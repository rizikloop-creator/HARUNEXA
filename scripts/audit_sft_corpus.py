#!/usr/bin/env python3
"""Audit pt-BR SFT corpus diversity and family isolation before any training.

This tool never edits examples, labels, authorizations, or checkpoints. It reports
repeated answer templates and refuses a strict preflight when task-family metadata
is absent or a category is too narrow to support an independent validation split.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def normalize(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as stream:
        for line_number, raw in enumerate(stream, 1):
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON at {path}:{line_number}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_number} must be a JSON object")
            rows.append(row)
    if not rows:
        raise ValueError(f"no examples found in {path}")
    return rows


def _assistant_turns(row: dict[str, Any], line_number: int) -> list[tuple[str, str]]:
    messages = row.get("messages")
    if not isinstance(messages, list) or not messages or len(messages) % 2:
        raise ValueError(f"record {line_number} must contain complete user/assistant pairs")
    result: list[tuple[str, str]] = []
    for index in range(0, len(messages), 2):
        user = messages[index]
        assistant = messages[index + 1]
        if not isinstance(user, dict) or user.get("role") != "user":
            raise ValueError(f"record {line_number}: message {index} must be user")
        if not isinstance(assistant, dict) or assistant.get("role") != "assistant":
            raise ValueError(f"record {line_number}: message {index + 1} must be assistant")
        prompt = user.get("content")
        answer = assistant.get("content")
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError(f"record {line_number}: empty user prompt")
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError(f"record {line_number}: empty assistant answer")
        result.append((prompt, answer))
    return result


def audit_rows(
    rows: list[dict[str, Any]],
    *,
    min_unique_answers_per_category: int = 20,
    min_families_per_category: int = 5,
    max_exact_answer_repeats: int = 20,
    max_single_answer_share: float = 0.15,
) -> dict[str, Any]:
    if min_unique_answers_per_category < 1 or min_families_per_category < 2:
        raise ValueError("diversity thresholds must be positive; families require at least two")
    if max_exact_answer_repeats < 1 or not 0 < max_single_answer_share <= 1:
        raise ValueError("answer-repeat thresholds are invalid")

    by_category: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "records": 0,
            "families": set(),
            "missing_family_ids": 0,
            "prompts": set(),
            "answers": Counter(),
            "prefixes": set(),
            "assistant_turns": 0,
            "short_answers_le_10_chars": 0,
            "starts_with_nao": 0,
        }
    )
    missing_family_records: list[str] = []
    total_turns = 0
    total_records = 0

    for line_number, row in enumerate(rows, 1):
        record_id = row.get("id")
        category = row.get("category")
        if not isinstance(record_id, str) or not record_id.strip():
            raise ValueError(f"record {line_number} needs a non-empty id")
        if not isinstance(category, str) or not category.strip():
            raise ValueError(f"record {line_number} needs a non-empty category")
        family_id = row.get("family_id")
        item = by_category[category]
        item["records"] += 1
        total_records += 1
        if not isinstance(family_id, str) or not family_id.strip():
            item["missing_family_ids"] += 1
            missing_family_records.append(record_id)
        else:
            item["families"].add(family_id.strip())

        for prompt, answer in _assistant_turns(row, line_number):
            prompt_norm = normalize(prompt)
            answer_norm = normalize(answer)
            item["prompts"].add(prompt_norm)
            item["answers"][answer_norm] += 1
            item["prefixes"].add(" ".join(re.findall(r"[^\W_]+", answer_norm, flags=re.UNICODE)[:5]))
            item["assistant_turns"] += 1
            total_turns += 1
            if len(answer.strip()) <= 10:
                item["short_answers_le_10_chars"] += 1
            if answer_norm.startswith("não ") or answer_norm == "não":
                item["starts_with_nao"] += 1

    failures: list[dict[str, Any]] = []
    category_report: dict[str, Any] = {}
    for category, item in sorted(by_category.items()):
        answers: Counter[str] = item["answers"]
        unique_answers = len(answers)
        max_repeat = max(answers.values(), default=0)
        most_common_share = max_repeat / max(1, item["assistant_turns"])
        unique_families = len(item["families"])
        stats = {
            "records": item["records"],
            "assistant_turns": item["assistant_turns"],
            "unique_families": unique_families,
            "missing_family_ids": item["missing_family_ids"],
            "unique_user_prompts": len(item["prompts"]),
            "unique_exact_answers": unique_answers,
            "unique_answer_prefixes_5_words": len(item["prefixes"]),
            "max_exact_answer_repeats": max_repeat,
            "max_exact_answer_share": round(most_common_share, 6),
            "short_answers_le_10_chars": item["short_answers_le_10_chars"],
            "starts_with_nao": item["starts_with_nao"],
            "top_repeated_answers": [
                {
                    "answer_sha256": digest(answer),
                    "answer_preview": answer[:120],
                    "count": count,
                }
                for answer, count in answers.most_common(10)
                if count > 1
            ],
        }
        category_report[category] = stats

        if item["missing_family_ids"]:
            failures.append({
                "category": category,
                "gate": "family_id_missing",
                "count": item["missing_family_ids"],
            })
        if unique_families < min_families_per_category:
            failures.append({
                "category": category,
                "gate": "too_few_independent_task_families",
                "observed": unique_families,
                "minimum": min_families_per_category,
            })
        if unique_answers < min_unique_answers_per_category:
            failures.append({
                "category": category,
                "gate": "too_few_unique_assistant_answers",
                "observed": unique_answers,
                "minimum": min_unique_answers_per_category,
            })
        if max_repeat > max_exact_answer_repeats or most_common_share > max_single_answer_share:
            failures.append({
                "category": category,
                "gate": "repeated_answer_template",
                "max_exact_answer_repeats": max_repeat,
                "max_exact_answer_share": round(most_common_share, 6),
                "max_repeats_allowed": max_exact_answer_repeats,
                "max_share_allowed": max_single_answer_share,
            })

    return {
        "audit": "harunexa-sft-corpus-diversity-v1",
        "status": "BLOCKED" if failures else "PASS",
        "record_count": total_records,
        "assistant_turn_count": total_turns,
        "min_unique_answers_per_category": min_unique_answers_per_category,
        "min_families_per_category": min_families_per_category,
        "max_exact_answer_repeats": max_exact_answer_repeats,
        "max_single_answer_share": max_single_answer_share,
        "missing_family_record_count": len(missing_family_records),
        "missing_family_record_ids_sample": missing_family_records[:30],
        "category_count": len(category_report),
        "categories": category_report,
        "failures": failures,
        "decision": (
            "Do not start SFT: add explicit task-family metadata, rebuild independent "
            "family-level train/validation/test splits, and improve category diversity."
            if failures else
            "Diversity preflight passed; source rights authorization and human review remain separate gates."
        ),
    }


def check_split_family_isolation(train_rows: list[dict[str, Any]], valid_rows: list[dict[str, Any]]) -> dict[str, Any]:
    def family_set(rows: list[dict[str, Any]], split: str) -> set[str]:
        missing = [row.get("id", f"{split}-unknown") for row in rows if not isinstance(row.get("family_id"), str) or not row["family_id"].strip()]
        if missing:
            raise ValueError(f"{split} split has {len(missing)} records without family_id")
        return {row["family_id"].strip() for row in rows}

    train_families = family_set(train_rows, "train")
    valid_families = family_set(valid_rows, "validation")
    overlap = sorted(train_families & valid_families)
    if overlap:
        raise ValueError(f"task-family leakage between train and validation: {overlap[:20]}")
    return {
        "train_family_count": len(train_families),
        "validation_family_count": len(valid_families),
        "family_overlap_count": 0,
        "status": "PASS",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="JSONL with id/category/family_id/messages")
    parser.add_argument("--train", type=Path, help="Optional train split for family leakage check")
    parser.add_argument("--valid", type=Path, help="Optional validation split; requires --train")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--min-unique-answers-per-category", type=int, default=20)
    parser.add_argument("--min-families-per-category", type=int, default=5)
    parser.add_argument("--max-exact-answer-repeats", type=int, default=20)
    parser.add_argument("--max-single-answer-share", type=float, default=0.15)
    parser.add_argument("--strict", action="store_true", help="Exit with code 2 when the diversity gate is blocked")
    args = parser.parse_args()
    if bool(args.train) != bool(args.valid):
        parser.error("--train and --valid must be supplied together")

    try:
        rows = read_jsonl(args.input)
        report = audit_rows(
            rows,
            min_unique_answers_per_category=args.min_unique_answers_per_category,
            min_families_per_category=args.min_families_per_category,
            max_exact_answer_repeats=args.max_exact_answer_repeats,
            max_single_answer_share=args.max_single_answer_share,
        )
        if args.train:
            report["split_family_isolation"] = check_split_family_isolation(
                read_jsonl(args.train), read_jsonl(args.valid)
            )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in (
        "status", "record_count", "assistant_turn_count", "missing_family_record_count",
        "category_count", "failures"
    )}, ensure_ascii=False, indent=2))
    if args.strict and report["status"] != "PASS":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
