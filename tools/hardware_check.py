# Copyright (c) Ant Group. All rights reserved. (portions aligned with ming_standalone manifest)
"""硬體與環境自動偵測工具（純雲端 Google Flow vs 選配免 ComfyUI Ming-3.0-TTS）。

僅使用 Python 標準函式庫（可選配偵測 PyTorch / NVIDIA GPU），不載入任何 AI 模型、
不自動下載權重，亦不啟動 ComfyUI。依據實際選定裝置（含 CUDA_VISIBLE_DEVICES 順序）、
原始位元組顯存（bytes）與實際推論精度（BF16 / FP32）給出一致建議。

用法：
  python tools/hardware_check.py
  python tools/hardware_check.py --json
  python tools/hardware_check.py --model-dir path/to/Ming-3.0-tts-0.5b
"""

from __future__ import annotations

import argparse
import ctypes
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


GIB = 1024 ** 3
MING_MIN_VRAM_BF16_BYTES = 4 * GIB
MING_COMFORTABLE_VRAM_BF16_BYTES = 6 * GIB
MING_MIN_VRAM_FP32_BYTES = 6 * GIB
MING_COMFORTABLE_VRAM_FP32_BYTES = 8 * GIB
COSY_VC_MIN_VRAM_BYTES = 2 * GIB
COSY_VC_COMFORTABLE_VRAM_BYTES = 4 * GIB
MING_MIN_RAM_GB = 8.0

REQUIRED_PYTHON_PACKAGES = (
    "torch",
    "transformers",
    "tokenizers",
    "safetensors",
    "onnxruntime",
    "torchaudio",
    "soundfile",
)
OPTIONAL_PYTHON_PACKAGES = ("opencc", "huggingface_hub")
COSY_VC_PYTHON_PACKAGES = (
    "torch",
    "torchaudio",
    "hyperpyyaml",
    "omegaconf",
    "hydra",
    "lightning",
    "onnxruntime",
    "librosa",
    "conformer",
    "diffusers",
    "soundfile",
    "whisper",
    "inflect",
    "pyarrow",
)
# Minimal valid ONNX ModelProto (ir_version=7, opset=13, single float[1] Identity node) used to test CUDAExecutionProvider loading.
_TINY_IDENTITY_ONNX = (
    b'\x08\x07:7\n\x10\n\x01x\x12\x01y"\x08Identity\x12\x01gZ\x0f\n\x01x\x12\n\n\x08\x08\x01\x12\x04\n\x02\x08\x01'
    b'b\x0f\n\x01y\x12\n\n\x08\x08\x01\x12\x04\n\x02\x08\x01B\x02\x10\r'
)


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except OSError:
                pass


