"""Conservative corpus preparation with per-document rights and quality gates.

The source text is never overwritten. Derived text only receives reversible,
mechanical normalization (BOM/newline/NFC/NBSP). C1 controls, replacement
characters, HTML artifacts and suspicious text are quarantined for review.
Historical/literary Portuguese is kept separate from contemporary pt-BR assistant
data. No training split is emitted unless rights and task compatibility pass.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import unicodedata
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

SPLITS = ("train", "validation", "test")
RIGHTS_FIELDS = (
    "filename", "work_title", "author", "translator", "publication_year",
    "source_url", "work_rights_status", "translation_rights_status", "license",
    "license_evidence_url", "training_permission", "commercial_use_permission",
    "checkpoint_distribution_permission", "attribution_obligations", "decision",
    "reviewed_at", "reviewer", "rights_note",
)
ALLOWED_LICENSES = {"CC0-1.0", "Public-Domain"}
VERIFIED_RIGHTS = {"verified_public_domain", "verified_license"}
WORD_RE = re.compile(r"[^\W_]+(?:['’][^\W_]+)?", re.UNICODE)
TOKEN_RE = re.compile(r"\S+")
HTML_TAG_RE = re.compile(r"<\/?[A-Za-z][^>]{0,120}>")
HTML_ENTITY_RE = re.compile(r"&(?:#[0-9]{1,7}|#x[0-9A-Fa-f]{1,6}|[A-Za-z][A-Za-z0-9]{1,30});")
URL_RE = re.compile(r"https?://", re.IGNORECASE)
MIXED_ALPHA_DIGIT_RE = re.compile(r"(?=.*[A-Za-zÀ-ÿ])(?=.*[0-9])")


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def valid_https(value: str) -> bool:
    try:
        parsed = urlparse(value)
        return parsed.scheme == "https" and bool(parsed.netloc) and not any(ch.isspace() for ch in value)
    except ValueError:
        return False


def normalized_group(row: dict) -> str:
    explicit = row.get("work_group_id") or row.get("group_id")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip().casefold()
    title = str(row.get("work_title", "")).strip()
    # The Machado importer stores chapter titles as Work/Chapter.
    if "/" in title:
        title = title.split("/", 1)[0]
    return " ".join(title.casefold().split())


def mechanical_normalize(text: str) -> tuple[str, list[str]]:
    actions = []
    value = text
    if value.startswith("\ufeff"):
        value = value.lstrip("\ufeff")
        actions.append("removed_leading_bom")
    if "\r" in value:
        value = value.replace("\r\n", "\n").replace("\r", "\n")
        actions.append("normalized_line_endings")
    if "\u00a0" in value:
        value = value.replace("\u00a0", " ")
        actions.append("converted_nonbreaking_spaces")
    nfc = unicodedata.normalize("NFC", value)
    if nfc != value:
        value = nfc
        actions.append("unicode_nfc")
    # Do not rewrite spelling, punctuation, paragraph structure, or C1 controls.
    return value, actions


def text_quality_flags(text: str) -> list[str]:
    flags: list[str] = []
    controls = [
        ch for ch in text
        if unicodedata.category(ch) == "Cc" and ch not in "\n\r\t"
    ]
    c1 = [ch for ch in controls if 0x80 <= ord(ch) <= 0x9F]
    if c1:
        flags.append("c1_controls_require_source_comparison")
    if any(ch not in c1 for ch in controls):
        flags.append("unexpected_control_characters")
    if "\ufffd" in text:
        flags.append("unicode_replacement_character")
    if any(ch in text for ch in ("\u200b", "\u200c", "\u200d", "\u2060", "\ufeff")):
        flags.append("zero_width_or_embedded_bom")
    if HTML_TAG_RE.search(text):
        flags.append("html_tags_present")
    if HTML_ENTITY_RE.search(text):
        flags.append("html_entities_present")

    words = [w.casefold() for w in WORD_RE.findall(text)]
    if len(words) < 200:
        flags.append("short_document_manual_review")
    tokens = TOKEN_RE.findall(text)
    mixed = sum(bool(MIXED_ALPHA_DIGIT_RE.search(token)) for token in tokens)
    if mixed:
        flags.append("tokens_mixing_letters_and_digits")
    if words:
        fourgrams = list(zip(words, words[1:], words[2:], words[3:]))
        repeated_ratio = (len(fourgrams) - len(set(fourgrams))) / len(fourgrams) if fourgrams else 0.0
        if repeated_ratio > 0.04:
            flags.append("high_repeated_fourgram_ratio")
        alpha_ratio = sum(ch.isalpha() for ch in text) / max(1, sum(not ch.isspace() for ch in text))
        if alpha_ratio < 0.55:
            flags.append("low_alphabetic_character_ratio")
        # Consume closing quotes/brackets after punctuation before splitting.
        sentence_parts = re.split(r"""(?<=[.!?])(?:["'”’»)\]]+)?\s+""", text)
        sentence_lengths = [len(WORD_RE.findall(part)) for part in sentence_parts if part.strip()]
        if sum(length > 45 for length in sentence_lengths) >= 2:
            flags.append("many_very_long_sentences")
    return sorted(set(flags))


def classify_source(row: dict) -> dict:
    label = str(row.get("source_label", "")).casefold()
    source_urls = row.get("source_urls") or [row.get("source", "")]
    joined_urls = " ".join(str(x) for x in source_urls).casefold()
    if "wikisource" in label or "gutenberg" in label or "wikisource.org" in joined_urls or "gutenberg.org" in joined_urls:
        return {
            "domain": "historical_literary",
            "language_scope": "pt_unspecified_region",
            "target_profiles": ["historical_literary_lm"],
            "assistant_profile_compatible": False,
        }
    domain = row.get("domain")
    if domain in {"ptbr_conversation", "ptbr_instruction", "ptbr_educational"} and row.get("language") == "pt-BR" and row.get("domain_review_status") == "approved":
        return {
            "domain": domain,
            "language_scope": "pt-BR",
            "target_profiles": ["ptbr_assistant"],
            "assistant_profile_compatible": True,
        }
    return {
        "domain": "unclassified",
        "language_scope": str(row.get("language", "unknown")),
        "target_profiles": [],
        "assistant_profile_compatible": False,
    }


def validate_rights_row(row: dict[str, str], line_number: int) -> list[str]:
    errors = []
    for key in RIGHTS_FIELDS:
        if key not in row or not isinstance(row.get(key), str):
            errors.append(f"line {line_number}: missing {key}")
    if errors:
        return errors
    for key in ("filename", "work_title", "author", "publication_year", "reviewer"):
        if not row[key].strip():
            errors.append(f"line {line_number}: {key} is required")
    if not row["publication_year"].isdigit():
        errors.append(f"line {line_number}: publication_year must contain digits only")
    if not valid_https(row["source_url"].strip()):
        errors.append(f"line {line_number}: source_url must be HTTPS")
    if not valid_https(row["license_evidence_url"].strip()):
        errors.append(f"line {line_number}: license_evidence_url must be HTTPS")
    if row["work_rights_status"] not in VERIFIED_RIGHTS:
        errors.append(f"line {line_number}: work rights are not verified")
    if row["translation_rights_status"] not in (VERIFIED_RIGHTS | {"not_applicable"}):
        errors.append(f"line {line_number}: translation rights are not verified")
    if not row["translator"].strip() and row["translation_rights_status"] != "not_applicable":
        errors.append(f"line {line_number}: translator absent but translation rights not marked not_applicable")
    if row["translator"].strip() and row["translation_rights_status"] == "not_applicable":
        errors.append(f"line {line_number}: translated work requires separate rights verification")
    if row["license"] not in ALLOWED_LICENSES:
        errors.append(f"line {line_number}: license not allowed by policy")
    for key in ("training_permission", "commercial_use_permission", "checkpoint_distribution_permission"):
        if row[key] != "yes":
            errors.append(f"line {line_number}: {key} must be yes")
    if len(row["attribution_obligations"].strip()) < 10:
        errors.append(f"line {line_number}: attribution obligations are required")
    if row["decision"] != "approve":
        errors.append(f"line {line_number}: decision must be approve")
    try:
        date.fromisoformat(row["reviewed_at"])
    except (TypeError, ValueError):
        errors.append(f"line {line_number}: reviewed_at must be YYYY-MM-DD")
    if len(row["rights_note"].strip()) < 40:
        errors.append(f"line {line_number}: rights_note must document evidence and scope")
    return errors


def load_rights_registry(path: Path | None) -> dict[str, dict[str, str]]:
    if path is None or not path.exists():
        return {}
    approved: dict[str, dict[str, str]] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if reader.fieldnames != list(RIGHTS_FIELDS):
            raise ValueError("rights registry must use the exact 18-column header from data/RIGHTS_REVIEW.md")
        for line_number, row in enumerate(reader, start=2):
            if not row or not any((value or "").strip() for value in row.values() if isinstance(value, str)):
                continue
            errors = validate_rights_row(row, line_number)
            if errors:
                raise ValueError("rights registry rejected:\n" + "\n".join(errors))
            document_id = row["filename"].strip()
            if document_id in approved:
                raise ValueError(f"duplicate rights approval for document_id/filename {document_id}")
            approved[document_id] = row
    return approved


def rights_match(row: dict, approval: dict[str, str] | None) -> tuple[bool, str]:
    if approval is None:
        return False, "no_document_level_rights_approval"
    if approval["work_title"].strip() != str(row.get("work_title", "")).strip():
        return False, "rights_registry_work_title_mismatch"
    source_urls = row.get("source_urls") or [row.get("source", "")]
    if approval["source_url"].strip() not in {str(url).strip() for url in source_urls}:
        return False, "rights_registry_source_url_mismatch"
    return True, "document_level_rights_approved"


def read_split(path: Path, split: str) -> list[dict]:
    if not path.is_file():
        raise FileNotFoundError(path)
    result = []
    with path.open("r", encoding="utf-8") as stream:
        for line_number, raw in enumerate(stream, start=1):
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number}: invalid JSON") from exc
            if not isinstance(row, dict) or not isinstance(row.get("text"), str) or not row["text"].strip():
                raise ValueError(f"{path}:{line_number}: record must contain non-empty text")
            if row.get("split") != split:
                raise ValueError(f"{path}:{line_number}: row split does not match {split}")
            for key in ("document_id", "work_title", "source", "language"):
                if not isinstance(row.get(key), str) or not row[key].strip():
                    raise ValueError(f"{path}:{line_number}: missing {key}")
            result.append(row)
    return result


