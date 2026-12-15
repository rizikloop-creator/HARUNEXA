"""Validate the existing 100-step current-architecture smoke checkpoint."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import torch

# Running a script by path sets sys.path[0] to scripts/, not the repository root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from training.checkpoint_compat import CURRENT_ARCHITECTURE, build_model_for_checkpoint
from training.model import ModelConfig
from training.serve import load_engine


EXPECTED_SHA256 = "29c5807a2fab4ca8137e259480b240207bc05f4bbb85cb485ad26dfaa9faa59b"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-sha256", default=EXPECTED_SHA256)
    args = parser.parse_args()

    digest = hashlib.sha256(args.checkpoint.read_bytes()).hexdigest()
    if digest != args.expected_sha256:
        raise ValueError(f"smoke checkpoint SHA-256 mismatch: {digest}")
    checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    if checkpoint.get("step") != 120:
        raise ValueError(f"expected 120-step smoke checkpoint, got {checkpoint.get('step')}")
    config = ModelConfig(**checkpoint["model_config"])
    if config.vocab_size != 257 or config.block_size != 64:
        raise ValueError("unexpected synthetic smoke model configuration")

    model, architecture = build_model_for_checkpoint(
        config, checkpoint["model_state_dict"], device=torch.device("cpu")
    )
    if architecture != CURRENT_ARCHITECTURE:
        raise ValueError(f"expected current architecture, got {architecture}")
    tokens = torch.tensor([[73, 102, 109, 110, 33]], dtype=torch.long)
    with torch.inference_mode():
        logits, loss, caches = model(tokens, tokens)
    if logits.shape != (1, 5, config.vocab_size) or not torch.isfinite(logits).all():
        raise ValueError("current architecture forward test failed")
    if not torch.isfinite(loss) or not isinstance(caches, list):
        raise ValueError("current architecture loss or KV-cache result is invalid")

    engine = load_engine(args.checkpoint, device_name="cpu", expected_sha256=digest)
    health = engine.health()
    if health["provider"] != "own-model" or health["model_architecture"] != CURRENT_ARCHITECTURE:
        raise ValueError("native inference engine did not identify the current architecture")

    report = {
        "validation": "current-rope-rmsnorm-synthetic-smoke-v1",
        "checkpoint_sha256": digest,
        "step": checkpoint["step"],
        "model_config": config.to_dict(),
        "model_architecture": architecture,
        "training_data": "15 original synthetic train documents, 5 validation, 3 test; smoke only",
        "strict_state_dict_load": "pass",
        "forward_and_loss": "pass",
        "kv_cache_return": "pass",
        "native_service_load": "pass",
        "health": health,
        "limitations": [
            "120 steps are a software smoke test, not production pretraining.",
            "Synthetic data is not representative of contemporary Brazilian Portuguese.",
            "This report does not establish conversational ability, factuality or reasoning quality.",
            "Do not mix this checkpoint with Machado legacy checkpoints or their BPE tokenizers.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
