"""Import only individually reviewed PT-BR book documents from Hugging Face."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from scripts.validate_rights_registry import validate_registry

DATASET_ID = "dataseek/ptbr-books-publicos"
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
URL_RE = re.compile(r"https?://\S+|\bwww\.\S+", re.IGNORECASE)
PHONE_RE = re.compile(r"(?<!\w)(?:\+?55\s*)?(?:\(?\d{2}\)?\s*)?9?\d{4}[-. ]?\d{4}(?!\w)")


def split_for_filename(filename: str) -> str:
    bucket = int(hashlib.sha256(filename.encode("utf-8")).hexdigest()[:8], 16) % 100
    return "test" if bucket < 5 else "validation" if bucket < 10 else "train"


def load_allowlist(path: Path) -> dict[str, dict[str, str]]:
    """Load only records accepted by the shared 15-field document-rights validator."""
    approved, errors = validate_registry(path)
    if errors:
        raise ValueError("rights registry rejected:\n" + "\n".join(errors))
    if not approved:
        raise ValueError("rights registry is empty; review and approve at least one document first")
    return {row["filename"]: row for row in approved}


def resolve_dataset_revision(revision: str, api) -> str:
    """Resolve a branch/tag to an immutable Hugging Face dataset commit SHA."""
    info = api.dataset_info(DATASET_ID, revision=revision)
    resolved = getattr(info, "sha", None)
    if not isinstance(resolved, str) or len(resolved) != 40:
        raise ValueError("Hugging Face did not return a full 40-character dataset commit SHA")
    return resolved


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allowlist", required=True, type=Path, help="15-column approved rights registry exported by the validator")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--max-records", type=int, default=0, help="0 means no limit")
    parser.add_argument("--revision", default="main", help="Hugging Face dataset branch, tag or commit; resolved SHA is saved to the manifest")
    args = parser.parse_args()
    if args.max_records < 0:
        parser.error("max-records cannot be negative")
    try:
        allowlist = load_allowlist(args.allowlist)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    try:
        from datasets import load_dataset
        from huggingface_hub import HfApi
    except ImportError:
        parser.error("Install optional dependency first: pip install -r requirements-data.txt")
    try:
        resolved_revision = resolve_dataset_revision(args.revision, HfApi())
        dataset = load_dataset(DATASET_ID, split="train", revision=resolved_revision)
    except Exception as exc:
        parser.error(f"Could not resolve/load immutable dataset revision: {type(exc).__name__}: {exc}")
    accepted = {"train": [], "validation": [], "test": []}
    counts = {"seen": 0, "not_allowlisted": 0, "short": 0, "pii_pattern": 0, "accepted": 0}
    reviewed_files = set()
    for row in dataset:
        counts["seen"] += 1
        filename = str(row.get("filename", "")).strip()
        if filename not in allowlist:
            counts["not_allowlisted"] += 1
            continue
        approval = allowlist[filename]
        text = " ".join(str(row.get("text", "")).split())
        if len(text) < 1000:
            counts["short"] += 1
            continue
        if EMAIL_RE.search(text) or URL_RE.search(text) or PHONE_RE.search(text):
            counts["pii_pattern"] += 1
            continue
        split = split_for_filename(filename)
        accepted[split].append({
            "text": text,
            "source": approval["source_url"],
            "license": approval["license"],
            "license_evidence_url": approval["license_evidence_url"],
            "document_id": filename,
            "language": "pt-BR",
            "split": split,
        })
        reviewed_files.add(filename)
        counts["accepted"] += 1
        if args.max_records and counts["accepted"] >= args.max_records:
            break
    if not accepted["train"] or not accepted["validation"]:
        parser.error("approved data did not produce both train and validation records; review allowlist and source diversity")

    args.output.mkdir(parents=True, exist_ok=True)
    file_manifest = {}
    for split, rows in accepted.items():
        payload = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        destination = args.output / f"{split}.jsonl"
        destination.write_text(payload, encoding="utf-8")
        file_manifest[destination.name] = {
            "documents": len(rows),
            "bytes": len(payload.encode("utf-8")),
            "sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
        }
    manifest = {
        "rights_decision": "APPROVED_BY_DOCUMENT_REVIEW",
        "files": file_manifest,
        "dataset": DATASET_ID,
        "dataset_revision_requested": args.revision,
        "dataset_revision": resolved_revision,
        "dataset_card_license": "CC0-1.0 (declared by publisher; each source document remains individually reviewed)",
        "counts": counts,
        "approved_files": sorted(reviewed_files),
        "split_policy": "deterministic by filename hash; all chunks from a filename stay in one split",
        "privacy_filter": "rejects simple email, URL and phone patterns only; this is not comprehensive PII detection",
        "rights_review": {name: allowlist[name] for name in sorted(reviewed_files)},
        "warning": "Manual source/rights review is mandatory. The dataset card warns that source text was not PII-scrubbed. Do not treat this filter as a privacy guarantee.",
    }
    (args.output / "import_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
