"""Deterministic UTF-8 byte encoding for the first HARUNEXA baseline."""
from __future__ import annotations

import json
from pathlib import Path

EOS_ID = 0
BYTE_OFFSET = 1
VOCAB_SIZE = 257


def encode_text(text: str) -> list[int]:
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    return [byte + BYTE_OFFSET for byte in text.encode("utf-8")] + [EOS_ID]


def decode_tokens(tokens: list[int]) -> str:
    raw = bytearray()
    for token in tokens:
        if token == EOS_ID:
            break
        if not BYTE_OFFSET <= token < VOCAB_SIZE:
            raise ValueError(f"token id outside byte vocabulary: {token}")
        raw.append(token - BYTE_OFFSET)
    return raw.decode("utf-8", errors="replace")


def load_texts(path: Path) -> list[str]:
    texts: list[str] = []
    with path.open("r", encoding="utf-8") as stream:
        for line_number, raw in enumerate(stream, start=1):
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON on line {line_number}") from exc
            if not isinstance(row, dict) or not isinstance(row.get("text"), str) or not row["text"].strip():
                raise ValueError(f"missing text on line {line_number}")
            texts.append(row["text"].strip())
    if not texts:
        raise ValueError(f"no training text found in {path}")
    return texts


def load_token_stream(path: Path, tokenizer=None) -> list[int]:
    texts = load_texts(path)
    if tokenizer is not None:
        return [token for text in texts for token in tokenizer.encode(text)]
    tokens: list[int] = []
    for text in texts:
        tokens.extend(encode_text(text))
    return tokens
