"""HarunexaGPT — decoder-only Transformer with RoPE, RMSNorm and KV-cache.

Fully native implementation. No external model APIs.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Optional

import torch
from torch import nn
from torch.nn import functional as F


@dataclass
class ModelConfig:
    vocab_size: int = 257
    block_size: int = 128
    n_layer: int = 4
    n_head: int = 4
    n_embd: int = 128
    dropout: float = 0.1
    rope_theta: float = 10000.0

    def validate(self) -> None:
        if self.vocab_size < 257:
            raise ValueError("vocab_size must include EOS and all 256 byte fallback tokens")
        if self.block_size < 8 or self.n_layer < 1 or self.n_head < 1:
            raise ValueError("block_size must be >= 8 and layer/head counts must be positive")
        if self.n_embd < 8 or self.n_embd % self.n_head:
            raise ValueError("n_embd must be >= 8 and divisible by n_head")
        head_dim = self.n_embd // self.n_head
        if head_dim % 2:
            raise ValueError("per-head dimension must be even for paired RoPE rotations")
        if not 0 <= self.dropout < 1:
            raise ValueError("dropout must be in [0, 1)")

    def to_dict(self) -> dict:
        return asdict(self)


class RMSNorm(nn.Module):
    def __init__(self, dim: int, eps: float = 1e-6):
        super().__init__()
        self.eps = eps
        self.weight = nn.Parameter(torch.ones(dim))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: [..., dim]
        variance = x.pow(2).mean(dim=-1, keepdim=True)
        x = x * torch.rsqrt(variance + self.eps)
        return self.weight * x


def precompute_freqs_cis(dim: int, end: int, theta: float = 10000.0, device: torch.device | None = None):
    freqs = 1.0 / (theta ** (torch.arange(0, dim, 2, device=device).float() / dim))
    t = torch.arange(end, device=device)
    freqs = torch.outer(t, freqs)  # [end, dim//2]
    freqs_cis = torch.polar(torch.ones_like(freqs), freqs)  # complex
    return freqs_cis


def apply_rotary_emb(xq: torch.Tensor, xk: torch.Tensor, freqs_cis: torch.Tensor):
    # xq, xk: [B, n_head, T, head_dim]
    # freqs_cis: [T, head_dim//2] complex
    xq_ = torch.view_as_complex(xq.float().reshape(*xq.shape[:-1], -1, 2))
    xk_ = torch.view_as_complex(xk.float().reshape(*xk.shape[:-1], -1, 2))
    # freqs_cis needs shape [1, 1, T, head_dim//2]
    freqs_cis = freqs_cis.view(1, 1, freqs_cis.shape[0], freqs_cis.shape[1])
    xq_out = torch.view_as_real(xq_ * freqs_cis).flatten(3)
    xk_out = torch.view_as_real(xk_ * freqs_cis).flatten(3)
    return xq_out.type_as(xq), xk_out.type_as(xk)


class CausalSelfAttention(nn.Module):
    def __init__(self, config: ModelConfig):
        super().__init__()
        self.n_head = config.n_head
        self.head_dim = config.n_embd // config.n_head
        self.dropout = config.dropout
        self.qkv = nn.Linear(config.n_embd, 3 * config.n_embd, bias=False)
        self.proj = nn.Linear(config.n_embd, config.n_embd, bias=False)
        self.resid_dropout = nn.Dropout(config.dropout)

    def forward(
        self,
        x: torch.Tensor,
        freqs_cis: torch.Tensor,
        kv_cache: Optional[tuple[torch.Tensor, torch.Tensor]] = None,
    ) -> tuple[torch.Tensor, tuple[torch.Tensor, torch.Tensor]]:
        batch, length, channels = x.shape
        q, k, v = self.qkv(x).split(channels, dim=-1)

        shape = (batch, length, self.n_head, self.head_dim)
        q = q.view(shape).transpose(1, 2)  # [B, n_head, T, head_dim]
        k = k.view(shape).transpose(1, 2)
        v = v.view(shape).transpose(1, 2)

        # Apply RoPE only on the new tokens' positions
        q, k = apply_rotary_emb(q, k, freqs_cis)

        past_length = 0
        if kv_cache is not None:
            past_k, past_v = kv_cache
            past_length = past_k.shape[2]
            k = torch.cat([past_k, k], dim=2)
            v = torch.cat([past_v, v], dim=2)

        new_kv = (k, v)

        # With no cache, SDPA's built-in causal mask is correctly aligned.
        # With a cache, query positions start at past_length while key positions
        # start at zero. Build the offset causal mask explicitly; is_causal=True
        # alone is top-left aligned and can hide most of the cached prefix when
        # the query contains only one or a few new tokens.
        dropout_p = self.dropout if self.training else 0.0
        if kv_cache is None:
            attended = F.scaled_dot_product_attention(
                q, k, v,
                attn_mask=None,
                dropout_p=dropout_p,
                is_causal=True,
            )
        else:
            query_positions = past_length + torch.arange(length, device=x.device)
            key_positions = torch.arange(k.shape[2], device=x.device)
            causal_mask = key_positions.unsqueeze(0) <= query_positions.unsqueeze(1)
            attended = F.scaled_dot_product_attention(
                q, k, v,
                attn_mask=causal_mask[None, None, :, :],
                dropout_p=dropout_p,
                is_causal=False,
            )
        attended = attended.transpose(1, 2).contiguous().view(batch, length, channels)
        return self.resid_dropout(self.proj(attended)), new_kv


class SwiGLU(nn.Module):
    def __init__(self, width: int, dropout: float):
        super().__init__()
        # Standard SwiGLU: intermediate size ~ 8/3 * width, but keep previous 4x effective
        hidden = 4 * width
        self.in_proj = nn.Linear(width, 2 * hidden, bias=False)
        self.out_proj = nn.Linear(hidden, width, bias=False)
        self.dropout = nn.Dropout(dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        value, gate = self.in_proj(x).chunk(2, dim=-1)
        return self.dropout(self.out_proj(value * F.silu(gate)))


class Block(nn.Module):
    def __init__(self, config: ModelConfig):
        super().__init__()
        self.norm1 = RMSNorm(config.n_embd)
        self.attn = CausalSelfAttention(config)
        self.norm2 = RMSNorm(config.n_embd)
        self.mlp = SwiGLU(config.n_embd, config.dropout)

    def forward(
        self,
        x: torch.Tensor,
        freqs_cis: torch.Tensor,
        kv_cache: Optional[tuple[torch.Tensor, torch.Tensor]] = None,
    ) -> tuple[torch.Tensor, tuple[torch.Tensor, torch.Tensor]]:
        attn_out, new_kv = self.attn(self.norm1(x), freqs_cis, kv_cache)
        x = x + attn_out
        x = x + self.mlp(self.norm2(x))
        return x, new_kv


class HarunexaGPT(nn.Module):
    def __init__(self, config: ModelConfig):
        super().__init__()
        config.validate()
        self.config = config
        self.token_embedding = nn.Embedding(config.vocab_size, config.n_embd)
        self.drop = nn.Dropout(config.dropout)
        self.blocks = nn.ModuleList([Block(config) for _ in range(config.n_layer)])
        self.final_norm = RMSNorm(config.n_embd)
        self.lm_head = nn.Linear(config.n_embd, config.vocab_size, bias=False)
        # Weight tying
        self.lm_head.weight = self.token_embedding.weight

        # Precompute RoPE frequencies up to block_size
        self.register_buffer(
            "freqs_cis",
            precompute_freqs_cis(
                config.n_embd // config.n_head,
                config.block_size * 2,  # extra headroom
                config.rope_theta,
            ),
            persistent=False,
        )

        self.apply(self._init_weights)
        # Residual scaling
        for block in self.blocks:
            nn.init.normal_(block.attn.proj.weight, mean=0.0, std=0.02 / (2 * config.n_layer) ** 0.5)
            nn.init.normal_(block.mlp.out_proj.weight, mean=0.0, std=0.02 / (2 * config.n_layer) ** 0.5)

    @staticmethod
    def _init_weights(module: nn.Module) -> None:
        if isinstance(module, nn.Linear):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
        elif isinstance(module, nn.Embedding):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def forward(
        self,
        tokens: torch.Tensor,
        targets: torch.Tensor | None = None,
        kv_caches: Optional[list] = None,
    ):
        if tokens.ndim != 2:
            raise ValueError("tokens must have shape [batch, sequence]")
        batch, length = tokens.shape
        if length > self.config.block_size:
            raise ValueError("input sequence exceeds configured block_size")

        # Validate cache structure and ensure cached decoding never exceeds the
        # trained context window. Generation must rebuild a sliding window first.
        start_pos = 0
        if kv_caches is not None:
            if not isinstance(kv_caches, (list, tuple)) or len(kv_caches) != len(self.blocks):
                raise ValueError("kv_caches must contain one cache entry per transformer layer")
            populated = [cache for cache in kv_caches if cache is not None]
            if populated and len(populated) != len(self.blocks):
                raise ValueError("kv_caches cannot mix populated and empty layer caches")
            if populated:
                lengths = []
                for cache in populated:
                    if not isinstance(cache, (list, tuple)) or len(cache) != 2:
                        raise ValueError("each KV cache entry must contain key and value tensors")
                    key, value = cache
                    if key.ndim != 4 or value.ndim != 4 or key.shape[2] != value.shape[2]:
                        raise ValueError("KV cache tensors must have matching [batch, heads, sequence, dim] shapes")
                    lengths.append(key.shape[2])
                if len(set(lengths)) != 1:
                    raise ValueError("all transformer layers must have the same KV cache length")
                start_pos = lengths[0]
                if start_pos + length > self.config.block_size:
                    raise ValueError(
                        "KV cache plus new tokens exceeds configured block_size; rebuild the sliding window first"
                    )

        # Select the correct RoPE frequencies for this sequence length. The cache
        # offset keeps rotary positions aligned with the full sequence.

        freqs = self.freqs_cis[start_pos : start_pos + length]

        x = self.drop(self.token_embedding(tokens))

        new_caches = []
        for i, block in enumerate(self.blocks):
            cache = kv_caches[i] if kv_caches is not None else None
            x, new_kv = block(x, freqs, cache)
            new_caches.append(new_kv)

        logits = self.lm_head(self.final_norm(x))
        loss = None
        if targets is not None:
            loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), targets.reshape(-1))
        return logits, loss, new_caches

    @torch.no_grad()
    def generate(
        self,
        tokens: torch.Tensor,
        max_new_tokens: int = 100,
        temperature: float = 0.8,
        top_k: int = 40,
        top_p: float = 0.95,
        repetition_penalty: float = 1.08,
        use_cache: bool = True,
    ):
        if not isinstance(use_cache, bool):
            raise ValueError("use_cache must be a boolean")
        if temperature <= 0:
            raise ValueError("temperature must be positive")
        if top_k < 1:
            raise ValueError("top_k must be positive")
        if not 0 < top_p <= 1:
            raise ValueError("top_p must be in (0, 1]")
        if repetition_penalty < 1:
            raise ValueError("repetition_penalty must be >= 1")
        if tokens.ndim != 2 or tokens.shape[1] < 1:
            raise ValueError("tokens must be a non-empty [batch, sequence] tensor")

        was_training = self.training
        self.eval()
        try:
            # First forward: build a cache, or keep full-recompute mode for regression comparison.
            context = tokens[:, -self.config.block_size :]
            if use_cache:
                logits, _, kv_caches = self(context)
            else:
                logits, _, _ = self(context)
                kv_caches = None

            for _ in range(max_new_tokens):
                next_logits = logits[:, -1, :].clone()

                # Repetition penalty
                if repetition_penalty > 1:
                    for batch_index in range(tokens.shape[0]):
                        seen = torch.unique(tokens[batch_index, -self.config.block_size :])
                        seen = seen[(seen >= 0) & (seen < next_logits.shape[-1])]
                        selected = next_logits[batch_index, seen]
                        next_logits[batch_index, seen] = torch.where(
                            selected > 0,
                            selected / repetition_penalty,
                            selected * repetition_penalty,
                        )

                next_logits = next_logits / temperature

                # Top-k
                k = min(top_k, next_logits.size(-1))
                values, _ = torch.topk(next_logits, k)
                next_logits[next_logits < values[:, [-1]]] = float("-inf")

                # Top-p (nucleus)
                if top_p < 1:
                    sorted_logits, sorted_indices = torch.sort(next_logits, descending=True, dim=-1)
                    cumulative = torch.softmax(sorted_logits, dim=-1).cumsum(dim=-1)
                    remove = cumulative > top_p
                    remove[..., 1:] = remove[..., :-1].clone()
                    remove[..., 0] = False
                    remove_mask = torch.zeros_like(remove).scatter(-1, sorted_indices, remove)
                    next_logits = next_logits.masked_fill(remove_mask, float("-inf"))

                next_token = torch.multinomial(torch.softmax(next_logits, dim=-1), num_samples=1)
                tokens = torch.cat((tokens, next_token), dim=1)

                if (next_token == 0).all():
                    break

                if use_cache and tokens.shape[1] <= self.config.block_size:
                    # Incremental decode while the complete sequence fits in the window.
                    logits, _, kv_caches = self(next_token, kv_caches=kv_caches)
                else:
                    # Sliding-window rebuild: reset RoPE positions and cache when the
                    # visible context would exceed block_size. This also serves as
                    # the reference path when use_cache=False.
                    context = tokens[:, -self.config.block_size :]
                    if use_cache:
                        logits, _, kv_caches = self(context)
                    else:
                        logits, _, _ = self(context)

        finally:
            self.train(was_training)
        return tokens
