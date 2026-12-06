# Copyright (c) Ant Group. All rights reserved.
# Adapted from inclusionAI/Ming-3.0-tts and Saganaki22/ComfyUI-Ming-3-tts.
# Copyright (c) 2025 inclusionAI. Licensed under the MIT License (see LICENSE and NOTICE.md).
# Modified pure-PyTorch RoPE formulas (`apply_rope_split_half`, `apply_rope_interleaved`) derived
# from Comfy-Org/comfy-kitchen (Copyright (c) 2025 Comfy Org. All rights reserved., Apache-2.0;
# see LICENSE-ComfyKitchen.txt and NOTICE.md) and rewritten in eager PyTorch without C++/CUDA extension dispatch.
"""Pure PyTorch standalone Ming-3.0-tts-0.5b architecture and safetensors loader (no ComfyUI)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

import torch
from safetensors.torch import load_file as load_safetensors
from tokenizers import Tokenizer
from torch import nn
from torch.nn import functional as F
from transformers import PreTrainedTokenizerFast

from . import dense_prompt
from .manifest import resolve_checkpoint_files as checkpoint_files


class RMSNorm(nn.Module):
    """Pure PyTorch RMSNorm compatible with all PyTorch 2.x versions."""

    def __init__(self, dim: int, eps: float = 1e-6):
        super().__init__()
        self.eps = eps
        self.weight = nn.Parameter(torch.ones(dim))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        orig_dtype = x.dtype
        x_f = x.float()
        normed = x_f * torch.rsqrt(x_f.pow(2).mean(dim=-1, keepdim=True) + self.eps)
        return (normed * self.weight.float()).to(orig_dtype)


class CastLayerNorm(nn.LayerNorm):
    def forward(self, input: torch.Tensor) -> torch.Tensor:  # noqa: A002
        return super().forward(input.to(dtype=self.weight.dtype)).to(dtype=input.dtype)


class CastLinear(nn.Linear):
    def forward(self, input: torch.Tensor) -> torch.Tensor:  # noqa: A002
        bias = self.bias.to(dtype=input.dtype) if self.bias is not None else None
        return F.linear(input, self.weight.to(dtype=input.dtype), bias)


class _StandaloneOps:
    Linear = CastLinear
    RMSNorm = RMSNorm
    LayerNorm = CastLayerNorm
    Embedding = nn.Embedding


OPS = _StandaloneOps()


def rope_matrix(positions: torch.Tensor, inv_freq: torch.Tensor) -> torch.Tensor:
    angles = positions.float().unsqueeze(-1) * inv_freq.float()
    cos, sin = angles.cos(), angles.sin()
    return torch.stack((cos, -sin, sin, cos), dim=-1).reshape(*angles.shape, 2, 2)


def apply_rope_split_half(
    xq: torch.Tensor, xk: torch.Tensor, freqs: torch.Tensor
) -> tuple[torch.Tensor, torch.Tensor]:
    def _rot(t: torch.Tensor) -> torch.Tensor:
        t_ = t.reshape(*t.shape[:-1], 2, -1).movedim(-2, -1).unsqueeze(-2).to(freqs.dtype)
        t_out = freqs[..., 0] * t_[..., 0] + freqs[..., 1] * t_[..., 1]
        return t_out.movedim(-1, -2).reshape(*t.shape).type_as(t)

    return _rot(xq), _rot(xk)


def apply_rope_interleaved(
    xq: torch.Tensor, xk: torch.Tensor, freqs: torch.Tensor
) -> tuple[torch.Tensor, torch.Tensor]:
    def _rot(t: torch.Tensor) -> torch.Tensor:
        t_ = t.reshape(*t.shape[:-1], -1, 2).unsqueeze(-2).to(freqs.dtype)
        t_out = freqs[..., 0] * t_[..., 0] + freqs[..., 1] * t_[..., 1]
        return t_out.reshape(*t.shape).type_as(t)

    return _rot(xq), _rot(xk)


def sdpa_attention(
    q: torch.Tensor,
    k: torch.Tensor,
    v: torch.Tensor,
    heads: int,
    mask: Optional[torch.Tensor] = None,
) -> torch.Tensor:
    """Compute SDPA on (batch, heads, seq, head_dim) tensors and return (batch, seq, heads * head_dim)."""
    batch, _, q_len, head_dim = q.shape
    if k.dtype != q.dtype:
        k = k.to(dtype=q.dtype)
    if v.dtype != q.dtype:
        v = v.to(dtype=q.dtype)
    attn_mask = mask.to(dtype=q.dtype) if mask is not None and mask.dtype != q.dtype else mask
    out = F.scaled_dot_product_attention(q, k, v, attn_mask=attn_mask, dropout_p=0.0, is_causal=False)
    return out.transpose(1, 2).reshape(batch, q_len, heads * head_dim)


def causal_mask(
    length: int, previous: int, device: torch.device, window: Optional[int] = None
) -> Optional[torch.Tensor]:
    if length == 1 and (window is None or previous + length <= window):
        return None
    query = torch.arange(previous, previous + length, device=device).unsqueeze(1)
    key = torch.arange(previous + length, device=device).unsqueeze(0)
    allowed = key <= query
    if window is not None:
        allowed &= key > query - window
    return torch.zeros((length, previous + length), device=device).masked_fill_(~allowed, float("-inf"))


class QwenAttention(nn.Module):
    def __init__(self, config: Dict[str, Any], operations=_StandaloneOps):
        super().__init__()
        dim = config["hidden_size"]
        self.heads = config["num_attention_heads"]
        self.kv_heads = config["num_key_value_heads"]
        self.head_dim = dim // self.heads
        self.q_proj = operations.Linear(dim, dim, bias=True)
        self.k_proj = operations.Linear(dim, self.kv_heads * self.head_dim, bias=True)
        self.v_proj = operations.Linear(dim, self.kv_heads * self.head_dim, bias=True)
        self.o_proj = operations.Linear(dim, dim, bias=False)

    def forward(
        self,
        x: torch.Tensor,
        rope: torch.Tensor,
        mask: Optional[torch.Tensor],
        cache: Optional[List[torch.Tensor]],
    ) -> torch.Tensor:
        batch, length, _ = x.shape
        q = self.q_proj(x).reshape(batch, length, self.heads, self.head_dim)
        k = self.k_proj(x).reshape(batch, length, self.kv_heads, self.head_dim)
        q, k = apply_rope_split_half(q, k, rope[None, :, None])
        q, k = q.transpose(1, 2), k.transpose(1, 2)
        v = self.v_proj(x).reshape(batch, length, self.kv_heads, self.head_dim).transpose(1, 2)
        if cache is not None:
            if cache:
                k, v = torch.cat((cache[0], k), dim=2), torch.cat((cache[1], v), dim=2)
            cache[:] = [k, v]
        groups = self.heads // self.kv_heads
        if groups != 1:
            k, v = k.repeat_interleave(groups, dim=1), v.repeat_interleave(groups, dim=1)
        return self.o_proj(sdpa_attention(q, k, v, self.heads, mask=mask))


class GatedMLP(nn.Module):
    def __init__(self, dim: int, intermediate: int, operations=_StandaloneOps):
        super().__init__()
        self.gate_proj = operations.Linear(dim, intermediate, bias=False)
        self.up_proj = operations.Linear(dim, intermediate, bias=False)
        self.down_proj = operations.Linear(intermediate, dim, bias=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.down_proj(F.silu(self.gate_proj(x)) * self.up_proj(x))


class QwenBlock(nn.Module):
    def __init__(self, config: Dict[str, Any], operations=_StandaloneOps):
        super().__init__()
        dim, eps = config["hidden_size"], config["rms_norm_eps"]
        self.self_attn = QwenAttention(config, operations)
        self.mlp = GatedMLP(dim, config["intermediate_size"], operations)
        self.input_layernorm = operations.RMSNorm(dim, eps=eps)
        self.post_attention_layernorm = operations.RMSNorm(dim, eps=eps)

    def forward(
        self,
        x: torch.Tensor,
        rope: torch.Tensor,
        mask: Optional[torch.Tensor],
        cache: Optional[List[torch.Tensor]],
    ) -> torch.Tensor:
        x = x + self.self_attn(self.input_layernorm(x), rope, mask, cache)
        return x + self.mlp(self.post_attention_layernorm(x))


class QwenModel(nn.Module):
    def __init__(self, config: Dict[str, Any], operations=_StandaloneOps):
        super().__init__()
        self.embed_tokens = operations.Embedding(config["vocab_size"], config["hidden_size"])
        self.layers = nn.ModuleList(
            QwenBlock(config, operations) for _ in range(config["num_hidden_layers"])
        )
        self.norm = operations.RMSNorm(config["hidden_size"], eps=config["rms_norm_eps"])
        self.head_dim = config["hidden_size"] // config["num_attention_heads"]
        self.theta = config["rope_theta"]
        self.window = config.get("sliding_window") if config.get("use_sliding_window", False) else None
        self.window_start = config.get("max_window_layers", 0)

    def forward(
        self,
        x: torch.Tensor,
        cache: Optional[List[List[torch.Tensor]]] = None,
    ) -> torch.Tensor:
        previous = cache[0][0].shape[2] if cache is not None and cache[0] else 0
        positions = torch.arange(previous, previous + x.shape[1], device=x.device)
        inv_freq = self.theta ** (
            -torch.arange(0, self.head_dim, 2, device=x.device, dtype=torch.float32) / self.head_dim
        )
        rope = rope_matrix(positions, inv_freq)
        mask = causal_mask(x.shape[1], previous, x.device)
        window_mask = causal_mask(x.shape[1], previous, x.device, self.window) if self.window else mask
        for i, layer in enumerate(self.layers):
            layer_mask = window_mask if self.window and i >= self.window_start else mask
            x = layer(x, rope, layer_mask, None if cache is None else cache[i])
        return self.norm(x)


class RotaryEmbedding(nn.Module):
    def __init__(self, dim: int):
        super().__init__()
        self.register_buffer("inv_freq", torch.empty(dim // 2, dtype=torch.float32))

    def forward(self, length: int, device: torch.device) -> torch.Tensor:
        return rope_matrix(torch.arange(length, device=device), self.inv_freq.to(device))


class FlowAttention(nn.Module):
    def __init__(self, dim: int, heads: int, operations=_StandaloneOps):
        super().__init__()
        self.heads = heads
        self.to_q = operations.Linear(dim, dim)
        self.to_k = operations.Linear(dim, dim)
        self.to_v = operations.Linear(dim, dim)
        self.to_out = nn.ModuleList((operations.Linear(dim, dim), nn.Identity()))

    def forward(self, x: torch.Tensor, rope: torch.Tensor) -> torch.Tensor:
        shape = (*x.shape[:2], self.heads, x.shape[-1] // self.heads)
        q = self.to_q(x).reshape(shape)
        k = self.to_k(x).reshape(shape)
        v = self.to_v(x).reshape(shape)
        q, k = apply_rope_interleaved(q, k, rope[None, :, None])
        out = sdpa_attention(q.transpose(1, 2), k.transpose(1, 2), v.transpose(1, 2), self.heads)
        return self.to_out[0](out)


class FeedForward(nn.Module):
    def __init__(self, dim: int, ratio: float, operations=_StandaloneOps):
        super().__init__()
        self.ff = nn.Sequential(
            nn.Sequential(operations.Linear(dim, int(dim * ratio)), nn.GELU(approximate="tanh")),
            nn.Identity(),
            operations.Linear(int(dim * ratio), dim),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.ff(x)


class FlowBlock(nn.Module):
    def __init__(self, dim: int, heads: int, ratio: float, operations=_StandaloneOps):
        super().__init__()
        self.norm1 = operations.RMSNorm(dim, eps=1e-6)
        self.attn = FlowAttention(dim, heads, operations)
        self.norm2 = operations.RMSNorm(dim, eps=1e-6)
        self.mlp = FeedForward(dim, ratio, operations)

    def forward(self, x: torch.Tensor, rope: torch.Tensor) -> torch.Tensor:
        x = x + self.attn(self.norm1(x), rope)
        return x + self.mlp(self.norm2(x))


class FinalLayer(nn.Module):
    def __init__(self, dim: int, out: int, operations=_StandaloneOps):
        super().__init__()
        self.norm_final = operations.RMSNorm(dim, eps=1e-6)
        self.linear = operations.Linear(dim, out)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.linear(self.norm_final(x))


class Aggregator(nn.Module):
    def __init__(self, config: Dict[str, Any], latent_dim: int, llm_dim: int, operations=_StandaloneOps):
        super().__init__()
        dim, heads = config["hidden_size"], config["num_heads"]
        self.word_embedder = operations.Embedding(1, dim)
        self.x_embedder = operations.Linear(latent_dim, dim)
        self.rotary_embed = RotaryEmbedding(dim // heads)
        self.blocks = nn.ModuleList(
            FlowBlock(dim, heads, config["mlp_ratio"], operations) for _ in range(config["depth"])
        )
        self.final_layer = FinalLayer(dim, llm_dim, operations)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.x_embedder(x)
        cls = self.word_embedder(torch.zeros((x.shape[0], 1), dtype=torch.long, device=x.device))
        x = torch.cat((cls, x), dim=1)
        rope = self.rotary_embed(x.shape[1], x.device)
        for block in self.blocks:
            x = block(x, rope)
        return self.final_layer(x)[:, :1]


class TimestepEmbedder(nn.Module):
    def __init__(self, dim: int, operations=_StandaloneOps):
        super().__init__()
        self.time_mlp = nn.Sequential(operations.Linear(256, dim), nn.SiLU(), operations.Linear(dim, dim))

    def forward(self, t: torch.Tensor) -> torch.Tensor:
        freq = torch.exp(
            torch.arange(128, dtype=torch.float32, device=t.device) * (-math.log(10000) / 127)
        )
        angles = 1000 * t.unsqueeze(1) * freq
        return self.time_mlp(torch.cat((angles.sin(), angles.cos()), dim=-1).to(t.dtype))


class CondEmbedder(nn.Module):
    def __init__(self, llm_dim: int, dim: int, operations=_StandaloneOps):
        super().__init__()
        self.cond_embedder = operations.Linear(llm_dim, dim)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.cond_embedder(x)


class DiT(nn.Module):
    def __init__(self, config: Dict[str, Any], latent_dim: int, llm_dim: int, operations=_StandaloneOps):
        super().__init__()
        dim, heads = config["hidden_size"], config["num_heads"]
        self.t_embedder = TimestepEmbedder(dim, operations)
        self.x_embedder = operations.Linear(latent_dim, dim)
        self.c_embedder = CondEmbedder(llm_dim, dim, operations)
        self.rotary_embed = RotaryEmbedding(dim // heads)
        self.blocks = nn.ModuleList(
            FlowBlock(dim, heads, config["mlp_ratio"], operations) for _ in range(config["depth"])
        )
        self.final_layer = FinalLayer(dim, latent_dim, operations)

    def forward(self, x: torch.Tensor, t: torch.Tensor, c: torch.Tensor, history: torch.Tensor) -> torch.Tensor:
        y = self.t_embedder(t).unsqueeze(1) + self.c_embedder(c)
        x = torch.cat((y, self.x_embedder(history), self.x_embedder(x)), dim=1)
        rope = self.rotary_embed(x.shape[1], x.device)
        for block in self.blocks:
            x = block(x, rope)
        return self.final_layer(x)


EPSS = {
    5: (0, 2, 4, 8, 16, 32),
    6: (0, 2, 4, 6, 8, 16, 32),
    7: (0, 2, 4, 6, 8, 16, 24, 32),
    10: (0, 2, 4, 6, 8, 12, 16, 20, 24, 28, 32),
    12: (0, 2, 4, 6, 8, 10, 12, 14, 16, 20, 24, 28, 32),
    16: (0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 14, 16, 20, 24, 28, 32),
}


class CFM(nn.Module):
    def __init__(self, config: Dict[str, Any], latent_dim: int, llm_dim: int, operations=_StandaloneOps):
        super().__init__()
        self.model = DiT(config, latent_dim, llm_dim, operations)


class FlowHead(nn.Module):
    def __init__(self, config: Dict[str, Any], latent_dim: int, llm_dim: int, operations=_StandaloneOps):
        super().__init__()
        self.cfm = CFM(config, latent_dim, llm_dim, operations)
        self.latent_dim = latent_dim

    def sample(
        self,
        z: torch.Tensor,
        history: torch.Tensor,
        patch_size: int,
        cfg: float,
        sigma: float,
        temperature: float,
        steps: int,
    ) -> torch.Tensor:
        shape = (z.shape[0], patch_size, self.latent_dim)
        x = torch.randn(shape, device=z.device, dtype=z.dtype)
        sde_noise = torch.randn((steps, *shape), device=z.device, dtype=z.dtype)
        t = (
            torch.tensor(EPSS[steps], device=x.device, dtype=x.dtype) / 32
            if steps in EPSS
            else torch.linspace(0, 1, steps + 1, device=x.device, dtype=x.dtype)
        )
        t = 1 - torch.cos(torch.pi * t / 2)
        for i in range(steps):
            both = self.cfm.model(
                torch.cat((x, x)),
                t[i].expand(2 * x.shape[0]),
                torch.cat((z, torch.zeros_like(z))),
                torch.cat((history, history)),
            )[:, -patch_size:]
            cond, uncond = both.chunk(2)
            pred = cond + cfg * (cond - uncond)
            dt = t[i + 1] - t[i]
            x = x + pred * dt
            x = x + sigma * math.sqrt(temperature) * dt.abs().sqrt() * sde_noise[i]
        return x


class AudioEncoder(nn.Module):
    def __init__(self, config: Dict[str, Any], patch_size: int, operations=_StandaloneOps):
        super().__init__()
        backbone = config["backbone"]
        dim = backbone["hidden_size"]
        self.input_dim, self.hop_size = config["input_dim"], config["hop_size"]
        self.patch_size = patch_size
        self.encoder = QwenModel(backbone, operations)
        self.fc1 = operations.Linear(self.input_dim, dim, bias=False)
        self.fc2 = operations.Linear(dim, dim)
        self.fc3 = operations.Linear(dim, config["latent_dim"] * 2)
        self.norm = operations.LayerNorm(dim)
        if patch_size != -1:
            self.aggregator = QwenModel({**backbone, "num_hidden_layers": 4}, operations)
            self.cls_embed = nn.Parameter(torch.empty(1, 1, dim))

    def forward(self, waveform: torch.Tensor) -> torch.Tensor:
        frames = (waveform.shape[-1] + self.hop_size - 1) // self.hop_size
        waveform = F.pad(waveform, (0, (frames - 1) * self.hop_size + self.input_dim - waveform.shape[-1]))
        x = self.fc2(self.fc1(waveform.unfold(-1, self.input_dim, self.hop_size)))
        x = self.encoder(x)
        if self.patch_size != -1:
            batch, length, dim = x.shape
            x = F.pad(x, (0, 0, 0, -length % self.patch_size)).reshape(-1, self.patch_size, dim)
            cls = self.cls_embed.to(device=x.device, dtype=x.dtype)
            x = torch.cat((x, cls.expand(x.shape[0], -1, -1)), dim=1).reshape(batch, -1, dim)
            x = self.aggregator(x)
            x = x.reshape(batch, -1, self.patch_size + 1, dim)[:, :, -1]
        mean, scale = self.fc3(x).transpose(1, 2).chunk(2, dim=1)
        noise = torch.randn(mean.shape, device=mean.device, dtype=mean.dtype)
        return (mean + (F.softplus(scale) + 1e-4) * noise).transpose(1, 2)


class ISTFT(nn.Module):
    def __init__(self, n_fft: int, hop: int):
        super().__init__()
        self.n_fft, self.hop = n_fft, hop
        self.register_buffer("window", torch.empty(n_fft))

    def forward(self, spectrum: torch.Tensor) -> torch.Tensor:
        frames = spectrum.shape[-1]
        window = self.window.to(device=spectrum.device, dtype=torch.float32)
        signal = torch.fft.irfft(spectrum, n=self.n_fft, dim=1) * window[None, :, None]
        length = (frames - 1) * self.hop + self.n_fft
        signal = F.fold(signal, (1, length), (1, self.n_fft), stride=(1, self.hop))[:, 0, 0]
        envelope = F.fold(
            window.square().expand(1, frames, -1).transpose(1, 2),
            (1, length),
            (1, self.n_fft),
            stride=(1, self.hop),
        )[0, 0, 0]
        pad = (self.n_fft - self.hop) // 2
        return signal[:, pad:-pad] / envelope[pad:-pad]


class ISTFTHead(nn.Module):
    def __init__(self, dim: int, hop: int, operations=_StandaloneOps):
        super().__init__()
        self.out = operations.Linear(dim, hop * 4 + 2)
        self.istft = ISTFT(hop * 4, hop)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        magnitude, phase = self.out(x).transpose(1, 2).chunk(2, dim=1)
        spectrum = magnitude.exp().clamp(max=100).float() * torch.complex(
            phase.cos().float(), phase.sin().float()
        )
        return self.istft(spectrum)


class AudioDecoder(nn.Module):
    def __init__(self, config: Dict[str, Any], patch_size: int, operations=_StandaloneOps):
        super().__init__()
        dim = config["backbone"]["hidden_size"]
        self.decoder = QwenModel(config["backbone"], operations)
        self.fc1 = operations.Linear(config["latent_dim"], dim)
        self.head = ISTFTHead(dim, config["output_dim"], operations)
        self.patch_size = patch_size

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.fc1(x)
        if self.patch_size != -1:
            x = F.interpolate(
                x.transpose(1, 2), scale_factor=self.patch_size, mode="linear", align_corners=False
            ).transpose(1, 2)
        return self.head(self.decoder(x))


class AudioVAE(nn.Module):
    def __init__(self, config: Dict[str, Any], operations=_StandaloneOps):
        super().__init__()
        self.encoder = AudioEncoder(config["enc_kwargs"], config["patch_size"], operations)
        self.decoder = AudioDecoder(config["dec_kwargs"], config["patch_size"], operations)


class LanguageModel(nn.Module):
    def __init__(self, backbone: nn.Module):
        super().__init__()
        self.model = backbone


class MingModel(nn.Module):
    def __init__(self, config: Dict[str, Any], operations=_StandaloneOps):
        super().__init__()
        dim = config["llm_config"]["hidden_size"]
        audio_config = config["audio_tokenizer_config"]
        latent_dim = audio_config["enc_kwargs"]["latent_dim"]
        self.model = LanguageModel(QwenModel(config["llm_config"], operations))
        self.audio = AudioVAE(audio_config, operations)
        self.linear_proj_audio = Aggregator(config["aggregator_config"], latent_dim, dim, operations)
        self.flowloss = FlowHead(config["ditar_config"], latent_dim, dim, operations)
        self.stop_head = operations.Linear(dim, 2)
        self.spk_head = operations.Linear(192, dim)


def load_weights(model: MingModel, model_dir: Path, dtype: torch.dtype) -> None:
    files = [load_safetensors(str(shard), device="cpu") for shard in checkpoint_files(model_dir)]
    locations: Dict[str, tuple[Dict[str, torch.Tensor], str]] = {}
    for file in files:
        for key in file:
            if key in locations:
                raise ValueError(f"Duplicate Ming checkpoint tensor: {key}")
            locations[key] = (file, key)

    by_module: Dict[str, List[str]] = {}
    for key in locations:
        owner, _, _ = key.rpartition(".")
        by_module.setdefault(owner, []).append(key)

    consumed: set[str] = set()
    for name, module in model.named_modules():
        prefix = name + "." if name else ""
        keys = by_module.get(name, [])
        expected = set(module._parameters) | set(module._buffers)
        expected = {key for key in expected if key not in module._non_persistent_buffers_set}
        expected = {key for key in expected if key != "bias" or getattr(module, "bias", None) is not None}
        missing = {prefix + key for key in expected} - set(locations)
        if missing:
            raise ValueError(f"Missing Ming checkpoint tensors: {sorted(missing)}")
        if not keys:
            continue
        state: Dict[str, torch.Tensor] = {}
        for key in keys:
            file, original = locations[key]
            value = file[original]
            local = key[len(prefix):]
            if value.dtype == torch.int8:
                raise ValueError(
                    "INT8 quantized checkpoint detected; standalone pure-PyTorch runner requires standard "
                    "BF16/FP32 'Ming-3.0-tts-0.5b' weights."
                )
            if value.is_floating_point():
                keep_fp32 = ".mlp.gate." in key or local in ("inv_freq", "window", "weight_scale")
                value = value.to(dtype=torch.float32 if keep_fp32 else dtype)
            state[local] = value
            consumed.add(key)
        if list(module.children()):
            for local, value in state.items():
                if local in module._parameters:
                    module._parameters[local] = nn.Parameter(value, requires_grad=False)
                elif local in module._buffers:
                    module._buffers[local] = value
                else:
                    raise ValueError(f"Unexpected Ming tensor: {prefix}{local}")
        else:
            module.load_state_dict(state, strict=True, assign=True)

    ignored = {"model.lm_head.weight"}
    unexpected = set(locations) - consumed - ignored
    if unexpected:
        raise ValueError(f"Unexpected Ming checkpoint tensors: {sorted(unexpected)}")
    meta = [
        key
        for key, value in list(model.named_parameters()) + list(model.named_buffers())
        if value.is_meta
    ]
    if meta:
        raise ValueError(f"Ming weights were not materialized: {meta}")


def load_tokenizer(assets_dir: Path) -> PreTrainedTokenizerFast:
    settings = json.loads((assets_dir / "tokenizer_config.json").read_text(encoding="utf-8"))
    specials = {}
    for name in ("eos_token", "bos_token", "pad_token", "unk_token"):
        value = settings.get(name)
        if value is not None:
            specials[name] = value["content"] if isinstance(value, dict) else value
    tokenizer = PreTrainedTokenizerFast(
        tokenizer_object=Tokenizer.from_file(str(assets_dir / "tokenizer.json")), **specials
    )
    dense_prompt.validate_tokenizer(tokenizer, "dense")
    return tokenizer
