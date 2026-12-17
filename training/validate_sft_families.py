"""Fail-closed family and repetition audit for an independent SFT dataset."""
from __future__ import annotations

import argparse
import hashlib
import json
import unicodedata
from collections import Counter, defaultdict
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


def normalize_text(value: str) -> str:
    """Normalize for exact duplicate detection without removing meaningful words."""
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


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


def _validate_messages(row: dict[str, Any], prefix: str) -> list[tuple[str, str]]:
    messages = row.get("messages")
    if not isinstance(messages, list) or len(messages) < 2 or len(messages) % 2:
        raise ValueError(f"{prefix}: messages must contain complete user/assistant pairs")
    pairs: list[tuple[str, str]] = []
    for index in range(0, len(messages), 2):
        user, assistant = messages[index], messages[index + 1]
        if not isinstance(user, dict) or user.get("role") != "user":
            raise ValueError(f"{prefix}: messages[{index}] must be a user turn")
        if not isinstance(assistant, dict) or assistant.get("role") != "assistant":
            raise ValueError(f"{prefix}: messages[{index + 1}] must be an assistant turn")
        q, a = user.get("content"), assistant.get("content")
        if not isinstance(q, str) or not q.strip() or not isinstance(a, str) or not a.strip():
            raise ValueError(f"{prefix}: every user/assistant turn must contain non-empty text")
        pairs.append((q.strip(), a.strip()))
    return pairs


