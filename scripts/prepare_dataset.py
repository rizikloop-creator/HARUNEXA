#!/usr/bin/env python3
"""Validate a JSONL corpus, remove normalized exact duplicates and write split files."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from collections import Counter
from pathlib import Path

VERSION = "0.2.0"
SPLITS = ("train", "validation", "test")
REQUIRED = ("text", "source", "license", "language", "split")


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def normalized_text(value: str) -> str:
    return " ".join(value.split()).casefold()


def prepare(source: Path, output: Path, min_chars: int = 40) -> dict:
    if min_chars < 1:
        raise ValueError("min_chars must be positive")
    if not source.is_file():
        raise FileNotFoundError(source)

    accepted = {split: [] for split in SPLITS}
    rejected = []
    seen = {}
    source_splits = {}
    counts = Counter()

    with source.open("r", encoding="utf-8") as stream:
        for line_no, raw in enumerate(stream, start=1):
            counts["read"] += 1
            line = raw.rstrip("\r\n")
            if not line.strip():
                rejected.append({"line": line_no, "reason": "blank-line", "raw_sha256": sha256(line)})
                counts["rejected"] += 1
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                rejected.append({"line": line_no, "reason": "invalid-json", "raw_sha256": sha256(line)})
                counts["rejected"] += 1
                continue
            if not isinstance(row, dict):
                rejected.append({"line": line_no, "reason": "record-must-be-object", "raw_sha256": sha256(line)})
                counts["rejected"] += 1
                continue

            missing = [key for key in REQUIRED if not isinstance(row.get(key), str) or not row[key].strip()]
            if missing:
                reason = "missing-or-empty:" + ",".join(missing)
                rejected.append({"line": line_no, "reason": reason, "raw_sha256": sha256(line)})
                counts["rejected"] += 1
                continue
            if row["split"] not in SPLITS:
                rejected.append({"line": line_no, "reason": "invalid-split", "raw_sha256": sha256(line)})
                counts["rejected"] += 1
                continue

            text = " ".join(row["text"].split())
            if len(text) < min_chars:
                rejected.append({"line": line_no, "reason": "text-too-short", "raw_sha256": sha256(line)})
                counts["rejected"] += 1
                continue
            if len(row["language"]) > 35 or len(row["license"]) > 120 or len(row["source"]) > 500:
                rejected.append({"line": line_no, "reason": "metadata-too-long", "raw_sha256": sha256(line)})
                counts["rejected"] += 1
                continue

            evidence_url = row.get("license_evidence_url")
            if evidence_url is not None and (not isinstance(evidence_url, str) or not evidence_url.strip().startswith("https://")):
                rejected.append({"line": line_no, "reason": "invalid-license-evidence-url", "raw_sha256": sha256(line)})
                counts["rejected"] += 1
                continue

            dedup_key = normalized_text(text)
            if dedup_key in seen:
                first_line, first_split = seen[dedup_key]
                rejected.append({
                    "line": line_no,
                    "reason": f"duplicate-of-line:{first_line}:split:{first_split}",
                    "raw_sha256": sha256(line),
                })
                counts["duplicates"] += 1
                counts["rejected"] += 1
                continue
            source_id = row["source"].strip()
            if source_id in source_splits and source_splits[source_id] != row["split"]:
                rejected.append({
                    "line": line_no,
                    "reason": f"source-split-conflict:first-split:{source_splits[source_id]}",
                    "raw_sha256": sha256(line),
                })
                counts["rejected"] += 1
                continue

            seen[dedup_key] = (line_no, row["split"])
            source_splits[source_id] = row["split"]
            prepared_row = {
                "text": text,
                "source": row["source"].strip(),
                "license": row["license"].strip(),
                "language": row["language"].strip(),
                "split": row["split"],
            }
            if evidence_url is not None:
                prepared_row["license_evidence_url"] = evidence_url.strip()
            accepted[row["split"]].append(prepared_row)
            counts["accepted"] += 1

    output.mkdir(parents=True, exist_ok=True)
    output = output.resolve()
    payloads = {
        f"{split}.jsonl": "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows)
        for split, rows in accepted.items()
    }
    payloads["rejected.jsonl"] = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rejected)

    manifest = {
        "pipeline_version": VERSION,
        "input_file": source.name,
        "min_chars": min_chars,
        "counts": {name: counts[name] for name in ("read", "accepted", "rejected", "duplicates")},
        "splits": {split: len(accepted[split]) for split in SPLITS},
        "outputs": {
            name: {"sha256": sha256(content), "bytes": len(content.encode("utf-8"))}
            for name, content in payloads.items()
        },
        "warning": "A presença de um campo license não comprova direitos de uso; revisão humana é obrigatória.",
    }
    payloads["manifest.json"] = json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n"

    temporary = []
    try:
        for name, content in payloads.items():
            fd, temp_name = tempfile.mkstemp(prefix=f".{name}.", dir=output, text=True)
            temp_path = Path(temp_name)
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(content)
            temporary.append((temp_path, output / name))
        for temp_path, destination in temporary:
            temp_path.replace(destination)
    finally:
        for temp_path, _ in temporary:
            if temp_path.exists():
                temp_path.unlink()
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Input JSONL file")
    parser.add_argument("--output", required=True, type=Path, help="Output directory")
    parser.add_argument("--min-chars", type=int, default=40)
    args = parser.parse_args()
    try:
        report = prepare(args.input, args.output, args.min_chars)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
