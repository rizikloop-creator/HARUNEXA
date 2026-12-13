#!/usr/bin/env python3
"""Validate JSONL corpus records, exact-deduplicate and write an audit manifest."""
from __future__ import annotations
import argparse, hashlib, json
from collections import Counter
from pathlib import Path

ALLOWED_SPLITS = {"train", "validation", "test"}
REQUIRED = ("text", "source", "license", "language", "split")

def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def prepare(source: Path, output: Path, min_chars: int = 40) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    accepted, rejected, seen = [], [], set()
    counts = Counter()
    with source.open("r", encoding="utf-8") as stream:
        for line_no, raw in enumerate(stream, 1):
            if not raw.strip():
                continue
            counts["read"] += 1
            try:
                row = json.loads(raw)
                if not isinstance(row, dict):
                    raise ValueError("record_not_object")
                missing = [key for key in REQUIRED if not isinstance(row.get(key), str) or not row[key].strip()]
                if missing:
                    raise ValueError("missing_or_empty:" + ",".join(missing))
                text = " ".join(row["text"].split())
                if len(text) < min_chars:
                    raise ValueError("text_too_short")
                if row["split"] not in ALLOWED_SPLITS:
                    raise ValueError("invalid_split")
                if len(row["language"]) > 35 or len(row["license"]) > 120:
                    raise ValueError("metadata_too_long")
                key = digest(text)
                if key in seen:
                    counts["duplicates"] += 1
                    continue
                seen.add(key)
                accepted.append({**row, "text": text, "content_sha256": key})
                counts["accepted"] += 1
            except (json.JSONDecodeError, ValueError) as exc:
                rejected.append({"line": line_no, "reason": str(exc), "raw_sha256": digest(raw.rstrip("\n"))})
                counts["rejected"] += 1
    # Separate splits so the trainer cannot accidentally mix validation into training.
    for split, filename in (("train", "train.jsonl"), ("validation", "validation.jsonl"), ("test", "test.jsonl")):
        target = output / filename
        with target.open("w", encoding="utf-8") as stream:
            for row in accepted:
                if row["split"] == split:
                    stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    with (output / "rejected.jsonl").open("w", encoding="utf-8") as stream:
        for row in rejected:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    manifest = {"input": str(source), "min_chars": min_chars, "counts": dict(counts),
                "accepted_by_split": dict(Counter(row["split"] for row in accepted)),
                "unique_texts": len(seen),
                "warning": "License validity, consent, privacy and source rights require human review."}
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--min-chars", type=int, default=40)
    args = parser.parse_args()
    if args.min_chars < 1:
        parser.error("--min-chars precisa ser positivo")
    print(json.dumps(prepare(args.input, args.output, args.min_chars), ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
