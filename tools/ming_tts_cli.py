# Copyright (c) Ant Group. All rights reserved.
# Adapted from inclusionAI/Ming-3.0-tts and Saganaki22/ComfyUI-Ming-3-tts (MIT License).
"""免 ComfyUI 獨立版 Ming-3.0-TTS-0.5b 命令列工具（選配本機語音工具）。

不依賴 ComfyUI 伺服器或 comfy.* 套件，直接以純 PyTorch 執行 Ming-3.0-tts-0.5b 推論。
與 tools/hardware_check.py 共用裝置與精度（BF16／FP32）判斷邏輯及原始位元組顯存門檻；
必須成對指定 --allow-cpu --device cpu 才允許 CPU 慢速試跑，絕不靜默退回 CPU。

用法範例：
  # 1. 先檢查硬體與本機權重是否就緒
  python tools/ming_tts_cli.py --hardware-check

  # 2. 預覽固定版本權重與資產下載清單（無須先安裝 PyTorch）
  python tools/ming_tts_cli.py --download --dry-run

  # 3. 聲音設計模式（免參考音檔，直接用描述生出固定聲線）
  python tools/ming_tts_cli.py --task voice_design --style "溫暖沈穩的男聲說書人，吐字清晰" --text "今天我們來看一個有趣的小故事。" --out out.wav

  # 4. 聲音克隆模式（需附參考音檔與參考逐字稿）
  python tools/ming_tts_cli.py --task clone --ref ref.wav --ref-text "參考音檔原句" --text "要念的新台詞" --out out.wav

  # 5. 批次讀取 JSON 清單合成（預設原子防覆寫既有檔案，加 --force 才允許覆寫）
  python tools/ming_tts_cli.py --jobs dub_jobs.json
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import hardware_check  # noqa: E402
from ming_standalone.manifest import (  # noqa: E402
    HF_BUNDLE_FILES,
    HF_BUNDLE_MANIFEST,
    HF_BUNDLE_REPO,
    HF_BUNDLE_REVISION,
    verify_file_sha256,
)

VALID_TASKS = ("clone", "voice_design", "freeform", "ip")
VALID_EMOTIONS = ("happy", "sad", "angry", "afraid", "disgusted", "surprised", "neutral")
VALID_SPEEDS = ("slow", "medium", "fast")
VALID_LEVELS = ("low", "medium", "high")
VALID_DIALECTS = ("Sichuanese", "Cantonese")


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except OSError:
                pass


def _print_download_preview(download_dir: Path, report: Dict[str, Any]) -> None:
    target = download_dir.expanduser().resolve()
    files = report["local_files"]
    missing_keys = [k for k in ("weights_file", "config_file", "tokenizer_dir", "campplus_file") if not files.get(k)]
    print(
        f"[dry-run] 固定上游：{HF_BUNDLE_REPO} (revision={HF_BUNDLE_REVISION[:8]})\n"
        f"  目標下載目錄：{target}"
    )
    if not missing_keys:
        stale_idx = (Path(files["model_dir"]) / "model.safetensors.index.json").is_file() if files.get("model_dir") else False
        if not stale_idx:
            print(f"  既有機碼目錄：{files.get('model_dir')}")
            for fname in HF_BUNDLE_FILES:
                print(f"  - {fname:<22} : 已由本機路徑就緒（略過下載）")
            print(f"[dry-run] 本機資產已齊全，預計下載 0 / {len(HF_BUNDLE_FILES)} 個檔案。")
            return

    need_count = 0
    for fname in HF_BUNDLE_FILES:
        meta = HF_BUNDLE_MANIFEST[fname]
        fpath = target / fname
        if verify_file_sha256(fpath, meta["sha256"], meta["size"]):
            state = "已完整存在於目標目錄（略過下載）"
        elif fpath.exists():
            state = "存在不完整或雜湊不符殘檔（將重新下載並原子替換）"
            need_count += 1
        else:
            state = "將從 HuggingFace 下載"
            need_count += 1
        print(f"  - {fname:<22} : {state}")
    print(f"[dry-run] 預計下載 {need_count} / {len(HF_BUNDLE_FILES)} 個檔案。")


def _resolve_or_download_paths(
    report: Dict[str, Any],
    download: bool,
    download_dir: Path,
    dry_run: bool,
) -> tuple[Path, Path, Path, Path]:
    if download and dry_run:
        _print_download_preview(download_dir, report)
        raise SystemExit(0)

    files = dict(report["local_files"])
    missing = [k for k in ("weights_file", "config_file", "tokenizer_dir", "campplus_file") if not files.get(k)]
    if missing and download:
        from ming_standalone.runtime import download_ming_bundle

        downloaded = download_ming_bundle(download_dir)
        files = {
            "model_dir": str(download_dir.resolve()),
            "weights_file": str(downloaded["model.safetensors"]),
            "config_file": str(downloaded["config.json"]),
            "tokenizer_dir": str(download_dir.resolve()),
            "campplus_file": str(downloaded["campplus.onnx"]),
        }
    elif missing:
        raise SystemExit(
            "[error] 找不到完整的本機 Ming-3.0-tts-0.5b 權重或設定檔。\n"
            f"  缺少項目: {', '.join(missing)}\n"
            "  解法 1（建議一般電腦）：改用 Google Flow 雲端素材模式（@角色 + @語音），無須下載任何權重。\n"
            "  解法 2（選配本機執行）：加上 --download 參數從 HuggingFace 下載至快取目錄，\n"
            "          或使用 --model-dir / --assets-dir 指定既有模型資料夾。"
        )

    assert files["model_dir"] and files["config_file"] and files["tokenizer_dir"] and files["campplus_file"]
    return (
        Path(files["model_dir"]),
        Path(files["config_file"]),
        Path(files["tokenizer_dir"]),
        Path(files["campplus_file"]),
    )


def _parse_int(value: Any, name: str, idx: int, minimum: int, maximum: int) -> int:
    if isinstance(value, (bool, float)):
        raise SystemExit(f"[error] 第 {idx} 筆的 {name} 必須為整數，不可為布林或小數（收到 {value!r}）。")
    if isinstance(value, str):
        if not value.strip().lstrip("+-").isdigit():
            raise SystemExit(f"[error] 第 {idx} 筆的 {name} 必須為整數字串（收到 {value!r}）。")
        parsed = int(value)
    elif isinstance(value, int):
        parsed = value
    else:
        raise SystemExit(f"[error] 第 {idx} 筆的 {name} 必須為整數（收到 {type(value).__name__}）。")
    if not (minimum <= parsed <= maximum):
        raise SystemExit(f"[error] 第 {idx} 筆的 {name}={parsed} 超出範圍 [{minimum}, {maximum}]。")
    return parsed


def _parse_float(value: Any, name: str, idx: int, minimum: float, maximum: float) -> float:
    if isinstance(value, bool):
        raise SystemExit(f"[error] 第 {idx} 筆的 {name} 不可為布林值。")
    if not isinstance(value, (int, float, str)):
        raise SystemExit(f"[error] 第 {idx} 筆的 {name} 必須為數值（收到 {type(value).__name__}）。")
    try:
        parsed = float(value)
    except ValueError as exc:
        raise SystemExit(f"[error] 第 {idx} 筆的 {name} 必須為數值，收到 {value!r}。") from exc
    if not (minimum <= parsed <= maximum):
        raise SystemExit(f"[error] 第 {idx} 筆的 {name}={parsed} 超出範圍 [{minimum}, {maximum}]。")
    return parsed


def _parse_opt_str(
    value: Any, name: str, idx: int, allowed: Optional[tuple[str, ...]] = None
) -> Optional[str]:
    if value is None:
        return None
    if not isinstance(value, str):
        raise SystemExit(f"[error] 第 {idx} 筆的 {name} 必須為字串或 null（收到 {type(value).__name__}）。")
    cleaned = value.strip()
    if not cleaned:
        return None
    if allowed is not None and cleaned not in allowed:
        raise SystemExit(f"[error] 第 {idx} 筆的 {name}={cleaned!r} 無效，請選用 {allowed}。")
    return cleaned


def _load_jobs(args: argparse.Namespace) -> List[Dict[str, Any]]:
    if args.jobs:
        jobs_path = Path(args.jobs).expanduser()
        if not jobs_path.is_file():
            raise SystemExit(f"[error] 找不到批次清單檔: {jobs_path}")
        try:
            raw = json.loads(jobs_path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SystemExit(f"[error] 無法讀取或解析 --jobs JSON: {exc}") from exc
        if not isinstance(raw, list) or not raw:
            raise SystemExit("[error] --jobs JSON 必須是非空陣列。")
        jobs = raw
    else:
        if not args.text:
            raise SystemExit("[error] 請指定 --text \"要念的台詞\"，或提供 --jobs <清單.json>。")
        if not args.out:
            raise SystemExit("[error] 單句合成請指定 --out <輸出.wav>。")
        jobs = [
            {
                "id": "single",
                "text": args.text,
                "out": args.out,
                "task": args.task,
                "ref": args.ref,
                "ref_text": args.ref_text,
                "style": args.style,
                "emotion": args.emotion,
                "speed": args.speed,
                "pitch": args.pitch,
                "volume": args.volume,
                "dialect": args.dialect,
                "voice": args.voice,
                "instruction": args.instruction,
                "seed": args.seed,
                "cfg": args.cfg,
                "flow_steps": args.flow_steps,
                "max_steps": args.max_steps,
                "language": args.language,
            }
        ]

    seen_outputs: set[Path] = set()
    normalized_jobs: List[Dict[str, Any]] = []
    for idx, job in enumerate(jobs, 1):
        if not isinstance(job, dict):
            raise SystemExit(f"[error] 第 {idx} 筆工作必須為 JSON 物件（dict）。")
        text_val = job.get("text")
        if not isinstance(text_val, str) or not text_val.strip():
            raise SystemExit(f"[error] 第 {idx} 筆工作的 text 必須為非空字串。")
        out_val = job.get("out")
        if not isinstance(out_val, str) or not out_val.strip():
            raise SystemExit(f"[error] 第 {idx} 筆工作的 out 必須為非空輸出路徑字串。")
        out_path = Path(out_val).expanduser().resolve()
        if out_path in seen_outputs:
            raise SystemExit(f"[error] 批次清單內有重複的輸出路徑: {out_path}")
        seen_outputs.add(out_path)
        if out_path.exists() and not args.force:
            raise SystemExit(f"[error] 輸出檔已存在，為避免誤覆寫已停止：{out_path}（若確定要覆寫請加 --force）")

        task = job.get("task", args.task)
        if not isinstance(task, str) or task not in VALID_TASKS:
            raise SystemExit(f"[error] 第 {idx} 筆的 task={task!r} 無效，請選用 {VALID_TASKS}。")

        style = _parse_opt_str(job.get("style", args.style), "style", idx)
        emotion = _parse_opt_str(job.get("emotion", args.emotion), "emotion", idx, VALID_EMOTIONS)
        speed = _parse_opt_str(job.get("speed", args.speed), "speed", idx, VALID_SPEEDS)
        pitch = _parse_opt_str(job.get("pitch", args.pitch), "pitch", idx, VALID_LEVELS)
        volume = _parse_opt_str(job.get("volume", args.volume), "volume", idx, VALID_LEVELS)
        dialect = _parse_opt_str(job.get("dialect", args.dialect), "dialect", idx, VALID_DIALECTS)
        voice = _parse_opt_str(job.get("voice", args.voice), "voice", idx)
        language = _parse_opt_str(job.get("language", args.language), "language", idx) or "Chinese"
        instruction = _parse_opt_str(job.get("instruction", args.instruction), "instruction", idx)
        if task == "freeform" and not instruction:
            raise SystemExit(f"[error] 第 {idx} 筆為 freeform 模式，必須提供非空 instruction。")

        raw_ref = job.get("ref") if job.get("ref") is not None else args.ref
        raw_ref_text = job.get("ref_text") if job.get("ref_text") is not None else args.ref_text
        if raw_ref is not None and not isinstance(raw_ref, str):
            raise SystemExit(f"[error] 第 {idx} 筆的 ref 必須為檔案路徑字串或 null（收到 {type(raw_ref).__name__}）。")
        ref_val = raw_ref.strip() if isinstance(raw_ref, str) and raw_ref.strip() else None
        ref_text_val = _parse_opt_str(raw_ref_text, "ref_text", idx)

        if task == "clone":
            if not ref_val or not ref_text_val:
                raise SystemExit(
                    f"[error] 第 {idx} 筆為 clone 模式，必須同時提供 --ref 音檔與 --ref-text 參考逐字稿"
                    "（或改用 --task voice_design 免參考音檔生成）。"
                )
            if not Path(ref_val).expanduser().is_file():
                raise SystemExit(f"[error] 第 {idx} 筆找不到參考音檔: {ref_val}")
        elif ref_val is not None:
            if not Path(ref_val).expanduser().is_file():
                raise SystemExit(f"[error] 第 {idx} 筆找不到指定的參考音檔: {ref_val!r}")

        no_trim = job.get("no_trim", args.no_trim)
        if not isinstance(no_trim, bool):
            raise SystemExit(f"[error] 第 {idx} 筆的 no_trim 必須為布林值。")

        seed = _parse_int(job.get("seed", args.seed), "seed", idx, 0, 2 ** 31 - 1)
        flow_steps = _parse_int(job.get("flow_steps", args.flow_steps), "flow_steps", idx, 1, 64)
        max_steps = _parse_int(job.get("max_steps", args.max_steps), "max_steps", idx, 1, 2000)
        cfg = _parse_float(job.get("cfg", args.cfg), "cfg", idx, 0.0, 20.0)

        normalized_jobs.append(
            {
                "id": job.get("id", f"job-{idx}"),
                "text": text_val,
                "task": task,
                "out_path": out_path,
                "ref_path": Path(ref_val).expanduser().resolve() if ref_val else None,
                "ref_text": ref_text_val,
                "style": style,
                "emotion": emotion,
                "speed": speed,
                "pitch": pitch,
                "volume": volume,
                "dialect": dialect,
                "voice": voice,
                "language": language,
                "instruction": instruction,
                "no_trim": no_trim,
                "seed": seed,
                "flow_steps": flow_steps,
                "max_steps": max_steps,
                "cfg": cfg,
            }
        )
    return normalized_jobs


def main(argv: Optional[List[str]] = None) -> int:
    _configure_stdio()
    logging.basicConfig(level=logging.INFO, format="[ming] %(message)s")

    parser = argparse.ArgumentParser(description="免 ComfyUI 獨立版 Ming-3.0-TTS-0.5b 命令列工具")
    parser.add_argument("--hardware-check", action="store_true", help="只執行硬體與套件檢查並印出路線建議")
    parser.add_argument("--ignore-gpu", action="store_true", help="模擬無 GPU 環境（測試硬體檢查與保護機制用）")
    parser.add_argument("--allow-cpu", action="store_true", help="須與 --device cpu 成對使用，明確授權純 CPU 慢速推論")
    parser.add_argument("--dry-run", action="store_true", help="只驗證環境、權重路徑（或 --download 計畫）與清單，不載入模型")
    parser.add_argument("--download", action="store_true", help="若本機找不到權重與設定檔，從 HuggingFace 下載（約 3 GB）")
    parser.add_argument(
        "--download-dir",
        default=str(Path.home() / ".cache" / "ming_tts" / "Ming-3.0-tts-0.5b"),
        help="使用 --download 時的存放目錄",
    )
    parser.add_argument("--model-dir", default=None, help="Ming-3.0-tts-0.5b 權重資料夾（含 model.safetensors）")
    parser.add_argument("--assets-dir", default=None, help="含 config.json、tokenizer.json、campplus.onnx 的資料夾")
    parser.add_argument("--device", default="auto", help="運算裝置（auto / cuda:0 / cpu）")
    parser.add_argument("--precision", default="auto", choices=("auto", "bf16", "fp32"), help="推論精度")
    parser.add_argument("--force", action="store_true", help="允許覆寫既有輸出檔案")

    parser.add_argument("--jobs", default=None, help="批次合成 JSON 檔路徑")
    parser.add_argument("--text", default=None, help="單句待合成台詞")
    parser.add_argument("--out", default=None, help="單句輸出 WAV 路徑")
    parser.add_argument(
        "--task",
        default="clone",
        choices=VALID_TASKS,
        help="合成模式（預設 clone；無參考音檔可用 voice_design）",
    )
    parser.add_argument("--ref", default=None, help="聲音克隆參考音檔（.wav / .flac）")
    parser.add_argument("--ref-text", default=None, help="參考音檔的逐字稿")
    parser.add_argument("--language", default="Chinese", help="目標語言（clone 模式用）")
    parser.add_argument("--style", default=None, help="風格描述（voice_design 模式用）")
    parser.add_argument("--emotion", default=None, help="情感（happy/sad/angry/neutral/...）")
    parser.add_argument("--speed", default=None, help="語速（slow/medium/fast）")
    parser.add_argument("--pitch", default=None, help="音高（low/medium/high）")
    parser.add_argument("--volume", default=None, help="音量（low/medium/high）")
    parser.add_argument("--dialect", default=None, help="方言（Sichuanese/Cantonese）")
    parser.add_argument("--voice", default=None, help="IP 角色名稱（ip 模式用）")
    parser.add_argument("--instruction", default=None, help="自由指令（freeform 模式用）")
    parser.add_argument("--seed", type=int, default=42, help="隨機種子")
    parser.add_argument("--cfg", type=float, default=2.0, help="Classifier-Free Guidance 係數")
    parser.add_argument("--flow-steps", type=int, default=10, help="Flow matching 步數")
    parser.add_argument("--max-steps", type=int, default=250, help="每段最大解碼步數")
    parser.add_argument("--no-trim", action="store_true", help="保留結尾靜音，不做自動修剪")
    parser.add_argument("--no-opencc", action="store_true", help="停用繁體→簡體字形正規化")
    args = parser.parse_args(argv)

    target_device = args.device.strip().lower()
    report = hardware_check.collect_report(
        REPO_ROOT,
        model_dir=args.model_dir,
        assets_dir=args.assets_dir,
        ignore_gpu=args.ignore_gpu,
        target_device=target_device,
        precision=args.precision,
    )
    if args.hardware_check:
        print(hardware_check.render_report_text(report))
        return 0

    if args.download and args.dry_run and not args.text and not args.jobs:
        _print_download_preview(Path(args.download_dir), report)
        return 0

    if (target_device == "cpu") != bool(args.allow_cpu):
        print(
            "[blocked] 為防止誤觸極慢的純 CPU 推論，使用 CPU 模式必須成對傳入 `--allow-cpu --device cpu`；\n"
            "         否則請維持預設純雲端 Google Flow 或改用支援 CUDA 的顯示卡。",
            file=sys.stderr,
        )
        return 2

    if not report["precision_supported"]:
        print(f"[blocked] {report['precision_error']}", file=sys.stderr)
        return 2

    if target_device != "cpu":
        if report["selected_gpu"] is None or report["recommendation"] == "pure_flow_recommended":
            print(hardware_check.render_report_text(report), file=sys.stderr)
            print(
                "\n[blocked] 選定裝置無法滿足 Ming-3.0-tts-0.5b 最低顯存／硬體門檻，已中止本機推論（不自動退回 CPU）。\n"
                "         一般教師建議改採 Google Flow 雲端固定語音；若仍要以純 CPU 測試，請明確同時加上 `--allow-cpu --device cpu`。",
                file=sys.stderr,
            )
            return 2
        if not report["torch_cuda"]:
            print(
                "[blocked] 偵測到 NVIDIA GPU，但目前 Python 的 PyTorch 未啟用 CUDA；已停止（不自動退回 CPU）。\n"
                "         請改裝 CUDA 版 PyTorch，或明確同時加上 `--allow-cpu --device cpu` 才允許 CPU 推論。",
                file=sys.stderr,
            )
            return 2

    if report["missing_required_packages"]:
        print(
            "[error] 缺少獨立版 Ming-3.0-TTS 必要 Python 套件："
            + ", ".join(report["missing_required_packages"])
            + "\n請先執行：\n"
            "  pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu128\n"
            "  pip install transformers tokenizers safetensors onnxruntime soundfile opencc huggingface_hub",
            file=sys.stderr,
        )
        return 1

    jobs = _load_jobs(args)
    model_dir, config_path, tokenizer_dir, campplus_path = _resolve_or_download_paths(
        report,
        download=args.download,
        download_dir=Path(args.download_dir),
        dry_run=args.dry_run,
    )

    if args.dry_run:
        print("[dry-run] 硬體與檔案驗證通過：")
        print(f"  device        : {target_device} (有效精度={report['effective_precision']})")
        print(f"  model_dir     : {model_dir}")
        print(f"  config_file   : {config_path}")
        print(f"  tokenizer_dir : {tokenizer_dir}")
        print(f"  campplus_file : {campplus_path}")
        print(f"  待處理筆數    : {len(jobs)} 筆")
        return 0

    from ming_standalone.runtime import MingStandaloneTTS, SynthesisConfig, save_audio_wav

    logging.info(
        "載入獨立版 Ming-3.0-tts-0.5b（零 ComfyUI，device=%s, precision=%s）...",
        target_device,
        report["effective_precision"],
    )
    engine = MingStandaloneTTS(
        model_dir=model_dir,
        config_path=config_path,
        tokenizer_dir=tokenizer_dir,
        campplus_path=campplus_path,
        device=target_device,
        precision=report["effective_precision"],
        allow_cpu=bool(args.allow_cpu and target_device == "cpu"),
    )

    for idx, job in enumerate(jobs, 1):
        cfg = SynthesisConfig(
            task=job["task"],
            language=job["language"],
            seed=job["seed"],
            cfg=job["cfg"],
            flow_steps=job["flow_steps"],
            max_steps=job["max_steps"],
            trim=not job["no_trim"],
            style=job["style"],
            emotion=job["emotion"],
            speed=job["speed"],
            pitch=job["pitch"],
            volume=job["volume"],
            dialect=job["dialect"],
            voice=job["voice"],
            instruction=job["instruction"],
            use_opencc=not args.no_opencc,
        )
        res = engine.synthesize(
            text=str(job["text"]),
            cfg=cfg,
            ref_wav=job["ref_path"],
            ref_text=job["ref_text"],
        )
        save_audio_wav(job["out_path"], res.waveform, res.sample_rate, force=args.force)
        print(
            f"[ok] [{idx}/{len(jobs)}] {job['out_path']} | {res.duration_sec:.2f}s "
            f"({res.sample_rate}Hz) | 耗時 {res.elapsed_sec:.2f}s (RTF {res.rtf:.2f})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
