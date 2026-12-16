"""Fail-closed family isolation preflight for a new independent SFT dataset."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

FAMILY_DIMENSIONS = ("origin", "authorship", "task", "structure")
SPLITS = ("train", "validation", "test")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load(path: Path, split: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            row = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{split}:{line_number}: invalid JSON: {exc.msg}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"{split}:{line_number}: each JSONL row must be an object")
        row["_line"] = line_number
        rows.append(row)
    if not rows:
        raise ValueError(f"{split}: split is empty")
    return rows


def validate_family_isolation(paths: dict[str, Path]) -> dict[str, Any]:
    """Validate IDs, conversation groups, content and four family dimensions."""
    if set(paths) != set(SPLITS):
        raise ValueError("paths must contain exactly train, validation and test")

    rows_by_split = {split: _load(paths[split], split) for split in SPLITS}
    ids: dict[str, set[str]] = {}
    groups: dict[str, set[str]] = {}
    contents: dict[str, set[str]] = {}
    families: dict[str, dict[str, set[str]]] = {}

    for split, rows in rows_by_split.items():
        ids[split], groups[split], contents[split] = set(), set(), set()
        families[split] = {dimension: set() for dimension in FAMILY_DIMENSIONS}
        for row in rows:
            line = row["_line"]
            prefix = f"{split}:{line}"
            record_id = row.get("id")
            group_id = row.get("group_id")
            if not isinstance(record_id, str) or not record_id.strip():
                raise ValueError(f"{prefix}: id must be a non-empty string")
            if record_id.startswith("ptbr-v3-") or row.get("dataset_version") == "v3":
                raise ValueError(f"{prefix}: V3 is locked and cannot enter this dataset")
            if record_id in ids[split]:
                raise ValueError(f"{prefix}: duplicate id {record_id}")
            ids[split].add(record_id)
            if not isinstance(group_id, str) or not group_id.strip():
                raise ValueError(f"{prefix}: group_id must be a non-empty string")
            if group_id in groups[split]:
                raise ValueError(f"{prefix}: duplicate group_id {group_id}")
            groups[split].add(group_id)

            messages = row.get("messages")
            if not isinstance(messages, list) or not messages:
                raise ValueError(f"{prefix}: messages must be a non-empty list")
            canonical = json.dumps(messages, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            content_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            if content_hash in contents[split]:
                raise ValueError(f"{prefix}: duplicate conversation content")
            contents[split].add(content_hash)

            family_map = row.get("families")
            if not isinstance(family_map, dict):
                raise ValueError(f"{prefix}: families object is required")
            for dimension in FAMILY_DIMENSIONS:
                family_id = family_map.get(dimension)
                if not isinstance(family_id, str) or not family_id.strip():
                    raise ValueError(f"{prefix}: families.{dimension} must be a non-empty stable ID")
                families[split][dimension].add(family_id.strip())

    for index, left in enumerate(SPLITS):
        for right in SPLITS[index + 1:]:
            shared_ids = ids[left] & ids[right]
            shared_groups = groups[left] & groups[right]
            shared_content = contents[left] & contents[right]
            if shared_ids:
                raise ValueError(f"id leakage between {left} and {right}: {sorted(shared_ids)[:3]}")
            if shared_groups:
                raise ValueError(f"group_id leakage between {left} and {right}: {sorted(shared_groups)[:3]}")
            if shared_content:
                raise ValueError(f"duplicate conversation content between {left} and {right}")
            for dimension in FAMILY_DIMENSIONS:
                shared = families[left][dimension] & families[right][dimension]
                if shared:
                    raise ValueError(
                        f"{dimension} family leakage between {left} and {right}: {sorted(shared)[:3]}"
                    )

    return {
        "status": "FAMILY_ISOLATION_PASSED",
        "splits": {
            split: {
                "records": len(rows_by_split[split]),
                "sha256": _sha256(paths[split]),
                "unique_families": {
                    dimension: len(families[split][dimension])
                    for dimension in FAMILY_DIMENSIONS
                },
            }
            for split in SPLITS
        },
        "family_dimensions_checked": list(FAMILY_DIMENSIONS),
        "v3_reuse": "BLOCKED",
        "limitations": [
            "This is a structural leakage check, not a legal or quality approval.",
            "Human review must approve each response before SFT.",
            "The reserved test split must remain unused for training and model selection.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for split in SPLITS:
        parser.add_argument(f"--{split}", required=True, type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = validate_family_isolation({
        "train": args.train,
        "validation": args.validation,
        "test": args.test,
    })
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
