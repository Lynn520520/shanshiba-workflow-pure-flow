"""Google Flow 純雲端版成片組裝腳本（無本機 ComfyUI／無本機配音）：
直接採用 Google Flow 生成之影片與原生聲音（<shot_id>/flow_raw.mp4），
燒錄底部置中字幕、統一 1920x1080 @ 24fps 與 -16 LUFS 響度，輸出 1080p 成片、手機版與 1fps 審查圖。

用法：
  python assemble_flow.py shots.json --work-dir . --out-dir ./cut [--font path/to/font.otf] [--title 片名]
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def _run(cmd: list[str], cwd: Path | None = None) -> None:
    res = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        check=False,
        cwd=str(cwd) if cwd else None,
    )
    if res.returncode != 0:
        raise RuntimeError(f"指令失敗 ({res.returncode}): {' '.join(cmd)}\n{res.stderr}")


def _probe_duration(media_path: Path) -> float:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(media_path)],
        capture_output=True, text=True, check=False,
    )
    return float(res.stdout.strip() or 0.0)


def _has_audio(media_path: Path) -> bool:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(media_path)],
        capture_output=True, text=True, check=False,
    )
    return bool(res.stdout.strip())


def _resolve_font(user_font: str | None) -> Path | None:
    candidates = []
    if user_font:
        candidates.append(Path(user_font).expanduser())
    here = Path(__file__).resolve()
    for base in (here.parents[2], Path.cwd(), Path(os.environ.get("AI_ROOT", r"C:\AI"))):
        candidates.append(base / "字型庫" / "源石黑體" / "GenSekiGothic2TW-B.otf")
        candidates.append(base / "fonts" / "GenSekiGothic2TW-B.otf")
    if os.name == "nt":
        candidates.append(Path(r"C:\Windows\Fonts\msjhbd.ttc"))
    else:
        candidates.append(Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"))
    for p in candidates:
        if p.is_file():
            return p.resolve()
    return None


_WIN_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def _validate_safe_filename(name: str, label: str = "名稱") -> str:
    """確保字串只代表單一安全檔名／目錄名（擋路徑穿越、尾端句點/空白、特殊字元及 Windows 保留名稱）。"""
    raw = name or ""
    cleaned = raw.strip()
    stem = cleaned.split(".")[0].upper() if cleaned else ""
    if (
        not cleaned
        or raw != cleaned
        or cleaned.endswith(".")
        or cleaned in (".", "..")
        or any(sep in cleaned for sep in ("/", "\\", "\x00"))
        or re.search(r'[<>:"|?*\x00-\x1f]', cleaned)
        or Path(cleaned).name != cleaned
        or stem in _WIN_RESERVED
    ):
        raise ValueError(f"不安全的{label}（禁止路徑、尾端句點/空白、特殊字元或系統保留名稱）: {name!r}")
    return cleaned


def _build_shot(shot: dict, work_dir: Path, tmp_dir: Path, idx: int, font_name: str | None) -> Path:
    sid = _validate_safe_filename(str(shot.get("shot_id") or shot.get("id") or f"S{idx:02d}"), "shot_id")
    dialogue = str(shot.get("dialogue") or "").strip()
    shot_dir = work_dir / sid

    raw_mp4 = shot_dir / "flow_raw.mp4"
    if not raw_mp4.is_file():
        raise FileNotFoundError(f"{sid}: 找不到 Google Flow 原始影片檔 {raw_mp4}")

    v_dur = _probe_duration(raw_mp4)
    has_bg_audio = _has_audio(raw_mp4)

    vf_parts = [
        "scale=1920:1080:force_original_aspect_ratio=decrease",
        "pad=1920:1080:(ow-iw)/2:(oh-ih)/2",
        "fps=24",
        "format=yuv420p",
    ]
    if dialogue and font_name:
        sub_txt = tmp_dir / f"{sid}_sub.txt"
        sub_txt.write_text(dialogue, encoding="utf-8")
        # Windows ffmpeg drawtext 遇到含中文或非 ASCII 絕對路徑容易發生存取違規 (0xC0000005)，
        # 因此在 tmp_dir 下以純 ASCII 相對檔名呼叫字型與字幕文字檔。
        vf_parts.append(
            f"drawtext=fontfile='{font_name}':"
            f"textfile='{sub_txt.name}':"
            "fontsize=52:fontcolor=white:borderw=4:bordercolor=black@0.85:"
            "box=1:boxcolor=black@0.45:boxborderw=14:"
            "x=(w-text_w)/2:y=h-th-64"
        )
    vf_chain = ",".join(vf_parts)

    out_seg = tmp_dir / f"{idx:03d}_{sid}.mp4"
    if has_bg_audio:
        _run([
            "ffmpeg", "-y", "-i", str(raw_mp4),
            "-vf", vf_chain,
            "-af", "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=11",
            "-c:v", "libx264", "-crf", "17", "-preset", "medium",
            "-c:a", "aac", "-b:a", "192k", str(out_seg),
        ], cwd=tmp_dir)
    else:
        _run([
            "ffmpeg", "-y", "-i", str(raw_mp4),
            "-f", "lavfi", "-t", f"{v_dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
            "-vf", vf_chain, "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-crf", "17", "-preset", "medium",
            "-c:a", "aac", "-b:a", "192k", "-shortest", str(out_seg),
        ], cwd=tmp_dir)
    return out_seg


def _normalize_final_loudness(src_mp4: Path, dst_mp4: Path) -> None:
    """兩段式 loudnorm 將串接後的成片精準校準至 -16 LUFS（僅重編碼音軌、視訊 stream copy）。"""
    probe_res = subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(src_mp4),
            "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
            "-f", "null", os.devnull,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    m = re.search(r"\{\s*\"input_i\"\s*:.*?\}", probe_res.stderr, re.S)
    if not m:
        shutil.copy2(src_mp4, dst_mp4)
        return
    stats = json.loads(m.group(0))
    try:
        in_i = float(stats["input_i"])
    except (KeyError, ValueError, TypeError):
        shutil.copy2(src_mp4, dst_mp4)
        return
    if not math.isfinite(in_i) or in_i <= -69.0:
        shutil.copy2(src_mp4, dst_mp4)
        return

    af = (
        f"loudnorm=I=-16:TP=-1.5:LRA=11:"
        f"measured_I={stats['input_i']}:"
        f"measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:"
        f"measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true"
    )
    _run([
        "ffmpeg", "-y", "-i", str(src_mp4),
        "-c:v", "copy", "-af", af,
        "-c:a", "aac", "-ar", "48000", "-b:a", "192k", str(dst_mp4),
    ])


def main() -> int:
    parser = argparse.ArgumentParser(description="Google Flow 純雲端版成片組裝（純 ffmpeg）")
    parser.add_argument("shots_json", type=Path, help="shots.json 分鏡檔路徑")
    parser.add_argument("--work-dir", type=Path, required=True, help="各鏡資料夾所在的根目錄（包含 <shot_id>/flow_raw.mp4）")
    parser.add_argument("--out-dir", type=Path, required=True, help="成片輸出目錄")
    parser.add_argument("--font", help="字幕字型檔路徑（預設自動尋找源石黑體或系統粗黑體）")
    parser.add_argument("--title", help="輸出片名（預設取 shots.json 的 project 欄位）")
    args = parser.parse_args()

    shots_path = args.shots_json.expanduser().resolve()
    work_dir = args.work_dir.expanduser().resolve()
    out_dir = args.out_dir.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    spec = json.loads(shots_path.read_text(encoding="utf-8"))
    shots = spec.get("shots", [])
    if not shots:
        raise SystemExit("shots.json 沒有任何鏡頭")

    title = _validate_safe_filename(str(args.title or spec.get("project") or shots_path.stem), "片名 (--title / project)")
    font_path = _resolve_font(args.font)
    print(f"[font] {font_path or '找不到字型，將略過字幕燒錄'}")

    with tempfile.TemporaryDirectory(prefix="assemble_flow_") as tmp_str:
        tmp = Path(tmp_str)
        font_name: str | None = None
        if font_path:
            local_font = tmp / f"sub_font{font_path.suffix}"
            shutil.copy2(font_path, local_font)
            font_name = local_font.name
        segs = [_build_shot(s, work_dir, tmp, idx, font_name) for idx, s in enumerate(shots, 1)]
        concat_txt = tmp / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{s.name}'" for s in segs), encoding="utf-8")

        raw_concat = tmp / "raw_concat.mp4"
        out_1080 = out_dir / f"{title}_1080p.mp4"
        out_phone = out_dir / f"{title}_phone.mp4"
        out_grid = out_dir / "review_1fps.jpg"

        _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(raw_concat)])
        _normalize_final_loudness(raw_concat, out_1080)
        _run([
            "ffmpeg", "-y", "-i", str(out_1080),
            "-vf", "scale=1280:720", "-c:v", "libx264", "-crf", "23", "-preset", "medium",
            "-c:a", "aac", "-b:a", "128k", str(out_phone),
        ])
        total_dur = max(1, math.ceil(_probe_duration(out_1080)))
        rows = max(1, math.ceil(total_dur / 4))
        _run([
            "ffmpeg", "-y", "-i", str(out_1080),
            "-vf", f"fps=1,scale=384:-1,tile=4x{rows}",
            "-frames:v", "1", str(out_grid),
        ])

    print(f"[ok] 1080p 成片: {out_1080} ({out_1080.stat().st_size} bytes)")
    print(f"[ok] 手機版:    {out_phone} ({out_phone.stat().st_size} bytes)")
    print(f"[ok] 1fps 審查: {out_grid}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
