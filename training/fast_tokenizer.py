"""Fast Rust-backed byte-level BPE tokenizer for Portuguese corpora.

The tokenizer is trained only on the training split, retains full UTF-8 byte
coverage through ByteLevel, and reserves token ID 0 for the HARUNEXA EOS token.
"""
from __future__ import annotations

from pathlib import Path

EOS_ID = 0
EOS_TOKEN = "<|harunexa_eos|>"


class FastByteBPETokenizer:
    def __init__(self, tokenizer):
        self._tokenizer = tokenizer
        self.eos_id = tokenizer.token_to_id(EOS_TOKEN)
        if self.eos_id != EOS_ID:
            raise ValueError(f"EOS token must have id 0, got {self.eos_id}")
        self.vocab_size = tokenizer.get_vocab_size(with_added_tokens=True)

    @classmethod
    def train(cls, texts: list[str], vocab_size: int = 1024, min_frequency: int = 2):
        try:
            from tokenizers import Tokenizer, models, pre_tokenizers, decoders, trainers
        except ImportError as exc:
            raise RuntimeError("Install tokenizers from requirements-training.txt to use fast-bpe") from exc

        if not texts or any(not isinstance(text, str) or not text for text in texts):
            raise ValueError("texts must be a non-empty list of non-empty strings")
        if vocab_size < 257:
            raise ValueError("vocab_size must be >= 257 to include EOS and the full byte alphabet")
        if min_frequency < 2:
            raise ValueError("min_frequency must be >= 2")

        tokenizer = Tokenizer(models.BPE(unk_token=None))
        tokenizer.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False, use_regex=True)
        tokenizer.decoder = decoders.ByteLevel()
        trainer = trainers.BpeTrainer(
            vocab_size=vocab_size,
            min_frequency=min_frequency,
            show_progress=False,
            special_tokens=[EOS_TOKEN],
            initial_alphabet=sorted(pre_tokenizers.ByteLevel.alphabet()),
        )
        tokenizer.train_from_iterator(texts, trainer=trainer, length=len(texts))
        return cls(tokenizer)

    def encode(self, text: str, add_eos: bool = True) -> list[int]:
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        ids = self._tokenizer.encode(text, add_special_tokens=False).ids
        if add_eos:
            ids.append(self.eos_id)
        return ids

    def decode(self, tokens: list[int]) -> str:
        ids = []
        for token in tokens:
            if token == self.eos_id:
                break
            ids.append(int(token))
        return self._tokenizer.decode(ids, skip_special_tokens=True)

    def to_dict(self) -> dict:
        return {
            "type": "fast-byte-bpe",
            "version": 1,
            "eos_id": self.eos_id,
            "vocab_size": self.vocab_size,
            "tokenizer_json": self._tokenizer.to_str(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "FastByteBPETokenizer":
        if data.get("type") != "fast-byte-bpe" or data.get("version") != 1:
            raise ValueError("unsupported fast byte-BPE tokenizer format")
        if data.get("eos_id") != EOS_ID:
            raise ValueError("fast byte-BPE EOS metadata is incompatible")
        try:
            from tokenizers import Tokenizer
        except ImportError as exc:
            raise RuntimeError("Install tokenizers from requirements-training.txt to load this checkpoint") from exc
        tokenizer_json = data.get("tokenizer_json")
        if not isinstance(tokenizer_json, str) or not tokenizer_json:
            raise ValueError("fast byte-BPE tokenizer JSON is missing")
        tokenizer = Tokenizer.from_str(tokenizer_json)
        instance = cls(tokenizer)
        if instance.vocab_size != data.get("vocab_size"):
            raise ValueError("fast byte-BPE vocabulary size does not match tokenizer JSON")
        return instance

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._tokenizer.save(str(path), pretty=True)
