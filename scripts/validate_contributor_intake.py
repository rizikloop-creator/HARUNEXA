"""Validate independent-contributor intake records without authorizing training.

This validator is an intake gate only. It preserves every row, emits a review
report, and never creates an allowlist or sets training/embedding/RAG permission.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

FIELDS = (
    "record_id",
    "contributor_id",
    "contribution_title",
    "contribution_type",
    "source_url",
    "submitted_at",
    "content_sha256",
    "originality_declaration",
    "third_party_material",
    "permission_training",
    "permission_commercial",
    "permission_checkpoint_distribution",
    "permission_embeddings",
    "permission_rag",
    "license",
    "license_evidence_url",
    "attribution_requirements",
    "consent_evidence_ref",
    "consent_evidence_sha256",
    "review_decision",
    "reviewer_id",
    "reviewed_at",
    "review_notes",
)
YES_NO = {"yes", "no"}
DECISIONS = {"pending", "approve", "reject"}
SHA256 = re.compile(r"^[a-f0-9]{64}$")


def https_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme == "https" and bool(parsed.netloc) and not any(c.isspace() for c in value)


def valid_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
        return True
    except (TypeError, ValueError):
        return False


def validate_row(row: dict[str, str], line: int) -> list[str]:
    errors: list[str] = []
    for field in FIELDS:
        if field not in row or not isinstance(row.get(field), str):
            errors.append(f"line {line}: missing field {field}")
    if errors:
        return errors

    for field in ("record_id", "contributor_id", "contribution_title", "contribution_type",
                  "submitted_at", "license", "license_evidence_url", "attribution_requirements",
                  "consent_evidence_ref", "review_decision"):
        if not row[field].strip():
            errors.append(f"line {line}: {field} is required")

    if row["source_url"].strip() and not https_url(row["source_url"].strip()):
        errors.append(f"line {line}: source_url must be HTTPS when supplied")
    if not SHA256.fullmatch(row["content_sha256"].strip()):
        errors.append(f"line {line}: content_sha256 must be a lowercase SHA-256")
    if not SHA256.fullmatch(row["consent_evidence_sha256"].strip()):
        errors.append(f"line {line}: consent_evidence_sha256 must be a lowercase SHA-256")
    if not https_url(row["license_evidence_url"].strip()):
        errors.append(f"line {line}: license_evidence_url must be HTTPS")
    if not valid_date(row["submitted_at"].strip()):
        errors.append(f"line {line}: submitted_at must be YYYY-MM-DD")

    for field in ("originality_declaration", "third_party_material", "permission_training",
                  "permission_commercial", "permission_checkpoint_distribution",
                  "permission_embeddings", "permission_rag"):
        if row[field].strip().lower() not in YES_NO:
            errors.append(f"line {line}: {field} must be yes or no")

    if row["originality_declaration"].strip().lower() != "yes":
        errors.append(f"line {line}: contributor originality declaration is not affirmative")
    if row["third_party_material"].strip().lower() != "no":
        errors.append(f"line {line}: third-party material must be excluded or separately rights-reviewed")
    for field in ("permission_training", "permission_commercial",
                  "permission_checkpoint_distribution", "permission_embeddings", "permission_rag"):
        if row[field].strip().lower() != "yes":
            errors.append(f"line {line}: explicit {field} is required for a complete intake")

    if len(row["attribution_requirements"].strip()) < 10:
        errors.append(f"line {line}: attribution_requirements must be documented")
    if not row["consent_evidence_ref"].strip():
        errors.append(f"line {line}: private consent evidence reference is required")

    decision = row["review_decision"].strip().lower()
    if decision not in DECISIONS:
        errors.append(f"line {line}: review_decision must be pending, approve, or reject")
    if decision == "approve":
        if not row["reviewer_id"].strip():
            errors.append(f"line {line}: reviewer_id is required for approval")
        if not valid_date(row["reviewed_at"].strip()):
            errors.append(f"line {line}: reviewed_at must be YYYY-MM-DD for approval")
        if len(row["review_notes"].strip()) < 30:
            errors.append(f"line {line}: review_notes must document the independent review")
    elif row["reviewed_at"].strip() and not valid_date(row["reviewed_at"].strip()):
        errors.append(f"line {line}: reviewed_at must be YYYY-MM-DD when supplied")

    return errors


def audit_registry(path: Path) -> dict:
    rows: list[dict[str, str]] = []
    errors: list[str] = []
    seen: set[str] = set()
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\\t")
        if reader.fieldnames != list(FIELDS):
            raise ValueError("intake header must exactly match: " + "\\t".join(FIELDS))
        for line, row in enumerate(reader, start=2):
            row_errors = validate_row(row, line)
            if None in row and row[None]:
                row_errors.append(f"line {line}: unexpected extra TSV field(s)")
            record_id = row.get("record_id", "").strip()
            if record_id in seen:
                row_errors.append(f"line {line}: duplicate record_id {record_id}")
            seen.add(record_id)
            rows.append({
                "record_id": record_id,
                "contributor_id": row.get("contributor_id", "").strip(),
                "review_decision": row.get("review_decision", "").strip().lower(),
                "intake_status": "BLOCKED" if row_errors else (
                    "READY_FOR_SEPARATE_RIGHTS_REVIEW"
                    if row.get("review_decision", "").strip().lower() == "approve"
                    else "PENDING_HUMAN_REVIEW"
                ),
                "training_allowed": False,
                "embedding_allowed": False,
                "rag_allowed": False,
                "errors": row_errors,
            })
            errors.extend(row_errors)

    return {
        "audit": "harunexa-independent-contributor-intake-v1",
        "status": "BLOCKED" if errors else "INTAKE_RECORDED_NOT_TRAINING_AUTHORIZED",
        "records_received": len(rows),
        "records_preserved": len(rows),
        "records": rows,
        "errors": errors,
        "policy": (
            "This is an intake and evidence-integrity check only. Even an approved "
            "intake must pass the separate document-level rights registry, privacy "
            "and quality review, source-family/diversity audit, split isolation, and "
            "training authorization. No allowlist is generated."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--intake", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    if not args.intake.is_file():
        parser.error(f"intake file does not exist: {args.intake}")
    try:
        report = audit_registry(args.intake)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"],
        "records_received": report["records_received"],
        "records_preserved": report["records_preserved"],
        "training_authorized": 0,
        "report": str(args.report),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
