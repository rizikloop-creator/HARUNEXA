#!/usr/bin/env python3
"""Smoke-test a local Qwen3 OpenAI-compatible endpoint before benchmarking."""
from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path

_module_path = Path(__file__).resolve().with_name("compare_local_models.py")
_spec = importlib.util.spec_from_file_location("harunexa_compare_local_models", _module_path)
if _spec is None or _spec.loader is None:
    raise RuntimeError(f"could not load comparison helpers from {_module_path}")
_compare = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_compare)
build_messages = _compare.build_messages
build_qwen_payload = _compare.build_qwen_payload
generate_qwen = _compare.generate_qwen


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qwen-url", default="http://127.0.0.1:8081")
    parser.add_argument("--qwen-model", default="Qwen/Qwen3-0.6B-GGUF:Q8_0")
    parser.add_argument("--timeout", type=float, default=300.0)
    args = parser.parse_args()
    messages = build_messages("Quanto é 2 + 2? Responda com o resultado e uma conta curta.")
    payload = build_qwen_payload(
        messages,
        model=args.qwen_model,
        max_tokens=64,
        temperature=0.2,
        top_k=40,
        top_p=0.95,
        repeat_penalty=1.08,
    )
    response = generate_qwen(args.qwen_url, payload, timeout=args.timeout)
    print(f"Qwen3 probe passed: non-empty final content ({len(response)} characters).")


if __name__ == "__main__":
    main()