def prepare_corpus(data_dir: Path, rights_registry: Path | None, output_dir: Path) -> dict:
    manifest_path = data_dir / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(manifest_path)
    source_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    approvals = load_rights_registry(rights_registry)
    rows_by_split = {split: read_split(data_dir / f"{split}.jsonl", split) for split in SPLITS}

    groups: dict[str, str] = {}
    hashes: dict[str, str] = {}
    for split, rows in rows_by_split.items():
        for row in rows:
            group = normalized_group(row)
            if not group:
                raise ValueError(f"empty work group for {row['document_id']}")
            previous = groups.setdefault(group, split)
            if previous != split:
                raise ValueError(f"work leakage across splits: {group} appears in {previous} and {split}")
            normalized = " ".join(row["text"].split()).casefold()
            digest = sha256_text(normalized)
            previous_split = hashes.setdefault(digest, split)
            if previous_split != split:
                raise ValueError("exact normalized text duplicate crosses train/validation/test")

    output_dir.mkdir(parents=True, exist_ok=True)
    eligible = {split: [] for split in SPLITS}
    review_queue = []
    counts = Counter({key: 0 for key in ("input_documents", "duplicate_within_split", "held_rights", "held_quality", "held_profile_mismatch", "eligible_documents", "held_documents")})
    clean_manifests = {}
    for split, rows in rows_by_split.items():
        seen = set()
        for row in rows:
            counts["input_documents"] += 1
            original = row["text"]
            derived, actions = mechanical_normalize(original)
            flags = text_quality_flags(derived)
            normalized_hash = sha256_text(" ".join(derived.split()).casefold())
            if normalized_hash in seen:
                counts["duplicate_within_split"] += 1
                flags = sorted(set(flags + ["duplicate_normalized_text_within_split"]))
            else:
                seen.add(normalized_hash)

            approval_ok, approval_reason = rights_match(row, approvals.get(row["document_id"]))
            classification = classify_source(row)
            if not approval_ok:
                counts["held_rights"] += 1
            if flags:
                counts["held_quality"] += 1
            if not classification["assistant_profile_compatible"]:
                counts["held_profile_mismatch"] += 1

            eligible_row = (
                approval_ok
                and not flags
                and classification["assistant_profile_compatible"]
                and "duplicate_normalized_text_within_split" not in flags
            )
            transformed = dict(row)
            transformed["text"] = derived
            transformed["original_text_sha256"] = sha256_text(original)
            transformed["derived_text_sha256"] = sha256_text(derived)
            transformed["normalization_actions"] = actions
            transformed["classification"] = classification
            if eligible_row:
                eligible[split].append(transformed)
                counts["eligible_documents"] += 1
            else:
                counts["held_documents"] += 1
                review_queue.append({
                    "document_id": row["document_id"],
                    "work_title": row["work_title"],
                    "split": split,
                    "source_urls": row.get("source_urls") or [row["source"]],
                    "source_label": row.get("source_label"),
                    "classification": classification,
                    "quality_flags": flags,
                    "normalization_actions": actions,
                    "rights_status": approval_reason,
                    "next_action": (
                        "Review document/edition/transcription rights and enter an individually approved "
                        "18-column record; compare any C1 controls with the exact source page; classify "
                        "language/domain for the intended task. Do not auto-correct."
                    ),
                })
        content = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in eligible[split])
        path = output_dir / f"eligible_{split}.jsonl"
        path.write_text(content, encoding="utf-8")
        clean_manifests[split] = {
            "documents": len(eligible[split]),
            "sha256": sha256_text(content),
            "bytes": len(content.encode("utf-8")),
        }

    review_path = output_dir / "review_queue.jsonl"
    review_path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in review_queue),
        encoding="utf-8",
    )
    split_minimums = {"train": 100, "validation": 20, "test": 20}
    split_minimums_met = all(len(eligible[s]) >= split_minimums[s] for s in SPLITS)
    rights_decision = source_manifest.get("rights_decision", "unknown")
    report = {
        "pipeline": "harunexa-training-readiness-v1",
        "source_dataset": source_manifest.get("dataset"),
        "source_dataset_sha256": source_manifest.get("dataset_file_sha256"),
        "source_rights_decision": rights_decision,
        "rights_registry_path": str(rights_registry) if rights_registry else None,
        "rights_approval_count": len(approvals),
        "counts": dict(counts),
        "input_splits": {s: len(rows_by_split[s]) for s in SPLITS},
        "eligible_splits": clean_manifests,
        "review_queue": {"records": len(review_queue), "sha256": sha256_text(review_path.read_text(encoding="utf-8"))},
        "training_ready_for_ptbr_assistant": bool(split_minimums_met),
        "minimum_document_policy": split_minimums,
        "minimum_document_policy_met": split_minimums_met,
        "target_profile": "ptbr_assistant",
        "decisions": [
            "No source text is overwritten; derived text is a separate copy with original and derived hashes.",
            "C1 controls and ambiguous transcription artifacts are held for source comparison; no punctuation is invented or replaced.",
            "Historical Machado/Gutenberg/Wikisource literature remains a separate domain and is not treated as contemporary pt-BR assistant data.",
            "Rights are approved per document only when the exact work, source URL, license evidence, training, commercial and checkpoint-distribution permissions are explicitly reviewed.",
            "A file-level/public dataset license declaration alone never clears a document.",
            "No training is launched by this pipeline.",
        ],
        "warnings": [
            "The current Machado corpus is historical literary Portuguese marked as language 'pt', not verified pt-BR conversational data.",
            "A rights-approved literary document still does not become an assistant instruction example.",
            "The private synthetic SFT pilot is separate, limited to its user-authorized private-only scope, and is not a general pretraining corpus.",
        ],
    }
    (output_dir / "readiness-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--rights-registry", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--require-ready", action="store_true")
    args = parser.parse_args()
    try:
        report = prepare_corpus(args.data_dir, args.rights_registry, args.output)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.require_ready and not report["training_ready_for_ptbr_assistant"]:
        parser.error("training is blocked: corpus does not meet rights, quality, profile and minimum-size gates")


if __name__ == "__main__":
    main()
