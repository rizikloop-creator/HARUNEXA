#!/usr/bin/env python3
"""Audit an exported ptbr-dou JSONL without copying article bodies to the report.

This is a privacy, provenance and text-quality triage only. It never authorizes
training or RAG and never writes article bodies to the output report.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import unicodedata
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
MOJIBAKE_RE = re.compile(r"(?:Ã[\x80-\xBF]|Â[\x80-\xBF]|â€[˜œž“”‘’])")
REPEATED_CHAR_RE = re.compile(r"(.)\1{11,}", re.DOTALL)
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
    allowed_host = (
        host == "pesquisa.in.gov.br"
        or host == "in.gov.br"
        or host.endswith(".in.gov.br")
    )
    allowed_scheme = (
        parsed.scheme == "https"
        or (parsed.scheme == "http" and host == "pesquisa.in.gov.br")
    )
    try:
        safe_port = parsed.port in (None, 80, 443)
    except ValueError:
        safe_port = False
    return (
        allowed_scheme and allowed_host and bool(parsed.path)
        and not parsed.username and not parsed.password and safe_port
    )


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
    if MOJIBAKE_RE.search(value):
        flags.append("possible_mojibake")
    if value and not any(char.isalpha() for char in value):
        flags.append("no_alphabetic_characters")
    if REPEATED_CHAR_RE.search(value):
        flags.append("long_repeated_character_run")
    if any(
        unicodedata.category(char) == "Cc" and char not in "\n\r\t\f"
        for char in value
    ):
        flags.append("unexpected_control_character")
    if len(value.strip()) < 80:
        flags.append("very_short_text")
    return flags


def normalized_text_sha256(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value)
    normalized = " ".join(normalized.split()).casefold()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def audit_records(path: Path) -> dict:
    rows = []
    seen_materia: set[str] = set()
    duplicate_materia = set()
    seen_text_hashes: set[str] = set()
    duplicate_text_ids = set()
    counts = Counter()
    flag_counts = Counter()
    pub_counts = Counter()
    type_counts = Counter()
    category_counts = Counter()
    hosts = Counter()
    char_deltas = []
    word_deltas = []
    text_lengths = []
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
            flags = text_flags(body) if body else ["empty_text"]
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

            text_hash = normalized_text_sha256(body) if body else None
            if text_hash and text_hash in seen_text_hashes:
                duplicate_text_ids.add(materia_id or article_id or f"line-{line_number}")
                flags.append("duplicate_normalized_text")
            elif text_hash:
                seen_text_hashes.add(text_hash)

            reported_chars = record.get("n_chars")
            actual_chars = len(body)
            char_delta = None
            if isinstance(reported_chars, int):
                char_delta = reported_chars - actual_chars
                char_deltas.append(char_delta)
                char_tolerance = max(10, int(actual_chars * 0.02))
                if abs(char_delta) > char_tolerance:
                    flags.append("character_count_mismatch")

            reported_words = record.get("n_words")
            actual_words = len(body.split())
            word_delta = None
            if isinstance(reported_words, int):
                word_delta = reported_words - actual_words
                word_deltas.append(word_delta)
                word_tolerance = max(3, int(actual_words * 0.05))
                # The publisher does not document its word-tokenization method.
                # Keep this delta as a diagnostic; do not gate records on whitespace splitting.

            if body:
                text_lengths.append(actual_chars)
                total_chars += actual_chars

            privacy_flags = {
                "email", "phone", "formatted_cpf", "sensitive_identifier_or_context"
            }
            quality_flags = {
                "replacement_character", "possible_mojibake",
                "no_alphabetic_characters", "long_repeated_character_run",
                "unexpected_control_character", "very_short_text",
                "empty_text", "duplicate_normalized_text",
                "character_count_mismatch",
            }
            if any(flag in privacy_flags for flag in flags):
                issues.append("privacy_review_required")
            if any(flag in quality_flags for flag in flags):
                issues.append("text_quality_review_required")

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
                "title": (
                    str(record.get("titulo", "")).strip()
                    or str(record.get("identifica", "")).strip()
                    or None
                ),
                "review_status": status,
                "issues": issues,
                "flags": sorted(set(flags)),
                "n_chars_reported": reported_chars if isinstance(reported_chars, int) else None,
                "n_chars_actual": actual_chars,
                "n_chars_delta": char_delta,
                "n_words_reported": reported_words if isinstance(reported_words, int) else None,
                "n_words_actual": actual_words,
                "n_words_delta": word_delta,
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

    def distribution(values: list[int]) -> dict:
        if not values:
            return {"min": None, "median": None, "max": None}
        return {
            "min": min(values),
            "median": statistics.median(values),
            "max": max(values),
        }

    return {
        "source_file": path.name,
        "source_sha256": sha256_file(path),
        "records_audited": len(rows),
        "input_errors": input_errors,
        "total_text_characters": total_chars,
        "text_character_distribution": distribution(text_lengths),
        "character_count_delta_distribution": distribution(char_deltas),
        "word_count_delta_distribution": distribution(word_deltas),
        "review_status_counts": dict(sorted(counts.items())),
        "privacy_and_quality_flag_counts": dict(sorted(flag_counts.items())),
        "publication_counts": dict(sorted(pub_counts.items())),
        "article_type_counts": dict(sorted(type_counts.items())),
        "article_category_counts": dict(sorted(category_counts.items())),
        "pdf_hosts": dict(sorted(hosts.items())),
        "duplicate_id_materia_count": len(duplicate_materia),
        "duplicate_normalized_text_count": len(duplicate_text_ids),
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
        "duplicate_normalized_text_count": report["duplicate_normalized_text_count"],
        "training_authorized": 0,
        "report": str(args.output),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
