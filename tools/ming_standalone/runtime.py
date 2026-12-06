# Copyright (c) Ant Group. All rights reserved.
# Adapted from inclusionAI/Ming-3.0-tts and Saganaki22/ComfyUI-Ming-3-tts.
# Copyright (c) 2025 inclusionAI. Licensed under the MIT License (see LICENSE and NOTICE.md).
"""Pure PyTorch standalone synthesis runtime for Ming-3.0-tts-0.5b."""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import tempfile
import time
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import onnxruntime
import soundfile as sf
import torch
import torchaudio.compliance.kaldi as kaldi
import torchaudio.functional as AF
from torch.nn import functional as F

from .manifest import HF_BUNDLE_FILES, HF_BUNDLE_MANIFEST, HF_BUNDLE_REPO, HF_BUNDLE_REVISION, verify_file_sha256
from .model import MingModel, _StandaloneOps, load_tokenizer, load_weights
from .prompts import build_prompt
from .text_segment import split_text

# 繁→簡後「著」字詞尾校正：簡體「著」只讀 zhù（著作），動作持續助詞須寫「着」。
ZHU_WORDS = (
    "著作", "著名", "著称", "著述", "著录", "著者", "著书", "著有",
    "名著", "原著", "巨著", "专著", "论著", "编著", "合著", "译著",
    "遗著", "新著", "拙著", "大著", "土著", "显著", "卓著", "昭著",
    "彰著", "撰著",
)


def fix_zhe(text: str) -> str:
    keep = {i for w in ZHU_WORDS for m in re.finditer(w, text) for i in range(m.start(), m.end())}
    return "".join("着" if c == "著" and i not in keep else c for i, c in enumerate(text))


def normalize_zh_text(text: str, use_opencc: bool = True) -> str:
    """Strip inline reading hints and normalize Traditional Chinese to Simplified glyphs for Ming."""
    cleaned = re.sub(r"\[:[^\]]*\]", "", text)
    if not use_opencc:
        return fix_zhe(cleaned)
    try:
        import opencc  # type: ignore

        converter = opencc.OpenCC("t2s")
        return fix_zhe(converter.convert(cleaned))
    except ImportError:
        logging.warning("未安裝 opencc，將跳過繁轉簡（若台詞含繁體字，建議 pip install opencc）。")
        return fix_zhe(cleaned)


@dataclass
class SynthesisConfig:
    task: str = "clone"
    language: str = "Chinese"
    seed: int = 42
    cfg: float = 2.0
    flow_steps: int = 10
    sigma: float = 0.25
    temperature: float = 0.0
    max_steps: int = 250
    trim: bool = True
    style: Optional[str] = None
    emotion: Optional[str] = None
    speed: Optional[str] = None
    pitch: Optional[str] = None
    volume: Optional[str] = None
    dialect: Optional[str] = None
    voice: Optional[str] = None
    instruction: Optional[str] = None
    use_opencc: bool = True


@dataclass
class SynthesisResult:
    waveform: torch.Tensor
    sample_rate: int
    duration_sec: float
    elapsed_sec: float
    rtf: float


def load_audio_wav(path: Path) -> tuple[torch.Tensor, int]:
    """Read an audio file via soundfile and return (channels, samples) float32 CPU tensor."""
    data, sr = sf.read(str(path), dtype="float32", always_2d=True)
    wave = torch.from_numpy(data.T.copy()).float().cpu()
    if wave.shape[0] > 1:
        wave = wave.mean(dim=0, keepdim=True)
    return wave, int(sr)


def save_audio_wav(path: Path, waveform: torch.Tensor, sample_rate: int, *, force: bool = False) -> None:
    path = Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    audio = waveform.detach().float().cpu().squeeze()
    if audio.ndim != 1:
        audio = audio.mean(dim=0)
    if force:
        fd, tmp_name = tempfile.mkstemp(prefix=".tmp_ming_", suffix=".wav", dir=str(path.parent))
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "wb") as f:
                sf.write(f, audio.numpy(), sample_rate, format="WAV", subtype="PCM_16")
            os.replace(tmp_path, path)
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise
        return
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    try:
        fd = os.open(str(path), flags, 0o666)
    except FileExistsError as exc:
        raise FileExistsError(f"輸出檔已存在，為避免誤覆寫已停止：{path}（請加 --force 才允許覆寫）") from exc
    try:
        with os.fdopen(fd, "wb") as f:
            sf.write(f, audio.numpy(), sample_rate, format="WAV", subtype="PCM_16")
    except Exception:
        path.unlink(missing_ok=True)
        raise


