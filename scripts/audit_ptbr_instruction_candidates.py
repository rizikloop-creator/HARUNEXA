"""Audit original pt-BR instruction candidates and their recorded authorization scope.

Checks structure, authorization boundaries, duplicates, basic text hygiene and URLs.
It does NOT replace human quality review, source verification or legal review.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse


REQUIRED = {
    "id", "group_id", "language", "category", "messages", "source_id",
    "evidence_urls", "license", "rights_status", "rights_evidence_url",
    "training_permission", "commercial_use_permission",
    "checkpoint_distribution_permission", "attribution_obligations",
    "review_status", "reviewer", "reviewed_at", "authoring_status",
    "ai_quality_precheck",
}
EMAIL = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
CPF = re.compile(r"(?<!\d)\d{3}[. ]?\d{3}[. ]?\d{3}[- ]?\d{2}(?!\d)")
PHONE = re.compile(r"(?<!\d)(?:\+?55[ .-]?)?(?:\(?\d{2}\)?[ .-]?)?9?\d{4}[ .-]?\d{4}(?!\d)")


def valid_https(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme == "https" and bool(parsed.netloc) and not any(ch.isspace() for ch in value)


def validate_record(row: object, line: int) -> list[str]:
    errors: list[str] = []
    if not isinstance(row, dict):
        return [f"line {line}: record must be a JSON object"]
    missing = sorted(REQUIRED - row.keys())
    if missing:
        return [f"line {line}: missing fields: {', '.join(missing)}"]

    for field in ("id", "group_id", "category", "source_id", "license", "rights_status",
                  "rights_evidence_url", "training_permission", "commercial_use_permission",
                  "checkpoint_distribution_permission", "attribution_obligations",
                  "review_status", "authoring_status", "ai_quality_precheck"):
        if not isinstance(row.get(field), str) or not row[field].strip():
            errors.append(f"line {line}: {field} must be non-empty text")

    if row.get("language") != "pt-BR":
        errors.append(f"line {line}: language must be pt-BR")
    private_authorized = (
        row.get("license") == "INTERNAL-PRIVATE-TRAINING"
        and row.get("rights_status") == "user_authorized_synthetic"
        and row.get("rights_evidence_url") in {
            "user-authorization:chat-2026-12-15",
            "user-authorization:chat-2026-12-15-instructions-v3",
        }
        and row.get("training_permission") == "yes"
        and row.get("commercial_use_permission") == "no"
        and row.get("checkpoint_distribution_permission") == "no"
    )
    pending_unapproved = (
        row.get("license") == "PENDING_REVIEW"
        and row.get("rights_status") == "pending"
        and row.get("training_permission") == "pending"
    )
    if not (private_authorized or pending_unapproved):
        errors.append(f"line {line}: rights fields do not match a supported pending or private-only authorization state")
    review_status = row.get("review_status")
    if review_status not in ("pending", "approved"):
        errors.append(f"line {line}: review_status must be pending or approved")
    if review_status == "approved":
        if row.get("reviewer") != "project_owner_confirmed" or row.get("reviewed_at") != "2026-12-15":
            errors.append(f"line {line}: approved record requires the recorded project-owner sign-off and date")
        if row.get("authoring_status") != "assistant_authored_candidate_human_review_approved":
            errors.append(f"line {line}: approved record has inconsistent authoring_status")
        if row.get("ai_quality_precheck") != "assisted_pre_review_and_human_review_approved":
            errors.append(f"line {line}: approved record has inconsistent quality-precheck status")
    else:
        if row.get("reviewer") not in ("", None) or row.get("reviewed_at") not in ("", None):
            errors.append(f"line {line}: pending record cannot contain reviewer/reviewed_at")
        if row.get("authoring_status") != "assistant_authored_candidate_not_training_data":
            errors.append(f"line {line}: pending authoring_status must identify this as a candidate")
        if row.get("ai_quality_precheck") != "assisted_pre_review_complete_human_signoff_pending":
            errors.append(f"line {line}: pending record has unexpected quality-precheck status")
    if row.get("commercial_use_permission") != "no":
        errors.append(f"line {line}: commercial use must remain blocked")
    if row.get("checkpoint_distribution_permission") != "no":
        errors.append(f"line {line}: checkpoint distribution must remain blocked")

    messages = row.get("messages")
    if not isinstance(messages, list) or len(messages) < 2 or len(messages) % 2:
        errors.append(f"line {line}: messages must contain complete user/assistant pairs")
    else:
        for index, message in enumerate(messages):
            expected = "user" if index % 2 == 0 else "assistant"
            if not isinstance(message, dict) or message.get("role") != expected:
                errors.append(f"line {line}: message {index + 1} must have role {expected}")
                continue
            content = message.get("content")
            if not isinstance(content, str) or not content.strip():
                errors.append(f"line {line}: message {index + 1} has empty content")
                continue
            if "\ufffd" in content:
                errors.append(f"line {line}: message {index + 1} contains Unicode replacement character")
            if EMAIL.search(content) or CPF.search(content) or PHONE.search(content):
                errors.append(f"line {line}: message {index + 1} matches a basic PII pattern")

    evidence = row.get("evidence_urls")
    if not isinstance(evidence, list):
        errors.append(f"line {line}: evidence_urls must be a list")
    else:
        for url in evidence:
            if not isinstance(url, str) or not valid_https(url):
                errors.append(f"line {line}: evidence URL must be valid HTTPS")
                break
    return errors


def audit(path: Path) -> dict:
    records = []
    errors = []
    ids, groups, canonical = set(), set(), set()
    categories = Counter()
    with path.open("r", encoding="utf-8") as stream:
        for line_no, raw in enumerate(stream, start=1):
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError as exc:
                errors.append(f"line {line_no}: invalid JSON ({exc.msg})")
                continue
            errors.extend(validate_record(row, line_no))
            if isinstance(row, dict):
                if row.get("id") in ids:
                    errors.append(f"line {line_no}: duplicate id {row.get('id')}")
                ids.add(row.get("id"))
                if row.get("group_id") in groups:
                    errors.append(f"line {line_no}: duplicate group_id {row.get('group_id')}")
                groups.add(row.get("group_id"))
                signature = json.dumps(row.get("messages"), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                if signature in canonical:
                    errors.append(f"line {line_no}: duplicate conversation content")
                canonical.add(signature)
                if isinstance(row.get("category"), str):
                    categories[row["category"]] += 1
                records.append(row)

    return {
        "audit": "harunexa-ptbr-instruction-candidates-preaudit-v1",
        "file": str(path),
        "records": len(records),
        "unique_ids": len(ids),
        "unique_groups": len(groups),
        "categories": dict(sorted(categories.items())),
        "records_with_evidence_urls": sum(bool(row.get("evidence_urls")) for row in records),
        "private_use_authorized": sum(
            row.get("rights_status") == "user_authorized_synthetic"
            and row.get("license") == "INTERNAL-PRIVATE-TRAINING"
            and row.get("training_permission") == "yes"
            and row.get("commercial_use_permission") == "no"
            and row.get("checkpoint_distribution_permission") == "no"
            for row in records
        ),
        "human_quality_review_approved": sum(row.get("review_status") == "approved" for row in records),
        "training_ready": sum(row.get("training_permission") == "yes" and row.get("review_status") == "approved" for row in records),
        "status": (
            "PRIVATE_USE_AUTHORIZED_HUMAN_QUALITY_REVIEW_APPROVED"
            if not errors and records and all(row.get("rights_status") == "user_authorized_synthetic" and row.get("review_status") == "approved" for row in records)
            else ("PRIVATE_USE_AUTHORIZED_HUMAN_QUALITY_REVIEW_PENDING"
            if not errors and all(row.get("rights_status") == "user_authorized_synthetic" for row in records)
            else ("STRUCTURAL_PREAUDIT_PASSED_USER_AUTHORIZATION_PENDING" if not errors else "FAILED"))
        ),
        "errors": errors,
        "limitations": [
            "This script checks structure and simple patterns only.",
            "It does not verify factual correctness, naturalness, safety or copyright status.",
            "Recorded private-only user authorization is distinct from quality approval.",
            "Approved records require explicit reviewer/date fields; pending records remain ineligible.",
            "Commercial use and checkpoint distribution must remain disabled for this batch.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        report = audit(args.input)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    if report["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
