"""Audit SFT candidate-source templates before a dataset is written.

The audit is read-only. It detects repeated/near-identical prompt templates,
artificial variations, repeated assistant answers/openings and missing provenance
families. It never deletes examples or rewrites original response text.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter, defaultdict
from typing import Any

from training.sft_integrity import _near_duplicate_pairs

FAMILY_DIMENSIONS = ("origin", "authorship", "task", "structure")


def canonical_text(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    value = "".join(
        char for char in unicodedata.normalize("NFKD", value)
        if not unicodedata.combining(char)
    )
    return " ".join(re.findall(r"[a-z0-9]+", value))


def template_signature(value: str) -> str:
    """Remove likely variable slots while retaining the authored prompt skeleton."""
    value = unicodedata.normalize("NFKC", value).casefold()
    value = re.sub(r"`[^`]*`", " <expr> ", value)
    value = re.sub(r"\b(?:len|sum|max|min|count)\s*\([^)]*\)", " <expr> ", value)
    value = re.sub(r"[“”\"'][^“”\"']*[“”\"']", " <quoted> ", value)
    value = re.sub(r"\b(?:caso|variante|pedido|exemplo|versao|versão)\s*#?\s*\d+\b", " <case> ", value)
    value = re.sub(r"\b\d+(?:[.,]\d+)?\b", " <num> ", value)
    value = "".join(
        char for char in unicodedata.normalize("NFKD", value)
        if not unicodedata.combining(char)
    )
    tokens = re.findall(r"[a-z0-9]+|<[^>]+>", value)
    return " ".join(tokens)


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _messages(row: dict[str, Any], index: int) -> list[dict[str, str]]:
    messages = row.get("messages")
    if not isinstance(messages, list) or not messages:
        raise ValueError(f"record {index}: messages must be a non-empty list")
    output: list[dict[str, str]] = []
    expected = "user"
    for turn, message in enumerate(messages, 1):
        if not isinstance(message, dict) or message.get("role") != expected:
            raise ValueError(f"record {index}: message {turn} must have role {expected}")
        text = message.get("content")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"record {index}: message {turn} is empty")
        output.append({"role": expected, "content": text})
        expected = "assistant" if expected == "user" else "user"
    return output


def audit_source_templates(
    rows: list[dict[str, Any]],
    *,
    min_unique_prompt_templates: int = 20,
    min_unique_question_families: int = 20,
    min_unique_answers: int = 20,
    min_families_per_dimension: int = 5,
    max_template_share: float = 0.25,
    max_question_family_share_limit: float = 0.25,
    max_exact_answer_share: float = 0.25,
    max_answer_opening_share: float = 0.25,
) -> dict[str, Any]:
    """Produce aggregate category diagnostics; repeated records stay untouched."""
    if not rows:
        raise ValueError("candidate source contains no records")
    if min(min_unique_prompt_templates, min_unique_question_families, min_unique_answers, min_families_per_dimension) < 1:
        raise ValueError("minimum diversity thresholds must be positive")
    if not all(0 < value <= 1 for value in (
        max_template_share, max_question_family_share_limit, max_exact_answer_share, max_answer_opening_share
    )):
        raise ValueError("maximum concentration thresholds must be in (0, 1]")

    categories: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "record_ids": [],
            "first_questions": Counter(),
            "prompt_templates": Counter(),
            "prompt_openings": Counter(),
            "question_items": [],
            "answers": Counter(),
            "answer_openings": Counter(),
            "families": {dimension: set() for dimension in FAMILY_DIMENSIONS},
            "missing_family_records": 0,
        }
    )
    seen_ids: set[str] = set()

    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f"record {index} must be an object")
        record_id = row.get("id")
        category = row.get("category")
        if not isinstance(record_id, str) or not record_id.strip():
            raise ValueError(f"record {index}: id must be a non-empty string")
        if record_id in seen_ids:
            raise ValueError(f"duplicate record id: {record_id}")
        seen_ids.add(record_id)
        if not isinstance(category, str) or not category.strip():
            raise ValueError(f"record {record_id}: category is required")
        messages = _messages(row, index)
        item = categories[category.strip()]
        item["record_ids"].append(record_id)

        family_map = row.get("families")
        if not isinstance(family_map, dict):
            item["missing_family_records"] += 1
        else:
            for dimension in FAMILY_DIMENSIONS:
                value = family_map.get(dimension)
                if not isinstance(value, str) or not value.strip():
                    item["missing_family_records"] += 1
                    break
                item["families"][dimension].add(value.strip())

        first_user_question = True
        for message in messages:
            if message["role"] == "user":
                question = message["content"]
                canonical_question = canonical_text(question)
                if not canonical_question:
                    raise ValueError(f"record {record_id}: user question normalizes to empty text")
                signature = template_signature(question)
                opening = " ".join(canonical_question.split()[:5])
                if first_user_question:
                    item["first_questions"][canonical_question] += 1
                    first_user_question = False
                item["prompt_templates"][signature] += 1
                item["prompt_openings"][opening] += 1
                item["question_items"].append({
                    "record_id": record_id,
                    "record_ids": [record_id],
                    "canonical": canonical_question,
                    "sha256": _hash(canonical_question),
                    "tokens": set(canonical_question.split()),
                })
            elif message["role"] == "assistant":
                answer = canonical_text(message["content"])
                if not answer:
                    raise ValueError(f"record {record_id}: assistant response normalizes to empty text")
                item["answers"][answer] += 1
                item["answer_openings"][" ".join(answer.split()[:8])] += 1

    failures: list[dict[str, Any]] = []
    report: dict[str, Any] = {}
    for category, item in sorted(categories.items()):
        record_count = len(item["record_ids"])
        answers: Counter[str] = item["answers"]
        templates: Counter[str] = item["prompt_templates"]
        openings: Counter[str] = item["answer_openings"]
        prompt_openings: Counter[str] = item["prompt_openings"]
        # Count normalized exact prompts and near-duplicate paraphrases as
        # connected question families. This prevents superficial wording edits
        # from inflating the source's independent prompt count.
        unique_questions: dict[str, dict[str, Any]] = {}
        question_counts: Counter[str] = Counter()
        for question in item["question_items"]:
            question_counts[question["canonical"]] += 1
            unique_questions.setdefault(question["canonical"], question)
        unique_question_items = list(unique_questions.values())
        near_prompt_pairs = _near_duplicate_pairs(
            unique_question_items, unique_question_items
        )
        question_parent = {
            question: question for question in unique_questions
        }

        def find_question(question: str) -> str:
            parent = question_parent[question]
            if parent != question:
                question_parent[question] = find_question(parent)
            return question_parent[question]

        for pair in near_prompt_pairs:
            first = next(
                (q for q in unique_questions if _hash(q) == pair["left_question_sha256"]),
                None,
            )
            second = next(
                (q for q in unique_questions if _hash(q) == pair["right_question_sha256"]),
                None,
            )
            if first is not None and second is not None:
                left_root, right_root = find_question(first), find_question(second)
                if left_root != right_root:
                    question_parent[right_root] = left_root

        question_family_counts: Counter[str] = Counter()
        for question, count in question_counts.items():
            question_family_counts[find_question(question)] += count
        unique_question_families = len(question_family_counts)
        question_occurrences = sum(question_counts.values())
        max_question_family_share = (
            max(question_family_counts.values(), default=0) / max(1, question_occurrences)
        )
        max_prompt_opening_count = max(prompt_openings.values(), default=0)
        max_template_count = max(templates.values(), default=0)
        max_answer_count = max(answers.values(), default=0)
        max_answer_opening_count = max(openings.values(), default=0)
        family_counts = {
            dimension: len(values)
            for dimension, values in item["families"].items()
        }
        metrics = {
            "records": record_count,
            "first_question_occurrences": sum(item["first_questions"].values()),
            "unique_first_questions": len(item["first_questions"]),
            "user_question_occurrences": question_occurrences,
            "unique_user_questions": len(question_counts),
            "unique_prompt_templates": len(templates),
            "unique_question_families": unique_question_families,
            "max_question_family_share": round(max_question_family_share, 4),
            "max_prompt_template_share": round(max_template_count / max(1, question_occurrences), 4),
            "max_five_word_prompt_opening_share": round(
                max_prompt_opening_count / max(1, question_occurrences), 4
            ),
            "near_duplicate_first_question_pairs": len(near_prompt_pairs),
            "near_duplicate_first_question_pair_hashes": [
                {
                    "left_question_sha256": pair["left_question_sha256"],
                    "right_question_sha256": pair["right_question_sha256"],
                    "left_record_ids": pair["left_record_ids"],
                    "right_record_ids": pair["right_record_ids"],
                }
                for pair in near_prompt_pairs[:30]
            ],
            "assistant_responses": sum(answers.values()),
            "unique_assistant_answers": len(answers),
            "max_exact_answer_share": round(max_answer_count / max(1, sum(answers.values())), 4),
            "max_eight_word_answer_opening_share": round(
                max_answer_opening_count / max(1, sum(answers.values())), 4
            ),
            "family_counts": family_counts,
            "missing_family_records": item["missing_family_records"],
            "top_prompt_templates": [
                {"template_sha256": _hash(template), "count": count}
                for template, count in templates.most_common(5)
            ],
            "top_answer_openings": [
                {"opening_sha256": _hash(opening), "count": count}
                for opening, count in openings.most_common(5)
            ],
            "repeated_exact_first_questions": sum(1 for count in item["first_questions"].values() if count > 1),
        }
        report[category] = metrics

        def fail(gate: str, observed: Any, expected: Any) -> None:
            failures.append({
                "category": category,
                "gate": gate,
                "observed": observed,
                "expected": expected,
            })

        if len(templates) < min_unique_prompt_templates:
            fail("too_few_independent_prompt_templates", len(templates), min_unique_prompt_templates)
        if metrics["unique_assistant_answers"] < min_unique_answers:
            fail("too_few_unique_assistant_answers", metrics["unique_assistant_answers"], min_unique_answers)
        if metrics["unique_question_families"] < min_unique_question_families:
            fail(
                "too_few_independent_question_families",
                metrics["unique_question_families"],
                min_unique_question_families,
            )
        if max_question_family_share > max_question_family_share_limit:
            fail(
                "question_family_concentration",
                metrics["max_question_family_share"],
                max_question_family_share_limit,
            )
        if max_template_count / max(1, question_occurrences) > max_template_share:
            fail("prompt_template_concentration", metrics["max_prompt_template_share"], max_template_share)
        if max_prompt_opening_count / max(1, question_occurrences) > max_template_share:
            fail(
                "prompt_opening_concentration",
                metrics["max_five_word_prompt_opening_share"],
                max_template_share,
            )
        if max_answer_count / max(1, sum(answers.values())) > max_exact_answer_share:
            fail("exact_answer_concentration", metrics["max_exact_answer_share"], max_exact_answer_share)
        if max_answer_opening_count / max(1, sum(answers.values())) > max_answer_opening_share:
            fail("answer_opening_concentration", metrics["max_eight_word_answer_opening_share"], max_answer_opening_share)
        if item["missing_family_records"]:
            fail("missing_or_incomplete_family_metadata", item["missing_family_records"], 0)
        for dimension, count in family_counts.items():
            if count < min_families_per_dimension:
                fail(f"too_few_{dimension}_families", count, min_families_per_dimension)

    return {
        "audit": "harunexa-sft-source-template-audit-v1",
        "status": "BLOCKED" if failures else "PASS",
        "read_only": True,
        "records_preserved": len(rows),
        "categories": report,
        "thresholds": {
            "min_unique_prompt_templates": min_unique_prompt_templates,
            "min_unique_question_families": min_unique_question_families,
            "min_unique_answers": min_unique_answers,
            "min_families_per_dimension": min_families_per_dimension,
            "max_template_share": max_template_share,
            "max_question_family_share": max_question_family_share_limit,
            "max_exact_answer_share": max_exact_answer_share,
            "max_answer_opening_share": max_answer_opening_share,
        },
        "failures": failures,
        "decision": (
            "Do not create or train from this candidate source. Add independently authored, "
            "substantively distinct prompts and original answers with real provenance; do not "
            "manufacture diversity by changing numbers, names, punctuation or case labels."
            if failures else
            "Source-level template diversity passed; independent rights, human review and "
            "train/validation family isolation still remain mandatory."
        ),
    }