def download_ming_bundle(
    target_dir: Path,
    repo_id: str = HF_BUNDLE_REPO,
    revision: str = HF_BUNDLE_REVISION,
) -> Dict[str, Path]:
    """Explicitly download pinned Ming-3.0-tts-0.5b BF16 weights + config/tokenizer + campplus.onnx with SHA-256 verification."""
    try:
        from huggingface_hub import hf_hub_download  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "需要 huggingface_hub 才能使用 --download；請執行: pip install huggingface_hub"
        ) from exc

    target_dir = target_dir.expanduser().resolve()
    target_dir.mkdir(parents=True, exist_ok=True)
    resolved: Dict[str, Path] = {}
    for remote_path in HF_BUNDLE_FILES:
        meta = HF_BUNDLE_MANIFEST[remote_path]
        local_path = target_dir / remote_path
        if verify_file_sha256(local_path, meta["sha256"], meta["size"]):
            resolved[remote_path] = local_path
            continue
        if local_path.exists():
            logging.warning("偵測到 %s 大小或雜湊不符（可能為不完整殘檔），將重新下載。", local_path.name)
        logging.info("下載 %s (%s @ %s)...", remote_path, repo_id, revision[:8])
        cached = Path(hf_hub_download(repo_id=repo_id, revision=revision, filename=remote_path))
        fd, tmp_name = tempfile.mkstemp(prefix=".tmp_dl_", suffix=f"_{remote_path}", dir=str(target_dir))
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            shutil.copy2(cached, tmp_path)
            if not verify_file_sha256(tmp_path, meta["sha256"], meta["size"]):
                raise RuntimeError(
                    f"下載檔案 {remote_path} 完整性驗證失敗（預期 SHA-256={meta['sha256']}）。"
                )
            os.replace(tmp_path, local_path)
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise
        resolved[remote_path] = local_path
    stale_index = target_dir / "model.safetensors.index.json"
    if stale_index.is_file():
        logging.warning("偵測到舊分片索引檔 %s，將移除以免干擾單檔模型載入。", stale_index.name)
        stale_index.unlink(missing_ok=True)
    incomplete_marker = target_dir / ".incomplete"
    if incomplete_marker.exists():
        incomplete_marker.unlink(missing_ok=True)
    return resolved


def speaker_embeddings(references: Sequence[Dict[str, Any]], campplus_path: Path) -> torch.Tensor:
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 2
    session = onnxruntime.InferenceSession(
        str(campplus_path), sess_options=options, providers=["CPUExecutionProvider"]
    )
    input_name = session.get_inputs()[0].name
    embeddings: List[torch.Tensor] = []
    for ref in references:
        waveform, sr = ref["waveform"], int(ref["sample_rate"])
        if waveform.shape[0] > 1:
            waveform = waveform.mean(dim=0, keepdim=True)
        waveform = waveform.float().cpu()
        if sr != 16000:
            waveform = AF.resample(waveform, sr, 16000)
        features = kaldi.fbank(waveform, num_mel_bins=80, dither=0, sample_frequency=16000)
        features = features - features.mean(dim=0, keepdim=True)
        embedding = session.run(None, {input_name: features.unsqueeze(0).numpy()})[0]
        embeddings.append(torch.from_numpy(embedding).reshape(1, -1))
    return torch.cat(embeddings)


