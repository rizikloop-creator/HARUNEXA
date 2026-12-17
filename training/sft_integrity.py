"""Fail-closed integrity checks for conversational SFT train/validation splits.

No record is deleted or rewritten. Repeated prompts and close variants are retained
and reported; any exact/near prompt or provenance-family leakage across splits
blocks training before model weights are loaded or changed.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from typing import Any

FAMILY_DIMENSIONS = ("origin", "authorship", "task", "structure")
_MIN_FUZZY_TOKENS = 5
_NEAR_JACCARD = 0.84
_NEAR_SEQUENCE = 0.92


def normalize_question(value: str) -> str:
    """Canonicalize punctuation, case, accents and whitespace for exact matching."""
    normalized = unicodedata.normalize("NFKC", value).casefold()
    normalized = "".join(
        char for char in unicodedata.normalize("NFKD", normalized)
        if not unicodedata.combining(char)
    )
    return " ".join(re.findall(r"[a-z0-9]+", normalized, flags=re.IGNORECASE))


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _canonical_messages(messages: list[dict[str, Any]]) -> str:
    normalized = [
        {
            "role": item["role"],
            "content": " ".join(unicodedata.normalize("NFKC", item["content"]).casefold().split()),
        }
        for item in messages
    ]
    return json.dumps(normalized, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _validate_row_metadata(row: dict[str, Any], split: str, index: int) -> dict[str, str]:
    prefix = f"{split} record {index} ({row.get('id', 'unknown')})"
    for field in ("id", "group_id", "source_id"):
        value = row.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{prefix}: {field} must be a stable non-empty string")

    families = row.get("families")
    if not isinstance(families, dict):
        raise ValueError(f"{prefix}: families object is required; classify origin/authorship/task/structure before splitting")
    result: dict[str, str] = {}
    for dimension in FAMILY_DIMENSIONS:
        value = families.get(dimension)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{prefix}: families.{dimension} must be a stable non-empty family ID")
        result[dimension] = value.strip()
    return result


def _questions(rows: list[dict[str, Any]], split: str) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for row in rows:
        messages = row.get("messages")
        if not isinstance(messages, list) or not messages:
            raise ValueError(f"{split} record {row.get('id', 'unknown')}: messages must be a non-empty list")
        for message in messages:
            if not isinstance(message, dict):
                raise ValueError(f"{split} record {row.get('id', 'unknown')}: message must be an object")
            if message.get("role") != "user":
                continue
            prompt = message.get("content")
            if not isinstance(prompt, str) or not prompt.strip():
                raise ValueError(f"{split} record {row.get('id', 'unknown')}: user question must be non-empty text")
            canonical = normalize_question(prompt)
            # Do not lose short but explicit questions such as "Quanto custa?"
            # or "Por quê?". Only discard short conversational acknowledgements.
            tokens = canonical.split()
            is_explicit_question = "?" in prompt or canonical.startswith(
                ("o que ", "quem ", "qual ", "quais ", "como ", "quando ",
                 "onde ", "por que", "quanto ", "quantos ", "quantas ")
            )
            is_acknowledgement = canonical in {
                "oi", "ola", "bom dia", "boa tarde", "boa noite", "ok",
                "certo", "entendi", "sim", "nao", "obrigado", "obrigada",
                "valeu", "blz", "tudo bem",
            }
            if len(tokens) < 3 and not is_explicit_question and is_acknowledgement:
                continue
            if not canonical:
                continue
            result.append({
                "record_id": row["id"],
                "canonical": canonical,
                "sha256": _sha256(canonical),
                "tokens": set(canonical.split()),
            })
    return result


def _unique_questions(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    unique: dict[str, dict[str, Any]] = {}
    for item in items:
        existing = unique.get(item["canonical"])
        if existing is None:
            unique[item["canonical"]] = {
                **item,
                "record_ids": [item["record_id"]],
            }
        elif item["record_id"] not in existing["record_ids"]:
            existing["record_ids"].append(item["record_id"])
    return list(unique.values())


def _near_duplicate_pairs(
    left: list[dict[str, Any]], right: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    pairs: list[dict[str, Any]] = []
    for first_index, first in enumerate(left):
        first_tokens = first["tokens"]
        if len(first_tokens) < _MIN_FUZZY_TOKENS:
            continue
        for second_index, second in enumerate(right):
            if left is right and second_index <= first_index:
                continue
            if first["canonical"] == second["canonical"]:
                continue
            second_tokens = second["tokens"]
            if len(second_tokens) < _MIN_FUZZY_TOKENS:
                continue
            shorter = min(len(first_tokens), len(second_tokens))
            longer = max(len(first_tokens), len(second_tokens))
            if shorter / longer < 0.72:
                continue
            union = first_tokens | second_tokens
            jaccard = len(first_tokens & second_tokens) / max(1, len(union))
            if jaccard < _NEAR_JACCARD:
                continue
            sequence = SequenceMatcher(
                None, first["canonical"], second["canonical"], autojunk=False
            ).ratio()
            if sequence >= _NEAR_SEQUENCE:
                pairs.append({
                    "left_record_ids": first["record_ids"],
                    "right_record_ids": second["record_ids"],
                    "left_question_sha256": first["sha256"],
                    "right_question_sha256": second["sha256"],
                    "token_jaccard": round(jaccard, 4),
                    "sequence_similarity": round(sequence, 4),
                })
    return pairs



def _category_diversity(rows: list[dict[str, Any]], split: str) -> dict[str, Any]:
    """Preserve records and enforce answer, prompt and family diversity per category."""
    minimum_answers = 20 if split == "train" else 5
    minimum_questions = 20 if split == "train" else 5
    minimum_families = 5 if split == "train" else 2
    maximum_answer_share = 0.25 if split == "train" else 0.50
    maximum_prefix_share = 0.25 if split == "train" else 0.50
    maximum_question_share = 0.25 if split == "train" else 0.50
    categories: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "answers": Counter(),
            "questions": set(),
            "question_counts": Counter(),
            "families": {dimension: set() for dimension in FAMILY_DIMENSIONS},
            "assistant_responses": 0,
        }
    )

    for index, row in enumerate(rows, 1):
        category = row.get("category")
        if not isinstance(category, str) or not category.strip():
            raise ValueError(
                f"{split} record {index} ({row.get('id', 'unknown')}): "
                "category is required; category diversity cannot be skipped"
            )
        item = categories[category.strip()]
        for dimension in FAMILY_DIMENSIONS:
            item["families"][dimension].add(row["families"][dimension].strip())

        for message in row["messages"]:
            normalized = normalize_question(message["content"])
            if message["role"] == "user":
                if len(normalized.split()) >= 3:
                    item["questions"].add(normalized)
                    item["question_counts"][normalized] += 1
            elif message["role"] == "assistant":
                if not normalized:
                    raise ValueError(
                        f"{split} record {index}: assistant answer normalizes to empty text"
                    )
                item["answers"][normalized] += 1
                item["assistant_responses"] += 1

    report: dict[str, Any] = {}
    failures: list[str] = []
    for category, item in sorted(categories.items()):
        answers: Counter[str] = item["answers"]
        total = item["assistant_responses"]
        max_answer_share = max(answers.values(), default=0) / max(1, total)
        prefix_counts = Counter()
        for answer, count in answers.items():
            prefix_counts[" ".join(answer.split()[:8])] += count
        max_prefix_share = max(prefix_counts.values(), default=0) / max(1, total)
        question_total = sum(item["question_counts"].values())
        # Collapse close paraphrases into one question family for diversity
        # scoring. This keeps superficial word substitutions from inflating
        # the apparent number of distinct prompts.
        question_items = [
            {
                "canonical": question,
                "sha256": _sha256(question),
                "tokens": set(question.split()),
                "record_ids": [_sha256(question)],
            }
            for question in sorted(item["question_counts"])
        ]
        near_question_pairs = _near_duplicate_pairs(question_items, question_items)
        question_parent = {entry["sha256"]: entry["sha256"] for entry in question_items}

        def find_question(value: str) -> str:
            parent = question_parent[value]
            if parent != value:
                question_parent[value] = find_question(parent)
            return question_parent[value]

        for pair in near_question_pairs:
            left_key = pair["left_record_ids"][0]
            right_key = pair["right_record_ids"][0]
            left_root, right_root = find_question(left_key), find_question(right_key)
            if left_root != right_root:
                question_parent[right_root] = left_root

        question_family_counts: Counter[str] = Counter()
        for question, count in item["question_counts"].items():
            question_family_counts[find_question(_sha256(question))] += count
        max_question_share = (
            max(question_family_counts.values(), default=0) / max(1, question_total)
        )
        unique_answers = len(answers)
        unique_questions = len(item["questions"])
        unique_question_families = len(question_family_counts)
        family_counts = {
            dimension: len(values) for dimension, values in item["families"].items()
        }
        report[category] = {
            "assistant_responses": total,
            "unique_answers": unique_answers,
            "unique_questions": unique_questions,
            "unique_question_families": unique_question_families,
            "near_duplicate_question_pairs": len(near_question_pairs),
            "family_counts": family_counts,
            "max_exact_answer_share": round(max_answer_share, 4),
            "max_eight_word_prefix_share": round(max_prefix_share, 4),
            "max_exact_question_share": round(max_question_share, 4),
            "max_exact_question_repeats": max(item["question_counts"].values(), default=0),
        }

        if unique_answers < minimum_answers:
            failures.append(
                f"{split}/{category}: unique answers {unique_answers} < {minimum_answers}"
            )
        if unique_question_families < minimum_questions:
            failures.append(
                f"{split}/{category}: independent question families "
                f"{unique_question_families} < {minimum_questions} "
                f"(exact prompts: {unique_questions})"
            )
        if max_answer_share > maximum_answer_share:
            failures.append(
                f"{split}/{category}: exact-answer concentration {max_answer_share:.3f} "
                f"> {maximum_answer_share:.3f}"
            )
        if max_prefix_share > maximum_prefix_share:
            failures.append(
                f"{split}/{category}: eight-word-prefix concentration {max_prefix_share:.3f} "
                f"> {maximum_prefix_share:.3f}"
            )
        if max_question_share > maximum_question_share:
            failures.append(
                f"{split}/{category}: exact/near-duplicate question-family concentration "
                f"{max_question_share:.3f} > {maximum_question_share:.3f}"
            )
        for dimension, count in family_counts.items():
            if count < minimum_families:
                failures.append(
                    f"{split}/{category}: {dimension} families {count} < {minimum_families}"
                )

    if failures:
        raise ValueError(
            "SFT category diversity gate blocked training: " + "; ".join(failures[:20])
        )
    return {
        "status": "PASS",
        "categories": report,
        "minimum_unique_answers": minimum_answers,
        "minimum_unique_questions": minimum_questions,
        "minimum_families_per_dimension": minimum_families,
        "maximum_exact_answer_share": maximum_answer_share,
        "maximum_eight_word_prefix_share": maximum_prefix_share,
        "maximum_exact_question_share": maximum_question_share,
    }

def validate_train_validation_splits(
    train_rows: list[dict[str, Any]],
    validation_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """Require independent provenance families and prevent question leakage.

    This function is deliberately read-only. It never drops repeated examples,
    rewrites original answers, or changes split membership.
    """
    if not train_rows or not validation_rows:
        raise ValueError("train and validation splits must both be non-empty")

    per_split: dict[str, dict[str, Any]] = {}
    for split, rows in (("train", train_rows), ("validation", validation_rows)):
        ids: set[str] = set()
        groups: set[str] = set()
        content_hashes: set[str] = set()
        families = {dimension: set() for dimension in FAMILY_DIMENSIONS}
        source_ids: set[str] = set()
        for index, row in enumerate(rows, 1):
            if not isinstance(row, dict):
                raise ValueError(f"{split} record {index} must be an object")
            family_values = _validate_row_metadata(row, split, index)
            record_id = row["id"].strip()
            group_id = row["group_id"].strip()
            if record_id in ids:
                raise ValueError(f"{split}: duplicate id {record_id}")
            # group_id is intentionally allowed to repeat within a split: it
            # identifies related records that must remain together. Only
            # cross-split group overlap is leakage.
            ids.add(record_id)
            groups.add(group_id)
            source_ids.add(row["source_id"].strip())
            for dimension, family_id in family_values.items():
                families[dimension].add(family_id)
            canonical = _canonical_messages(row["messages"])
            content_hashes.add(_sha256(canonical))
        question_items = _questions(rows, split)
        unique_questions = _unique_questions(question_items)
        repeated = [
            {"question_sha256": item["sha256"], "record_ids": item["record_ids"], "count": len(item["record_ids"])}
            for item in unique_questions if len(item["record_ids"]) > 1
        ]
        per_split[split] = {
            "records": len(rows),
            "ids": ids,
            "groups": groups,
            "source_ids": source_ids,
            "content_hashes": content_hashes,
            "families": families,
            "question_items": question_items,
            "unique_questions": unique_questions,
            "repeated_exact_questions": repeated,
        }

    train_categories = {
        row["category"].strip()
        for row in train_rows
        if isinstance(row.get("category"), str) and row["category"].strip()
    }
    validation_categories = {
        row["category"].strip()
        for row in validation_rows
        if isinstance(row.get("category"), str) and row["category"].strip()
    }
    if train_categories != validation_categories:
        raise ValueError(
            "SFT category coverage mismatch: "
            f"missing from train={sorted(validation_categories - train_categories)}, "
            f"missing from validation={sorted(train_categories - validation_categories)}"
        )

    left, right = per_split["train"], per_split["validation"]
    for label, left_values, right_values in (
        ("ID", left["ids"], right["ids"]),
        ("conversation group", left["groups"], right["groups"]),
        ("normalized conversation content", left["content_hashes"], right["content_hashes"]),
    ):
        overlap = left_values & right_values
        if overlap:
            sample = sorted(overlap)[:5]
            raise ValueError(f"train/validation {label} leakage detected: {sample}")

    for dimension in FAMILY_DIMENSIONS:
        overlap = left["families"][dimension] & right["families"][dimension]
        if overlap:
            raise ValueError(
                f"train/validation {dimension} family leakage detected: {sorted(overlap)[:5]}"
            )

    train_question_map = {item["canonical"]: item for item in left["unique_questions"]}
    valid_question_map = {item["canonical"]: item for item in right["unique_questions"]}
    exact_question_overlap = set(train_question_map) & set(valid_question_map)
    if exact_question_overlap:
        examples = sorted(_sha256(value) for value in exact_question_overlap)[:5]
        raise ValueError(
            "train/validation repeated normalized user questions detected "
            f"({len(exact_question_overlap)} question families; SHA-256 sample: {examples})"
        )

    near_cross = _near_duplicate_pairs(left["unique_questions"], right["unique_questions"])
    if near_cross:
        raise ValueError(
            "train/validation near-duplicate question variants detected "
            f"({len(near_cross)} pairs); keep each related question family in one split"
        )

    # Report within-split repetition without deleting or rewriting any record.
    near_train = _near_duplicate_pairs(left["unique_questions"], left["unique_questions"])
    near_validation = _near_duplicate_pairs(right["unique_questions"], right["unique_questions"])
    train_diversity = _category_diversity(train_rows, "train")
    validation_diversity = _category_diversity(validation_rows, "validation")
    dimension_counts = {
        split: {dimension: len(values) for dimension, values in state["families"].items()}
        for split, state in per_split.items()
    }
    return {
        "status": "PASS",
        "read_only": True,
        "records_preserved": {
            "train": len(train_rows),
            "validation": len(validation_rows),
        },
        "family_dimensions_checked": list(FAMILY_DIMENSIONS),
        "unique_family_counts": dimension_counts,
        "category_diversity": {
            "train": train_diversity,
            "validation": validation_diversity,
        },
        "question_integrity": {
            "train_question_occurrences": len(left["question_items"]),
            "validation_question_occurrences": len(right["question_items"]),
            "train_unique_normalized_questions": len(left["unique_questions"]),
            "validation_unique_normalized_questions": len(right["unique_questions"]),
            "train_repeated_exact_question_groups": len(left["repeated_exact_questions"]),
            "validation_repeated_exact_question_groups": len(right["repeated_exact_questions"]),
            "train_repeated_exact_questions": left["repeated_exact_questions"][:100],
            "validation_repeated_exact_questions": right["repeated_exact_questions"][:100],
            "within_train_near_duplicate_pairs": len(near_train),
            "within_validation_near_duplicate_pairs": len(near_validation),
            "cross_split_exact_question_overlaps": 0,
            "cross_split_near_duplicate_pairs": 0,
            "near_duplicate_rule": {
                "minimum_distinct_tokens": _MIN_FUZZY_TOKENS,
                "minimum_token_jaccard": _NEAR_JACCARD,
                "minimum_sequence_similarity": _NEAR_SEQUENCE,
            },
        },
        "decision": (
            "No records were removed. Train/validation passed independent source, "
            "authorship, task, structure, group, exact-question and near-question checks. "
            "Review within-split repeated question groups before training."
        ),
    }