def validate_family_isolation(
    paths: dict[str, Path], *, max_exact_qa_frequency: int = 5, max_prompt_family_frequency: int = 5
) -> dict[str, Any]:
    """Check IDs/groups/content/families/prompt families and repetitive QA pairs."""
    if set(paths) != set(SPLITS):
        raise ValueError("paths must contain exactly train, validation and test")
    if max_exact_qa_frequency < 1:
        raise ValueError("max_exact_qa_frequency must be positive")
    if max_prompt_family_frequency < 1:
        raise ValueError("max_prompt_family_frequency must be positive")

    rows_by_split = {split: _load(paths[split], split) for split in SPLITS}
    ids: dict[str, set[str]] = {}
    groups: dict[str, set[str]] = {}
    contents: dict[str, set[str]] = {}
    families: dict[str, dict[str, set[str]]] = {}
    prompt_families: dict[str, set[str]] = {}
    prompt_family_counts: dict[str, Counter[str]] = {}
    qa_counts: dict[str, Counter[tuple[str, str]]] = {}
    stats: dict[str, dict[str, Any]] = {}

    for split, rows in rows_by_split.items():
        ids[split], groups[split], contents[split] = set(), set(), set()
        families[split] = {dimension: set() for dimension in FAMILY_DIMENSIONS}
        prompt_families[split] = set()
        prompt_family_counts[split] = Counter()
        qa_counts[split] = Counter()
        category_answers: dict[str, list[int]] = defaultdict(list)
        short_answers = 0
        assistant_turns = 0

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
            pairs = _validate_messages(row, prefix)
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

            row_prompt_families = row.get("prompt_family_ids")
            if not isinstance(row_prompt_families, list) or len(row_prompt_families) != len(pairs):
                raise ValueError(
                    f"{prefix}: prompt_family_ids must contain exactly one stable ID per user/assistant turn"
                )
            if any(not isinstance(value, str) or not value.strip() for value in row_prompt_families):
                raise ValueError(f"{prefix}: every prompt_family_ids item must be a non-empty stable ID")
            for family_id in row_prompt_families:
                family_id = family_id.strip()
                prompt_families[split].add(family_id)
                prompt_family_counts[split][family_id] += 1

            category = row.get("category", "__uncategorized__")
            if not isinstance(category, str) or not category.strip():
                raise ValueError(f"{prefix}: category must be a non-empty string")
            for question, answer in pairs:
                qa_counts[split][(normalize_text(question), normalize_text(answer))] += 1
                category_answers[category].append(len(answer))
                short_answers += len(answer) <= 10
                assistant_turns += 1

        over_limit = [
            {"frequency": frequency, "question": question, "answer": answer}
            for (question, answer), frequency in qa_counts[split].most_common(20)
            if frequency > max_exact_qa_frequency
        ]
        if over_limit:
            sample = [
                {"frequency": item["frequency"], "question": item["question"][:100]}
                for item in over_limit[:5]
            ]
            raise ValueError(
                f"{split}: exact question/answer pair frequency exceeds "
                f"{max_exact_qa_frequency}; review duplicated prompt families: {sample}"
            )

        overused_prompt_families = [
            {"family_id": family_id, "frequency": frequency}
            for family_id, frequency in prompt_family_counts[split].most_common(20)
            if frequency > max_prompt_family_frequency
        ]
        if overused_prompt_families:
            raise ValueError(
                f"{split}: prompt-family frequency exceeds {max_prompt_family_frequency}; "
                f"split or curate repeated prompt families: {overused_prompt_families[:5]}"
            )

        stats[split] = {
            "records": len(rows),
            "assistant_turns": assistant_turns,
            "unique_exact_qa_pairs": len(qa_counts[split]),
            "duplicate_exact_qa_occurrences": sum(
                frequency - 1 for frequency in qa_counts[split].values() if frequency > 1
            ),
            "max_exact_qa_frequency": max(qa_counts[split].values(), default=0),
            "prompt_family_count": len(prompt_families[split]),
            "max_prompt_family_frequency": max(prompt_family_counts[split].values(), default=0),
            "answers_le_10_chars": short_answers,
            "answer_length_by_category": {
                category: {
                    "count": len(lengths),
                    "median_chars": sorted(lengths)[len(lengths) // 2],
                    "minimum_chars": min(lengths),
                }
                for category, lengths in sorted(category_answers.items())
            },
            "sha256": _sha256(paths[split]),
            "unique_families": {
                dimension: len(families[split][dimension])
                for dimension in FAMILY_DIMENSIONS
            },
        }

    for index, left in enumerate(SPLITS):
        for right in SPLITS[index + 1:]:
            shared_ids = ids[left] & ids[right]
            shared_groups = groups[left] & groups[right]
            shared_content = contents[left] & contents[right]
            shared_prompts = prompt_families[left] & prompt_families[right]
            shared_qa = set(qa_counts[left]) & set(qa_counts[right])
            if shared_ids:
                raise ValueError(f"id leakage between {left} and {right}: {sorted(shared_ids)[:3]}")
            if shared_groups:
                raise ValueError(f"group_id leakage between {left} and {right}: {sorted(shared_groups)[:3]}")
            if shared_content:
                raise ValueError(f"duplicate conversation content between {left} and {right}")
            if shared_prompts:
                raise ValueError(
                    f"prompt family leakage between {left} and {right}: {sorted(shared_prompts)[:3]}"
                )
            if shared_qa:
                raise ValueError(f"exact question/answer leakage between {left} and {right}")

            for dimension in FAMILY_DIMENSIONS:
                shared = families[left][dimension] & families[right][dimension]
                if shared:
                    raise ValueError(
                        f"{dimension} family leakage between {left} and {right}: {sorted(shared)[:3]}"
                    )

    return {
        "status": "FAMILY_AND_QUALITY_ISOLATION_PASSED",
        "splits": stats,
        "family_dimensions_checked": list(FAMILY_DIMENSIONS),
        "prompt_families_checked": True,
        "max_exact_qa_frequency": max_exact_qa_frequency,
        "max_prompt_family_frequency": max_prompt_family_frequency,
        "v3_reuse": "BLOCKED",
        "limitations": [
            "This is a structural/repetition check, not a legal or human quality approval.",
            "Every response still needs human review and source-level rights approval.",
            "The reserved test split must remain unused for training and model selection.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for split in SPLITS:
        parser.add_argument(f"--{split}", required=True, type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-exact-qa-frequency", type=int, default=5)
    parser.add_argument("--max-prompt-family-frequency", type=int, default=5)
    args = parser.parse_args()
    report = validate_family_isolation(
        {"train": args.train, "validation": args.validation, "test": args.test},
        max_exact_qa_frequency=args.max_exact_qa_frequency,
        max_prompt_family_frequency=args.max_prompt_family_frequency,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
