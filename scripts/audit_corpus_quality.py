#!/usr/bin/env python3
"""Audit prepared corpus quality metadata without copying text into the report.

This is a deterministic screening tool, not a language-quality certification,
PII guarantee, rights review, or authorization to train.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
URL_RE = re.compile(r"https?://\S+|\bwww\.\S+", re.IGNORECASE)
PHONE_RE = re.compile(r"(?<!\w)(?:\+?55\s*)?(?:\(?\d{2}\)?\s*)?9?\d{4}[-. ]?\d{4}(?!\w)")
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
MIN_CHARS = 1000


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalized_digest(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    normalized = " ".join(normalized.split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def inspect_text(text: str) -> tuple[list[str], dict]:
    flags = []
    chars = len(text)
    alpha_ratio = (sum(ch.isalpha() for ch in text) / chars) if chars else 0.0
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    repeated_line_ratio = (
        (len(lines) - len(set(lines))) / len(lines) if lines else 0.0
    )
    pii = {
        "email_pattern": bool(EMAIL_RE.search(text)),
        "url_pattern": bool(URL_RE.search(text)),
        "phone_pattern": bool(PHONE_RE.search(text)),
    }
    if chars < MIN_CHARS:
        flags.append("text_too_short")
    if alpha_ratio < 0.50:
        flags.append("low_alphabetic_character_ratio")
    if "\ufffd" in text:
        flags.append("unicode_replacement_character")
    if CONTROL_RE.search(text):
        flags.append("control_characters")
    if repeated_line_ratio > 0.40 and len(lines) >= 5:
        flags.append("many_repeated_lines")
    if any(pii.values()):
        flags.append("possible_personal_or_link_pattern")
    metrics = {
        "characters": chars,
        "words_whitespace_split": len(text.split()),
        "alphabetic_ratio": round(alpha_ratio, 4),
        "nonempty_lines": len(lines),
        "repeated_line_ratio": round(repeated_line_ratio, 4),
        "possible_email_pattern": pii["email_pattern"],
        "possible_url_pattern": pii["url_pattern"],
        "possible_phone_pattern": pii["phone_pattern"],
    }
    return flags, metrics


def audit_split(path: Path, expected_split: str) -> dict:
    lengths = []
    alpha_ratios = []
    flagged = []
    records = []
    document_splits = defaultdict(set)
    content_splits = defaultdict(set)
    parse_errors = 0
    declared_split_mismatches = 0
    language_mismatches = 0
    with path.open("r", encoding="utf-8") as stream:
        for line_number, raw in enumerate(stream, start=1):
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError:
                parse_errors += 1
                flagged.append({"record_index": line_number, "flags": ["invalid_json"]})
                continue
            if not isinstance(row, dict) or not isinstance(row.get("text"), str):
                flagged.append({"record_index": line_number, "flags": ["missing_text_field"]})
                continue
            text = row["text"]
            flags, metrics = inspect_text(text)
            doc_id = str(row.get("document_id", "")).strip()
            if not doc_id:
                flags.append("missing_document_id")
            else:
                document_splits[doc_id].add(expected_split)
            declared_split = str(row.get("split", "")).strip()
            if declared_split != expected_split:
                flags.append("declared_split_mismatch")
                declared_split_mismatches += 1
            if str(row.get("language", "")).strip() != "pt-BR":
                flags.append("language_metadata_not_pt-BR")
                language_mismatches += 1
            content_digest = normalized_digest(text)
            content_splits[content_digest].add(expected_split)
            lengths.append(metrics["characters"])
            alpha_ratios.append(metrics["alphabetic_ratio"])
            records.append({
                "record_index": line_number,
                "document_id": doc_id or None,
                "content_digest": content_digest,
                "flags": flags,
                "metrics": metrics,
            })
            if flags:
                flagged.append({
                    "record_index": line_number,
                    "document_id": doc_id or None,
                    "flags": flags,
                })
    return {
        "split": expected_split,
        "path": path.name,
        "sha256": sha256_file(path),
        "records": records,
        "flagged_records": flagged,
        "parse_errors": parse_errors,
        "declared_split_mismatches": declared_split_mismatches,
        "language_metadata_mismatches": language_mismatches,
        "text_length": {
            "min": min(lengths) if lengths else 0,
            "median": statistics.median(lengths) if lengths else 0,
            "max": max(lengths) if lengths else 0,
            "mean": round(statistics.mean(lengths), 2) if lengths else 0,
        },
        "mean_alphabetic_ratio": round(statistics.mean(alpha_ratios), 4) if alpha_ratios else 0,
        "document_ids": sorted(document_splits),
        "content_digests": sorted(content_splits),
    }


def audit_corpus(paths: dict[str, Path]) -> dict:
    reports = {split: audit_split(path, split) for split, path in paths.items()}
    doc_to_splits = defaultdict(set)
    digest_to_splits = defaultdict(set)
    for split, report in reports.items():
        for doc_id in report["document_ids"]:
            doc_to_splits[doc_id].add(split)
        for digest in report["content_digests"]:
            digest_to_splits[digest].add(split)
    leaked_docs = sorted(doc for doc, splits in doc_to_splits.items() if len(splits) > 1)
    duplicate_content = sum(1 for splits in digest_to_splits.values() if len(splits) > 1)
    # Remove per-row digests and full record lists from the summary output.
    summary = {}
    total_records = 0
    flagged_records = 0
    for split, report in reports.items():
        total_records += len(report["records"])
        flagged_records += len(report["flagged_records"])
        summary[split] = {
            key: value for key, value in report.items()
            if key not in {"records", "document_ids", "content_digests"}
        }
    return {
        "audit": "harunexa-corpus-quality-v1",
        "total_records": total_records,
        "flagged_record_count": flagged_records,
        "cross_split_document_leakage_count": len(leaked_docs),
        "cross_split_exact_duplicate_content_count": duplicate_content,
        "cross_split_document_leakage_ids": leaked_docs,
        "splits": summary,
        "decision": "manual_review_required",
        "limitations": [
            "No text content is copied to this report.",
            "Heuristic flags are not proof that a record is bad or safe.",
            "Email, URL and phone patterns are not comprehensive PII detection.",
            "Statistics do not certify natural, correct, factual or representative pt-BR.",
            "This report does not review licenses, grant rights, or authorize training.",
            "Cross-split duplicate detection covers normalized exact duplicates, not near-duplicates.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", required=True, type=Path)
    parser.add_argument("--validation", required=True, type=Path)
    parser.add_argument("--test", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    paths = {
        "train": args.train,
        "validation": args.validation,
        "test": args.test,
    }
    missing = [f"{name}={path}" for name, path in paths.items() if not path.is_file()]
    if missing:
        parser.error("missing split file(s): " + ", ".join(missing))
    report = audit_corpus(paths)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "total_records": report["total_records"],
        "flagged_record_count": report["flagged_record_count"],
        "cross_split_document_leakage_count": report["cross_split_document_leakage_count"],
        "cross_split_exact_duplicate_content_count": report["cross_split_exact_duplicate_content_count"],
        "decision": report["decision"],
        "report": str(args.output),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
