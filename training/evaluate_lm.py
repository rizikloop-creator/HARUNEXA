#!/usr/bin/env python3
"""Evaluate authorized language-model text with comparable bits-per-byte metrics."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
from pathlib import Path

import torch
import torch.nn.functional as F

from training.authorization import validate_training_authorization
from training.checkpoint_compat import build_model_for_checkpoint
from training.data import EOS_ID, load_texts, load_token_stream
from training.model import ModelConfig
from training.tokenizer import load_tokenizer


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@torch.inference_mode()
def score_stream(model, token_stream: list[int], *, block_size: int, device: torch.device) -> dict:
    """Score every text token exactly once, with a sliding context and EOS masked."""
    if block_size < 8:
        raise ValueError("block_size must be at least 8")
    if not token_stream:
        raise ValueError("evaluation token stream is empty")
    data = torch.tensor([EOS_ID, *token_stream], dtype=torch.long)
    stride = max(1, block_size // 2)
    total_nll = 0.0
    scored_tokens = 0
    target_start = 1

    while target_start < data.numel():
        target_end = min(data.numel(), target_start + stride)
        target_count = target_end - target_start
        context_length = block_size - target_count + 1
        context_start = max(0, target_start - context_length)

        x = data[context_start : target_end - 1].unsqueeze(0).to(device)
        y = data[context_start + 1 : target_end].to(device)
        if x.shape[1] > block_size:
            raise AssertionError("evaluation window exceeds model context")

        logits, _, _ = model(x)
        losses = F.cross_entropy(logits[0], y, reduction="none")
        target_positions = torch.arange(context_start + 1, target_end, device=device)
        mask = (target_positions >= target_start) & (y != EOS_ID)
        if mask.any():
            total_nll += float(losses[mask].sum().item())
            scored_tokens += int(mask.sum().item())
        target_start = target_end

    return {
        "negative_log_likelihood_nats": total_nll,
        "scored_text_tokens": scored_tokens,
        "bits_per_token": total_nll / scored_tokens / math.log(2) if scored_tokens else None,
        "token_perplexity": math.exp(min(total_nll / scored_tokens, 20)) if scored_tokens else None,
    }


def evaluate(
    checkpoint_path: Path,
    manifest_path: Path,
    train_path: Path,
    valid_path: Path,
    test_path: Path,
    split: str,
    output_path: Path,
    device_name: str = "auto",
) -> dict:
    authorization = validate_training_authorization(
        manifest_path, train_path, valid_path, test_path
    )
    if split not in {"validation", "test"}:
        raise ValueError("split must be validation or test")
    eval_path = valid_path if split == "validation" else test_path

    if device_name == "auto":
        device = torch.device(
            "cuda" if torch.cuda.is_available()
            else "mps" if hasattr(torch.backends, "mps") and torch.backends.mps.is_available()
            else "cpu"
        )
    else:
        device = torch.device(device_name)

    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=True)
    if not isinstance(checkpoint, dict) or not {"model_state_dict", "model_config"}.issubset(checkpoint):
        raise ValueError("checkpoint is missing model_state_dict or model_config")
    config = ModelConfig(**checkpoint["model_config"])
    model, architecture = build_model_for_checkpoint(
        config, checkpoint["model_state_dict"], device=device
    )
    model.eval()

    tokenizer_meta = checkpoint.get("tokenizer", {"type": "utf8-byte"})
    tokenizer = load_tokenizer(tokenizer_meta)
    texts = load_texts(eval_path)
    token_stream = load_token_stream(eval_path, tokenizer)
    expected_tokens = sum(
        len(tokenizer.encode(text, add_eos=False)) if tokenizer is not None
        else len(text.encode("utf-8"))
        for text in texts
    )
    text_bytes = sum(len(text.encode("utf-8")) for text in texts)
    if text_bytes <= 0:
        raise ValueError("evaluation split contains no UTF-8 bytes")

    scores = score_stream(
        model, token_stream, block_size=config.block_size, device=device
    )
    if scores["scored_text_tokens"] != expected_tokens:
        raise AssertionError(
            f"token coverage mismatch: expected {expected_tokens}, scored {scores['scored_text_tokens']}"
        )
    bits_per_byte = (
        scores["negative_log_likelihood_nats"] / math.log(2) / text_bytes
    )
    report = {
        "benchmark": "harunexa-authorized-corpus-language-model-v1",
        "split": split,
        "checkpoint_sha256": sha256_file(checkpoint_path),
        "checkpoint_step": checkpoint.get("step"),
        "manifest_sha256": authorization["manifest_sha256"],
        "model_config": config.to_dict(),
        "model_architecture": architecture,
        "tokenizer_type": tokenizer_meta.get("type", "utf8-byte"),
        "tokenizer_vocab_size": tokenizer_meta.get("vocab_size", 257),
        "document_windows": len(texts),
        "utf8_bytes": text_bytes,
        "scored_text_tokens": scores["scored_text_tokens"],
        "eos_tokens_excluded": len(texts),
        "negative_log_likelihood_nats": scores["negative_log_likelihood_nats"],
        "bits_per_token": scores["bits_per_token"],
        "token_perplexity": scores["token_perplexity"],
        "bits_per_byte": bits_per_byte,
        "evaluation_method": (
            "Every non-EOS text token is scored exactly once; sliding windows retain up to "
            "the configured context. EOS targets are excluded from the byte denominator."
        ),
        "authorization": authorization,
        "device": str(device),
        "torch_version": torch.__version__,
        "python_version": platform.python_version(),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--train", required=True, type=Path)
    parser.add_argument("--valid", required=True, type=Path)
    parser.add_argument("--test", required=True, type=Path)
    parser.add_argument("--split", choices=("validation", "test"), required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--device", default="auto")
    args = parser.parse_args()
    try:
        report = evaluate(
            args.checkpoint, args.manifest, args.train, args.valid, args.test,
            args.split, args.output, args.device,
        )
    except (OSError, RuntimeError, ValueError, PermissionError, TypeError, KeyError) as exc:
        parser.error(f"language-model evaluation failed: {exc}")
    print(json.dumps({
        key: report[key]
        for key in (
            "split", "checkpoint_sha256", "checkpoint_step", "tokenizer_type",
            "tokenizer_vocab_size", "utf8_bytes", "scored_text_tokens",
            "bits_per_token", "token_perplexity", "bits_per_byte",
        )
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
