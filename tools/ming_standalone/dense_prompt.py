# Copyright (c) Ant Group. All rights reserved.
# Adapted from inclusionAI/Ming-3.0-tts and Saganaki22/ComfyUI-Ming-3-tts.
# Copyright (c) 2025 inclusionAI. Licensed under the MIT License (see LICENSE and NOTICE.md).
"""Token-level input contract for Ming-3.0-tts-0.5b (dense)."""

from __future__ import annotations

from typing import List, Tuple

DENSE_SYSTEM_PREFIX = "<|im_start|>system\nYou are a helpful assistant.<|im_end|>\n"
DENSE_USER_PREFIX = "<|im_start|>user\n"
DENSE_USER_SUFFIX = "<|im_end|>\n"
DENSE_ASSISTANT_PREFIX = "<|im_start|>assistant\n"
DENSE_SPEAKER_START = "<|vision_start|>"
DENSE_SPEAKER_PAD = "<|vision_pad|>"
DENSE_SPEAKER_END = "<|vision_end|>\n"
DENSE_INSTRUCTION_EOS = "<|im_end|>"

DENSE_TOKEN_IDS = {
    "<|endoftext|>": 151643,
    "<|im_start|>": 151644,
    "<|im_end|>": 151645,
    "<|vision_start|>": 151652,
    "<|vision_end|>": 151653,
    "<|vision_pad|>": 151654,
    "<audioPatch>": 151705,
    "<audio>": 151706,
}

TEXT_INPUT_PREFIX = " Text input:\n"
AUDIO_START = "<audio>"
AUDIO_PATCH = "<audioPatch>"
_BGM_MARKERS = ("Genre: ", "Mood: ", "Instrument: ", "Theme: ", "Duration: ")


def _dialect(model_type: str):
    if str(model_type) == "dense":
        return {
            "speaker_start": DENSE_SPEAKER_START,
            "speaker_pad": DENSE_SPEAKER_PAD,
            "speaker_end": DENSE_SPEAKER_END,
            "instruction_eos": DENSE_INSTRUCTION_EOS,
        }
    raise NotImplementedError(
        f"model_type={model_type!r} is not supported by standalone Ming-3.0-tts-0.5b."
    )


def required_tokens(model_type: str) -> Tuple[str, ...]:
    tokens = _dialect(model_type)
    return (
        AUDIO_START,
        AUDIO_PATCH,
        tokens["speaker_start"],
        tokens["speaker_pad"],
        tokens["instruction_eos"],
    )


def expected_token_ids(model_type: str):
    return dict(DENSE_TOKEN_IDS) if str(model_type) == "dense" else {}


def validate_tokenizer(tokenizer, model_type: str) -> None:
    broken = {}
    for token in required_tokens(model_type):
        token_id = tokenizer.convert_tokens_to_ids(token)
        if token_id is None or token_id == getattr(tokenizer, "unk_token_id", None):
            broken[token] = token_id
            continue
        encoded = tokenizer.encode(token, add_special_tokens=False)
        if encoded != [token_id]:
            broken[token] = encoded
    if broken:
        details = ", ".join(f"{name!r} -> {got!r}" for name, got in broken.items())
        raise ValueError(
            f"Tokenizer does not match the Ming-3.0-tts {model_type} contract: {details}."
        )

    mismatched = {
        token: (want, tokenizer.convert_tokens_to_ids(token))
        for token, want in expected_token_ids(model_type).items()
        if tokenizer.convert_tokens_to_ids(token) != want
    }
    if mismatched:
        details = ", ".join(
            f"{token!r}: expected {want}, got {got}"
            for token, (want, got) in sorted(mismatched.items())
        )
        raise ValueError(f"Tokenizer IDs do not match Ming-3.0-tts training: {details}.")


def build_input_ids(
    tokenizer,
    model_type: str,
    prompt: str,
    text: str,
    *,
    num_speakers: int = 0,
    instruction: str | None = None,
    prompt_text: str | None = None,
    prompt_latent_steps: int = 0,
) -> Tuple[List[int], List[int], int]:
    tokens = _dialect(model_type)
    encode = lambda value: tokenizer.encode(value, add_special_tokens=False)

    speaker_block: List[int] = []
    for index in range(num_speakers):
        speaker_block.extend(
            encode(f"  speaker_{index + 1}:")
            + encode(tokens["speaker_start"])
            + encode(tokens["speaker_pad"])
            + encode(tokens["speaker_end"])
        )

    instruction_block: List[int] = []
    if instruction is not None:
        instruction_block = encode(instruction) + encode(tokens["instruction_eos"])

    prompt_text_block: List[int] = []
    latent_block: List[int] = []
    if prompt_latent_steps > 0 and prompt_text is not None:
        prompt_text_block = encode(prompt_text)
        latent_block = encode(AUDIO_PATCH) * prompt_latent_steps

    text_prefix = [] if all(m in text for m in _BGM_MARKERS) else encode(TEXT_INPUT_PREFIX)
    head = encode(DENSE_SYSTEM_PREFIX) + encode(DENSE_USER_PREFIX) + encode(prompt)
    turn_end = encode(DENSE_USER_SUFFIX) + encode(DENSE_ASSISTANT_PREFIX)

    input_ids = (
        head
        + speaker_block
        + text_prefix
        + prompt_text_block
        + encode(text)
        + turn_end
        + instruction_block
        + encode(AUDIO_START)
    )

    speaker_pad_id = tokenizer.convert_tokens_to_ids(tokens["speaker_pad"])
    speaker_start_id = tokenizer.convert_tokens_to_ids(tokens["speaker_start"])
    speaker_positions = [
        position + 1
        for position, token_id in enumerate(input_ids)
        if token_id == speaker_start_id
    ]
    if len(speaker_positions) != num_speakers:
        raise RuntimeError(f"expected {num_speakers} speaker slots, found {len(speaker_positions)}")
    for position in speaker_positions:
        if input_ids[position] != speaker_pad_id:
            raise RuntimeError("speaker slot is not followed by its pad token")

    latent_position = len(input_ids) if latent_block else -1
    input_ids.extend(latent_block)
    return input_ids, speaker_positions, latent_position
