"""Measure Portuguese byte-BPE efficiency without training a language model.

Tokenizers are fitted exclusively on the training split. Validation and test
texts are used only for measurement. This is a diagnostic, not a model-quality
benchmark and not a rights approval.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from training.data import load_texts
from training.fast_tokenizer import FastByteBPETokenizer
from training.authorization import validate_training_authorization


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def percentile(values: list[int], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * fraction))))
    return float(ordered[index])


def measure_split(texts: list[str], tokenizer: FastByteBPETokenizer, word_sample_limit: int = 10000) -> dict[str, Any]:
    if not texts or any(not isinstance(text, str) for text in texts):
        raise ValueError("split must contain a non-empty list of strings")
    total_bytes = 0
    total_tokens = 0
    exact_round_trips = 0
    words: list[str] = []

    for text in texts:
        encoded = tokenizer.encode(text, add_eos=False)
        total_bytes += len(text.encode("utf-8"))
        total_tokens += len(encoded)
        if tokenizer.decode(encoded) == text:
            exact_round_trips += 1
        if len(words) < word_sample_limit:
            words.extend(re.findall(r"\S+", text)[: word_sample_limit - len(words)])

    word_token_counts = [len(tokenizer.encode(word, add_eos=False)) for word in words]
    split_words = sum(count > 1 for count in word_token_counts)
    return {
        "documents": len(texts),
        "utf8_bytes": total_bytes,
        "tokens_without_eos": total_tokens,
        "bytes_per_token": round(total_bytes / total_tokens, 6) if total_tokens else None,
        "tokens_per_1000_bytes": round(1000 * total_tokens / total_bytes, 6) if total_bytes else None,
        "exact_round_trip_documents": exact_round_trips,
        "round_trip_exact": exact_round_trips == len(texts),
        "word_fragmentation_sample": {
            "sampled_whitespace_units": len(word_token_counts),
            "units_split_into_multiple_tokens": split_words,
            "fraction_split": round(split_words / len(word_token_counts), 6) if word_token_counts else None,
            "mean_tokens_per_unit": round(sum(word_token_counts) / len(word_token_counts), 6) if word_token_counts else None,
            "p50_tokens_per_unit": percentile(word_token_counts, 0.50),
            "p95_tokens_per_unit": percentile(word_token_counts, 0.95),
            "sample_limit": word_sample_limit,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", required=True, type=Path)
    parser.add_argument("--valid", required=True, type=Path)
    parser.add_argument("--test", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--vocab-sizes", nargs="+", type=int, default=[512, 1024, 2048])
    parser.add_argument("--min-frequency", type=int, default=2)
    parser.add_argument("--word-sample-limit", type=int, default=10000)
    args = parser.parse_args()

    if any(size < 257 for size in args.vocab_sizes) or len(set(args.vocab_sizes)) != len(args.vocab_sizes):
        parser.error("vocab-sizes must be unique integers >= 257")
    if args.min_frequency < 2 or args.word_sample_limit < 1:
        parser.error("min-frequency must be >= 2 and word-sample-limit must be positive")

    try:
        authorization = validate_training_authorization(
            args.manifest, args.train, args.valid, args.test
        )
    except (OSError, ValueError, PermissionError) as exc:
        parser.error(f"Tokenizer fitting blocked by authorization gate: {exc}")

    train_texts = load_texts(args.train)
    valid_texts = load_texts(args.valid)
    test_texts = load_texts(args.test)

    report: dict[str, Any] = {
        "experiment": "Portuguese byte-level BPE tokenizer diagnostics; no language-model training",
        "authorization": authorization,
        "fit_policy": "Each tokenizer is trained only on train.jsonl; validation and test are measurement-only",
        "min_frequency": args.min_frequency,
        "word_sample_limit_per_split": args.word_sample_limit,
        "inputs": {
            "train": {"path": str(args.train), "sha256": sha256_file(args.train), "documents": len(train_texts)},
            "validation": {"path": str(args.valid), "sha256": sha256_file(args.valid), "documents": len(valid_texts)},
            "test": {"path": str(args.test), "sha256": sha256_file(args.test), "documents": len(test_texts)},
        },
        "results": [],
    }

    for requested_size in args.vocab_sizes:
        tokenizer = FastByteBPETokenizer.train(
            train_texts,
            vocab_size=requested_size,
            min_frequency=args.min_frequency,
        )
        tokenizer_payload = tokenizer.to_dict()
        tokenizer_bytes = json.dumps(tokenizer_payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
        result = {
            "requested_vocab_size": requested_size,
            "actual_vocab_size": tokenizer.vocab_size,
            "tokenizer_sha256": hashlib.sha256(tokenizer_bytes).hexdigest(),
            "splits": {
                "train": measure_split(train_texts, tokenizer, args.word_sample_limit),
                "validation": measure_split(valid_texts, tokenizer, args.word_sample_limit),
                "test": measure_split(test_texts, tokenizer, args.word_sample_limit),
            },
        }
        report["results"].append(result)
        print(json.dumps({
            "requested_vocab_size": requested_size,
            "actual_vocab_size": tokenizer.vocab_size,
            "train_bytes_per_token": result["splits"]["train"]["bytes_per_token"],
            "validation_bytes_per_token": result["splits"]["validation"]["bytes_per_token"],
            "test_bytes_per_token": result["splits"]["test"]["bytes_per_token"],
            "test_word_fragmentation": result["splits"]["test"]["word_fragmentation_sample"]["fraction_split"],
        }, ensure_ascii=False), flush=True)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Report written to {args.output}", flush=True)


if __name__ == "__main__":
    main()