def detect_ram_gb() -> Optional[float]:
    system = platform.system()
    try:
        if system == "Windows":
            class _MemoryStatusEx(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = _MemoryStatusEx()
            stat.dwLength = ctypes.sizeof(stat)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return round(stat.ullTotalPhys / GIB, 1)
        elif system == "Linux":
            meminfo = Path("/proc/meminfo")
            if meminfo.is_file():
                for line in meminfo.read_text(encoding="utf-8", errors="ignore").splitlines():
                    if line.startswith("MemTotal:"):
                        kb = int(line.split()[1])
                        return round((kb * 1024) / GIB, 1)
        elif system == "Darwin":
            res = subprocess.run(
                ["sysctl", "-n", "hw.memsize"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if res.returncode == 0 and res.stdout.strip().isdigit():
                return round(int(res.stdout.strip()) / GIB, 1)
    except Exception:
        return None
    return None


def _cuda_env_disabled() -> bool:
    raw = os.environ.get("CUDA_VISIBLE_DEVICES")
    if raw is None:
        return False
    return raw.strip().lower() in ("", "-1", "none", "null")


def _apply_cuda_visible_order(gpus: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Reorder nvidia-smi physical GPUs when CUDA_VISIBLE_DEVICES specifies integer indices."""
    raw = os.environ.get("CUDA_VISIBLE_DEVICES")
    if raw is None:
        return gpus
    tokens = [tok.strip() for tok in raw.split(",") if tok.strip()]
    if not tokens or not all(tok.isdigit() for tok in tokens):
        return gpus
    by_physical = {g["index"]: g for g in gpus}
    ordered: List[Dict[str, Any]] = []
    for logical_idx, tok in enumerate(tokens):
        phys = by_physical.get(int(tok))
        if phys is None:
            continue
        item = dict(phys)
        item["physical_index"] = phys["index"]
        item["index"] = logical_idx
        ordered.append(item)
    return ordered


def detect_nvidia_gpus(ignore_gpu: bool = False) -> Tuple[List[Dict[str, Any]], str]:
    if ignore_gpu or _cuda_env_disabled():
        return [], "disabled"
    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        try:
            res = subprocess.run(
                [
                    nvidia_smi,
                    "--query-gpu=index,name,memory.total,driver_version",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=6,
                check=False,
            )
            if res.returncode == 0 and res.stdout.strip():
                raw_gpus: List[Dict[str, Any]] = []
                for line in res.stdout.strip().splitlines():
                    parts = [p.strip() for p in line.split(",")]
                    if len(parts) >= 3:
                        try:
                            gpu_idx = int(parts[0])
                        except ValueError:
                            gpu_idx = len(raw_gpus)
                        try:
                            vram_mb = int(round(float(parts[2])))
                        except ValueError:
                            vram_mb = 0
                        vram_bytes = vram_mb * 1024 * 1024
                        raw_gpus.append(
                            {
                                "index": gpu_idx,
                                "name": parts[1],
                                "vram_bytes": vram_bytes,
                                "vram_mb": vram_mb,
                                "vram_gb": round(vram_bytes / GIB, 2),
                                "driver": parts[3] if len(parts) >= 4 else "",
                                "bf16_supported": None,
                            }
                        )
                ordered = _apply_cuda_visible_order(raw_gpus)
                if ordered:
                    return ordered, "nvidia-smi"
        except Exception:
            pass
    return [], "none"


def probe_torch_cuda(ignore_gpu: bool = False) -> Tuple[bool, Optional[str], List[Dict[str, Any]]]:
    if importlib.util.find_spec("torch") is None:
        return False, None, []
    try:
        import torch  # type: ignore

        ver = getattr(torch, "__version__", None)
        if ignore_gpu or _cuda_env_disabled():
            return False, ver, []
        if torch.cuda.is_available() and torch.cuda.device_count() > 0:
            cuda_gpus: List[Dict[str, Any]] = []
            for idx in range(torch.cuda.device_count()):
                props = torch.cuda.get_device_properties(idx)
                with torch.cuda.device(idx):
                    bf16_ok = bool(torch.cuda.is_bf16_supported())
                vram_bytes = int(props.total_memory)
                cuda_gpus.append(
                    {
                        "index": idx,
                        "name": props.name,
                        "vram_bytes": vram_bytes,
                        "vram_mb": int(round(vram_bytes / (1024 ** 2))),
                        "vram_gb": round(vram_bytes / GIB, 2),
                        "driver": "",
                        "bf16_supported": bf16_ok,
                    }
                )
            return True, ver, cuda_gpus
        return False, ver, []
    except Exception:
        return False, None, []


def _dedupe_paths(paths: List[Path]) -> List[Path]:
    seen: set[Path] = set()
    unique: List[Path] = []
    for p in paths:
        try:
            resolved = p.resolve()
        except OSError:
            resolved = p
        if resolved not in seen:
            seen.add(resolved)
            unique.append(resolved)
    return unique


def default_model_search_roots(repo_root: Path) -> List[Path]:
    roots: List[Path] = []
    for env_key in ("MING_TTS_MODEL_DIR", "MING_TTS_CACHE_DIR"):
        val = os.environ.get(env_key, "").strip()
        if val:
            roots.append(Path(val).expanduser())
    roots.extend(
        [
            repo_root / "models" / "Ming-3.0-tts-0.5b",
            Path.home() / ".cache" / "ming_tts" / "Ming-3.0-tts-0.5b",
        ]
    )
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app:
        roots.append(Path(local_app) / "ming_tts" / "Ming-3.0-tts-0.5b")

    comfy_env = os.environ.get("COMFYUI_DIR", "").strip()
    candidate_bases = [Path(comfy_env).expanduser()] if comfy_env else []
    for child in sorted(Path.home().glob("ComfyUI*")):
        if child.is_dir():
            candidate_bases.append(child)
    for base in candidate_bases:
        roots.append(base / "models" / "checkpoints" / "Ming-3.0-tts-0.5b")
        roots.append(base / "models" / "checkpoints" / "ming3_tts" / "Ming-3.0-tts-0.5b")
        roots.append(base / "models" / "ming3_tts" / "Ming-3.0-tts-0.5b")
    return _dedupe_paths(roots)


def default_assets_search_roots(repo_root: Path, model_dir: Optional[Path] = None) -> List[Path]:
    roots: List[Path] = []
    env_assets = os.environ.get("MING_TTS_ASSETS_DIR", "").strip()
    if env_assets:
        roots.append(Path(env_assets).expanduser())
    if model_dir is not None:
        roots.extend([model_dir, model_dir / "assets" / "0.5b"])
    roots.extend(
        [
            repo_root / "models" / "Ming-3.0-tts-0.5b",
            repo_root / "models" / "ming_assets" / "0.5b",
            Path.home() / ".cache" / "ming_tts" / "Ming-3.0-tts-0.5b",
            Path.home() / ".cache" / "ming_tts" / "assets" / "0.5b",
        ]
    )
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app:
        roots.append(Path(local_app) / "ming_tts" / "Ming-3.0-tts-0.5b")

    comfy_env = os.environ.get("COMFYUI_DIR", "").strip()
    candidate_bases = [Path(comfy_env).expanduser()] if comfy_env else []
    for child in sorted(Path.home().glob("ComfyUI*")):
        if child.is_dir():
            candidate_bases.append(child)
    for base in candidate_bases:
        roots.append(base / "custom_nodes" / "ComfyUI-Ming-3-tts" / "assets" / "0.5b")
        roots.append(base / "custom_nodes" / "ComfyUI-Ming-3-tts" / "assets")
    return _dedupe_paths(roots)


def _has_complete_weights(cand: Path) -> Optional[Path]:
    tools_dir = str(Path(__file__).resolve().parent)
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    from ming_standalone.manifest import resolve_checkpoint_files

    try:
        files = resolve_checkpoint_files(cand)
    except ValueError:
        return None
    index = cand / "model.safetensors.index.json"
    return index if index.is_file() else files[0]


def probe_local_ming_files(
    repo_root: Path,
    model_dir: Optional[str] = None,
    assets_dir: Optional[str] = None,
) -> Dict[str, Optional[str]]:
    tools_dir = str(Path(__file__).resolve().parent)
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    from ming_standalone.manifest import is_valid_campplus_file, is_valid_config_file, is_valid_json_dict

    found_model_dir: Optional[Path] = None
    found_weights: Optional[Path] = None
    candidates = [Path(model_dir).expanduser().resolve()] if model_dir else []
    candidates.extend(default_model_search_roots(repo_root))
    for cand in candidates:
        weight_entry = _has_complete_weights(cand)
        if weight_entry is not None:
            found_model_dir = cand.resolve()
            found_weights = weight_entry.resolve()
            break

    asset_candidates = [Path(assets_dir).expanduser().resolve()] if assets_dir else []
    asset_candidates.extend(default_assets_search_roots(repo_root, found_model_dir))
    found_config: Optional[Path] = None
    found_tokenizer: Optional[Path] = None
    found_campplus: Optional[Path] = None
    for cand in asset_candidates:
        if not cand.is_dir():
            continue
        if found_config is None and is_valid_config_file(cand / "config.json"):
            found_config = cand / "config.json"
        if (
            found_tokenizer is None
            and is_valid_json_dict(cand / "tokenizer.json", ("model",))
            and is_valid_json_dict(cand / "tokenizer_config.json")
        ):
            found_tokenizer = cand
        if found_campplus is None:
            for rel in (cand / "campplus.onnx", cand.parent / "campplus.onnx"):
                if is_valid_campplus_file(rel):
                    found_campplus = rel
                    break

    return {
        "model_dir": str(found_model_dir) if found_model_dir else None,
        "weights_file": str(found_weights) if found_weights else None,
        "config_file": str(found_config) if found_config else None,
        "tokenizer_dir": str(found_tokenizer) if found_tokenizer else None,
        "campplus_file": str(found_campplus) if found_campplus else None,
    }


def default_breezyvoice_code_roots(repo_root: Path) -> List[Path]:
    roots: List[Path] = []
    env_dir = os.environ.get("BREEZYVOICE_DIR", "").strip()
    if env_dir:
        base = Path(env_dir).expanduser()
        roots.extend([base, base / "code"])
    roots.extend(
        [
            repo_root / "BreezyVoice" / "code",
            Path.home() / "BreezyVoice" / "code",
            Path.home() / ".cache" / "breezyvoice" / "code",
        ]
    )
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app:
        roots.append(Path(local_app) / "breezyvoice" / "code")
    return _dedupe_paths(roots)


def default_breezyvoice_model_roots(repo_root: Path, code_dir: Optional[Path] = None) -> List[Path]:
    roots: List[Path] = []
    env_model = os.environ.get("BREEZYVOICE_MODEL_DIR", "").strip()
    if env_model:
        roots.append(Path(env_model).expanduser())
    env_dir = os.environ.get("BREEZYVOICE_DIR", "").strip()
    if env_dir:
        roots.append(Path(env_dir).expanduser() / "model")
    if code_dir is not None:
        roots.extend([code_dir.parent / "model", code_dir / "model"])
    roots.extend(
        [
            repo_root / "BreezyVoice" / "model",
            Path.home() / "BreezyVoice" / "model",
            Path.home() / ".cache" / "breezyvoice" / "model",
        ]
    )
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app:
        roots.append(Path(local_app) / "breezyvoice" / "model")
    return _dedupe_paths(roots)


def _is_non_lfs_file(path: Path, min_bytes: int) -> bool:
    if not path.is_file():
        return False
    try:
        if path.stat().st_size < min_bytes:
            return False
        with path.open("rb") as f:
            head = f.read(64)
        return not head.startswith(b"version https://git-lfs.github.com/spec/v1")
    except OSError:
        return False


def probe_local_breezyvoice_files(
    repo_root: Path,
    breezy_dir: Optional[str] = None,
    vc_model_dir: Optional[str] = None,
) -> Dict[str, Optional[str]]:
    tools_dir = str(Path(__file__).resolve().parent)
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    from ming_standalone.manifest import is_valid_campplus_file

    found_code: Optional[Path] = None
    code_candidates: List[Path] = []
    if breezy_dir:
        bd = Path(breezy_dir).expanduser().resolve()
        code_candidates.extend([bd, bd / "code"])
    code_candidates.extend(default_breezyvoice_code_roots(repo_root))
    for cand in code_candidates:
        if not cand.is_dir():
            continue
        req = (
            cand / "cosyvoice" / "cli" / "frontend.py",
            cand / "cosyvoice" / "cli" / "model.py",
            cand / "cosyvoice" / "utils" / "file_utils.py",
            cand / "third_party" / "Matcha-TTS" / "matcha" / "__init__.py",
        )
        if all(p.is_file() for p in req):
            found_code = cand.resolve()
            break

    found_model: Optional[Path] = None
    model_candidates = [Path(vc_model_dir).expanduser().resolve()] if vc_model_dir else []
    model_candidates.extend(default_breezyvoice_model_roots(repo_root, found_code))
    req_binaries = (
        ("speech_tokenizer_v1.onnx", 1024 * 1024),
        ("flow.pt", 1024 * 1024),
        ("hift.pt", 1024 * 1024),
        ("llm.pt", 1024 * 1024),
        ("spk2info.pt", 1024),
    )
    for cand in model_candidates:
        if not cand.is_dir():
            continue
        if (
            _is_non_lfs_file(cand / "cosyvoice.yaml", 200)
            and all(_is_non_lfs_file(cand / name, min_sz) for name, min_sz in req_binaries)
            and is_valid_campplus_file(cand / "campplus.onnx")
        ):
            found_model = cand.resolve()
            break

    return {
        "code_dir": str(found_code) if found_code else None,
        "vc_model_dir": str(found_model) if found_model else None,
    }


def parse_cuda_index(target_device: str) -> Optional[int]:
    dev = target_device.strip().lower()
    if dev in ("auto", "cuda"):
        return 0
    if dev == "cpu":
        return None
    if dev.startswith("cuda:"):
        idx_str = dev.split(":", 1)[1]
        if idx_str.isdigit():
            return int(idx_str)
    return -1


def resolve_effective_precision(
    requested_precision: str,
    target_device: str,
    selected_gpu: Optional[Dict[str, Any]],
    torch_cuda: bool,
) -> Tuple[str, bool, Optional[str]]:
    req = requested_precision.strip().lower()
    is_cpu = target_device.strip().lower() == "cpu"
    if req == "bf16":
        if is_cpu:
            return "bf16", False, "CPU 模式不支援 --precision bf16，請改用 --precision fp32 或 auto。"
        if selected_gpu is not None and torch_cuda and selected_gpu.get("bf16_supported") is False:
            return "bf16", False, f"選定 GPU #{selected_gpu['index']} 不支援 BF16，請改用 --precision fp32 或 auto。"
        return "bf16", True, None
    if req == "fp32":
        return "fp32", True, None
    if is_cpu or selected_gpu is None or not torch_cuda:
        return "fp32", True, None
    return ("bf16" if selected_gpu.get("bf16_supported") is True else "fp32"), True, None


def collect_report(
    repo_root: Path,
    model_dir: Optional[str] = None,
    assets_dir: Optional[str] = None,
    ignore_gpu: bool = False,
    target_device: str = "auto",
    precision: str = "auto",
    breezy_dir: Optional[str] = None,
    vc_model_dir: Optional[str] = None,
) -> Dict[str, Any]:
    ram_gb = detect_ram_gb()
    cuda_ok, torch_ver, torch_cuda_gpus = probe_torch_cuda(ignore_gpu=ignore_gpu)
    smi_gpus, smi_source = detect_nvidia_gpus(ignore_gpu=ignore_gpu)

    if cuda_ok and torch_cuda_gpus:
        # Prefer PyTorch CUDA enumeration so indices & raw bytes match runtime CUDA_VISIBLE_DEVICES order.
        gpus = torch_cuda_gpus
        for g in gpus:
            for smi in smi_gpus:
                if smi["name"] == g["name"] and smi.get("driver"):
                    g["driver"] = smi["driver"]
                    break
        gpu_source = "torch.cuda"
    else:
        gpus = smi_gpus
        gpu_source = smi_source

    selected_idx = parse_cuda_index(target_device)
    selected_gpu: Optional[Dict[str, Any]] = None
    selected_vram_bytes = 0
    selected_vram_gb = 0.0
    if selected_idx is not None and selected_idx >= 0:
        for gpu in gpus:
            if gpu.get("index") == selected_idx:
                selected_gpu = gpu
                selected_vram_bytes = int(gpu.get("vram_bytes", 0))
                selected_vram_gb = float(gpu.get("vram_gb", 0.0))
                break

    effective_precision, precision_supported, precision_error = resolve_effective_precision(
        precision, target_device, selected_gpu, cuda_ok
    )
    uses_fp32 = effective_precision == "fp32"
    min_vram_bytes = MING_MIN_VRAM_FP32_BYTES if uses_fp32 else MING_MIN_VRAM_BF16_BYTES
    comfortable_vram_bytes = MING_COMFORTABLE_VRAM_FP32_BYTES if uses_fp32 else MING_COMFORTABLE_VRAM_BF16_BYTES
    min_vram_gib = round(min_vram_bytes / GIB, 2)
    comfortable_vram_gib = round(comfortable_vram_bytes / GIB, 2)

    packages = {
        pkg: (importlib.util.find_spec(pkg) is not None)
        for pkg in (*REQUIRED_PYTHON_PACKAGES, *OPTIONAL_PYTHON_PACKAGES)
    }
    tools = {
        "ffmpeg": shutil.which("ffmpeg") is not None,
        "ffprobe": shutil.which("ffprobe") is not None,
        "node": shutil.which("node") is not None,
    }
    local_files = probe_local_ming_files(repo_root, model_dir=model_dir, assets_dir=assets_dir)
    vc_files = probe_local_breezyvoice_files(repo_root, breezy_dir=breezy_dir, vc_model_dir=vc_model_dir)
    vc_packages = {
        pkg: (importlib.util.find_spec(pkg) is not None)
        for pkg in COSY_VC_PYTHON_PACKAGES
    }
    vc_missing_pkgs = [p for p in COSY_VC_PYTHON_PACKAGES if not vc_packages[p]]
    vc_missing_files = [k for k in ("code_dir", "vc_model_dir") if not vc_files[k]]
    ort_cuda = False
    if (
        vc_packages["onnxruntime"]
        and not ignore_gpu
        and not _cuda_env_disabled()
        and target_device.strip().lower() != "cpu"
        and selected_idx is not None
        and selected_idx >= 0
    ):
        try:
            import numpy as np  # type: ignore
            import onnxruntime as ort  # type: ignore

            if "CUDAExecutionProvider" in ort.get_available_providers():
                opts = ort.SessionOptions()
                opts.log_severity_level = 3
                opts.add_session_config_entry("session.disable_cpu_ep_fallback", "1")
                sess = ort.InferenceSession(
                    _TINY_IDENTITY_ONNX,
                    sess_options=opts,
                    providers=[("CUDAExecutionProvider", {"device_id": selected_idx})],
                )
                sess.disable_fallback()
                out = sess.run(["y"], {"x": np.array([1.0], dtype=np.float32)})
                ort_cuda = ("CUDAExecutionProvider" in sess.get_providers()) and len(out) == 1
        except Exception:
            ort_cuda = False

    if target_device.strip().lower() == "cpu":
        vc_recommendation = "pure_flow_recommended"
        vc_headline = "已指定 CPU 模式：可選極慢速 CPU 換聲，但仍建議改用純雲端 Flow @語音"
    elif selected_gpu is None:
        vc_recommendation = "pure_flow_recommended"
        vc_headline = "不建議於此環境啟用本機 cosy_vc（無可用 NVIDIA CUDA GPU）"
    elif selected_vram_bytes >= COSY_VC_COMFORTABLE_VRAM_BYTES:
        vc_recommendation = "optional_vc_supported"
        vc_headline = "顯卡規格充足：可選配免 ComfyUI 獨立版 cosy_vc（BreezyVoice 換聲）"
    elif selected_vram_bytes >= COSY_VC_MIN_VRAM_BYTES:
        vc_recommendation = "optional_vc_tight"
        vc_headline = "顯卡勉強達標（2–4 GiB）：可試跑短句 cosy_vc，預設仍建議純雲端 Flow"
    else:
        vc_recommendation = "pure_flow_recommended"
        vc_headline = "選定 GPU 顯存低於 2 GiB，不建議啟用本機 cosy_vc"

    cosy_vc_report = {
        "recommendation": vc_recommendation,
        "headline": vc_headline,
        "packages": vc_packages,
        "missing_required_packages": vc_missing_pkgs,
        "ort_cuda": ort_cuda,
        "local_files": vc_files,
        "missing_files": vc_missing_files,
        "min_vram_gb": round(COSY_VC_MIN_VRAM_BYTES / GIB, 2),
        "comfortable_vram_gb": round(COSY_VC_COMFORTABLE_VRAM_BYTES / GIB, 2),
    }

    missing_pkgs = [p for p in REQUIRED_PYTHON_PACKAGES if not packages[p]]
    missing_models = [k for k in ("weights_file", "config_file", "tokenizer_dir", "campplus_file") if not local_files[k]]

    reasons: List[str] = []
    if not precision_supported and precision_error:
        recommendation = "pure_flow_recommended"
        headline = f"精度與裝置不相容：{precision_error}"
        reasons.append(precision_error)
    elif target_device.strip().lower() == "cpu":
        recommendation = "pure_flow_recommended"
        headline = "已指定 CPU 模式：建議改採純雲端 Google Flow（CPU 跑 Ming-3.0-TTS 極慢）"
        reasons.append("CPU 推論 Ming-3.0-TTS 耗時高，僅建議有明確測試需求時以 --allow-cpu --device cpu 執行。")
    elif selected_idx == -1:
        recommendation = "pure_flow_recommended"
        headline = f"無法辨識裝置 {target_device!r}：建議維持純雲端 Google Flow"
        reasons.append(f"裝置名稱 {target_device!r} 格式無效。")
    elif selected_gpu is None:
        recommendation = "pure_flow_recommended"
        headline = "建議維持純雲端 Google Flow（未偵測到指定的可用 NVIDIA CUDA GPU）"
        if not gpus:
            reasons.append("未偵測到可用的 NVIDIA GPU；若用純 CPU 推論 Ming-3.0-TTS，生成速度會極慢。")
        else:
            reasons.append(f"找不到裝置 {target_device}（目前可用 GPU 編號：{[g['index'] for g in gpus]}）。")
    elif selected_vram_bytes >= comfortable_vram_bytes:
        recommendation = "optional_local_supported"
        headline = "硬體充裕：預設純雲端 Flow 即可；若要本機離線配音，可選用免 ComfyUI 獨立版 Ming-3.0-TTS"
        reasons.append(
            f"選定 GPU #{selected_gpu['index']}（{selected_gpu['name']}）顯存 {selected_vram_gb:.2f} GiB"
            f"（實際推論精度 {effective_precision.upper()}，高於舒適門檻 {comfortable_vram_gib:.0f} GiB）。"
        )
    elif selected_vram_bytes >= min_vram_bytes:
        recommendation = "optional_local_tight"
        headline = "硬體勉強可跑：建議預設走純雲端 Flow，短句可試選配 Ming-3.0-TTS"
        reasons.append(
            f"選定 GPU #{selected_gpu['index']} 顯存 {selected_vram_gb:.2f} GiB（達 {effective_precision.upper()} 最低門檻 "
            f"{min_vram_gib:.0f} GiB，但低於舒適值 {comfortable_vram_gib:.0f} GiB）。"
        )
    else:
        recommendation = "pure_flow_recommended"
        headline = "建議維持純雲端 Google Flow（選定 GPU 顯存不足以流暢執行 Ming-3.0-TTS）"
        reasons.append(
            f"選定 GPU #{selected_gpu['index']} 顯存為 {selected_vram_gb:.2f} GiB，低於 "
            f"{effective_precision.upper()} 最低建議 {min_vram_gib:.0f} GiB。"
        )

    if ram_gb is not None and ram_gb < MING_MIN_RAM_GB:
        reasons.append(f"系統記憶體 {ram_gb:.1f} GiB 偏低（低於 {MING_MIN_RAM_GB:.0f} GiB）。")
    if not packages["torch"]:
        reasons.append("目前 Python 環境尚未安裝 PyTorch（純雲端 Flow 版不需要安裝 PyTorch）。")
    elif selected_gpu is not None and not cuda_ok:
        reasons.append("系統有 NVIDIA GPU，但目前 Python 的 PyTorch 未啟用 CUDA（可能是 CPU 版 torch）。")
    if missing_pkgs:
        reasons.append(f"若要啟用本機 Ming-3.0-TTS，尚缺套件：{', '.join(missing_pkgs)}。")
    if not packages["opencc"]:
        reasons.append("未偵測到 opencc；若使用本機 Ming-3.0-TTS 念繁體中文，建議安裝 opencc。")
    if missing_models:
        reasons.append(
            "尚未在預設目錄偵測到完整 Ming-3.0-tts-0.5b 權重或設定檔"
            "（純雲端版不需下載；選配本機且具顯卡時可用 --download 從 HuggingFace 取得）。"
        )
    if not tools["ffmpeg"] or not tools["ffprobe"]:
        reasons.append("PATH 中找不到 ffmpeg / ffprobe，請先安裝以進行影片剪輯與音訊驗證。")

    return {
        "os": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "python": platform.python_version(),
        "cpu_cores": os.cpu_count() or 0,
        "ram_gb": ram_gb,
        "gpus": gpus,
        "gpu_source": gpu_source,
        "selected_device": target_device,
        "selected_gpu": selected_gpu,
        "selected_vram_bytes": selected_vram_bytes,
        "selected_vram_gb": selected_vram_gb,
        "requested_precision": precision,
        "effective_precision": effective_precision,
        "precision_supported": precision_supported,
        "precision_error": precision_error,
        "torch_version": torch_ver,
        "torch_cuda": cuda_ok,
        "tools": tools,
        "packages": packages,
        "local_files": local_files,
        "missing_required_packages": missing_pkgs,
        "missing_model_files": missing_models,
        "recommendation": recommendation,
        "headline": headline,
        "reasons": reasons,
        "cosy_vc": cosy_vc_report,
        "thresholds": {
            "ming_0_5b_weights_gb": 2.96,
            "min_vram_bytes": min_vram_bytes,
            "comfortable_vram_bytes": comfortable_vram_bytes,
            "min_vram_gb": min_vram_gib,
            "comfortable_vram_gb": comfortable_vram_gib,
            "min_ram_gb": MING_MIN_RAM_GB,
        },
    }


def render_report_text(report: Dict[str, Any]) -> str:
    lines: List[str] = []
    lines.append("=" * 68)
    lines.append("山獅霸製片環境硬體偵測與路線建議")
    lines.append("=" * 68)
    lines.append(f"作業系統  : {report['os']}")
    lines.append(
        f"Python    : {report['python']}  | CPU 核心: {report['cpu_cores']}  | RAM: {report['ram_gb'] or '未知'} GiB"
    )
    if report["gpus"]:
        for g in report["gpus"]:
            drv = f" (Driver {g['driver']})" if g.get("driver") else ""
            lines.append(f"GPU #{g['index']}    : {g['name']} | VRAM {g['vram_gb']:.2f} GiB ({g['vram_bytes']} bytes){drv}")
    else:
        lines.append("GPU       : 未偵測到可用的 NVIDIA CUDA GPU（純文書／CPU 模式）")
    torch_state = (
        f"PyTorch {report['torch_version']} (CUDA={'可用' if report['torch_cuda'] else '未啟用'})"
        if report["torch_version"]
        else "未安裝（純雲端 Flow 不需要）"
    )
    lines.append(f"PyTorch   : {torch_state}  | 解析精度: {report['effective_precision'].upper()}")
    lines.append(
        f"基礎工具  : ffmpeg={'OK' if report['tools']['ffmpeg'] else '缺少'} | "
        f"ffprobe={'OK' if report['tools']['ffprobe'] else '缺少'} | "
        f"node={'OK' if report['tools']['node'] else '缺少'}"
    )
    lines.append("")
    lines.append(f">>> 判定結果：{report['headline']}")
    for r in report["reasons"]:
        lines.append(f"  - {r}")
    lines.append("")
    lines.append("【你可以這樣選】")
    lines.append("  1. 預設路線（所有電腦適用、教師最省事）：純雲端 Google Flow")
    lines.append("     - 開口講話 / 固定旁白用 Omni 1.2 Flash「素材」模式掛 @角色 + @語音；控畫面用「影格」模式。")
    lines.append("     - 免裝 PyTorch、免下載 3 GB 權重、免開 ComfyUI。")
    if report["recommendation"] in ("optional_local_supported", "optional_local_tight"):
        lines.append("  2. 選配路線（此機器顯卡規格符合）：免 ComfyUI 獨立版 Ming-3.0-TTS-0.5b")
        if report["missing_required_packages"] or not report["torch_cuda"]:
            lines.append("     - 先安裝相容 CUDA 版 PyTorch 與音訊套件：")
            lines.append("       pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu128")
            lines.append("       pip install transformers tokenizers safetensors onnxruntime soundfile opencc huggingface_hub")
        if report["missing_model_files"]:
            lines.append("     - 預覽下載清單（免裝 torch 可先檢視）：python tools/ming_tts_cli.py --download --dry-run")
            lines.append(
                "     - 實際下載並試唸一句：python tools/ming_tts_cli.py --download --task voice_design "
                "--style \"溫暖沈穩的男聲說書人，吐字清晰\" --text \"大家好，今天測試本機語音\" --out test_ming.wav"
            )
        else:
            lines.append(
                "     - 直接以聲音設計試唸一句：python tools/ming_tts_cli.py --task voice_design "
                "--style \"溫暖沈穩的男聲說書人，吐字清晰\" --text \"大家好，今天測試本機語音\" --out test_ming.wav"
            )
    else:
        lines.append("  2. 選配路線 A — 本機 Ming-3.0-TTS（不建議於此環境啟用）")
        lines.append("     - 因缺少足夠 CUDA 顯存或 PyTorch CUDA，建議直接採用方案 1（Google Flow 雲端固定語音）。")
    vc = report.get("cosy_vc") or {}
    if vc.get("recommendation") in ("optional_vc_supported", "optional_vc_tight"):
        lines.append("  3. 選配路線 B（保留原片嘴型動作、只換音色）：免 ComfyUI 獨立版 cosy_vc（BreezyVoice 換聲）")
        if vc.get("missing_required_packages") or vc.get("missing_files") or not report["torch_cuda"] or not vc.get("ort_cuda"):
            lines.append("     - 須依 docs/hardware.md 另建 BreezyVoice Python 3.10 環境（含 onnxruntime-gpu）並指定 --breezy-dir 與 --vc-model-dir。")
        else:
            lines.append(
                "     - 目前 Python 環境與 BreezyVoice 模型皆已就緒：python tools/cosy_vc_cli.py "
                "--src 原片人聲.wav --ref 目標角色音.wav --out 換聲後.wav"
            )
    else:
        lines.append("  3. 選配路線 B — 本機 cosy_vc 換聲（不建議於此環境啟用）")
        lines.append(f"     - {vc.get('headline', '建議維持純雲端 Google Flow @語音。')}")
    lines.append("=" * 68)
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="偵測電腦硬體與環境，給出純雲端 Flow vs 選配獨立 Ming-3.0-TTS 建議")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式輸出詳細偵測結果")
    parser.add_argument("--model-dir", default=None, help="額外指定的 Ming-3.0-tts-0.5b 模型資料夾")
    parser.add_argument("--assets-dir", default=None, help="額外指定的 Ming 0.5b config/tokenizer/campplus 資料夾")
    parser.add_argument("--breezy-dir", default=None, help="額外指定的 BreezyVoice 程式碼資料夾（cosy_vc 選配用）")
    parser.add_argument("--vc-model-dir", default=None, help="額外指定的 BreezyVoice 模型資料夾（cosy_vc 選配用）")
    parser.add_argument("--device", default="auto", help="預定檢驗的運算裝置（auto / cuda:0 / cpu）")
    parser.add_argument("--precision", default="auto", choices=("auto", "bf16", "fp32"), help="預定檢驗的推論精度")
    parser.add_argument("--ignore-gpu", action="store_true", help="模擬無 GPU 的一般文書電腦狀態（測試建議文案用）")
    args = parser.parse_args(argv)

    repo_root = Path(__file__).resolve().parent.parent
    report = collect_report(
        repo_root,
        model_dir=args.model_dir,
        assets_dir=args.assets_dir,
        ignore_gpu=args.ignore_gpu,
        target_device=args.device,
        precision=args.precision,
        breezy_dir=args.breezy_dir,
        vc_model_dir=args.vc_model_dir,
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render_report_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
