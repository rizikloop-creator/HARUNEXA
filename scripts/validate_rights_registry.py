"""Validate document-level rights reviews and export only approved rows to the importer."""
from __future__ import annotations

import argparse
import csv
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

FIELDS = (
    "filename",
    "work_title",
    "author",
    "translator",
    "publication_year",
    "source_url",
    "work_rights_status",
    "translation_rights_status",
    "license",
    "license_evidence_url",
    "training_permission",
    "commercial_use_permission",
    "checkpoint_distribution_permission",
    "attribution_obligations",
    "decision",
    "reviewed_at",
    "reviewer",
    "rights_note",
)
ALLOWED_LICENSES = {"CC0-1.0", "Public-Domain"}
RIGHTS_STATUSES = {"verified_public_domain", "verified_license"}
TRANSLATION_STATUSES = RIGHTS_STATUSES | {"not_applicable"}


def valid_https_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme == "https" and bool(parsed.netloc) and not any(ch.isspace() for ch in value)


def validate_row(row: dict[str, str], line_number: int) -> list[str]:
    errors = []
    for field in FIELDS:
        if field not in row or not isinstance(row.get(field), str):
            errors.append(f"line {line_number}: missing or incomplete field {field}")
    if errors:
        return errors

    for field in ("filename", "work_title", "author", "publication_year", "reviewer"):
        if not row[field].strip():
            errors.append(f"line {line_number}: {field} is required")
    if row["publication_year"].strip() and not row["publication_year"].strip().isdigit():
        errors.append(f"line {line_number}: publication_year must contain digits only")
    if not valid_https_url(row["source_url"].strip()):
        errors.append(f"line {line_number}: source_url must be HTTPS")
    if not valid_https_url(row["license_evidence_url"].strip()):
        errors.append(f"line {line_number}: license_evidence_url must be HTTPS")
    if row["work_rights_status"] not in RIGHTS_STATUSES:
        errors.append(f"line {line_number}: work rights are not verified")
    if row["translation_rights_status"] not in TRANSLATION_STATUSES:
        errors.append(f"line {line_number}: translation rights are not verified")
    if not row["translator"].strip() and row["translation_rights_status"] != "not_applicable":
        errors.append(f"line {line_number}: missing translator requires translation_rights_status=not_applicable")
    if row["translator"].strip() and row["translation_rights_status"] == "not_applicable":
        errors.append(f"line {line_number}: translated work requires a separate translation rights review")
    if row["license"] not in ALLOWED_LICENSES:
        errors.append(f"line {line_number}: license is not on the importer's permitted list")
    if row["training_permission"] != "yes":
        errors.append(f"line {line_number}: explicit training permission is required")
    if row["commercial_use_permission"] != "yes":
        errors.append(f"line {line_number}: explicit commercial-use permission is required")
    if row["checkpoint_distribution_permission"] != "yes":
        errors.append(f"line {line_number}: explicit checkpoint-distribution permission is required")
    if len(row["attribution_obligations"].strip()) < 10:
        errors.append(f"line {line_number}: attribution_obligations must document the applicable attribution duties or why none apply")
    if row["decision"] != "approve":
        errors.append(f"line {line_number}: decision is not approve")
    try:
        date.fromisoformat(row["reviewed_at"])
    except (TypeError, ValueError):
        errors.append(f"line {line_number}: reviewed_at must be YYYY-MM-DD")
    if len(row["rights_note"].strip()) < 40:
        errors.append(f"line {line_number}: rights_note must contain at least 40 characters")
    return errors


def validate_registry(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    approved = []
    errors = []
    seen = set()
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if reader.fieldnames != list(FIELDS):
            raise ValueError("registry header must exactly match: " + "\t".join(FIELDS))
        for line_number, row in enumerate(reader, start=2):
            row_errors = validate_row(row, line_number)
            if None in row and row[None]:
                row_errors.append(f"line {line_number}: unexpected extra TSV field(s)")
            filename_value = row.get("filename")
            filename = filename_value.strip() if isinstance(filename_value, str) else ""
            if filename in seen:
                row_errors.append(f"line {line_number}: duplicate filename {filename}")
                approved = [item for item in approved if item["filename"] != filename]
            seen.add(filename)
            if row_errors:
                errors.extend(row_errors)
            else:
                approved.append(row)
    return approved, errors


def export_allowlist(rows: list[dict[str, str]], destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(FIELDS)
        for row in rows:
            writer.writerow([row[field] for field in FIELDS])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", required=True, type=Path)
    parser.add_argument("--export-allowlist", required=True, type=Path)
    args = parser.parse_args()
    try:
        approved, errors = validate_registry(args.registry)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if errors:
        parser.error("registry rejected:\n" + "\n".join(errors))
    if not approved:
        parser.error("registry contains no individually approved documents")
    export_allowlist(approved, args.export_allowlist)
    print(f"Validated {len(approved)} document review(s); allowlist exported to {args.export_allowlist}")


if __name__ == "__main__":
    main()
