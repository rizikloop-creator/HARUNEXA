"""Validate real historical HARUNEXA checkpoint artifacts without modifying them."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import torch

# Running a script by path sets sys.path[0] to scripts/, not the repository root.
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from training.checkpoint_compat import LEGACY_ARCHITECTURE, build_model_for_checkpoint
from training.model import ModelConfig
from training.tokenizer import load_tokenizer


ARTIFACTS = {
    "bpe1024": {
        "checkpoint": "outputs/harunexa-machado-duration-15k.pt",
        "tokenizer": "outputs/harunexa-machado-duration-15k.tokenizer.json",
        "sha256": "a7633f4e78db071cf0531d785339ddab3cd7005f2b3f6ad3b4ae7c3dfcd9d356",
        "tokenizer_sha256": "b38549fde87aed1a91070f9c94873435b760a871c0c3ac1854e6be393cef6b69",
        "step": 15000,
        "vocab_size": 1024,
        "block_size": 256,
    },
    "bpe2048": {
        "checkpoint": "outputs/harunexa-machado-bpe2048-context220-15k.pt",
        "tokenizer": "outputs/harunexa-machado-bpe2048-context220-15k.tokenizer.json",
        "sha256": "3aace016a29f7e2a257707a99f6dc49ef18171c0a3924b0b01b196e11f938b35",
        "tokenizer_sha256": "7cda5c5756bc3f6748fb90cdef3bf72e70f7739ad4dfe0edcb1f9a505562f0a1",
        "step": 15000,
        "vocab_size": 2048,
        "block_size": 220,
    },
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_one(root: Path, name: str, device: torch.device) -> dict:
    spec = ARTIFACTS[name]
    checkpoint_path = root / spec["checkpoint"]
    tokenizer_path = root / spec["tokenizer"]
    if not checkpoint_path.is_file() or not tokenizer_path.is_file():
        raise FileNotFoundError(f"{name}: checkpoint/tokenizer artifact is incomplete")
    checkpoint_hash = sha256(checkpoint_path)
    tokenizer_hash = sha256(tokenizer_path)
    if checkpoint_hash != spec["sha256"]:
        raise ValueError(f"{name}: checkpoint SHA-256 mismatch: {checkpoint_hash}")
    if tokenizer_hash != spec["tokenizer_sha256"]:
        raise ValueError(f"{name}: tokenizer SHA-256 mismatch: {tokenizer_hash}")

    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=True)
    if checkpoint.get("step") != spec["step"]:
        raise ValueError(f"{name}: expected step {spec['step']}, got {checkpoint.get('step')}")
    config = ModelConfig(**checkpoint["model_config"])
    if config.vocab_size != spec["vocab_size"] or config.block_size != spec["block_size"]:
        raise ValueError(f"{name}: model config does not match the historical manifest")

    tokenizer_meta = checkpoint.get("tokenizer")
    tokenizer = load_tokenizer(tokenizer_meta)
    if tokenizer is None or tokenizer.vocab_size != config.vocab_size:
        raise ValueError(f"{name}: checkpoint-embedded tokenizer does not match model vocabulary")
    sample = "HARUNEXA: português brasileiro, ação, coração, memória e ciência."
    if tokenizer.decode(tokenizer.encode(sample, add_eos=False)) != sample:
        raise ValueError(f"{name}: embedded tokenizer failed exact UTF-8 round trip")

    # Verify that the external tokenizer sidecar is the same tokenizer
    # payload recorded in the checkpoint, not merely a file with the right name.
    sidecar = json.loads(tokenizer_path.read_text(encoding="utf-8"))
    embedded = json.loads(tokenizer_meta["tokenizer_json"])
    if sidecar != embedded:
        raise ValueError(f"{name}: tokenizer sidecar differs from checkpoint metadata")

    model, architecture = build_model_for_checkpoint(
        config, checkpoint["model_state_dict"], device=device
    )
    if architecture != LEGACY_ARCHITECTURE:
        raise ValueError(f"{name}: expected historical architecture, got {architecture}")
    model.eval()
    token_ids = tokenizer.encode("Olá, HARUNEXA!", add_eos=False)
    tokens = torch.tensor([token_ids], dtype=torch.long, device=device)
    with torch.inference_mode():
        forward_result = model(tokens, tokens)
        if len(forward_result) == 2:
            logits, loss = forward_result
        elif len(forward_result) == 3:
            logits, loss, _ = forward_result
        else:
            raise ValueError(f"{name}: unsupported model forward signature")
        generated = model.generate(
            tokens, max_new_tokens=4, temperature=0.8, top_k=min(32, config.vocab_size),
            top_p=0.95, repetition_penalty=1.05,
        )
    if logits.shape != (1, len(token_ids), config.vocab_size):
        raise ValueError(f"{name}: model forward returned unexpected logits shape")
    if not torch.isfinite(logits).all() or not torch.isfinite(loss):
        raise ValueError(f"{name}: model forward produced non-finite values")
    generated_text = tokenizer.decode(generated[0].tolist())
    return {
        "name": name,
        "checkpoint_sha256": checkpoint_hash,
        "tokenizer_sha256": tokenizer_hash,
        "step": checkpoint["step"],
        "vocab_size": config.vocab_size,
        "context_tokens": config.block_size,
        "architecture": architecture,
        "tokenizer_type": tokenizer_meta.get("type"),
        "tokenizer_roundtrip": "pass",
        "strict_state_dict_load": "pass",
        "forward": "pass",
        "generation_executed": True,
        "generated_text_preview": generated_text[:160],
        "quality_assessment": "not_scored",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bpe1024-root", type=Path, required=True)
    parser.add_argument("--bpe2048-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    device = torch.device(args.device)
    results = [
        validate_one(args.bpe1024_root, "bpe1024", device),
        validate_one(args.bpe2048_root, "bpe2048", device),
    ]
    report = {
        "validation": "real-historical-checkpoint-artifacts-v1",
        "device": str(device),
        "results": results,
        "limitations": [
            "This verifies artifact integrity, tokenizer identity, strict legacy loading, forward and a generation call.",
            "Generated text is not automatically judged for language quality, instruction following or factuality.",
            "The source corpus rights review remains pending; this test does not approve training or distribution.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
