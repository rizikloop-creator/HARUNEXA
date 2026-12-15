#!/usr/bin/env python3
"""Stage the Mozilla Common Voice 26.0 Brazilian Portuguese text subset for review.

This tool reads a locally obtained Mozilla Data Collective archive. It does not
download, extract or copy audio, does not re-host the source dataset, and does
not create an authorization manifest. Staged records remain pending human review
and are deliberately rejected by the current training-authorization gate.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import tarfile
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Iterable

DATASET_ID = "cmruxo9ew00d3md07veethj6k"
DATASET_NAME = "Common Voice Scripted Speech 26.0 - Brazilian Portuguese"
SOURCE_URL = f"https://mozilladatacollective.com/datasets/{DATASET_ID}"
LICENSE_URL = "https://common-voice.github.io/common-voice-docs/en/datasets/data-rights/"
LICENSE = "CC0-1.0"
REFERENCE_COUNTS = {"train": 3762, "dev": 862, "test": 427}
SPLIT_NAMES = {"train": "train", "dev": "validation", "test": "test"}
REQUIRED_COLUMNS = {"sentence_id", "sentence", "up_votes", "down_votes"}
EMAIL_RE = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)\S+")
CPF_RE = re.compile(r"(?<!\d)\d{3}[. ]?\d{3}[. ]?\d{3}[- ]?\d{2}(?!\d)")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?55\s*)?(?:\(?\d{2}\)?\s*)?9?\d{4}[- ]?\d{4}(?!\d)")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_sentence(value: str) -> str:
    value = unicodedata.normalize("NFC", value)
    return " ".join(value.split()).strip()


def classify_sentence(value: str) -> str | None:
    """Return a rejection reason, or None if the line passes conservative checks."""
    if len(value) < 10:
        return "too_short"
    if len(value) > 500:
        return "too_long"
    if any(pattern.search(value) for pattern in (EMAIL_RE, URL_RE, CPF_RE, PHONE_RE)):
        return "possible_personal_data"
    if any(ord(ch) < 32 and ch not in "\t\n\r" for ch in value):
        return "control_character"
    return None


def find_split_members(archive: tarfile.TarFile) -> dict[str, tarfile.TarInfo]:
    found: dict[str, tarfile.TarInfo] = {}
    for member in archive.getmembers():
        if not member.isfile():
            continue
        name = Path(member.name).name.lower()
        if name in {"train.tsv", "dev.tsv", "test.tsv"}:
            split = name.removesuffix(".tsv")
            if split in found:
                raise ValueError(f"archive contains more than one {name}")
            found[split] = member
    missing = sorted({"train", "dev", "test"} - set(found))
    if missing:
        raise ValueError(f"archive is missing TSV splits: {', '.join(missing)}")
    return found


def read_split_rows(stream, split: str) -> list[dict[str, str]]:
    reader = csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8", newline=""), delimiter="\t")
    if not reader.fieldnames or not REQUIRED_COLUMNS.issubset(set(reader.fieldnames)):
        raise ValueError(f"{split}.tsv does not contain the required Common Voice columns")
    rows = []
    for line_number, row in enumerate(reader, start=2):
        try:
            up_votes = int(row.get("up_votes", ""))
            down_votes = int(row.get("down_votes", ""))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{split}.tsv line {line_number} has invalid vote counts") from exc
        if up_votes <= 0 or down_votes != 0:
            raise ValueError(
                f"{split}.tsv line {line_number} violates the published validated-clip filter"
            )
        sentence_id = (row.get("sentence_id") or "").strip()
        text = normalize_sentence(row.get("sentence") or "")
        if not sentence_id or not text:
            raise ValueError(f"{split}.tsv line {line_number} has an empty sentence_id or sentence")
        rows.append({"sentence_id": sentence_id, "text": text})
    return rows


def stage_records(
    records_by_split: dict[str, list[dict[str, str]]],
    output_dir: Path,
    *,
    archive_sha256: str,
    enforce_reference_counts: bool = True,
) -> dict:
    if set(records_by_split) != {"train", "dev", "test"}:
        raise ValueError("exactly train, dev and test source splits are required")
    for split, rows in records_by_split.items():
        if enforce_reference_counts and len(rows) != REFERENCE_COUNTS[split]:
            raise ValueError(
                f"{split} record count mismatch: expected {REFERENCE_COUNTS[split]}, got {len(rows)}"
            )

    # Preserve the held-out test partition first, then dev, then train. Exact
    # normalized duplicates cannot leak from a training partition into held-out data.
    seen_text: dict[str, str] = {}
    seen_ids: set[str] = set()
    kept: dict[str, list[dict]] = {"train": [], "validation": [], "test": []}
    rejected = Counter()
    duplicate_cross_split = 0

    for source_split in ("test", "dev", "train"):
        output_split = SPLIT_NAMES[source_split]
        for row in records_by_split[source_split]:
            sentence_id = row["sentence_id"]
            text = normalize_sentence(row["text"])
            if sentence_id in seen_ids:
                rejected["duplicate_sentence_id"] += 1
                continue
            seen_ids.add(sentence_id)
            reason = classify_sentence(text)
            if reason:
                rejected[reason] += 1
                continue
            digest = hashlib.sha256(text.casefold().encode("utf-8")).hexdigest()
            if digest in seen_text:
                rejected["duplicate_normalized_text"] += 1
                if seen_text[digest] != output_split:
                    duplicate_cross_split += 1
                continue
            seen_text[digest] = output_split
            kept[output_split].append({
                "document_id": f"commonvoice26-ptbr:{sentence_id}",
                "text": text,
                "language": "pt-BR",
                "split": output_split,
                "source": SOURCE_URL,
                "license": LICENSE,
                "license_evidence_url": LICENSE_URL,
                "dataset_id": DATASET_ID,
                "source_dataset": DATASET_NAME,
                "authorization_status": "PENDING_DOCUMENT_REVIEW",
            })

    output_dir.mkdir(parents=True, exist_ok=True)
    file_counts = {}
    review_rows = []
    for split, rows in kept.items():
        path = output_dir / f"candidate_{split}.jsonl"
        with path.open("w", encoding="utf-8", newline="\n") as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
                review_rows.append({
                    "document_id": row["document_id"],
                    "text_sha256": hashlib.sha256(row["text"].encode("utf-8")).hexdigest(),
                    "split": split,
                })
        file_counts[path.name] = len(rows)

    review_path = output_dir / "document_review_template.tsv"
    with review_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=[
                "document_id", "text_sha256", "split", "reviewer", "reviewed_at",
                "content_quality_decision", "privacy_review", "training_permission",
                "commercial_use_permission", "checkpoint_distribution_permission",
                "attribution_obligations", "notes",
            ],
            delimiter="\t",
        )
        writer.writeheader()
        for row in review_rows:
            writer.writerow({**row, "reviewer": "", "reviewed_at": ""})

    summary = {
        "dataset_name": DATASET_NAME,
        "dataset_id": DATASET_ID,
        "source_url": SOURCE_URL,
        "license_declared_by_mozilla_data_collective": LICENSE,
        "license_evidence_url": LICENSE_URL,
        "source_archive_sha256": archive_sha256,
        "reference_raw_split_counts": REFERENCE_COUNTS,
        "candidate_output_counts": file_counts,
        "rejected_counts": dict(sorted(rejected.items())),
        "cross_split_exact_duplicates_removed": duplicate_cross_split,
        "records_total_candidate": sum(file_counts.values()),
        "authorization_status": "PENDING_DOCUMENT_REVIEW",
        "rights_decision": "PENDING_DOCUMENT_REVIEW",
        "training_authorized": False,
        "checkpoint_distribution_authorized": False,
        "not_a_legal_approval": True,
        "privacy_controls": [
            "Only sentence_id and sentence text are retained.",
            "client_id, audio paths, age, gender, accents and locale-segment metadata are discarded.",
            "Basic email, URL, CPF and phone-pattern screening is heuristic and is not a guarantee of anonymization.",
            "Do not attempt to identify speakers.",
            "Do not upload, publish, mirror or redistribute the source dataset or staged sentence files.",
        ],
        "limitations": [
            "This is a small ASR-oriented transcription corpus, not a general conversational corpus.",
            "All candidate text requires human content-quality review before use.",
            "This script does not create a training authorization manifest.",
            "The current training gate must reject these pending candidates until a human completes the per-record review and authorization manifest.",
        ],
    }
    (output_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def stage_archive(
    archive_path: Path,
    output_dir: Path,
    expected_sha256: str,
    *,
    enforce_reference_counts: bool = True,
) -> dict:
    if not re.fullmatch(r"[0-9a-fA-F]{64}", expected_sha256 or ""):
        raise ValueError("--expected-sha256 must be a 64-character SHA-256 hex digest")
    actual_sha256 = sha256_file(archive_path)
    if actual_sha256.lower() != expected_sha256.lower():
        raise ValueError(f"archive SHA-256 mismatch: expected {expected_sha256}, got {actual_sha256}")

    with tarfile.open(archive_path, mode="r:gz") as archive:
        members = find_split_members(archive)
        records: dict[str, list[dict[str, str]]] = {}
        for split, member in members.items():
            fileobj = archive.extractfile(member)
            if fileobj is None:
                raise ValueError(f"could not read {member.name}")
            records[split] = read_split_rows(fileobj, split)
    return stage_records(
        records, output_dir, archive_sha256=actual_sha256,
        enforce_reference_counts=enforce_reference_counts,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path, help="Locally downloaded MDC .tar.gz archive")
    parser.add_argument("--expected-sha256", required=True, help="SHA-256 of the exact archive obtained through MDC")
    parser.add_argument("--output-dir", required=True, type=Path, help="Local output directory; keep it out of GitHub")
    args = parser.parse_args()
    if not args.archive.is_file():
        parser.error(f"archive does not exist: {args.archive}")
    try:
        summary = stage_archive(args.archive, args.output_dir, args.expected_sha256)
    except (OSError, tarfile.TarError, UnicodeDecodeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
