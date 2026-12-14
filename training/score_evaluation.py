#!/usr/bin/env python3
"""Aggregate human scores for a HARUNEXA capability evaluation report."""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

DIMENSIONS = ("correctness", "instruction_following", "clarity", "calibration")


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def score_report(report: dict, review: dict) -> dict:
    results = report.get("results")
    scores = review.get("scores")
    if not isinstance(results, list) or not results:
        raise ValueError("evaluation report has no results")
    if not isinstance(scores, list):
        raise ValueError("review must contain a scores array")

    expected = {row["id"]: row for row in results}
    supplied = {}
    for row in scores:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str):
            raise ValueError("each score row must contain a string id")
        task_id = row["id"]
        if task_id not in expected:
            raise ValueError(f"unknown task id: {task_id}")
        if task_id in supplied:
            raise ValueError(f"duplicate score for task: {task_id}")
        for dimension in DIMENSIONS:
            value = row.get(dimension)
            if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 4:
                raise ValueError(f"{task_id}.{dimension} must be an integer from 0 to 4")
        supplied[task_id] = row

    missing = sorted(set(expected) - set(supplied))
    if missing:
        raise ValueError(f"missing scores for tasks: {', '.join(missing)}")

    groups = defaultdict(list)
    dimension_values = defaultdict(list)
    task_scores = []
    for task_id, task in expected.items():
        score = supplied[task_id]
        dimensions = {key: score[key] for key in DIMENSIONS}
        average = sum(dimensions.values()) / len(DIMENSIONS)
        item = {
            "id": task_id,
            "category": task.get("category", "uncategorized"),
            "difficulty": task.get("difficulty") or "unspecified",
            "dimension_scores": dimensions,
            "mean_score_0_to_4": round(average, 3),
            "notes": score.get("notes", ""),
        }
        task_scores.append(item)
        groups[("category", item["category"])].append(average)
        groups[("difficulty", item["difficulty"])].append(average)
        for dimension, value in dimensions.items():
            dimension_values[dimension].append(value)

    def summarize(values: list[float]) -> dict:
        mean = sum(values) / len(values)
        return {"tasks": len(values), "mean_0_to_4": round(mean, 3),
                "percentage_of_max": round(mean / 4 * 100, 1)}

    return {
        "benchmark": report.get("benchmark"),
        "checkpoint_sha256": report.get("checkpoint_sha256"),
        "tasks_sha256": report.get("tasks_sha256"),
        "scored_task_count": len(task_scores),
        "rubric": {"scale": "0–4 per dimension", "dimensions": list(DIMENSIONS)},
        "overall": summarize([row["mean_score_0_to_4"] for row in task_scores]),
        "by_category": {
            key: summarize(values) for (kind, key), values in sorted(groups.items()) if kind == "category"
        },
        "by_difficulty": {
            key: summarize(values) for (kind, key), values in sorted(groups.items()) if kind == "difficulty"
        },
        "by_dimension": {
            key: summarize(values) for key, values in dimension_values.items()
        },
        "task_scores": task_scores,
        "interpretation": (
            "Human-review scores, not an automated truth metric. Compare checkpoints only "
            "with the same frozen tasks, rubric, decoding settings, and review procedure."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--review", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = score_report(load_json(args.report), load_json(args.review))
    except (OSError, json.JSONDecodeError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "task_scores"},
                     ensure_ascii=False, indent=2))
    print(f"Scored report written to {args.output}")


if __name__ == "__main__":
    main()
