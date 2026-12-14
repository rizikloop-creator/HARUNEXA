"""Load the pinned 15k checkpoint and run a small native-generation smoke test."""
from __future__ import annotations
import argparse, json, random
from pathlib import Path
import torch
from training.serve import EXPECTED_BPE2048_SHA256, load_engine

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-sha256", default=EXPECTED_BPE2048_SHA256)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--max-new-tokens", type=int, default=24)
    args = parser.parse_args()
    if not 1 <= args.max_new_tokens <= 64:
        parser.error("max-new-tokens must be between 1 and 64")
    torch.set_num_threads(1)
    torch.manual_seed(42)
    random.seed(42)
    engine = load_engine(args.checkpoint, device_name=args.device, expected_sha256=args.expected_sha256)
    health = engine.health()
    if health["checkpoint_step"] != 15000:
        raise SystemExit(f"expected 15000 training steps, got {health['checkpoint_step']}")
    if health["vocab_size"] != 2048 or health["context_tokens"] != 220:
        raise SystemExit(f"unexpected model config: {health}")
    if health["tokenizer_type"] != "fast-byte-bpe":
        raise SystemExit(f"unexpected tokenizer: {health['tokenizer_type']}")
    result = engine.generate(
        [{"role": "user", "content": "Olá, HARUNEXA. Apresente-se em uma frase."}],
        {"max_new_tokens": args.max_new_tokens, "temperature": 0.8, "top_k": 40},
    )
    if not result["response"].strip():
        raise SystemExit("model generated an empty response")
    report = {
        "test": "harunexa-native-checkpoint-smoke-v1",
        "passed": True,
        "engine": health,
        "generation": result,
        "limitations": [
            "This confirms checkpoint loading and token generation, not ChatGPT-level instruction following.",
            "The checkpoint was trained on the Machado literary pilot; rights review remains pending.",
            "This smoke test does not authorize checkpoint redistribution or public deployment.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
