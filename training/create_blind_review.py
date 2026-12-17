#!/usr/bin/env python3
"""Create a reviewer-facing response packet without model/checkpoint identity or answer keys."""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path


def create_blind_review(report_path: Path, output_path: Path, *, seed: int = 20261215) -> dict:
    report = json.loads(report_path.read_text(encoding="utf-8"))
    results = report.get("results")
    if not isinstance(results, list) or not results:
        raise ValueError("generation report has no results")
    rows = []
    seen = set()
    for item in results:
        task_id = item.get("id")
        if not isinstance(task_id, str) or not task_id or task_id in seen:
            raise ValueError("generation report contains a missing or duplicate task id")
        seen.add(task_id)
        prompt = item.get("prompt")
        response = item.get("response")
        criteria = item.get("review_criteria")
        if not all(isinstance(value, str) and value.strip() for value in (prompt, response, criteria)):
            raise ValueError(f"task {task_id} is missing prompt, response, or review criteria")
        rows.append({
            "blind_id": f"amostra-{len(rows) + 1:03d}",
            "category": item.get("category"),
            "difficulty": item.get("difficulty"),
            "prompt": prompt,
            "response": response,
            "review_criteria": criteria,
            "human_score": None,
            "review_notes": None,
        })
    random.Random(seed).shuffle(rows)
    # Reassign neutral IDs after shuffling so original benchmark order is not exposed.
    for index, row in enumerate(rows, start=1):
        row["blind_id"] = f"amostra-{index:03d}"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )
    return {
        "status": "BLIND_REVIEW_PACKET_CREATED",
        "sample_count": len(rows),
        "contains_checkpoint_identity": False,
        "contains_reference_answers": False,
        "seed": seed,
        "reviewer_file": str(output_path),
        "warning": "Keep the mapping and reference answers separate until blind scoring is complete.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--seed", type=int, default=20261215)
    args = parser.parse_args()
    result = create_blind_review(args.report, args.output, seed=args.seed)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