def reference_waveform(
    references: Sequence[Dict[str, Any]], sample_rate: int, align: int
) -> torch.Tensor:
    waves: List[torch.Tensor] = []
    for ref in references:
        wave, sr = ref["waveform"].float().cpu(), int(ref["sample_rate"])
        if wave.shape[0] > 1:
            wave = wave.mean(dim=0, keepdim=True)
        waves.append(AF.resample(wave, sr, sample_rate) if sr != sample_rate else wave)
    waveform = torch.cat(waves, dim=-1)
    pad = -waveform.shape[-1] % align
    return F.pad(waveform, (pad, 0))


def trim_silence(waveform: torch.Tensor, sample_rate: int) -> torch.Tensor:
    frame, tail = int(sample_rate * 0.1), int(sample_rate * 0.3)
    if waveform.shape[-1] < frame:
        return waveform[..., :tail]
    usable = waveform.shape[-1] // frame * frame
    scores = waveform[..., :usable].unfold(-1, frame, frame).abs().mean(dim=-1).flatten()
    active = torch.nonzero(scores > 1e-3).flatten()
    end = (int(active[-1]) + 1) * frame + tail if active.numel() else tail
    return waveform[..., : min(end, usable)]


def generated_reference(waveform: torch.Tensor, sample_rate: int, text: str) -> Dict[str, Any]:
    frame = max(1, int(sample_rate * 0.01))
    scores = F.pad(waveform.abs(), (0, -waveform.shape[-1] % frame))
    scores = scores.unfold(-1, frame, frame).mean(dim=-1).flatten()
    active = torch.nonzero(scores > 1e-3).flatten()
    if not active.numel():
        raise RuntimeError("Ming 首段音色描述未產生可辨識語音，請更換 seed 或風格描述。")
    end = min(waveform.shape[-1], (int(active[-1]) + 1) * frame)
    speech = waveform[..., :end].detach().float().cpu().contiguous()
    return {"waveform": speech, "sample_rate": sample_rate, "text": text}


def resolve_device_and_dtype(
    device_arg: str = "auto", precision: str = "auto", *, allow_cpu: bool = False
) -> tuple[torch.device, torch.dtype]:
    dev_str = device_arg.strip().lower()
    if dev_str == "cpu":
        if not allow_cpu:
            raise ValueError("CPU 推論必須明確同時設定 allow_cpu=True 與 device='cpu'。")
        device = torch.device("cpu")
    else:
        if not torch.cuda.is_available() or torch.cuda.device_count() < 1:
            raise RuntimeError("找不到可用的 CUDA 裝置，且已停用自動退回 CPU。")
        target = "cuda:0" if dev_str in ("auto", "cuda") else dev_str
        device = torch.device(target)
        if device.type != "cuda":
            raise ValueError(f"不支援的裝置類型 {device_arg!r}；僅接受 auto、cuda[:idx] 或成對的 --allow-cpu --device cpu。")
        idx = 0 if device.index is None else device.index
        if idx >= torch.cuda.device_count():
            raise ValueError(f"找不到裝置 {device_arg}（共有 {torch.cuda.device_count()} 張 CUDA GPU）。")
    if precision == "fp32":
        dtype = torch.float32
    elif precision == "bf16":
        if device.type == "cpu":
            raise ValueError("CPU 模式不支援 --precision bf16，請改用 --precision fp32 或 auto。")
        with torch.cuda.device(device):
            if not torch.cuda.is_bf16_supported():
                raise ValueError(f"選定裝置 {device} 不支援 BF16，請改用 --precision fp32 或 auto。")
        dtype = torch.bfloat16
    else:
        if device.type == "cuda":
            with torch.cuda.device(device):
                dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float32
        else:
            dtype = torch.float32
    return device, dtype


