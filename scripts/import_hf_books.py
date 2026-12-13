"""Import only manually allowlisted PT-BR public-domain book chunks from Hugging Face."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

DATASET_ID = "dataseek/ptbr-books-publicos"
DATASET_URL = "https://huggingface.co/datasets/dataseek/ptbr-books-publicos"
ALLOWED_LICENSES = {"CC0-1.0", "Public-Domain"}
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
URL_RE = re.compile(r"https?://\S+|\bwww\.\S+", re.IGNORECASE)
PHONE_RE = re.compile(r"(?<!\w)(?:\+?55\s*)?(?:\(?\d{2}\)?\s*)?9?\d{4}[-. ]?\d{4}(?!\w)")


def split_for_filename(filename: str) -> str:
    bucket = int(hashlib.sha256(filename.encode("utf-8")).hexdigest()[:8], 16) % 100
    return "test" if bucket < 5 else "validation" if bucket < 10 else "train"


def load_allowlist(path: Path) -> dict[str, tuple[str, str]]:
    allowed = {}
    with path.open("r", encoding="utf-8") as stream:
        for line_number, raw in enumerate(stream, 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) != 3:
                raise ValueError(f"allowlist line {line_number} must have filename<TAB>license<TAB>rights_note")
            filename, license_name, rights_note = (field.strip() for field in fields)
            if not filename or license_name not in ALLOWED_LICENSES or len(rights_note) < 15:
                raise ValueError(f"allowlist line {line_number} lacks a permitted license or review note")
            if filename in allowed:
                raise ValueError(f"duplicate filename in allowlist: {filename}")
            allowed[filename] = (license_name, rights_note)
    if not allowed:
        raise ValueError("allowlist is empty; review and approve at least one source file first")
    return allowed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allowlist", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--max-records", type=int, default=0, help="0 means no limit")
    args = parser.parse_args()
    if args.max_records < 0:
        parser.error("max-records cannot be negative")

    try:
        allowlist = load_allowlist(args.allowlist)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    try:
        from datasets import load_dataset
    except ImportError:
        parser.error("Install optional dependency first: pip install -r requirements-data.txt")

    dataset = load_dataset(DATASET_ID, split="train")
    accepted = {"train": [], "validation": [], "test": []}
    counts = {"seen": 0, "not_allowlisted": 0, "short": 0, "pii_pattern": 0, "accepted": 0}
    reviewed_files = set()

    for row in dataset:
        counts["seen"] += 1
        filename = str(row.get("filename", "")).strip()
        if filename not in allowlist:
            counts["not_allowlisted"] += 1
            continue
        license_name, rights_note = allowlist[filename]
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
            "source": f"{DATASET_URL}#filename={filename}",
            "license": license_name,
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
    for split, rows in accepted.items():
        path = args.output / f"{split}.jsonl"
        path.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
            encoding="utf-8",
        )
    manifest = {
        "dataset": DATASET_ID,
        "dataset_card_license": "CC0-1.0 (claimed by dataset publisher; upstream provenance still requires review)",
        "counts": counts,
        "approved_files": sorted(reviewed_files),
        "split_policy": "deterministic by filename hash; all chunks from a filename stay in one split",
        "privacy_filter": "rejects simple email, URL and phone patterns only; this is not comprehensive PII detection",
        "rights_review": {name: {"license": allowlist[name][0], "note": allowlist[name][1]} for name in sorted(reviewed_files)},
        "warning": "Manual source/rights review is mandatory. The dataset card warns that source text was not PII-scrubbed. Do not treat this filter as a privacy guarantee.",
    }
    (args.output / "import_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
