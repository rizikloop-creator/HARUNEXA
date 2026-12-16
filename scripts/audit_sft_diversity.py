#!/usr/bin/env python3
"""Audit response diversity before private pt-BR SFT.

This is a corpus-collapse detector, not an approval of rights, truthfulness,
safety, factual accuracy, or conversational quality. It reads local JSONL only
and emits aggregate metrics; it never copies source conversations to artifacts.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


NEGATIVE_START = re.compile(
    r"^(?:não|nao|nunca|jamais|não posso|nao posso|não sei|nao sei)\b",
    re.IGNORECASE,
)


def canonical_answer(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("assistant message content must be a string")
    normalized = unicodedata.normalize("NFKC", value)
    return re.sub(r"\s+", " ", normalized).strip().casefold()


def collect_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    all_answers: list[str] = []
    by_category: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        category = row.get("category")
        if not isinstance(category, str) or not category.strip():
            category = "sem_categoria"
        messages = row.get("messages")
        if not isinstance(messages, list):
            raise ValueError(f"{row.get('id', '<unknown>')}: messages must be a list")
        for message in messages:
            if not isinstance(message, dict):
                raise ValueError("each message must be an object")
            if message.get("role") != "assistant":
                continue
            answer = canonical_answer(message.get("content"))
            if not answer:
                raise ValueError(f"{row.get('id', '<unknown>')}: empty assistant response")
            all_answers.append(answer)
            by_category[category].append(answer)

    if not all_answers:
        raise ValueError("no assistant responses found")

    counts = Counter(all_answers)
    total = len(all_answers)
    distinct = len(counts)
    negative = sum(1 for answer in all_answers if NEGATIVE_START.search(answer))
    category_metrics: dict[str, dict[str, Any]] = {}
    for category, answers in sorted(by_category.items()):
        category_counts = Counter(answers)
        category_metrics[category] = {
            "assistant_responses": len(answers),
            "distinct_answers": len(category_counts),
            "unique_ratio": round(len(category_counts) / len(answers), 6),
            "most_common_answer_share": round(category_counts.most_common(1)[0][1] / len(answers), 6),
        }

    return {
        "conversations": len(rows),
        "assistant_responses": total,
        "distinct_assistant_answers": distinct,
        "global_unique_ratio": round(distinct / total, 6),
        "most_common_answer_share": round(counts.most_common(1)[0][1] / total, 6),
        "negative_start_responses": negative,
        "negative_start_share": round(negative / total, 6),
        "categories": category_metrics,
    }


def evaluate_gate(
    metrics: dict[str, Any],
    *,
    min_global_unique_ratio: float = 0.30,
    min_category_unique_ratio: float = 0.15,
    max_single_answer_share: float = 0.10,
    max_negative_start_share: float = 0.25,
    min_category_responses: int = 20,
) -> list[str]:
    failures: list[str] = []
    if metrics["global_unique_ratio"] < min_global_unique_ratio:
        failures.append(
            f"global unique-answer ratio {metrics['global_unique_ratio']:.3f} "
            f"is below {min_global_unique_ratio:.3f}"
        )
    if metrics["most_common_answer_share"] > max_single_answer_share:
        failures.append(
            f"most-common answer share {metrics['most_common_answer_share']:.3f} "
            f"exceeds {max_single_answer_share:.3f}"
        )
    if metrics["negative_start_share"] > max_negative_start_share:
        failures.append(
            f"negative/refusal opening share {metrics['negative_start_share']:.3f} "
            f"exceeds {max_negative_start_share:.3f}"
        )
    for category, values in metrics["categories"].items():
        count = values["assistant_responses"]
        ratio = values["unique_ratio"]
        if count >= min_category_responses and ratio < min_category_unique_ratio:
            failures.append(
                f"category {category!r} unique-answer ratio {ratio:.3f} "
                f"is below {min_category_unique_ratio:.3f} ({count} responses)"
            )
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Local JSONL input; never uploaded by this script.")
    parser.add_argument("--output", type=Path, help="Optional aggregate JSON report path.")
    parser.add_argument("--min-global-unique-ratio", type=float, default=0.30)
    parser.add_argument("--min-category-unique-ratio", type=float, default=0.15)
    parser.add_argument("--max-single-answer-share", type=float, default=0.10)
    parser.add_argument("--max-negative-start-share", type=float, default=0.25)
    parser.add_argument("--min-category-responses", type=int, default=20)
    args = parser.parse_args()

    rows: list[dict[str, Any]] = []
    with args.input.open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON at line {line_number}") from exc

    metrics = collect_metrics(rows)
    failures = evaluate_gate(
        metrics,
        min_global_unique_ratio=args.min_global_unique_ratio,
        min_category_unique_ratio=args.min_category_unique_ratio,
        max_single_answer_share=args.max_single_answer_share,
        max_negative_start_share=args.max_negative_start_share,
        min_category_responses=args.min_category_responses,
    )
    report = {
        "status": "FAIL" if failures else "PASS",
        "metrics": metrics,
        "gate": {
            "min_global_unique_ratio": args.min_global_unique_ratio,
            "min_category_unique_ratio": args.min_category_unique_ratio,
            "max_single_answer_share": args.max_single_answer_share,
            "max_negative_start_share": args.max_negative_start_share,
            "min_category_responses": args.min_category_responses,
        },
        "failures": failures,
        "limitations": [
            "This is a heuristic detector for repeated-answer collapse, not human quality review.",
            "PASS does not approve rights, accuracy, safety, or deployment.",
            "Thresholds are starting guardrails and should be calibrated against reviewed corpora.",
        ],
    }
    output = json.dumps(report, ensure_ascii=False, indent=2)
    print(output)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output + "\n", encoding="utf-8")
    return 1 if failures else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