class MingStandaloneTTS:
    """Zero-ComfyUI standalone inference runner for Ming-3.0-tts-0.5b."""

    def __init__(
        self,
        model_dir: Path,
        config_path: Path,
        tokenizer_dir: Path,
        campplus_path: Path,
        device: str = "auto",
        precision: str = "auto",
        allow_cpu: bool = False,
    ) -> None:
        self.model_dir = Path(model_dir).resolve()
        self.config_path = Path(config_path).resolve()
        self.tokenizer_dir = Path(tokenizer_dir).resolve()
        self.campplus_path = Path(campplus_path).resolve()

        self.config = json.loads(self.config_path.read_text(encoding="utf-8"))
        if self.config.get("model_type") != "dense":
            raise ValueError(
                f"獨立執行器僅支援 Ming-3.0-tts-0.5b (model_type='dense')，目前為 {self.config.get('model_type')!r}"
            )
        self.device, self.dtype = resolve_device_and_dtype(device, precision, allow_cpu=allow_cpu)
        with torch.device("meta"):
            model = MingModel(self.config, _StandaloneOps)
        load_weights(model, self.model_dir, self.dtype)
        model.eval()
        self.model = model.to(self.device)
        self.tokenizer = load_tokenizer(self.tokenizer_dir)

    def _encode_reference(
        self, references: Sequence[Dict[str, Any]]
    ) -> tuple[torch.Tensor, torch.Tensor]:
        audio_cfg = self.config["audio_tokenizer_config"]
        patch_size = self.config["ditar_config"]["patch_size"]
        align = audio_cfg["enc_kwargs"]["hop_size"] * max(1, audio_cfg["patch_size"]) * patch_size
        waveform = reference_waveform(references, audio_cfg["sample_rate"], align)
        waveform = waveform.to(device=self.device, dtype=self.dtype)
        latent = self.model.audio.encoder(waveform)
        grouped = latent.reshape(-1, patch_size, audio_cfg["enc_kwargs"]["latent_dim"])
        hidden = self.model.linear_proj_audio(grouped)
        return latent, hidden.reshape(1, -1, self.config["llm_config"]["hidden_size"])

    def _decode_fragment(
        self,
        text: str,
        task: str,
        values: Dict[str, Any],
        speaker_count: int,
        speakers: Optional[torch.Tensor],
        prompt_latent: Optional[torch.Tensor],
        prompt_hidden: Optional[torch.Tensor],
        reference_text: Optional[str],
        cfg: SynthesisConfig,
    ) -> torch.Tensor:
        audio_cfg = self.config["audio_tokenizer_config"]
        patch_size = self.config["ditar_config"]["patch_size"]
        history_size = self.config["ditar_config"].get("history_patch_size", patch_size)
        latent_dim = audio_cfg["enc_kwargs"]["latent_dim"]
        ids, positions = build_prompt(
            self.tokenizer,
            self.config,
            task,
            text,
            values,
            speaker_count,
            0 if prompt_hidden is None else prompt_hidden.shape[1],
            reference_text,
        )
        token_ids = torch.tensor([ids], device=self.device, dtype=torch.long)
        backbone = self.model.model.model
        current = backbone.embed_tokens(token_ids)
        if speakers is None:
            for pos in positions:
                current[:, pos] = 0
        else:
            projected = self.model.spk_head(speakers.to(device=self.device, dtype=self.dtype))
            for i, pos in enumerate(positions):
                current[:, pos] = projected[i]
        if prompt_hidden is not None:
            current[:, -prompt_hidden.shape[1] :] = prompt_hidden

        history = torch.zeros((1, history_size, latent_dim), device=self.device, dtype=self.dtype)
        if prompt_latent is not None:
            take = min(history_size, prompt_latent.shape[1])
            history[:, -take:] = prompt_latent[:, -take:]

        cache: List[List[torch.Tensor]] = [[] for _ in backbone.layers]
        generated: List[torch.Tensor] = []
        minimum = 5
        for step in range(cfg.max_steps):
            hidden = backbone(current, cache)
            hidden = hidden[:, -1:]
            sampled = self.model.flowloss.sample(
                hidden, history, patch_size, cfg.cfg, cfg.sigma, cfg.temperature, cfg.flow_steps
            )
            generated.append(sampled)
            current = self.model.linear_proj_audio(sampled)
            history = torch.cat((history, sampled), dim=1)[:, -history_size:].clone()
            stop = self.model.stop_head(hidden).softmax(dim=-1)[0, 0, 1]
            if step + 1 >= minimum and stop > 0.5:
                break
        latents = torch.cat(generated, dim=1)
        return self.model.audio.decoder(latents).float().cpu()

    def synthesize(
        self,
        text: str,
        cfg: SynthesisConfig,
        ref_wav: Optional[Path] = None,
        ref_text: Optional[str] = None,
    ) -> SynthesisResult:
        if not text.strip():
            raise ValueError("待合成文字不可為空。")
        started = time.perf_counter()
        norm_text = normalize_zh_text(text, use_opencc=cfg.use_opencc)
        norm_ref_text = normalize_zh_text(ref_text, use_opencc=cfg.use_opencc) if ref_text else None

        references: List[Dict[str, Any]] = []
        if cfg.task == "clone":
            if ref_wav is None or not norm_ref_text:
                raise ValueError("聲音克隆模式（clone）必須同時提供 --ref 參考音檔與 --ref-text 參考逐字稿。")
            wave, sr = load_audio_wav(ref_wav)
            references.append({"waveform": wave, "sample_rate": sr, "text": norm_ref_text})
        elif ref_wav is not None and norm_ref_text:
            wave, sr = load_audio_wav(ref_wav)
            references.append({"waveform": wave, "sample_rate": sr, "text": norm_ref_text})

        values = {
            "language": cfg.language,
            "style": cfg.style,
            "emotion": cfg.emotion,
            "speed": cfg.speed,
            "pitch": cfg.pitch,
            "volume": cfg.volume,
            "dialect": cfg.dialect,
            "voice": cfg.voice,
            "instruction": cfg.instruction or "",
        }
        sample_rate = int(self.config["audio_tokenizer_config"]["sample_rate"])
        speakers = speaker_embeddings(references, self.campplus_path) if references else None

        cuda_devices = [self.device.index or 0] if self.device.type == "cuda" else []
        device_ctx = torch.cuda.device(self.device) if self.device.type == "cuda" else nullcontext()
        with device_ctx, torch.inference_mode(), torch.random.fork_rng(devices=cuda_devices):
            torch.random.default_generator.manual_seed(cfg.seed)
            if self.device.type == "cuda":
                torch.cuda.manual_seed(cfg.seed)
            amp = (
                torch.autocast(device_type=self.device.type, dtype=self.dtype)
                if self.device.type in ("cuda", "xpu", "npu") and self.dtype != torch.float32
                else nullcontext()
            )
            with amp:
                prompt_latent = prompt_hidden = active_ref_text = None
                if cfg.task == "clone" and references:
                    prompt_latent, prompt_hidden = self._encode_reference(references)
                    active_ref_text = references[0]["text"]

                fragments = split_text(norm_text, cfg.task)
                reference_first = cfg.task in ("voice_design", "freeform") and len(fragments) > 1
                speaker_count = len(references)
                pieces: List[torch.Tensor] = []
                for idx, fragment in enumerate(fragments, 1):
                    wav = self._decode_fragment(
                        fragment,
                        cfg.task,
                        values,
                        speaker_count,
                        speakers,
                        prompt_latent,
                        prompt_hidden,
                        active_ref_text,
                        cfg,
                    )
                    if not torch.isfinite(wav).all():
                        raise FloatingPointError("Ming 產生了非有限數值音訊，請檢查權重或改用 --precision fp32。")
                    pieces.append(trim_silence(wav, sample_rate) if cfg.trim else wav)
                    if reference_first and idx == 1:
                        first_ref = generated_reference(wav, sample_rate, fragment)
                        speakers = speaker_embeddings([first_ref], self.campplus_path)
                        prompt_latent, prompt_hidden = self._encode_reference([first_ref])
                        active_ref_text, speaker_count = fragment, 1
                final_wave = torch.cat(pieces, dim=-1) if len(pieces) > 1 else pieces[0]

        elapsed = time.perf_counter() - started
        duration = float(final_wave.shape[-1]) / float(sample_rate)
        rtf = elapsed / max(duration, 1e-6)
        return SynthesisResult(
            waveform=final_wave,
            sample_rate=sample_rate,
            duration_sec=duration,
            elapsed_sec=elapsed,
            rtf=rtf,
        )
