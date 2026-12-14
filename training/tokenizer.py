"""Deterministic byte-level BPE tokenizer with lossless UTF-8 byte fallback.

Token IDs 0..256 retain the legacy EOS + byte mapping. Learned merges start
at 257, so this tokenizer is versioned separately and never changes old IDs.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

EOS_ID = 0
BYTE_OFFSET = 1
BASE_VOCAB_SIZE = 257


class ByteBPETokenizer:
    def __init__(self, merges: list[tuple[int, int]] | None = None):
        self.merges = list(merges or [])
        self._validate_merges()
        self._merge_to_id = {pair: BASE_VOCAB_SIZE + i for i, pair in enumerate(self.merges)}
        self._id_to_pair = {token_id: pair for pair, token_id in self._merge_to_id.items()}
        self.vocab_size = BASE_VOCAB_SIZE + len(self.merges)

    def _validate_merges(self) -> None:
        available = set(range(1, BASE_VOCAB_SIZE))
        seen: set[tuple[int, int]] = set()
        for pair in self.merges:
            if len(pair) != 2 or pair[0] not in available or pair[1] not in available:
                raise ValueError("each BPE merge must reference previously available token IDs")
            if pair in seen:
                raise ValueError("duplicate BPE merge")
            seen.add(pair)
            available.add(BASE_VOCAB_SIZE + len(seen) - 1)

    @classmethod
    def train(cls, texts: list[str], vocab_size: int = 2048, min_frequency: int = 2) -> "ByteBPETokenizer":
        if vocab_size < BASE_VOCAB_SIZE:
            raise ValueError(f"vocab_size must be at least {BASE_VOCAB_SIZE}")
        if min_frequency < 2:
            raise ValueError("min_frequency must be at least 2")
        if not texts or any(not isinstance(text, str) for text in texts):
            raise ValueError("texts must be a non-empty list of strings")

        # Identical documents have identical token sequences at every merge.
        # Keep their multiplicity as a weight so deduplication does not change
        # pair frequencies or the learned merge order.
        sequence_weights: Counter[tuple[int, ...]] = Counter(
            tuple(byte + BYTE_OFFSET for byte in text.encode("utf-8"))
            for text in texts
            if text
        )
        sequences = [(list(sequence), weight) for sequence, weight in sequence_weights.items()]
        merges: list[tuple[int, int]] = []
        while BASE_VOCAB_SIZE + len(merges) < vocab_size:
            counts: Counter[tuple[int, int]] = Counter()
            for sequence, weight in sequences:
                for pair in zip(sequence, sequence[1:]):
                    counts[pair] += weight
            if not counts:
                break
            best_count = max(counts.values())
            if best_count < min_frequency:
                break
            # Lexicographic tie-breaking makes training reproducible.
            best_pair = min(pair for pair, count in counts.items() if count == best_count)
            new_id = BASE_VOCAB_SIZE + len(merges)
            merges.append(best_pair)
            updated = []
            for sequence, weight in sequences:
                result: list[int] = []
                index = 0
                while index < len(sequence):
                    if index + 1 < len(sequence) and (sequence[index], sequence[index + 1]) == best_pair:
                        result.append(new_id)
                        index += 2
                    else:
                        result.append(sequence[index])
                        index += 1
                updated.append((result, weight))
            sequences = updated
        return cls(merges)

    def encode(self, text: str, add_eos: bool = True) -> list[int]:
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        tokens = [byte + BYTE_OFFSET for byte in text.encode("utf-8")]
        for merge_index, pair in enumerate(self.merges):
            new_id = BASE_VOCAB_SIZE + merge_index
            result: list[int] = []
            index = 0
            while index < len(tokens):
                if index + 1 < len(tokens) and (tokens[index], tokens[index + 1]) == pair:
                    result.append(new_id)
                    index += 2
                else:
                    result.append(tokens[index])
                    index += 1
            tokens = result
        if add_eos:
            tokens.append(EOS_ID)
        return tokens

    def decode(self, tokens: list[int]) -> str:
        raw = bytearray()

        def append_token(token: int) -> None:
            if token == EOS_ID:
                return
            if BYTE_OFFSET <= token < BASE_VOCAB_SIZE:
                raw.append(token - BYTE_OFFSET)
            elif token in self._id_to_pair:
                left, right = self._id_to_pair[token]
                append_token(left)
                append_token(right)
            else:
                raise ValueError(f"token id outside tokenizer vocabulary: {token}")

        for token in tokens:
            if token == EOS_ID:
                break
            append_token(token)
        return raw.decode("utf-8", errors="strict")

    def to_dict(self) -> dict:
        return {
            "type": "byte-bpe",
            "version": 1,
            "vocab_size": self.vocab_size,
            "eos_id": EOS_ID,
            "byte_offset": BYTE_OFFSET,
            "merges": [list(pair) for pair in self.merges],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ByteBPETokenizer":
        if data.get("type") != "byte-bpe" or data.get("version") != 1:
            raise ValueError("unsupported tokenizer format")
        if data.get("eos_id") != EOS_ID or data.get("byte_offset") != BYTE_OFFSET:
            raise ValueError("incompatible byte fallback metadata")
        merges = data.get("merges")
        if not isinstance(merges, list):
            raise ValueError("tokenizer merges must be a list")
        tokenizer = cls([tuple(pair) for pair in merges])
        if data.get("vocab_size") != tokenizer.vocab_size:
            raise ValueError("tokenizer vocabulary size does not match merges")
        return tokenizer

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "ByteBPETokenizer":
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))



def load_tokenizer(data: dict):
    """Load a checkpoint tokenizer while preserving byte-level legacy compatibility."""
    tokenizer_type = data.get("type", "utf8-byte")
    if tokenizer_type == "utf8-byte":
        return None
    if tokenizer_type == "byte-bpe":
        return ByteBPETokenizer.from_dict(data)
    if tokenizer_type == "fast-byte-bpe":
        from training.fast_tokenizer import FastByteBPETokenizer
        return FastByteBPETokenizer.from_dict(data)
    raise ValueError(f"unsupported checkpoint tokenizer type: {tokenizer_type}")
