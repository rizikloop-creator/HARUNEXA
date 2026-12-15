"""Compare BPE vocabulary sizes using identical, leakage-free text splits."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

from training.data import load_texts
from training.tokenizer import BASE_VOCAB_SIZE, ByteBPETokenizer
from training.authorization import validate_training_authorization


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def measure_split(tokenizer: ByteBPETokenizer, texts: list[str]) -> dict:
    started = time.perf_counter()
    byte_count = sum(len(text.encode("utf-8")) for text in texts)
    encoded = [tokenizer.encode(text) for text in texts]
    elapsed = time.perf_counter() - started
    token_count = sum(map(len, encoded))
    return {
        "documents": len(texts),
        "utf8_bytes": byte_count,
        "tokens_including_eos": token_count,
        "tokens_per_document": round(token_count / len(texts), 4) if texts else 0,
        "bytes_per_token": round(byte_count / token_count, 4) if token_count else None,
        "compression_vs_byte_baseline": round((byte_count + len(texts)) / token_count, 4) if token_count else None,
        "encode_seconds": round(elapsed, 6),
        "tokens_per_second": round(token_count / elapsed, 3) if elapsed else None,
    }


def compare_vocab_sizes(
    train_texts: list[str],
    evaluation_splits: dict[str, list[str]],
    vocab_sizes: list[int],
    min_frequency: int = 2,
) -> dict:
    if not train_texts:
        raise ValueError("training split must not be empty")
    if not vocab_sizes or any(size < BASE_VOCAB_SIZE for size in vocab_sizes):
        raise ValueError(f"all vocabulary sizes must be at least {BASE_VOCAB_SIZE}")
    if len(set(vocab_sizes)) != len(vocab_sizes):
        raise ValueError("vocabulary sizes must be unique")
    if min_frequency < 2:
        raise ValueError("min_frequency must be at least 2")

    results = []
    for requested_size in vocab_sizes:
        started = time.perf_counter()
        tokenizer = ByteBPETokenizer.train(
            train_texts, vocab_size=requested_size, min_frequency=min_frequency
        )
        training_seconds = time.perf_counter() - started
        splits = {
            name: measure_split(tokenizer, texts)
            for name, texts in evaluation_splits.items()
        }
        results.append({
            "requested_vocab_size": requested_size,
            "actual_vocab_size": tokenizer.vocab_size,
            "learned_merges": len(tokenizer.merges),
            "tokenizer_training_seconds": round(training_seconds, 6),
            "splits": splits,
        })
    return {
        "benchmark": "harunexa-bpe-vocab-comparison-v1",
        "tokenizer": "byte-bpe",
        "min_frequency": min_frequency,
        "training_documents": len(train_texts),
        "evaluation_splits": list(evaluation_splits),
        "results": results,
        "methodology": [
            "Every tokenizer is trained only on the same training split.",
            "Validation and test texts are used only for measurement, never for merge learning.",
            "All sizes use the same input documents and UTF-8 byte fallback.",
            "Token counts include one EOS token per document.",
            "Compression and throughput are tokenizer diagnostics, not measures of language quality.",
            "Choose model vocabulary size only after training comparable models and evaluating held-out loss and task quality.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", required=True, type=Path)
    parser.add_argument("--valid", required=True, type=Path)
    parser.add_argument("--test", type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--vocab-sizes", nargs="+", type=int, default=[1024, 2048, 4096, 8192])
    parser.add_argument("--min-frequency", type=int, default=2)
    parser.add_argument("--output", type=Path, default=Path("tokenizer-comparison.json"))
    args = parser.parse_args()

    try:
        authorization = validate_training_authorization(
            args.manifest, args.train, args.valid, args.test
        )
    except (OSError, ValueError, PermissionError) as exc:
        parser.error(f"Tokenizer comparison blocked by authorization gate: {exc}")

    paths = {"train": args.train, "validation": args.valid}
    if args.test:
        paths["test"] = args.test
    for name, path in paths.items():
        if not path.is_file():
            parser.error(f"{name} file does not exist: {path}")

    train_texts = load_texts(paths["train"])
    evaluation = {
        name: load_texts(path)
        for name, path in paths.items()
        if name != "train"
    }
    try:
        report = compare_vocab_sizes(
            train_texts, evaluation, args.vocab_sizes, args.min_frequency
        )
    except ValueError as exc:
        parser.error(str(exc))

    report["inputs"] = {
        name: {
            "path": str(path),
            "sha256": sha256_file(path),
            "documents": len(train_texts) if name == "train" else len(evaluation[name]),
        }
        for name, path in paths.items()
    }
    report["authorization"] = authorization
    report["python_version"] = platform.python_version()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
