# Copyright (c) Ant Group. All rights reserved.
# Adapted from inclusionAI/Ming-3.0-tts and Saganaki22/ComfyUI-Ming-3-tts (MIT License).
"""Standalone pure-PyTorch Ming-3.0-tts-0.5b inference package (zero ComfyUI)."""

from __future__ import annotations

from .manifest import HF_BUNDLE_FILES, HF_BUNDLE_REPO, HF_BUNDLE_REVISION

__all__ = [
    "HF_BUNDLE_FILES",
    "HF_BUNDLE_REPO",
    "HF_BUNDLE_REVISION",
    "MingStandaloneTTS",
    "SynthesisConfig",
    "SynthesisResult",
    "download_ming_bundle",
    "load_audio_wav",
    "normalize_zh_text",
    "save_audio_wav",
]


def __getattr__(name: str):
    if name in __all__ and name not in ("HF_BUNDLE_FILES", "HF_BUNDLE_REPO", "HF_BUNDLE_REVISION"):
        from . import runtime

        return getattr(runtime, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
