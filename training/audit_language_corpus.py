"""Audit linguistic and extraction signals in HARUNEXA JSONL text splits.

This is a screening report, not a Portuguese spell-checker, language certification,
rights review, or authorization to train.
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
from typing import Any

WORD_RE = re.compile(r"[^\W_]+(?:['’][^\W_]+)?", re.UNICODE)
SENTENCE_RE = re.compile(r"(?<=[.!?…])\s+")
HTML_TAG_RE = re.compile(r"</?[A-Za-z!][^>]*>")
HTML_ENTITY_RE = re.compile(r"&(?:#\d+|#x[0-9A-Fa-f]+|[A-Za-z][A-Za-z0-9]+);")
OCR_DIGIT_WORD_RE = re.compile(r"(?i)(?=[^\s]*[A-Za-zÀ-ÿ])(?=[^\s]*\d)[^\s]+")

SPLITS = ("train", "validation", "test")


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


def percentile(values: list[int], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * pct
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return round(ordered[lower] * (1 - fraction) + ordered[upper] * fraction, 2)


def inspect_text(text: str) -> tuple[list[str], dict[str, Any]]:
    words = WORD_RE.findall(text)
    sentences = [part.strip() for part in SENTENCE_RE.split(text) if part.strip()]
    sentence_lengths = [len(WORD_RE.findall(part)) for part in sentences]
    fourgrams = [tuple(words[i:i + 4]) for i in range(max(0, len(words) - 3))]
    alpha_chars = sum(ch.isalpha() for ch in text)
    char_count = len(text)
    long_words = sum(1 for word in words if len(word) > 24)
    mixed_digit_words = sum(1 for word in OCR_DIGIT_WORD_RE.findall(text))
    html_tags = len(HTML_TAG_RE.findall(text))
    html_entities = len(HTML_ENTITY_RE.findall(text))
    replacement_chars = text.count("\ufffd")
    control_chars = sum(
        1 for ch in text
        if unicodedata.category(ch) == "Cc" and ch not in "\n\r\t"
    )
    zero_width = sum(text.count(ch) for ch in ("\u200b", "\u200c", "\u200d", "\ufeff"))
    nbsp = text.count("\u00a0")
    repeated_space_runs = len(re.findall(r" {2,}", text))
    repeated_fourgram_ratio = (
        1.0 - len(set(fourgrams)) / len(fourgrams) if fourgrams else 0.0
    )
    very_long_sentences = sum(1 for n in sentence_lengths if n > 45)

    flags = []
    if char_count < 1000:
        flags.append("short_document")
    if char_count and alpha_chars / char_count < 0.50:
        flags.append("low_alphabetic_ratio")
    if replacement_chars:
        flags.append("unicode_replacement_character")
    if control_chars:
        flags.append("control_characters")
    if zero_width:
        flags.append("zero_width_characters")
    if html_tags:
        flags.append("html_tags_present")
    if html_entities:
        flags.append("html_entities_present")
    if words and long_words / len(words) > 0.05:
        flags.append("many_very_long_tokens")
    if mixed_digit_words:
        flags.append("tokens_mixing_letters_and_digits")
    if repeated_fourgram_ratio > 0.20 and len(fourgrams) >= 20:
        flags.append("high_repeated_fourgram_ratio")
    if very_long_sentences and sentences and very_long_sentences / len(sentences) > 0.25:
        flags.append("many_very_long_sentences")

    metrics = {
        "characters": char_count,
        "words": len(words),
        "sentences_heuristic": len(sentences),
        "sentence_words_p50": percentile(sentence_lengths, 0.50),
        "sentence_words_p90": percentile(sentence_lengths, 0.90),
        "sentences_over_45_words": very_long_sentences,
        "alphabetic_character_ratio": round(alpha_chars / char_count, 4) if char_count else 0.0,
        "very_long_token_count": long_words,
        "very_long_token_ratio": round(long_words / len(words), 4) if words else 0.0,
        "letter_digit_mixed_token_count": mixed_digit_words,
        "html_tag_count": html_tags,
        "html_entity_count": html_entities,
        "replacement_character_count": replacement_chars,
        "control_character_count": control_chars,
        "zero_width_character_count": zero_width,
        "nonbreaking_space_count": nbsp,
        "repeated_space_run_count": repeated_space_runs,
        "unicode_not_nfc": unicodedata.normalize("NFC", text) != text,
        "repeated_fourgram_ratio": round(repeated_fourgram_ratio, 4),
    }
    return flags, metrics


def summarize_values(values: list[float]) -> dict[str, float]:
    if not values:
        return {"mean": 0.0, "median": 0.0, "p90": 0.0}
    return {
        "mean": round(statistics.mean(values), 4),
        "median": round(statistics.median(values), 4),
        "p90": round(percentile([int(round(x * 10000)) for x in values], 0.90) / 10000, 4),
    }


def audit_split(path: Path, expected_split: str) -> dict[str, Any]:
    docs = []
    flags_counter: Counter[str] = Counter()
    control_codepoints: Counter[str] = Counter()
    parse_errors = 0
    malformed_rows = 0
    missing_metadata = Counter()
    doc_ids = set()
    content_digests = set()
    language_values = Counter()
    source_values = Counter()

    with path.open("r", encoding="utf-8") as stream:
        for line_no, raw in enumerate(stream, start=1):
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError:
                parse_errors += 1
                continue
            if not isinstance(row, dict) or not isinstance(row.get("text"), str):
                malformed_rows += 1
                continue

            text = row["text"]
            flags, metrics = inspect_text(text)
            control_codes = Counter(
                f"U+{ord(ch):04X} {unicodedata.name(ch, 'UNNAMED')}"
                for ch in text
                if unicodedata.category(ch) == "Cc" and ch not in "\\n\\r\\t"
            )
            control_codepoints.update(control_codes)
            document_id = str(row.get("document_id", "")).strip()
            if not document_id:
                flags.append("missing_document_id")
                missing_metadata["document_id"] += 1
            else:
                doc_ids.add(document_id)
            work_title = str(row.get("work_title", "")).strip()
            if not work_title:
                missing_metadata["work_title"] += 1
            language_values[str(row.get("language", "missing"))] += 1
            source_values[str(row.get("source_label", "missing"))] += 1
            if row.get("split") != expected_split:
                flags.append("declared_split_mismatch")
            content_digest = normalized_digest(text)
            content_digests.add(content_digest)
            for flag in flags:
                flags_counter[flag] += 1
            docs.append({
                "line": line_no,
                "document_id": document_id or None,
                "content_digest": content_digest,
                "work_title": work_title or None,
                "source_urls": row.get("source_urls") or ([row["source"]] if row.get("source") else []),
                "source_label": row.get("source_label"),
                "language": row.get("language"),
                "flags": flags,
                "control_codepoints": dict(sorted(control_codes.items())),
                "metrics": metrics,
            })

    metric_names = (
        "characters", "words", "sentences_heuristic", "sentence_words_p50",
        "sentence_words_p90", "alphabetic_character_ratio",
        "very_long_token_ratio", "repeated_fourgram_ratio",
    )
    aggregates = {
        name: summarize_values([float(doc["metrics"][name]) for doc in docs])
        for name in metric_names
    }
    flagged_docs = sum(bool(doc["flags"]) for doc in docs)
    return {
        "split": expected_split,
        "path": path.name,
        "sha256": sha256_file(path),
        "documents": len(docs),
        "parse_errors": parse_errors,
        "malformed_rows": malformed_rows,
        "flagged_documents": flagged_docs,
        "flag_counts": dict(sorted(flags_counter.items())),
        "control_codepoint_counts": dict(sorted(control_codepoints.items())),
        "missing_metadata_counts": dict(sorted(missing_metadata.items())),
        "language_metadata_counts": dict(sorted(language_values.items())),
        "source_label_counts": dict(sorted(source_values.items())),
        "aggregates": aggregates,
        "document_ids": sorted(doc_ids),
        "content_digests": sorted(content_digests),
        "review_records": docs,
    }


def audit_corpus(paths: dict[str, Path], review_samples_per_split: int = 10) -> dict[str, Any]:
    if review_samples_per_split < 1:
        raise ValueError("review_samples_per_split must be positive")
    reports = {
        split: audit_split(paths[split], split)
        for split in SPLITS
    }
    doc_splits: dict[str, set[str]] = defaultdict(set)
    digest_splits: dict[str, set[str]] = defaultdict(set)
    for split, report in reports.items():
        for document_id in report["document_ids"]:
            doc_splits[document_id].add(split)
        for digest in report["content_digests"]:
            digest_splits[digest].add(split)
    leaked_ids = sorted(doc for doc, splits in doc_splits.items() if len(splits) > 1)
    duplicate_digests = sorted(digest for digest, splits in digest_splits.items() if len(splits) > 1)

    split_summaries = {}
    review_samples = []
    flagged_review_candidates = []
    total_documents = 0
    flagged_documents = 0
    for split, report in reports.items():
        total_documents += report["documents"]
        flagged_documents += report["flagged_documents"]
        records = report.pop("review_records")
        ids = report.pop("document_ids")
        digests = report.pop("content_digests")
        split_summaries[split] = report

        eligible = sorted(records, key=lambda item: (item["document_id"] or "", item["line"]))
        priority_flags = {
            "control_characters", "unicode_replacement_character",
            "zero_width_characters", "html_tags_present", "html_entities_present",
            "tokens_mixing_letters_and_digits", "high_repeated_fourgram_ratio",
            "many_very_long_sentences", "low_alphabetic_ratio",
        }
        flagged_eligible = [
            item for item in records
            if priority_flags.intersection(item["flags"])
        ]
        for item in sorted(flagged_eligible, key=lambda x: (x["document_id"] or "", x["line"])):
            flagged_review_candidates.append({
                "split": split,
                "document_id": item["document_id"],
                "work_title": item["work_title"],
                "source_urls": item["source_urls"],
                "source_label": item["source_label"],
                "language": item["language"],
                "flags": item["flags"],
                "control_codepoints": item["control_codepoints"],
                "metrics": item["metrics"],
            })
        if eligible:
            count = min(review_samples_per_split, len(eligible))
            indices = [
                round(i * (len(eligible) - 1) / max(1, count - 1))
                for i in range(count)
            ]
            for index in indices:
                item = eligible[index]
                review_samples.append({
                    "split": split,
                    "document_id": item["document_id"],
                    "work_title": item["work_title"],
                    "source_urls": item["source_urls"],
                    "source_label": item["source_label"],
                    "language": item["language"],
                    "flags": item["flags"],
                    "metrics": item["metrics"],
                })

    return {
        "audit": "harunexa-language-corpus-audit-v1",
        "total_documents": total_documents,
        "flagged_documents": flagged_documents,
        "cross_split_document_id_leakage_count": len(leaked_ids),
        "cross_split_exact_duplicate_content_count": len(duplicate_digests),
        "cross_split_document_id_leakage": leaked_ids,
        "cross_split_exact_duplicate_content_digests": duplicate_digests,
        "splits": split_summaries,
        "manual_review_candidates": review_samples,
        "flagged_manual_review_candidates": flagged_review_candidates,
        "decision": "manual_language_and_source_review_required",
        "limitations": [
            "No full text is copied into this report; review candidates include source metadata and metrics only.",
            "Sentence segmentation is heuristic and may split abbreviations or historical punctuation incorrectly.",
            "Long words, unusual spelling, repeated phrases, or historical orthography are review signals, not automatic errors.",
            "This script does not run a Portuguese spell-checker or judge grammar, meaning, naturalness, or representativeness.",
            "The source corpus is literary Portuguese; these statistics cannot establish competence in contemporary Brazilian Portuguese.",
            "The audit does not review licenses, grant rights, or authorize training or checkpoint distribution.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", required=True, type=Path)
    parser.add_argument("--validation", required=True, type=Path)
    parser.add_argument("--test", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--review-samples-per-split", type=int, default=10)
    args = parser.parse_args()
    paths = {
        "train": args.train,
        "validation": args.validation,
        "test": args.test,
    }
    missing = [f"{name}={path}" for name, path in paths.items() if not path.is_file()]
    if missing:
        parser.error("missing split file(s): " + ", ".join(missing))
    try:
        report = audit_corpus(paths, args.review_samples_per_split)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "total_documents": report["total_documents"],
        "flagged_documents": report["flagged_documents"],
        "cross_split_document_id_leakage_count": report["cross_split_document_id_leakage_count"],
        "cross_split_exact_duplicate_content_count": report["cross_split_exact_duplicate_content_count"],
        "decision": report["decision"],
        "report": str(args.output),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
