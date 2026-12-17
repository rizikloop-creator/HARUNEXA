"""Build leakage-safe conversational SFT splits without deleting source records.

The input is a reviewed candidate pool, not an already split dataset. Exact and
near-duplicate user prompts, conversation groups, and provenance-family IDs are
joined into indivisible components before assignment to train/validation/test.
All original rows and answer strings are retained; weak categories fail closed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from training.sft_integrity import (
    FAMILY_DIMENSIONS,
    _canonical_messages,
    _category_diversity,
    _near_duplicate_pairs,
    _questions,
    _unique_questions,
    _validate_row_metadata,
    validate_train_validation_splits,
)

SPLIT_RATIOS = {"train": 0.80, "validation": 0.10, "test": 0.10}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_candidate_pool(path: Path) -> list[dict[str, Any]]:
    """Validate permissions and schema while retaining untouched parsed records."""
    from training.train_sft import validate_conversation

    if not path.is_file():
        raise FileNotFoundError(path)
    rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    with path.open("r", encoding="utf-8") as stream:
        for line_number, raw in enumerate(stream, 1):
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"candidate pool line {line_number}: invalid JSON") from exc
            validate_conversation(row, line_number)
            _validate_row_metadata(row, "candidate pool", line_number)
            category = row.get("category")
            if not isinstance(category, str) or not category.strip():
                raise ValueError(
                    f"candidate pool line {line_number}: category is required"
                )
            record_id = row["id"].strip()
            if record_id in seen_ids:
                raise ValueError(f"candidate pool line {line_number}: duplicate id {record_id}")
            seen_ids.add(record_id)
            # Keep the original dictionary and message contents exactly as supplied.
            rows.append(row)
    if not rows:
        raise ValueError("candidate pool is empty")
    return rows


class DisjointSet:
    def __init__(self, values: list[str]) -> None:
        self.parent = {value: value for value in values}
        self.rank = {value: 0 for value in values}

    def find(self, value: str) -> str:
        parent = self.parent[value]
        if parent != value:
            self.parent[value] = self.find(parent)
        return self.parent[value]

    def union(self, first: str, second: str) -> None:
        left, right = self.find(first), self.find(second)
        if left == right:
            return
        if self.rank[left] < self.rank[right]:
            left, right = right, left
        self.parent[right] = left
        if self.rank[left] == self.rank[right]:
            self.rank[left] += 1


def build_leakage_components(
    rows: list[dict[str, Any]],
) -> tuple[list[list[str]], dict[str, Any]]:
    """Join related rows by provenance, group, exact prompt, and near prompt."""
    record_ids = [row["id"].strip() for row in rows]
    if len(set(record_ids)) != len(record_ids):
        raise ValueError("candidate pool contains duplicate record IDs")
    dsu = DisjointSet(record_ids)

    def union_by(values_by_key: dict[str, list[str]]) -> None:
        for members in values_by_key.values():
            if len(members) > 1:
                first = members[0]
                for other in members[1:]:
                    dsu.union(first, other)

    group_members: dict[str, list[str]] = defaultdict(list)
    family_members: dict[str, list[str]] = defaultdict(list)
    content_members: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        record_id = row["id"].strip()
        group_members[row["group_id"].strip()].append(record_id)
        canonical_content = _canonical_messages(row["messages"])
        content_hash = hashlib.sha256(canonical_content.encode("utf-8")).hexdigest()
        content_members[content_hash].append(record_id)
        families = row["families"]
        for dimension in FAMILY_DIMENSIONS:
            family_members[f"{dimension}:{families[dimension].strip()}"].append(record_id)
    union_by(group_members)
    union_by(family_members)
    union_by(content_members)

    question_items = _questions(rows, "candidate pool")
    unique_questions = _unique_questions(question_items)
    question_occurrences: Counter[str] = Counter()
    question_record_ids: dict[str, set[str]] = defaultdict(set)
    for item in question_items:
        question_occurrences[item["canonical"]] += 1
        question_record_ids[item["canonical"]].add(item["record_id"])
    exact_groups = [
        {
            "question_sha256": hashlib.sha256(question.encode("utf-8")).hexdigest(),
            "record_ids": sorted(question_record_ids[question]),
            "count": count,
        }
        for question, count in sorted(question_occurrences.items())
        if count > 1
    ]
    for item in unique_questions:
        members = item["record_ids"]
        for other in members[1:]:
            dsu.union(members[0], other)

    near_pairs = _near_duplicate_pairs(unique_questions, unique_questions)
    for pair in near_pairs:
        left = pair["left_record_ids"]
        right = pair["right_record_ids"]
        for first in left:
            for second in right:
                if first != second:
                    dsu.union(first, second)

    components: dict[str, list[str]] = defaultdict(list)
    for record_id in record_ids:
        components[dsu.find(record_id)].append(record_id)
    ordered = [
        sorted(members)
        for members in components.values()
    ]
    ordered.sort(key=lambda members: (len(members), members[0]))
    report = {
        "records": len(rows),
        "leakage_component_count": len(ordered),
        "exact_duplicate_question_groups": exact_groups,
        "near_duplicate_question_pair_count": len(near_pairs),
        "group_id_link_count": sum(len(values) - 1 for values in group_members.values() if len(values) > 1),
        "family_link_count": sum(len(values) - 1 for values in family_members.values() if len(values) > 1),
        "exact_conversation_duplicate_groups": sum(1 for values in content_members.values() if len(values) > 1),
        "all_records_assigned_once": sum(len(group) for group in ordered) == len(rows),
    }
    return ordered, report


def assign_components(
    rows: list[dict[str, Any]],
    components: list[list[str]],
    *,
    seed: int = 42,
) -> dict[str, list[str]]:
    """Deterministically balance whole components; never split a leakage family."""
    by_id = {row["id"].strip(): row for row in rows}
    totals_by_category = Counter(row["category"].strip() for row in rows)
    target_total = {
        split: len(rows) * ratio for split, ratio in SPLIT_RATIOS.items()
    }
    target_category = {
        split: {
            category: count * ratio
            for category, count in totals_by_category.items()
        }
        for split, ratio in SPLIT_RATIOS.items()
    }
    counts = Counter()
    categories = {
        split: Counter()
        for split in SPLIT_RATIOS
    }
    assignments = {split: [] for split in SPLIT_RATIOS}

    def stable_key(members: list[str]) -> str:
        payload = str(seed) + "\0" + "\0".join(members)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    ordered = sorted(
        components,
        key=lambda members: (-len(members), stable_key(members)),
    )
    for members in ordered:
        component_categories = Counter(
            by_id[record_id]["category"].strip()
            for record_id in members
        )
        size = len(members)

        def score(candidate: str) -> float:
            total_score = 0.0
            for split in SPLIT_RATIOS:
                projected = counts[split] + (size if split == candidate else 0)
                target = target_total[split]
                total_score += ((projected - target) / max(1.0, target)) ** 2
                for category, category_total in totals_by_category.items():
                    projected_category = categories[split][category]
                    if split == candidate:
                        projected_category += component_categories[category]
                    category_target = target_category[split][category]
                    total_score += (
                        (projected_category - category_target)
                        / max(1.0, category_target)
                    ) ** 2
            return total_score

        selected = min(SPLIT_RATIOS, key=lambda split: (score(split), list(SPLIT_RATIOS).index(split)))
        assignments[selected].extend(members)
        counts[selected] += size
        categories[selected].update(component_categories)

    return assignments


def _cross_split_family_check(
    rows_by_split: dict[str, list[dict[str, Any]]]
) -> None:
    state: dict[str, dict[str, set[str]]] = {}
    for split, rows in rows_by_split.items():
        state[split] = {
            "ids": {row["id"].strip() for row in rows},
            "groups": {row["group_id"].strip() for row in rows},
            "content": {
                hashlib.sha256(
                    json.dumps(
                        row["messages"],
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                    ).encode("utf-8")
                ).hexdigest()
                for row in rows
            },
        }
        for dimension in FAMILY_DIMENSIONS:
            state[split][dimension] = {
                row["families"][dimension].strip() for row in rows
            }

    split_names = list(rows_by_split)
    for i, left in enumerate(split_names):
        for right in split_names[i + 1:]:
            for field in ("ids", "groups", "content", *FAMILY_DIMENSIONS):
                overlap = state[left][field] & state[right][field]
                if overlap:
                    raise ValueError(
                        f"{field} leakage between {left} and {right}: {sorted(overlap)[:5]}"
                    )


def _cross_split_question_check(
    rows_by_split: dict[str, list[dict[str, Any]]]
) -> None:
    """Independently verify no exact or near-question variant crosses any split."""
    split_names = list(rows_by_split)
    question_sets = {
        split: _unique_questions(_questions(rows, split))
        for split, rows in rows_by_split.items()
    }
    for index, left in enumerate(split_names):
        for right in split_names[index + 1:]:
            left_map = {item["canonical"]: item for item in question_sets[left]}
            right_map = {item["canonical"]: item for item in question_sets[right]}
            exact = set(left_map) & set(right_map)
            if exact:
                raise ValueError(
                    f"exact normalized question leakage between {left} and {right}: "
                    f"{len(exact)} question families"
                )
            near = _near_duplicate_pairs(question_sets[left], question_sets[right])
            if near:
                raise ValueError(
                    f"near-duplicate question leakage between {left} and {right}: "
                    f"{len(near)} pairs"
                )


def prepare_sft_splits(
    input_path: Path,
    output_dir: Path,
    *,
    seed: int = 42,
) -> dict[str, Any]:
    """Create a new immutable split directory only after every gate has passed."""
    if output_dir.exists():
        raise FileExistsError(
            f"output directory already exists; choose a new path to avoid overwriting: {output_dir}"
        )
    rows = read_candidate_pool(input_path)
    components, root_cause_report = build_leakage_components(rows)
    assignments = assign_components(rows, components, seed=seed)
    by_id = {row["id"].strip(): row for row in rows}
    rows_by_split = {
        split: [by_id[record_id] for record_id in record_ids]
        for split, record_ids in assignments.items()
    }
    empty_splits = [split for split, split_rows in rows_by_split.items() if not split_rows]
    if empty_splits:
        raise ValueError(f"family-level assignment produced empty splits: {empty_splits}")

    source_categories = {
        row["category"].strip()
        for row in rows
        if isinstance(row.get("category"), str) and row["category"].strip()
    }
    for split, split_rows in rows_by_split.items():
        split_categories = {
            row["category"].strip()
            for row in split_rows
            if isinstance(row.get("category"), str) and row["category"].strip()
        }
        missing_categories = sorted(source_categories - split_categories)
        if missing_categories:
            raise ValueError(
                f"{split} split is missing source categories: {missing_categories}"
            )

    _cross_split_family_check(rows_by_split)
    _cross_split_question_check(rows_by_split)
    # The same pairwise exact/near question checks used by the trainer are applied
    # before writing any data. The training and validation checks also enforce
    # category-level minima and concentration limits.
    integrity = validate_train_validation_splits(
        rows_by_split["train"], rows_by_split["validation"]
    )
    test_diversity = _category_diversity(rows_by_split["test"], "validation")
    integrity["test_category_diversity"] = test_diversity

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    temp_dir = Path(tempfile.mkdtemp(prefix=".harunexa-sft-splits-", dir=output_dir.parent))
    try:
        output_meta: dict[str, Any] = {}
        for split, split_rows in rows_by_split.items():
            path = temp_dir / f"{split}.jsonl"
            content = "".join(
                json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
                for row in split_rows
            )
            path.write_text(content, encoding="utf-8", newline="\n")
            output_meta[split] = {
                "records": len(split_rows),
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
            }
        manifest = {
            "schema": "harunexa-private-sft-family-split-v1",
            "seed": seed,
            "source_file_sha256": sha256_file(input_path),
            "source_records": len(rows),
            "records_preserved": sum(len(items) for items in rows_by_split.values()) == len(rows),
            "split_ratios_requested": SPLIT_RATIOS,
            "splits": output_meta,
            "root_cause_audit": root_cause_report,
            "integrity": integrity,
            "training_started": False,
            "checkpoints_modified": False,
        }
        (temp_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temp_dir.rename(output_dir)
    except Exception:
        if temp_dir.exists():
            for path in temp_dir.iterdir():
                path.unlink()
            temp_dir.rmdir()
        raise

    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Approved, family-annotated candidate pool JSONL")
    parser.add_argument("--output-dir", required=True, type=Path, help="New directory; existing directories are never overwritten")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    report = prepare_sft_splits(args.input, args.output_dir, seed=args.seed)
    print(json.dumps({
        "source_records": report["source_records"],
        "records_preserved": report["records_preserved"],
        "splits": report["splits"],
        "leakage_component_count": report["root_cause_audit"]["leakage_component_count"],
        "exact_duplicate_question_groups": len(report["root_cause_audit"]["exact_duplicate_question_groups"]),
        "near_duplicate_question_pair_count": report["root_cause_audit"]["near_duplicate_question_pair_count"],
        "training_started": report["training_started"],
        "checkpoints_modified": report["checkpoints_modified"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
