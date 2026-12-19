"""Import BACH conversational examples into a private review quarantine.

This tool never creates train/validation/test splits and never marks data approved.
It accepts only the conversational JSONL format, not the BACH intent-classifier dataset.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def load_manifest(path: Path) -> dict[str, dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    sources = payload.get("sources") if isinstance(payload, dict) else None
    if not isinstance(sources, list):
        raise ValueError("source manifest must contain a sources array")
    result = {}
    for source in sources:
        if not isinstance(source, dict) or not isinstance(source.get("id"), str):
            raise ValueError("each source needs a string id")
        if source["id"] in result:
            raise ValueError(f"duplicate source id: {source['id']}")
        result[source["id"]] = source
    return result


def import_to_quarantine(data_path: Path, manifest_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    sources = load_manifest(manifest_path)
    output: list[dict[str, Any]] = []
    seen = set()
    seen_ids = set()
    source_counts: dict[str, int] = {}

    for line_no, raw in enumerate(data_path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            item = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {line_no}: invalid JSON: {exc.msg}") from exc
        if not isinstance(item, dict):
            raise ValueError(f"line {line_no}: expected JSON object")

        user = item.get("user")
        assistant = item.get("assistant")
        source_id = item.get("source_id")
        if not isinstance(user, str) or not user.strip():
            raise ValueError(f"line {line_no}: missing user text")
        if not isinstance(assistant, str) or not assistant.strip():
            raise ValueError(f"line {line_no}: missing assistant text")
        if not isinstance(source_id, str) or source_id not in sources:
            raise ValueError(f"line {line_no}: unknown or missing source_id")

        source = sources[source_id]
        canonical = json.dumps(
            {"user": user.strip(), "assistant": assistant.strip()},
            ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        content_hash = sha256_text(canonical)
        if content_hash in seen:
            raise ValueError(f"line {line_no}: duplicate conversation content")
        seen.add(content_hash)

        record_id = item.get("id")
        if not isinstance(record_id, str) or not record_id.strip():
            record_id = "bach-import-" + content_hash[:16]
        if record_id.startswith("ptbr-v3-"):
            raise ValueError(f"line {line_no}: locked V3 identifiers cannot be imported")
        if record_id in seen_ids:
            raise ValueError(f"line {line_no}: duplicate record id: {record_id}")
        seen_ids.add(record_id)

        output.append({
            "id": record_id,
            "messages": [
                {"role": "user", "content": user.strip()},
                {"role": "assistant", "content": assistant.strip()},
            ],
            "provenance": {
                "origin": "BACH-RIZIK-IA",
                "source_id": source_id,
                "source_author": source.get("author", ""),
                "source_license": source.get("license", ""),
                "source_training_permission": source.get("training_permission") is True,
                "source_commercial_use_allowed": source.get("commercial_use_allowed") is True,
                "source_legal_reviewed": source.get("legal_reviewed") is True,
                "source_manifest_sha256": hashlib.sha256(
                    manifest_path.read_bytes()
                ).hexdigest(),
                "source_file_sha256": hashlib.sha256(data_path.read_bytes()).hexdigest(),
                "conversation_sha256": content_hash,
                "source_line": line_no,
            },
            "review": {
                "review_status": "pending_human",
                "reviewer": None,
                "quality_status": "not_reviewed",
                "rights_status": "pending_legal_review",
                "training_eligible": False,
                "commercial_eligible": False,
            },
            "family_classification_status": "pending_human",
            "split": None,
        })
        source_counts[source_id] = source_counts.get(source_id, 0) + 1

    report = {
        "status": "QUARANTINE_CREATED_NOT_TRAINABLE",
        "records": len(output),
        "sources": source_counts,
        "unique_conversations": len(seen),
        "automatic_approval": False,
        "split_created": False,
        "training_eligible_records": 0,
        "limitations": [
            "This import is not a legal or quality approval.",
            "Human review and the official rights registry gate remain mandatory.",
            "Task, authorship, origin and structure families must be classified before splitting.",
            "Do not use this quarantine file as a training input.",
        ],
    }
    return output, report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()

    records, report = import_to_quarantine(args.data, args.manifest)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records),
        encoding="utf-8",
    )
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
