"""Generate text from a trained HARUNEXA baseline checkpoint.

This is an experimental byte-level model runner, not a production chat server.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import torch

from training.data import BYTE_OFFSET, decode_tokens
from training.tokenizer import load_tokenizer
from training.model import HarunexaGPT, ModelConfig


def load_model(checkpoint_path: Path, device: torch.device):
    
    if not checkpoint_path.is_file():
        raise FileNotFoundError(f"checkpoint not found: {checkpoint_path}")
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=True)
    required = {"model_state_dict", "model_config"}
    if not isinstance(checkpoint, dict) or not required.issubset(checkpoint):
        raise ValueError("checkpoint is missing model_state_dict or model_config")
    config = ModelConfig(**checkpoint["model_config"])
    model = HarunexaGPT(config).to(device)
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()
    tokenizer_meta = checkpoint.get("tokenizer", {"type": "utf8-byte"})
    tokenizer = load_tokenizer(tokenizer_meta)
    return model, tokenizer


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--max-new-tokens", type=int, default=120)
    parser.add_argument("--temperature", type=float, default=0.8)
    parser.add_argument("--top-k", type=int, default=40)
    parser.add_argument("--top-p", type=float, default=0.95)
    parser.add_argument("--min-p", type=float, default=0.0, help="Relative probability threshold (0 disables)")
    parser.add_argument("--repetition-penalty", type=float, default=1.08)
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducible sampling")
    parser.add_argument("--device", default="auto")
    args = parser.parse_args()

    if args.max_new_tokens < 1:
        parser.error("max-new-tokens must be positive")
    if args.temperature <= 0:
        parser.error("temperature must be positive")
    if args.top_k < 1:
        parser.error("top-k must be positive")

    if args.device == "auto":
        device = torch.device(
            "cuda" if torch.cuda.is_available()
            else "mps" if hasattr(torch.backends, "mps") and torch.backends.mps.is_available()
            else "cpu"
        )
    else:
        device = torch.device(args.device)

    try:
        model, tokenizer = load_model(args.checkpoint, device)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
        parser.error(f"could not load HARUNEXA checkpoint: {exc}")

    # Legacy checkpoints keep byte IDs; BPE checkpoints carry their exact merge table.
    prompt_ids = tokenizer.encode(args.prompt, add_eos=False) if tokenizer else [byte + BYTE_OFFSET for byte in args.prompt.encode("utf-8")]
    if not prompt_ids:
        parser.error("prompt cannot be empty")
    tokens = torch.tensor([prompt_ids], dtype=torch.long, device=device)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)
    with torch.inference_mode():
        generated = model.generate(
            tokens,
            max_new_tokens=args.max_new_tokens,
            temperature=args.temperature,
            top_k=args.top_k,
            top_p=args.top_p,
            min_p=args.min_p,
            repetition_penalty=args.repetition_penalty,
        )
    print(tokenizer.decode(generated[0].tolist()) if tokenizer else decode_tokens(generated[0].tolist()))


if __name__ == "__main__":
    main()
