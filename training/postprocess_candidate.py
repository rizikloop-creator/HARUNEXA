#!/usr/bin/env python3
"""Verify a completed pretraining artifact and publish blind-review materials."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from training.create_blind_review import create_blind_review
from training.language_quality import analyze_portuguese_sanity


CHECKPOINT_NAME = "harunexa-gutenberg-bpe2048.pt"
TOKENIZER_NAME = "harunexa-gutenberg-bpe2048.tokenizer.json"
REPORT_NAME = "harunexa-gutenberg-bpe2048-ptbr-evaluation.json"
SUMMARY_NAME = "harunexa-gutenberg-bpe2048-summary.json"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def unique_file(root: Path, name: str) -> Path:
    matches = list(root.rglob(name))
    if len(matches) != 1:
        raise ValueError(f"expected exactly one {name}, found {len(matches)}")
    return matches[0]


def postprocess(artifact_dir: Path, output_dir: Path, expected_tasks: int = 30) -> dict:
    checkpoint = unique_file(artifact_dir, CHECKPOINT_NAME)
    tokenizer = unique_file(artifact_dir, TOKENIZER_NAME)
    report_path = unique_file(artifact_dir, REPORT_NAME)
    summary_path = unique_file(artifact_dir, SUMMARY_NAME)

    report = json.loads(report_path.read_text(encoding="utf-8"))
    training_summary = json.loads(summary_path.read_text(encoding="utf-8"))
    results = report.get("results")
    if not isinstance(results, list) or len(results) != expected_tasks:
        raise ValueError(f"expected {expected_tasks} benchmark responses, found {len(results) if isinstance(results, list) else 'invalid'}")
    if report.get("task_count") != len(results):
        raise ValueError("task_count does not match the generation results")
    if not isinstance(report.get("checkpoint_step"), int) or report["checkpoint_step"] <= 0:
        raise ValueError("generation report is missing the actual checkpoint step")

    checkpoint_sha = sha256_file(checkpoint)
    tokenizer_sha = sha256_file(tokenizer)
    report_sha = sha256_file(report_path)

    if report.get("checkpoint_sha256") != checkpoint_sha:
        raise ValueError("checkpoint SHA-256 does not match the generation report")
    if training_summary.get("checkpoint_sha256") != checkpoint_sha:
        raise ValueError("checkpoint SHA-256 does not match the candidate summary")
    if training_summary.get("tokenizer_sha256") != tokenizer_sha:
        raise ValueError("tokenizer SHA-256 does not match the candidate summary")
    if training_summary.get("original_checkpoints_modified") is not False:
        raise ValueError("candidate summary does not confirm original checkpoints were preserved")
    if training_summary.get("deployment_enabled") is not False:
        raise ValueError("candidate summary does not confirm deployment is disabled")

    diagnostics = []
    for item in results:
        response = item.get("response")
        if not isinstance(response, str):
            raise ValueError(f"task {item.get('id')} has a non-text response")
        diagnostics.append({
            "task_id": item.get("id"),
            "category": item.get("category"),
            "difficulty": item.get("difficulty"),
            "language_sanity": analyze_portuguese_sanity(response),
        })

    quality_counts = {
        status: sum(row["language_sanity"]["status"] == status for row in diagnostics)
        for status in ("likely_corrupt", "human_review_required", "no_obvious_corruption")
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    diagnostics_path = output_dir / "language-diagnostics.json"
    diagnostics_path.write_text(
        json.dumps({
            "checkpoint_sha256": checkpoint_sha,
            "tokenizer_sha256": tokenizer_sha,
            "generation_report_sha256": report_sha,
            "checkpoint_step": report["checkpoint_step"],
            "task_count": len(diagnostics),
            "status_counts": quality_counts,
            "automatic_quality_approval": False,
            "results": diagnostics,
            "note": "Heuristics identify possible corruption only; no-flag output still requires human review.",
        }, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    blind_path = output_dir / "blind-human-review.jsonl"
    blind_result = create_blind_review(
        report_path, blind_path, seed=20261215
    )

    result = {
        "status": "POSTPROCESSING_COMPLETE_HUMAN_REVIEW_REQUIRED",
        "checkpoint_sha256": checkpoint_sha,
        "tokenizer_sha256": tokenizer_sha,
        "generation_report_sha256": report_sha,
        "checkpoint_step": report["checkpoint_step"],
        "model_config": report.get("model_config"),
        "model_architecture": report.get("model_architecture"),
        "tokenizer_type": report.get("tokenizer_type"),
        "task_count": len(diagnostics),
        "language_sanity_counts": quality_counts,
        "blind_review": blind_result,
        "original_checkpoints_modified": False,
        "deployment_enabled": False,
        "generation_approval": "NOT_APPROVED_PENDING_BLIND_HUMAN_REVIEW",
    }
    (output_dir / "postprocess-summary.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--expected-tasks", type=int, default=30)
    args = parser.parse_args()
    result = postprocess(args.artifact_dir, args.output_dir, args.expected_tasks)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
