"""Generate reproducible qualitative samples from a HARUNEXA checkpoint."""
from __future__ import annotations

import argparse
import hashlib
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


def load_heldout_prompts(path: Path, count: int = 3, prefix_chars: int = 240) -> list[dict]:
    """Select deterministic prefixes from distinct held-out works."""
    if count < 1 or prefix_chars < 40:
        raise ValueError("count must be positive and prefix_chars must be >= 40")
    rows = []
    with path.open("r", encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            row = json.loads(line)
            text = row.get("text")
            title = row.get("work_title")
            urls = row.get("source_urls") or ([row["source"]] if row.get("source") else [])
            if isinstance(text, str) and len(text.strip()) >= prefix_chars + 80 and title and urls:
                rows.append({
                    "text": text.strip(), "work_title": title, "source_urls": urls,
                    "document_id": row.get("document_id", ""), "line": line_no,
                })
    if len(rows) < count:
        raise ValueError(f"held-out data has only {len(rows)} eligible documents; {count} required")

    chosen, used = [], set()
    indices = [round(i * (len(rows) - 1) / max(1, count - 1)) for i in range(count)]
    for index in indices:
        row = rows[index]
        if row["work_title"] in used:
            row = next((candidate for candidate in rows if candidate["work_title"] not in used), None)
        if row is None:
            raise ValueError("could not select distinct held-out works")
        used.add(row["work_title"])
        prompt = row["text"][:prefix_chars]
        if len(row["text"]) > prefix_chars and not row["text"][prefix_chars].isspace():
            prompt = prompt.rsplit(" ", 1)[0]
        chosen.append({
            "prompt": prompt,
            "work_title": row["work_title"],
            "source_urls": row["source_urls"],
            "document_id": row["document_id"],
        })
    return chosen


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def text_statistics(value: str) -> dict:
    words = re.findall(r"[^\W_]+(?:['’][^\W_]+)?", value.casefold(), flags=re.UNICODE)
    fourgrams = [tuple(words[i:i + 4]) for i in range(max(0, len(words) - 3))]
    return {
        "characters": len(value),
        "words": len(words),
        "unique_word_ratio": round(len(set(words)) / len(words), 4) if words else 0.0,
        "repeated_fourgram_ratio": round(1.0 - len(set(fourgrams)) / len(fourgrams), 4) if fourgrams else 0.0,
        "valid_utf8": True,
    }


def choose_device(requested: str) -> torch.device:
    if requested != "auto":
        return torch.device(requested)
    if torch.cuda.is_available():
        return torch.device("cuda")
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-new-tokens", type=int, default=350)
    parser.add_argument("--temperature", type=float, default=0.8)
    parser.add_argument("--top-k", type=int, default=50)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--prompt-data", type=Path, help="Held-out JSONL; only document prefixes are used")
    parser.add_argument("--prompt-count", type=int, default=3)
    parser.add_argument("--prompt-prefix-chars", type=int, default=240)
    args = parser.parse_args()
    if args.max_new_tokens < 1 or args.temperature <= 0 or args.top_k < 1:
        parser.error("max-new-tokens, temperature and top-k must be positive")

    device = choose_device(args.device)
    try:
        model, tokenizer = load_model(args.checkpoint, device)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
        parser.error(f"could not load HARUNEXA checkpoint: {exc}")

    if args.prompt_data:
        try:
            prompt_items = load_heldout_prompts(args.prompt_data, args.prompt_count, args.prompt_prefix_chars)
        except (OSError, ValueError, json.JSONDecodeError, KeyError) as exc:
            parser.error(f"could not prepare held-out prompts: {exc}")
    else:
        prompt_items = [
            {"prompt": prompt, "work_title": None, "source_urls": [], "document_id": None}
            for prompt in PROMPTS
        ]

    samples = []
    for index, item in enumerate(prompt_items):
        seed = args.seed + index
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
        prompt = item["prompt"]
        prompt_ids = tokenizer.encode(prompt, add_eos=False) if tokenizer else [
            byte + BYTE_OFFSET for byte in prompt.encode("utf-8")
        ]
        tokens = torch.tensor([prompt_ids], dtype=torch.long, device=device)
        with torch.inference_mode():
            generated = model.generate(tokens, max_new_tokens=args.max_new_tokens,
                                       temperature=args.temperature, top_k=args.top_k)
        result = tokenizer.decode(generated[0].tolist()) if tokenizer else decode_tokens(generated[0].tolist())
        samples.append({
            "seed": seed, "prompt": prompt, "text": result,
            "prompt_source": {
                "work_title": item["work_title"], "source_urls": item["source_urls"],
                "document_id": item["document_id"],
            },
            "statistics": text_statistics(result),
        })

    tokenizer_payload = tokenizer.to_dict() if tokenizer is not None else {"type": "utf8-byte", "version": 1}
    tokenizer_serialized = json.dumps(
        tokenizer_payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    tokenizer_sidecar = args.checkpoint.with_suffix(".tokenizer.json")
    tokenizer_fingerprint = (
        sha256_file(tokenizer_sidecar) if tokenizer_sidecar.is_file()
        else hashlib.sha256(tokenizer_serialized).hexdigest()
    )
    tokenizer_fingerprint_source = (
        "checkpoint-adjacent-sidecar" if tokenizer_sidecar.is_file()
        else "canonical-embedded-tokenizer-metadata"
    )
    model_config = model.config.to_dict() if hasattr(model, "config") else None
    model_architecture = (
        "legacy-layernorm-learned-position-v1"
        if type(model).__name__ == "LegacyHarunexaGPT"
        else "rope-rmsnorm-v2"
    )
    report = {
        "model": "HARUNEXA experimental causal language model",
        "checkpoint": str(args.checkpoint),
        "checkpoint_sha256": sha256_file(args.checkpoint),
        "model_architecture": model_architecture,
        "model_config": model_config,
        "tokenizer_type": tokenizer_payload.get("type", "utf8-byte"),
        "tokenizer_sha256": tokenizer_fingerprint,
        "tokenizer_fingerprint_source": tokenizer_fingerprint_source,
        "device": str(device),
        "prompt_mode": "held-out-work-prefixes" if args.prompt_data else "fixed-literary-prompts",
        "generation_config": {
            "base_seed": args.seed, "max_new_tokens": args.max_new_tokens,
            "temperature": args.temperature, "top_k": args.top_k,
        },
        "evaluation_note": "Descriptive statistics do not replace human review. Held-out prompts use only prefixes from test works; this is literary continuation, not a factuality or chat benchmark.",
        "samples": samples,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
