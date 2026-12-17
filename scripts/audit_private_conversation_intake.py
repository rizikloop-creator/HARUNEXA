#!/usr/bin/env python3
"""Audit a private HARUNEXA conversation-intake JSONL without exposing its text.

The corpus itself must remain outside the public repository. This command emits
aggregate metrics, SHA-256 values and fail-closed gate decisions only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any

from training.prepare_sft_splits import build_leakage_components
from training.sft_source_audit import audit_source_templates

REQUIRED_FIELDS = {
    "id", "group_id", "language", "category", "task", "source_id",
    "source_type", "author", "created_at", "provenance", "families",
    "license", "rights_status", "rights_evidence_url", "training_permission",
    "commercial_use_permission", "checkpoint_distribution_permission",
    "attribution_obligations", "review_status", "reviewer", "reviewed_at",
    "messages", "content_sha256",
}
FAMILY_DIMENSIONS = ("origin", "authorship", "task", "structure")


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def canonical_messages(messages: list[dict[str, str]]) -> str:
    return json.dumps(
        messages, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )


def validate_record(row: Any, line_number: int = 1) -> dict[str, Any]:
    """Validate intake metadata while allowing an explicitly pending review."""
    prefix = f"line {line_number}: "
    if not isinstance(row, dict):
        raise ValueError(prefix + "record must be a JSON object")
    missing = sorted(REQUIRED_FIELDS - row.keys())
    if missing:
        raise ValueError(prefix + "missing fields: " + ", ".join(missing))

    for field in (
        "id", "group_id", "source_id", "source_type", "author",
        "provenance", "category", "task", "license", "rights_status",
        "rights_evidence_url", "training_permission", "commercial_use_permission",
        "checkpoint_distribution_permission", "attribution_obligations",
        "review_status", "reviewer",
    ):
        if not _nonempty(row.get(field)):
            raise ValueError(prefix + f"{field} must be non-empty text")

    if row["language"] != "pt-BR":
        raise ValueError(prefix + "language must be pt-BR")
    try:
        date.fromisoformat(row["created_at"])
    except (TypeError, ValueError) as exc:
        raise ValueError(prefix + "created_at must be an ISO date") from exc

    families = row["families"]
    if not isinstance(families, dict):
        raise ValueError(prefix + "families must be an object")
    for dimension in FAMILY_DIMENSIONS:
        if not _nonempty(families.get(dimension)):
            raise ValueError(prefix + f"families.{dimension} must be non-empty")

    if row["rights_status"] == "user_authorized_synthetic":
        if row["license"] != "INTERNAL-PRIVATE-TRAINING":
            raise ValueError(prefix + "synthetic private data must use INTERNAL-PRIVATE-TRAINING")
        if not row["rights_evidence_url"].startswith("user-authorization:"):
            raise ValueError(prefix + "synthetic data requires user-authorization evidence")
        if row["commercial_use_permission"] != "no":
            raise ValueError(prefix + "commercial use must remain disabled")
        if row["checkpoint_distribution_permission"] != "no":
            raise ValueError(prefix + "checkpoint distribution must remain disabled")
    else:
        raise ValueError(prefix + "this intake auditor accepts only user-authorized synthetic records")

    if row["review_status"] not in {"pending_human_review", "approved"}:
        raise ValueError(prefix + "unsupported review_status")
    if row["training_permission"] not in {"pending_human_review", "yes"}:
        raise ValueError(prefix + "unsupported training_permission")
    if row["review_status"] == "approved":
        if row["training_permission"] != "yes":
            raise ValueError(prefix + "approved records must have explicit training_permission=yes")
        try:
            date.fromisoformat(row["reviewed_at"])
        except (TypeError, ValueError) as exc:
            raise ValueError(prefix + "approved records require an ISO reviewed_at date") from exc
        if row["reviewer"].startswith("pending"):
            raise ValueError(prefix + "approved records require an identified reviewer")
    else:
        if row["training_permission"] == "yes":
            raise ValueError(prefix + "pending human review cannot authorize training")
        if row["reviewed_at"] is not None:
            raise ValueError(prefix + "pending records must not claim a review date")

    messages = row["messages"]
    if not isinstance(messages, list) or len(messages) < 2:
        raise ValueError(prefix + "messages must contain at least one exchange")
    expected = "user"
    cleaned: list[dict[str, str]] = []
    for index, message in enumerate(messages):
        if not isinstance(message, dict):
            raise ValueError(prefix + f"messages[{index}] must be an object")
        role, content = message.get("role"), message.get("content")
        if role != expected:
            raise ValueError(prefix + f"messages[{index}] violates user/assistant alternation")
        if not _nonempty(content):
            raise ValueError(prefix + f"messages[{index}].content must be non-empty")
        cleaned.append({"role": role, "content": content})
        expected = "assistant" if expected == "user" else "user"
    if cleaned[-1]["role"] != "assistant":
        raise ValueError(prefix + "the final message must be an assistant response")

    expected_hash = hashlib.sha256(canonical_messages(cleaned).encode("utf-8")).hexdigest()
    if row["content_sha256"] != expected_hash:
        raise ValueError(prefix + "content_sha256 does not match the conversation")
    return row


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise FileNotFoundError(path)
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    with path.open("r", encoding="utf-8") as stream:
        for line_number, raw in enumerate(stream, 1):
            if not raw.strip():
                raise ValueError(f"line {line_number}: blank JSONL lines are not allowed")
            try:
                row = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {line_number}: invalid JSON") from exc
            validate_record(row, line_number)
            if row["id"] in seen:
                raise ValueError(f"line {line_number}: duplicate id {row['id']}")
            seen.add(row["id"])
            records.append(row)
    if not records:
        raise ValueError("candidate corpus is empty")
    return records


def audit_private_corpus(input_path: Path) -> dict[str, Any]:
    records = read_jsonl(input_path)
    source_audit = audit_source_templates(records)
    components, component_report = build_leakage_components(records)

    category_counts: dict[str, int] = {}
    for row in records:
        category_counts[row["category"]] = category_counts.get(row["category"], 0) + 1

    pending_review = sum(row["review_status"] != "approved" for row in records)
    pending_training_permission = sum(row["training_permission"] != "yes" for row in records)
    digest = hashlib.sha256(input_path.read_bytes()).hexdigest()

    if len(components) < 3:
        split_status = "BLOCKED_TOO_FEW_INDEPENDENT_COMPONENTS"
    else:
        split_status = "NOT_RUN_REQUIRES_FULL_THREE_SPLIT_GATE"

    # This intake auditor never grants SFT authorization. It does not create
    # the three splits, run independent conversational evaluation, or approve
    # a candidate for promotion. A separate explicit authorization is required.
    sft_authorized = False
    split_gate_ready = (
        source_audit["status"] == "PASS"
        and pending_review == 0
        and pending_training_permission == 0
        and len(components) >= 3
    )
    return {
        "audit": "harunexa-private-conversation-intake-v1",
        "input_file": input_path.name,
        "sha256": digest,
        "records": len(records),
        "category_counts": dict(sorted(category_counts.items())),
        "metadata_status": "PASS",
        "source_diversity_status": source_audit["status"],
        "source_diversity": source_audit,
        "family_component_count": len(components),
        "largest_family_component": max(map(len, components)),
        "family_component_report": component_report,
        "split_status": split_status,
        "pending_human_review_records": pending_review,
        "pending_training_permission_records": pending_training_permission,
        "split_gate_ready": bool(split_gate_ready),
        "sft_authorized": False,
        "decision": (
            "READY FOR SEPARATE SPLIT VALIDATION ONLY; SFT IS NOT AUTHORIZED"
            if split_gate_ready
            else "BLOCKED: keep the corpus in incoming; do not create splits or start SFT"
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="private JSONL path")
    parser.add_argument("--output", type=Path, help="optional aggregate JSON report path")
    args = parser.parse_args()
    report = audit_private_corpus(args.input)
    encoded = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded, encoding="utf-8")
    print(encoded, end="")
    # A blocked dataset is a valid audit result, not a process failure.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
