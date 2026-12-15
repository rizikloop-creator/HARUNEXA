"""Small decoder-only Transformer baseline implemented with PyTorch SDPA."""
from __future__ import annotations

from dataclasses import asdict, dataclass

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

    def validate(self) -> None:
        if self.vocab_size < 257:
            raise ValueError("vocab_size must include EOS and all 256 byte fallback tokens")
        if self.block_size < 8 or self.n_layer < 1 or self.n_head < 1:
            raise ValueError("block_size must be >= 8 and layer/head counts must be positive")
        if self.n_embd < 8 or self.n_embd % self.n_head:
            raise ValueError("n_embd must be >= 8 and divisible by n_head")
        if not 0 <= self.dropout < 1:
            raise ValueError("dropout must be in [0, 1)")
    
    def to_dict(self) -> dict:
        return asdict(self)


class CausalSelfAttention(nn.Module):
    def __init__(self, config: ModelConfig):
        super().__init__()
        self.n_head = config.n_head
        self.head_dim = config.n_embd // config.n_head
        self.dropout = config.dropout
        self.qkv = nn.Linear(config.n_embd, 3 * config.n_embd, bias=False)
        self.proj = nn.Linear(config.n_embd, config.n_embd, bias=False)
        self.resid_dropout = nn.Dropout(config.dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        batch, length, channels = x.shape
        q, k, v = self.qkv(x).split(channels, dim=-1)
        shape = (batch, length, self.n_head, self.head_dim)
        q = q.view(shape).transpose(1, 2)
        k = k.view(shape).transpose(1, 2)
        v = v.view(shape).transpose(1, 2)
        attended = F.scaled_dot_product_attention(
            q, k, v,
            attn_mask=None,
            dropout_p=self.dropout if self.training else 0.0,
            is_causal=True,
        )
        attended = attended.transpose(1, 2).contiguous().view(batch, length, channels)
        return self.resid_dropout(self.proj(attended))


class SwiGLU(nn.Module):
    def __init__(self, width: int, dropout: float):
        super().__init__()
        self.in_proj = nn.Linear(width, 8 * width, bias=False)
        self.out_proj = nn.Linear(4 * width, width, bias=False)
        self.dropout = nn.Dropout(dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        value, gate = self.in_proj(x).chunk(2, dim=-1)
        return self.dropout(self.out_proj(value * F.silu(gate)))


class Block(nn.Module):
    def __init__(self, config: ModelConfig):
        super().__init__()
        self.norm1 = nn.LayerNorm(config.n_embd)
        self.attn = CausalSelfAttention(config)
        self.norm2 = nn.LayerNorm(config.n_embd)
        self.mlp = SwiGLU(config.n_embd, config.dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = x + self.attn(self.norm1(x))
        x = x + self.mlp(self.norm2(x))
        return x


class HarunexaGPT(nn.Module):
    def __init__(self, config: ModelConfig):
        super().__init__()
        config.validate()
        self.config = config
        self.token_embedding = nn.Embedding(config.vocab_size, config.n_embd)
        self.position_embedding = nn.Embedding(config.block_size, config.n_embd)
        self.drop = nn.Dropout(config.dropout)
        self.blocks = nn.ModuleList([Block(config) for _ in range(config.n_layer)])
        self.final_norm = nn.LayerNorm(config.n_embd)
        self.lm_head = nn.Linear(config.n_embd, config.vocab_size, bias=False)
        self.lm_head.weight = self.token_embedding.weight
        self.apply(self._init_weights)
        for block in self.blocks:
            nn.init.normal_(block.attn.proj.weight, mean=0.0, std=0.02 / (2 * config.n_layer) ** 0.5)
            nn.init.normal_(block.mlp.out_proj.weight, mean=0.0, std=0.02 / (2 * config.n_layer) ** 0.5)

    @staticmethod
    def _init_weights(module: nn.Module) -> None:
        if isinstance(module, nn.Linear):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
        elif isinstance(module, nn.Embedding):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def forward(self, tokens: torch.Tensor, targets: torch.Tensor | None = None):
        if tokens.ndim != 2:
            raise ValueError("tokens must have shape [batch, sequence]")
        _, length = tokens.shape
        if length > self.config.block_size:
            raise ValueError("input sequence exceeds configured block_size")
        positions = torch.arange(length, device=tokens.device)
        x = self.drop(self.token_embedding(tokens) + self.position_embedding(positions))
        for block in self.blocks:
            x = block(x)
        logits = self.lm_head(self.final_norm(x))
        loss = None
        if targets is not None:
            loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), targets.reshape(-1))
        return logits, loss

    @torch.no_grad()
    def generate(
        self, tokens: torch.Tensor, max_new_tokens: int = 100, temperature: float = 0.8,
        top_k: int = 40, top_p: float = 0.95, repetition_penalty: float = 1.08,
    ):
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
            for _ in range(max_new_tokens):
                context = tokens[:, -self.config.block_size:]
                logits, _ = self(context)
                next_logits = logits[:, -1, :].clone()
                if repetition_penalty > 1:
                    for batch_index in range(tokens.shape[0]):
                        seen = torch.unique(tokens[batch_index, -self.config.block_size:])
                        seen = seen[(seen >= 0) & (seen < next_logits.shape[-1])]
                        selected = next_logits[batch_index, seen]
                        next_logits[batch_index, seen] = torch.where(
                            selected > 0, selected / repetition_penalty, selected * repetition_penalty
                        )
                next_logits = next_logits / temperature
                k = min(top_k, next_logits.size(-1))
                values, _ = torch.topk(next_logits, k)
                next_logits[next_logits < values[:, [-1]]] = float("-inf")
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
        finally:
            self.train(was_training)
        return tokens
