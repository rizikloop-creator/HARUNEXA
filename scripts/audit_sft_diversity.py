#!/usr/bin/env python3
"""Audit pt-BR SFT response diversity without modifying or discarding data."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Direct execution sets sys.path[0] to scripts/, not the repository root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from training.train_sft import audit_response_diversity, load_sft_examples, sha256_file


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Already split, approved training JSONL only")
    parser.add_argument("--output", required=True, type=Path, help="Write the complete category-level audit report")
    parser.add_argument("--min-unique-answers-per-category", type=int, default=20)
    parser.add_argument("--max-dominant-answer-share", type=float, default=0.25)
    parser.add_argument("--max-dominant-opening-share", type=float, default=0.25)
    args = parser.parse_args()
    if not args.input.is_file():
        parser.error(f"training split not found: {args.input}")
    rows = load_sft_examples(args.input)
    report = audit_response_diversity(
        rows,
        min_unique_answers_per_category=args.min_unique_answers_per_category,
        max_dominant_answer_share=args.max_dominant_answer_share,
        max_dominant_opening_share=args.max_dominant_opening_share,
    )
    report.update({
        "input_sha256": sha256_file(args.input),
        "training_rows": len(rows),
        "training_started": False,
        "examples_modified": False,
        "examples_discarded": False,
    })
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"],
        "training_allowed": report["training_allowed"],
        "total_assistant_responses": report["total_assistant_responses"],
        "blocked_categories": report["blocked_categories"],
        "report": str(args.output),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
