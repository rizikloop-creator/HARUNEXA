"""Reproducible full-stream benchmark for a HARUNEXA checkpoint."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import time
from pathlib import Path

import torch
import torch.nn.functional as F

from training.data import load_texts, load_token_stream
from training.tokenizer import load_tokenizer
from training.model import ModelConfig
from training.checkpoint_compat import build_model_for_checkpoint, forward_with_optional_cache


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@torch.inference_mode()
def benchmark(model, tokens: torch.Tensor, device: torch.device, normalization_bytes: int | None = None) -> dict:
    """Score every next-byte target exactly once using deterministic contiguous windows."""
    if tokens.ndim != 1 or tokens.numel() < 2:
        raise ValueError("benchmark data must contain at least two tokens")
    model_was_training = model.training
    model.eval()
    total_loss = 0.0
    total_targets = 0
    started = time.perf_counter()
    try:
        block_size = model.config.block_size
        for start in range(0, tokens.numel() - 1, block_size):
            chunk = tokens[start : start + block_size + 1]
            if chunk.numel() < 2:
                continue
            x = chunk[:-1].unsqueeze(0).to(device)
            y = chunk[1:].unsqueeze(0).to(device)
            logits, _, _ = forward_with_optional_cache(model, x)
            loss_sum = F.cross_entropy(
                logits.reshape(-1, logits.size(-1)),
                y.reshape(-1),
                reduction="sum",
            )
            total_loss += float(loss_sum.item())
            total_targets += y.numel()
    finally:
        model.train(model_was_training)
    mean_loss = total_loss / total_targets
    elapsed = time.perf_counter() - started
    return {
        "targets_scored": total_targets,
        "mean_token_cross_entropy": mean_loss,
        "token_perplexity": math.exp(min(mean_loss, 20)),
        "bits_per_byte": (total_loss / math.log(2) / normalization_bytes) if normalization_bytes else None,
        "normalization_bytes": normalization_bytes,
        "elapsed_seconds": round(elapsed, 6),
        "targets_per_second": round(total_targets / elapsed, 3) if elapsed else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--data", required=True, type=Path, help="Prepared validation.jsonl or test.jsonl")
    parser.add_argument("--output", type=Path, default=Path("benchmark-report.json"))
    parser.add_argument("--device", default="auto")
    args = parser.parse_args()

    if not args.checkpoint.is_file() or not args.data.is_file():
        parser.error("checkpoint and data files must exist")
    if args.device == "auto":
        device = torch.device(
            "cuda" if torch.cuda.is_available()
            else "mps" if hasattr(torch.backends, "mps") and torch.backends.mps.is_available()
            else "cpu"
        )
    else:
        device = torch.device(args.device)

    try:
        checkpoint = torch.load(args.checkpoint, map_location=device, weights_only=True)
        if not isinstance(checkpoint, dict) or not {"model_state_dict", "model_config"}.issubset(checkpoint):
            raise ValueError("checkpoint is missing model_state_dict or model_config")
        config = ModelConfig(**checkpoint["model_config"])
        model, model_architecture = build_model_for_checkpoint(
            config, checkpoint["model_state_dict"], device=device
        )
        tokenizer_meta = checkpoint.get("tokenizer", {"type": "utf8-byte"})
        tokenizer = load_tokenizer(tokenizer_meta)
        texts = load_texts(args.data)
        tokens = torch.tensor(load_token_stream(args.data, tokenizer), dtype=torch.long)
        normalization_bytes = sum(len(text.encode("utf-8")) for text in texts)
        metrics = benchmark(model, tokens, device, normalization_bytes)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
        parser.error(f"benchmark failed: {exc}")

    report = {
        "benchmark": "harunexa-token-stream-v3",
        "tokenizer_type": checkpoint.get("tokenizer", {}).get("type", "utf8-byte"),
        "checkpoint_sha256": sha256_file(args.checkpoint),
        "data_sha256": sha256_file(args.data),
        "checkpoint_step": checkpoint.get("step"),
        "model_config": config.to_dict(),
        "model_architecture": model_architecture,
        "device": str(device),
        "torch_version": torch.__version__,
        "python_version": platform.python_version(),
        "metrics": metrics,
        "limitations": [
            "Byte-level next-token prediction is not a measure of instruction-following or factual accuracy.",
            "Use a held-out test split that was never used for training or model selection.",
            "This benchmark does not establish production readiness.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
