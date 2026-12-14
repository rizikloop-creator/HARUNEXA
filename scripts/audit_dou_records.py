#!/usr/bin/env python3
"""Audit an exported ptbr-dou JSONL without copying article bodies to the report.

This is a privacy/provenance triage only. It never authorizes training or RAG.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

EMAIL_RE = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
PHONE_RE = re.compile(
    r"(?<!\d)(?:\+55[\s.-]*)?(?:\(?\d{2}\)?[\s.-]*)9?\d{4}[\s.-]?\d{4}(?!\d)"
)
CPF_RE = re.compile(r"(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)")
SENSITIVE_CONTEXT_RE = re.compile(
    r"(?i)\b(?:CPF|RG|passaporte|data de nascimento|prontu[aá]rio|diagn[oó]stico|"
    r"conta banc[aá]ria|chave PIX|endereço residencial)\b"
)
REQUIRED = (
    "id_materia", "article_id", "pub_name", "pub_date", "art_type",
    "pdf_url", "identifica", "text",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def official_inlabs_url(value: str) -> bool:
    parsed = urlparse(value.strip())
    host = (parsed.hostname or "").lower()
    allowed_host = host == "pesquisa.in.gov.br" or host == "in.gov.br" or host.endswith(".in.gov.br")
    allowed_scheme = parsed.scheme == "https" or (parsed.scheme == "http" and host == "pesquisa.in.gov.br")
    return allowed_scheme and allowed_host and bool(parsed.path) and not parsed.username and not parsed.password and parsed.port in (None, 80, 443)


def text_flags(value: str) -> list[str]:
    flags = []
    if EMAIL_RE.search(value):
        flags.append("email")
    if PHONE_RE.search(value):
        flags.append("phone")
    if CPF_RE.search(value):
        flags.append("formatted_cpf")
    if SENSITIVE_CONTEXT_RE.search(value):
        flags.append("sensitive_identifier_or_context")
    if "\ufffd" in value:
        flags.append("replacement_character")
    if value and not any(char.isalpha() for char in value):
        flags.append("no_alphabetic_characters")
    return flags


def audit_records(path: Path) -> dict:
    rows = []
    seen_materia: set[str] = set()
    duplicate_materia = set()
    counts = Counter()
    flag_counts = Counter()
    pub_counts = Counter()
    type_counts = Counter()
    category_counts = Counter()
    hosts = Counter()
    total_chars = 0
    input_errors = 0

    with path.open("r", encoding="utf-8") as stream:
        for line_number, raw in enumerate(stream, start=1):
            if not raw.strip():
                continue
            try:
                record = json.loads(raw)
            except json.JSONDecodeError:
                input_errors += 1
                rows.append({
                    "record_index": line_number,
                    "review_status": "hold_invalid_json",
                    "flags": ["invalid_json"],
                    "training_allowed": False,
                    "embedding_allowed": False,
                })
                counts["hold_invalid_json"] += 1
                flag_counts["invalid_json"] += 1
                continue

            if not isinstance(record, dict):
                record = {}
            missing = [
                field for field in REQUIRED
                if not isinstance(record.get(field), str) or not record[field].strip()
            ]
            article_id = str(record.get("article_id", "")).strip()
            materia_id = str(record.get("id_materia", "")).strip()
            pub_name = str(record.get("pub_name", "")).strip().upper()
            art_type = str(record.get("art_type", "")).strip()
            art_category = str(record.get("art_category", "")).strip()
            pdf_url = str(record.get("pdf_url", "")).strip()
            body = record.get("text") if isinstance(record.get("text"), str) else ""
            flags = text_flags(body) if body else []
            issues = []

            if missing:
                issues.append("missing_or_empty:" + ",".join(missing))
            if pub_name not in {"DO1", "DO1E"}:
                issues.append("outside_DO1_DO1E")
            if not official_inlabs_url(pdf_url):
                issues.append("pdf_url_not_verified_inlabs_domain")
            if materia_id and materia_id in seen_materia:
                duplicate_materia.add(materia_id)
                issues.append("duplicate_id_materia")
            elif materia_id:
                seen_materia.add(materia_id)

            reported_chars = record.get("n_chars")
            actual_chars = len(body)
            char_delta = None
            if isinstance(reported_chars, int):
                char_delta = reported_chars - actual_chars
                tolerance = max(100, int(actual_chars * 0.05))
                if abs(char_delta) > tolerance:
                    issues.append("n_chars_mismatch")

            if flags:
                issues.append("privacy_or_content_review_required")

            status = "candidate_for_human_review" if not issues else "hold_review_required"
            row = {
                "record_index": line_number,
                "id_materia": materia_id or None,
                "article_id": article_id or None,
                "pub_name": pub_name or None,
                "pub_date": str(record.get("pub_date", "")) or None,
                "art_type": art_type or None,
                "art_category": art_category or None,
                "pdf_url": pdf_url or None,
                "title": (str(record.get("titulo", "")).strip() or str(record.get("identifica", "")).strip() or None),
                "review_status": status,
                "issues": issues,
                "flags": sorted(set(flags)),
                "n_chars_reported": reported_chars if isinstance(reported_chars, int) else None,
                "n_chars_actual": actual_chars,
                "n_chars_delta": char_delta,
                "training_allowed": False,
                "embedding_allowed": False,
            }
            rows.append(row)
            counts[status] += 1
            flag_counts.update(row["flags"])
            if pub_name:
                pub_counts[pub_name] += 1
            if art_type:
                type_counts[art_type] += 1
            if art_category:
                category_counts[art_category] += 1
            host = (urlparse(pdf_url).hostname or "").lower()
            if host:
                hosts[host] += 1
            total_chars += actual_chars

    return {
        "source_file": path.name,
        "source_sha256": sha256_file(path),
        "records_audited": len(rows),
        "input_errors": input_errors,
        "total_text_characters": total_chars,
        "review_status_counts": dict(sorted(counts.items())),
        "privacy_and_quality_flag_counts": dict(sorted(flag_counts.items())),
        "publication_counts": dict(sorted(pub_counts.items())),
        "article_type_counts": dict(sorted(type_counts.items())),
        "article_category_counts": dict(sorted(category_counts.items())),
        "pdf_hosts": dict(sorted(hosts.items())),
        "duplicate_id_materia_count": len(duplicate_materia),
        "policy": (
            "Triage only. Article text was scanned in memory but never copied to this report. "
            "Every record remains training_allowed=false and embedding_allowed=false; "
            "a human must verify official-act status, source PDF, privacy, quality, and rights."
        ),
        "records": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="JSONL export of ptbr-dou")
    parser.add_argument("--output", required=True, type=Path, help="JSON audit report")
    args = parser.parse_args()
    if not args.input.is_file():
        parser.error(f"input file does not exist: {args.input}")
    report = audit_records(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "records_audited": report["records_audited"],
        "review_status_counts": report["review_status_counts"],
        "privacy_and_quality_flag_counts": report["privacy_and_quality_flag_counts"],
        "duplicate_id_materia_count": report["duplicate_id_materia_count"],
        "training_authorized": 0,
        "report": str(args.output),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
