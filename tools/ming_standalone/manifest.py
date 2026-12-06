# Copyright (c) Ant Group. All rights reserved.
# Adapted from inclusionAI/Ming-3.0-tts and Saganaki22/ComfyUI-Ming-3-tts (MIT License).
"""Dependency-free upstream checkpoint manifest and shared integrity checks for Ming-3.0-tts-0.5b."""

from __future__ import annotations

import hashlib
import json
import math
import struct
from pathlib import Path
from typing import Any, Dict, List, Optional

HF_BUNDLE_REPO = "inclusionAI/Ming-3.0-tts-0.5b"
HF_BUNDLE_REVISION = "ffd36ab5764c39c7e5565dfed66a3aeeced58ab9"
HF_BUNDLE_MANIFEST: Dict[str, Dict[str, Any]] = {
    "config.json": {
        "size": 4754,
        "sha256": "2fb0767361b3cd3f41dc9392709fc23fe5b40a39f19d70a38d04acabe991822c",
    },
    "tokenizer.json": {
        "size": 11431389,
        "sha256": "87d54ca3b44ea2f822ba39a0a45cb1b61644bd6606d9d3536dea75367bffb06d",
    },
    "tokenizer_config.json": {
        "size": 16260,
        "sha256": "12d6162c815edef24f8606e65b60d43fe0d92b0a4e150a0db8fa01c523aaf36a",
    },
    "campplus.onnx": {
        "size": 28303423,
        "sha256": "a6ac6a63997761ae2997373e2ee1c47040854b4b759ea41ec48e4e42df0f4d73",
    },
    "model.safetensors": {
        "size": 2959055504,
        "sha256": "45c4d78d8ad6b1d942e3da86ba035fece02de569f7b2ca7e9d121dfaf18d674c",
    },
}
HF_BUNDLE_FILES = tuple(HF_BUNDLE_MANIFEST.keys())

_SAFETENSORS_DTYPE_BYTES = {
    "BOOL": 1,
    "U8": 1,
    "I8": 1,
    "F8_E4M3": 1,
    "F8_E5M2": 1,
    "U16": 2,
    "I16": 2,
    "F16": 2,
    "BF16": 2,
    "U32": 4,
    "I32": 4,
    "F32": 4,
    "U64": 8,
    "I64": 8,
    "F64": 8,
}


def _contained(root: Path, relative: str) -> Path:
    root = root.resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or path == root:
        raise ValueError(f"Ming shard path must stay inside {root}: {relative!r}")
    return path


def verify_file_sha256(
    path: Path, expected_sha256: str, expected_size: Optional[int] = None
) -> bool:
    if not path.is_file():
        return False
    try:
        st = path.stat()
        if expected_size is not None and st.st_size != expected_size:
            return False
        digest = hashlib.sha256()
        with path.open("rb") as f:
            while chunk := f.read(8 * 1024 * 1024):
                digest.update(chunk)
        return digest.hexdigest().lower() == expected_sha256.lower()
    except OSError:
        return False


def _no_duplicate_keys(pairs: List[tuple[str, Any]]) -> Dict[str, Any]:
    obj: Dict[str, Any] = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError(f"Duplicate JSON key: {k!r}")
        obj[k] = v
    return obj


def _load_json_strict(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_no_duplicate_keys)


def is_valid_json_dict(path: Path, required_keys: tuple[str, ...] = ()) -> bool:
    if not path.is_file():
        return False
    try:
        data = _load_json_strict(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError):
        return False
    if not isinstance(data, dict):
        return False
    return all(k in data for k in required_keys)


def _is_pos_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool) and 0 < val <= 10 ** 9


def _is_pos_num(val: Any) -> bool:
    if isinstance(val, bool):
        return False
    if isinstance(val, int):
        return 0 < val <= 10 ** 9
    if isinstance(val, float):
        return math.isfinite(val) and val > 0
    return False


def _valid_backbone(cfg: Any) -> bool:
    if not isinstance(cfg, dict):
        return False
    return (
        all(_is_pos_int(cfg.get(k)) for k in ("hidden_size", "vocab_size", "num_hidden_layers", "num_attention_heads", "num_key_value_heads", "intermediate_size"))
        and _is_pos_num(cfg.get("rms_norm_eps"))
        and _is_pos_num(cfg.get("rope_theta"))
        and cfg["hidden_size"] % cfg["num_attention_heads"] == 0
    )


def is_valid_config_file(path: Path) -> bool:
    req = ("model_type", "llm_config", "audio_tokenizer_config", "aggregator_config", "ditar_config")
    if not is_valid_json_dict(path, req):
        return False
    try:
        data = _load_json_strict(path.read_text(encoding="utf-8"))
        if data.get("model_type") != "dense" or not all(isinstance(data.get(k), dict) for k in req[1:]):
            return False
        audio = data["audio_tokenizer_config"]
        agg = data["aggregator_config"]
        dit = data["ditar_config"]
        enc = audio.get("enc_kwargs")
        dec = audio.get("dec_kwargs")
        apatch = audio.get("patch_size")
        return (
            _valid_backbone(data["llm_config"])
            and _is_pos_int(audio.get("sample_rate"))
            and isinstance(apatch, int)
            and not isinstance(apatch, bool)
            and (apatch == -1 or apatch > 0)
            and isinstance(enc, dict)
            and isinstance(dec, dict)
            and _valid_backbone(enc.get("backbone"))
            and _valid_backbone(dec.get("backbone"))
            and all(_is_pos_int(enc.get(k)) for k in ("hop_size", "input_dim", "latent_dim"))
            and all(_is_pos_int(dec.get(k)) for k in ("output_dim", "latent_dim"))
            and all(_is_pos_int(agg.get(k)) for k in ("hidden_size", "num_heads", "depth"))
            and _is_pos_num(agg.get("mlp_ratio"))
            and all(_is_pos_int(dit.get(k)) for k in ("patch_size", "hidden_size", "num_heads", "depth"))
            and _is_pos_num(dit.get("mlp_ratio"))
        )
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError):
        return False


