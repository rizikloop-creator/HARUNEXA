"""Generate reproducible, multi-prompt qualitative samples from a HARUNEXA checkpoint."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import torch

from training.data import BYTE_OFFSET, decode_tokens
from training.generate import load_model


PROMPTS = [
    "Aquela manhã começou com uma notícia inesperada. Quando abri a porta,",
    "Ele voltou à cidade depois de muitos anos e descobriu que",
    "A carta estava sobre a mesa, mas ninguém parecia disposto a",
]


def choose_device(requested: str) -> torch.device:
    if requested != "auto":
        return torch.device(requested)
    if torch.cuda.is_available():
        return torch.device("cuda")
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def text_statistics(value: str) -> dict:
    words = re.findall(r"[^\W_]+(?:['’][^\W_]+)?", value.casefold(), flags=re.UNICODE)
    fourgrams = [tuple(words[i:i + 4]) for i in range(max(0, len(words) - 3))]
    repeated_fourgram_ratio = (
        1.0 - len(set(fourgrams)) / len(fourgrams) if fourgrams else 0.0
    )
    return {
        "characters": len(value),
        "words": len(words),
        "unique_word_ratio": round(len(set(words)) / len(words), 4) if words else 0.0,
        "repeated_fourgram_ratio": round(repeated_fourgram_ratio, 4),
        "valid_utf8": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-new-tokens", type=int, default=350)
    parser.add_argument("--temperature", type=float, default=0.8)
    parser.add_argument("--top-k", type=int, default=50)
    parser.add_argument("--device", default="auto")
    args = parser.parse_args()
    if args.max_new_tokens < 1 or args.temperature <= 0 or args.top_k < 1:
        parser.error("max-new-tokens, temperature and top-k must be positive")

    device = choose_device(args.device)
    try:
        model, tokenizer = load_model(args.checkpoint, device)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
        parser.error(f"could not load HARUNEXA checkpoint: {exc}")

    samples = []
    for index, prompt in enumerate(PROMPTS):
        seed = args.seed + index
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
        if tokenizer:
            prompt_ids = tokenizer.encode(prompt, add_eos=False)
        else:
            prompt_ids = [byte + BYTE_OFFSET for byte in prompt.encode("utf-8")]
        tokens = torch.tensor([prompt_ids], dtype=torch.long, device=device)
        with torch.inference_mode():
            generated = model.generate(
                tokens,
                max_new_tokens=args.max_new_tokens,
                temperature=args.temperature,
                top_k=args.top_k,
            )
        result = tokenizer.decode(generated[0].tolist()) if tokenizer else decode_tokens(generated[0].tolist())
        samples.append({
            "seed": seed,
            "prompt": prompt,
            "text": result,
            "statistics": text_statistics(result),
        })

    report = {
        "model": "HARUNEXA experimental causal language model",
        "checkpoint": str(args.checkpoint),
        "device": str(device),
        "generation_config": {
            "base_seed": args.seed,
            "max_new_tokens": args.max_new_tokens,
            "temperature": args.temperature,
            "top_k": args.top_k,
        },
        "evaluation_note": "Statistics are descriptive only. They do not replace human review of Portuguese grammar, coherence, originality, factuality or instruction-following.",
        "samples": samples,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
