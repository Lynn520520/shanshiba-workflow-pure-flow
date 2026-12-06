Standalone pure-PyTorch inference modules and prompt contracts in this directory are adapted from:

1. inclusionAI/Ming-3.0-tts (upstream revision e999c39fa676722aaa9ea29b5aa19a90525b271f), Copyright (c) Ant Group / inclusionAI, under the MIT License (see LICENSE).
2. Saganaki22/ComfyUI-Ming-3-tts (https://github.com/Saganaki22/ComfyUI-Ming-3-tts), under the MIT License.
3. Comfy-Org/comfy-kitchen (https://github.com/Comfy-Org/comfy-kitchen), under the Apache License 2.0 (see LICENSE-ComfyKitchen.txt): pure-PyTorch eager RoPE helper formulas (`apply_rope_split_half`, `apply_rope_interleaved`) in `model.py` are modified from ComfyKitchen's RoPE reference formulas without CUDA/C++ extension dispatch. Preserved applicable upstream NOTICE text from ComfyKitchen:
   - ComfyKitchen: Copyright (c) 2025 Comfy Org. All rights reserved.
   - PyTorch: Copyright (c) 2016-present, Meta Platforms, Inc. and PyTorch contributors (BSD-3-Clause, runtime dependency for tensor operations).
   Note: this standalone 0.5B package does NOT copy `audio_tokenizer/rope.py` from `inclusionAI/Ming-3.0-tts`.

Optional downloaded weights and tokenizer/speaker-encoder assets are fetched only on explicit user request (`--download`) from the MIT-licensed upstream model repository:
- inclusionAI/Ming-3.0-tts-0.5b (revision ffd36ab5764c39c7e5565dfed66a3aeeced58ab9): https://huggingface.co/inclusionAI/Ming-3.0-tts-0.5b
- Also compatible with BF16 safetensors weights from drbaph/Ming-3.0-tts-ComfyUI (revision 85504353d3cc0c43641e69751d6f0aed9b9b646d): https://huggingface.co/drbaph/Ming-3.0-tts-ComfyUI