def is_valid_campplus_file(path: Path) -> bool:
    meta = HF_BUNDLE_MANIFEST["campplus.onnx"]
    return verify_file_sha256(path, meta["sha256"], meta["size"])


def is_valid_safetensors_header(path: Path) -> bool:
    """Structural check verifying safetensors header dtypes, shapes, and byte offsets."""
    if not path.is_file():
        return False
    try:
        file_size = path.stat().st_size
        if file_size < 16:
            return False
        with path.open("rb") as f:
            header_len = struct.unpack("<Q", f.read(8))[0]
            if header_len == 0 or header_len > 100 * 1024 * 1024 or 8 + header_len > file_size:
                return False
            header = _load_json_strict(f.read(header_len).decode("utf-8"))
        if not isinstance(header, dict):
            return False
        data_bytes = file_size - 8 - header_len
        spans: List[tuple[int, int]] = []
        for key, meta in header.items():
            if key == "__metadata__":
                if not isinstance(meta, dict) or not all(
                    isinstance(mk, str) and isinstance(mv, str) for mk, mv in meta.items()
                ):
                    return False
                continue
            if not isinstance(meta, dict):
                return False
            dtype_name = meta.get("dtype")
            shape = meta.get("shape")
            offsets = meta.get("data_offsets")
            if not isinstance(dtype_name, str) or dtype_name not in _SAFETENSORS_DTYPE_BYTES:
                return False
            if (
                not isinstance(shape, list)
                or len(shape) > 32
                or not all(isinstance(d, int) and not isinstance(d, bool) and 0 <= d < 2 ** 63 for d in shape)
            ):
                return False
            if (
                not isinstance(offsets, list)
                or len(offsets) != 2
                or not all(isinstance(v, int) and not isinstance(v, bool) for v in offsets)
                or offsets[0] < 0
                or offsets[1] < offsets[0]
                or offsets[1] > data_bytes
            ):
                return False
            # Match upstream safetensors: accumulate total bit size across all non-zero dimensions
            # starting from dtype bits, then zero out size only after overflow checks pass.
            total_bits = _SAFETENSORS_DTYPE_BYTES[dtype_name] * 8
            has_zero = False
            for d in shape:
                if d == 0:
                    has_zero = True
                    continue
                total_bits *= d
                if total_bits >= 2 ** 64:
                    return False
            expected_nbytes = 0 if has_zero else (total_bits // 8)
            if offsets[1] - offsets[0] != expected_nbytes:
                return False
            spans.append((offsets[0], offsets[1]))
        spans.sort()
        cursor = 0
        for start, end in spans:
            if start != cursor:
                return False
            cursor = end
        return cursor == data_bytes
    except (OSError, struct.error, UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError, OverflowError):
        return False


def resolve_checkpoint_files(model_dir: Path) -> List[Path]:
    """Single source of truth for discovering and verifying Ming safetensors files."""
    if not model_dir.is_dir():
        raise ValueError(f"Checkpoint directory does not exist: {model_dir}")
    if (model_dir / ".incomplete").exists():
        raise ValueError(f"Ming checkpoint conversion is marked incomplete: {model_dir}")

    index = model_dir / "model.safetensors.index.json"
    if index.is_file():
        try:
            index_data = _load_json_strict(index.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError) as exc:
            raise ValueError(f"Invalid shard index {index}: {exc}") from exc
        if not isinstance(index_data, dict):
            raise ValueError(f"Invalid shard index {index}: top-level JSON must be a dict")
        weight_map = index_data.get("weight_map")
        if (
            not isinstance(weight_map, dict)
            or not weight_map
            or not all(isinstance(v, str) and v.strip() for v in weight_map.values())
        ):
            raise ValueError(f"Empty or invalid weight_map in {index}")
        shards = [_contained(model_dir, shard) for shard in sorted(set(weight_map.values()))]
        for shard in shards:
            if not is_valid_safetensors_header(shard):
                raise ValueError(f"Missing or truncated shard referenced by index: {shard}")
        return shards

    single = model_dir / "model.safetensors"
    if single.is_file():
        if not is_valid_safetensors_header(single):
            raise ValueError(f"Truncated or invalid safetensors checkpoint: {single}")
        return [single]

    files = sorted(model_dir.glob("*.safetensors"))
    if len(files) != 1 or not is_valid_safetensors_header(files[0]):
        raise ValueError(f"Expected one complete safetensors file or a shard index in {model_dir}")
    return files
