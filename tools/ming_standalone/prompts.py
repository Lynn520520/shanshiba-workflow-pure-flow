# Copyright (c) Ant Group. All rights reserved.
# Adapted from Saganaki22/ComfyUI-Ming-3-tts and inclusionAI/Ming-3.0-tts.
# Copyright (c) 2025 inclusionAI. Licensed under the MIT License (see LICENSE and NOTICE.md).
"""Prompt serialization for standalone Ming-3.0-tts-0.5b."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Tuple

from . import dense_prompt

LANGUAGES = ("Chinese", "English", "German", "Spanish", "French", "Korean", "Japanese")
EMOTIONS = {
    "happy": "高兴",
    "sad": "悲伤",
    "angry": "愤怒",
    "afraid": "恐惧",
    "disgusted": "厌恶",
    "surprised": "惊讶",
    "neutral": "中性",
}
DIALECTS = {"Sichuanese": "chuanyu dialect", "Cantonese": "cantonese"}
SPEEDS = {"slow": "慢速", "medium": "中速", "fast": "快速"}
LEVELS = {"low": "低", "medium": "中", "high": "高"}


def control_instruction(task: str, values: Dict[str, Any]) -> str:
    dialect = values.get("dialect")
    if dialect is not None:
        dialect = DIALECTS[dialect]
    fields = {
        "序号": 1,
        "说话人": "speaker_1",
        "方言": dialect,
        "风格": values.get("style"),
        "语速": SPEEDS.get(values.get("speed")),
        "基频": LEVELS.get(values.get("pitch")),
        "音量": LEVELS.get(values.get("volume")),
        "情感": EMOTIONS.get(values.get("emotion")),
        "BGM": {key: None for key in ("Genre", "Mood", "Instrument", "Theme", "ENV", "SNR")},
        "IP": values.get("voice"),
    }
    if task == "dialect":
        names = ("id", "speaker", "dialect", "style", "speed", "pitch", "volume", "emotion", "BGM", "ip")
        fields = dict(zip(names, fields.values()))
    return json.dumps({"audio_sequence": [fields]}, ensure_ascii=False)


def build_prompt(
    tokenizer,
    config: Dict[str, Any],
    task: str,
    text: str,
    values: Dict[str, Any],
    speaker_count: int,
    latent_tokens: int,
    reference_text: Optional[str],
) -> Tuple[List[int], List[int]]:
    if config.get("model_type") != "dense":
        raise NotImplementedError(
            f"Standalone runner only supports Ming-3.0-tts-0.5b ('dense'), got {config.get('model_type')!r}"
        )
    instruction = None
    if task == "freeform":
        instruction = values["instruction"]
    elif task in ("voice_design", "ip", "basic", "emotion", "dialect"):
        instruction = control_instruction(task, values)
    language = values.get("language") if task == "clone" else None
    prompt = "Please generate speech based on the following description.\n"
    if language:
        prompt += f"Target language: {language}.\n"
    ids, positions, _ = dense_prompt.build_input_ids(
        tokenizer,
        "dense",
        prompt,
        text,
        num_speakers=max(1, speaker_count) if speaker_count else 1,
        instruction=instruction,
        prompt_text=reference_text,
        prompt_latent_steps=latent_tokens,
    )
    return ids, positions
