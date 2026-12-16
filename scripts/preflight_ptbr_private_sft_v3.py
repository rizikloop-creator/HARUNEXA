#!/usr/bin/env python3
"""Strict preflight for the authorized, private-only 1,200-dialogue pt-BR v3 SFT set.

This script does not train and never writes model weights. It verifies the
exact authorization scope, creates a deterministic category-stratified split,
checks every assistant turn for lossless target coverage, and runs one finite
forward pass with the exact base checkpoint and tokenizer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import torch

from training.checkpoint_compat import build_model_for_checkpoint
from training.model import ModelConfig
from training.tokenizer import load_tokenizer
from training.data import EOS_ID
from training.train_sft import (
    IGNORE_INDEX,
    assert_disjoint_splits,
    collate_examples,
    encode_no_eos,
    prepare_conversation_examples,
    sha256_file,
    validate_conversation,
)

AUTHORIZATION_ID = "harunexa-ptbr-instructions-v3-private-only-2026-12-15"
EXPECTED_DATASET_SHA256 = "04a858e542f8a77ffa7ba2aba0916e961364b1f705cebf901103c55913e1d68d"
EXPECTED_BASE_CHECKPOINT_SHA256 = "f641a68aa1bd1ca8c7d6b74b07e90771e8e1deb19057188b5485696b80e53d25"
EXPECTED_REVIEWER = "project_owner_confirmed"
EXPECTED_REVIEW_DATE = "2026-12-15"
EXPECTED_CATEGORIES = {
    "lingua", "matematica", "programacao", "raciocinio", "incerteza", "ciencias",
    "dados", "seguranca", "instrucao", "dialogo", "planejamento", "verificacao",
}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON at {path}:{line_number}") from exc
    return rows


def audit_duplicate_conversations(rows: list[dict[str, Any]]) -> dict[str, Any]:
    exact, normalized, groups = defaultdict(list), defaultdict(list), defaultdict(set)
    for row in rows:
        exact_key = json.dumps(row['messages'], ensure_ascii=False, sort_keys=True, separators=(',', ':'))
        parts = []
        for message in row['messages']:
            value = unicodedata.normalize('NFKC', message['content']).casefold()
            value = re.sub(r'[^\\w]+', ' ', value, flags=re.UNICODE)
            parts.append(message['role'] + ':' + ' '.join(value.split()))
        exact[exact_key].append(row['id'])
        normalized['\\n'.join(parts)].append(row['id'])
        groups[row['group_id']].add(row['category'])
    if any(len(ids) > 1 for ids in exact.values()):
        raise ValueError('exact duplicate conversations detected in full v3 dataset')
    if any(len(ids) > 1 for ids in normalized.values()):
        raise ValueError('normalized duplicate conversations detected in full v3 dataset')
    if any(len(categories) > 1 for categories in groups.values()):
        raise ValueError('group_id reused across categories')
    return {'exact_duplicate_groups': 0, 'normalized_duplicate_groups': 0, 'unique_groups': len(groups)}

def validate_authorization(rows: list[dict[str, Any]], authorization: dict[str, Any], dataset_sha256: str) -> None:
    if authorization.get("authorization_id") != AUTHORIZATION_ID:
        raise PermissionError("unexpected v3 authorization ID")
    dataset_auth = authorization.get("dataset", {})
    if dataset_auth.get("record_count") != 1200:
        raise PermissionError("authorization does not cover exactly 1,200 records")
    if dataset_auth.get("sha256") != EXPECTED_DATASET_SHA256 or dataset_sha256 != EXPECTED_DATASET_SHA256:
        raise PermissionError("dataset SHA-256 does not match the approved v3 authorization")
    if dataset_auth.get("path") != "data/conversations/review_queue/ptbr_instruction_candidates_v3.jsonl":
        raise PermissionError("dataset path is outside the approved authorization scope")
    if dataset_auth.get("id_range") != ["ptbr-v3-0001", "ptbr-v3-1200"]:
        raise PermissionError("dataset ID range does not match the approved scope")

    permissions = authorization.get("permissions", {})
    if permissions.get("internal_private_training") is not True:
        raise PermissionError("internal private training is not authorized")
    if permissions.get("validation_for_internal_private_training") is not True:
        raise PermissionError("private validation is not authorized")
    for key in (
        "commercial_use", "checkpoint_distribution", "public_release_of_dataset",
        "public_release_of_derived_weights", "sublicensing_or_transfer",
    ):
        if permissions.get(key) is not False:
            raise PermissionError(f"restricted permission {key} must remain false")

    review = authorization.get("quality_review", {})
    if review.get("status") != "batch_approved_by_project_owner_request":
        raise PermissionError("unexpected v3 quality-review status")
    if review.get("reviewer") != EXPECTED_REVIEWER or review.get("reviewed_at") != EXPECTED_REVIEW_DATE:
        raise PermissionError("v3 owner authorization reviewer/date mismatch")


def split_by_category(
    rows: list[dict[str, Any]], *, validation_fraction: float = 0.2, seed: int = 42
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split by whole conversation group, retaining every category in both splits."""
    if not 0.05 <= validation_fraction <= 0.4:
        raise ValueError("validation_fraction must be between 0.05 and 0.4")
    grouped: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        category = row.get("category")
        group_id = row.get("group_id")
        if not isinstance(category, str) or not category or not isinstance(group_id, str) or not group_id:
            raise ValueError("each record must have a non-empty category and group_id")
        grouped[category][group_id].append(row)

    validation_groups: set[str] = set()
    category_counts: dict[str, int] = {}
    for category, groups in grouped.items():
        group_ids = sorted(groups)
        if len(group_ids) < 2:
            raise ValueError(f"category {category!r} needs at least two distinct groups")
        validation_count = max(1, min(len(group_ids) - 1, round(len(group_ids) * validation_fraction)))
        ranked = sorted(
            group_ids,
            key=lambda group_id: hashlib.sha256(f"{seed}:{category}:{group_id}".encode("utf-8")).hexdigest(),
        )
        validation_groups.update(ranked[:validation_count])
        category_counts[category] = len(group_ids)

    train_rows = [row for row in rows if row["group_id"] not in validation_groups]
    valid_rows = [row for row in rows if row["group_id"] in validation_groups]
    assert_disjoint_splits(train_rows, valid_rows)
    if set(row["category"] for row in train_rows) != set(grouped):
        raise AssertionError("a category disappeared from the training split")
    if set(row["category"] for row in valid_rows) != set(grouped):
        raise AssertionError("a category disappeared from the validation split")
    return train_rows, valid_rows


def prepare_lossless_windows(
    rows: list[dict[str, Any]], tokenizer: Any, block_size: int, split_name: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    windows_out: list[dict[str, Any]] = []
    coverage: list[dict[str, Any]] = []
    for row in rows:
        messages = row["messages"]
        windows = prepare_conversation_examples(messages, tokenizer, block_size)
        answers = [item["content"] for item in messages if item["role"] == "assistant"]
        response_indices = {item["response_index"] for item in windows}
        if response_indices != set(range(len(answers))):
            raise AssertionError(f"{row['id']}: an assistant turn has no training windows")
        for response_index, answer in enumerate(answers):
            expected_ids = encode_no_eos(answer, tokenizer)
            response_windows = [item for item in windows if item["response_index"] == response_index]
            covered_ids = [token for item in response_windows for token in item["answer_token_ids"]]
            if covered_ids != expected_ids:
                raise AssertionError(f"{row['id']} response {response_index}: answer tokens were lost, duplicated or reordered")
            supervised = [token for item in response_windows for token in item['target_ids'] if token != IGNORE_INDEX]
            if supervised != expected_ids + [EOS_ID]:
                raise AssertionError(f"{row['id']} response {response_index}: loss mask must supervise every answer token once plus one EOS")
            if any(len(item["input_ids"]) > block_size for item in response_windows):
                raise AssertionError(f"{row['id']} response {response_index}: window exceeds model context")
            coverage.append({
                "conversation_id": row["id"],
                "response_index": response_index,
                "split": split_name,
                "answer_tokens": len(expected_ids),
                "windows": len(response_windows),
                "covered_answer_tokens": len(covered_ids),
                "lossless": covered_ids == expected_ids,
            })
        windows_out.extend(windows)
    return windows_out, coverage


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--expected-checkpoint-sha256", default=EXPECTED_BASE_CHECKPOINT_SHA256)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--validation-fraction", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    dataset_sha256 = sha256_file(args.input)
    authorization = json.loads(args.authorization.read_text(encoding="utf-8"))
    if args.expected_checkpoint_sha256.lower() != EXPECTED_BASE_CHECKPOINT_SHA256:
        raise PermissionError("base checkpoint is outside the pinned Gutenberg BPE-2048 candidate")
    base_sha256 = sha256_file(args.checkpoint)
    if base_sha256 != EXPECTED_BASE_CHECKPOINT_SHA256:
        raise ValueError(f"base checkpoint SHA-256 mismatch: {base_sha256}")

    rows = read_jsonl(args.input)
    if len(rows) != 1200:
        raise ValueError(f"expected exactly 1,200 v3 conversations; found {len(rows)}")
    expected_ids = {f"ptbr-v3-{index:04d}" for index in range(1, 1201)}
    ids = [row.get("id") for row in rows]
    if set(ids) != expected_ids or len(set(ids)) != len(ids):
        raise ValueError("dataset IDs must exactly match ptbr-v3-0001..ptbr-v3-1200")
    validate_authorization(rows, authorization, dataset_sha256)

    validated: list[dict[str, Any]] = []
    for line_number, row in enumerate(rows, 1):
        item = validate_conversation(row, line_number)
        if item.get("reviewer") != EXPECTED_REVIEWER or item.get("reviewed_at") != EXPECTED_REVIEW_DATE:
            raise PermissionError(f"{item['id']} reviewer/date does not match v3 authorization")
        if item.get("rights_status") != "user_authorized_synthetic" or item.get("license") != "INTERNAL-PRIVATE-TRAINING":
            raise PermissionError(f"{item['id']} is outside private-only training scope")
        if item.get("training_permission") != "yes" or item.get("commercial_use_permission") != "no":
            raise PermissionError(f"{item['id']} permissions exceed or do not meet the private training scope")
        if item.get("checkpoint_distribution_permission") != "no":
            raise PermissionError(f"{item['id']} permits checkpoint distribution, which is forbidden")
        validated.append(item)

    duplicate_audit = audit_duplicate_conversations(validated)
    category_counts = Counter(row["category"] for row in validated)
    if set(category_counts) != EXPECTED_CATEGORIES or any(count != 100 for count in category_counts.values()):
        raise ValueError(f"v3 category balance differs from the approved 12 x 100 design: {dict(category_counts)}")

    train_rows, valid_rows = split_by_category(
        validated, validation_fraction=args.validation_fraction, seed=args.seed
    )
    with args.checkpoint.open("rb") as stream:
        checkpoint = torch.load(stream, map_location="cpu", weights_only=True)
    if not isinstance(checkpoint, dict) or not {"model_state_dict", "model_config"}.issubset(checkpoint):
        raise ValueError("base checkpoint is missing model_state_dict/model_config")
    config = ModelConfig(**checkpoint["model_config"])
    config.validate()
    tokenizer_metadata = checkpoint.get("tokenizer", {"type": "utf8-byte"})
    tokenizer = load_tokenizer(tokenizer_metadata)
    tokenizer_vocab = getattr(tokenizer, "vocab_size", 257) if tokenizer is not None else 257
    if tokenizer_vocab != config.vocab_size:
        raise ValueError("tokenizer vocabulary does not match the base model")
    if config.vocab_size != 2048 or config.block_size != 220:
        raise ValueError("base model must be the pinned BPE-2048 / context-220 candidate")

    train_windows, train_coverage = prepare_lossless_windows(train_rows, tokenizer, config.block_size, "train")
    valid_windows, valid_coverage = prepare_lossless_windows(valid_rows, tokenizer, config.block_size, "validation")
    answer_coverage = train_coverage + valid_coverage
    expected_responses = sum(sum(message["role"] == "assistant" for message in row["messages"]) for row in validated)
    if len(answer_coverage) != expected_responses or any(not row["lossless"] for row in answer_coverage):
        raise AssertionError("every assistant answer must have complete lossless token coverage")
    if len(train_coverage) + len(valid_coverage) != 3600:
        raise AssertionError("expected complete coverage for all 3,600 assistant responses")

    model, architecture = build_model_for_checkpoint(
        config, checkpoint["model_state_dict"], device=torch.device("cpu")
    )
    if architecture != "rope-rmsnorm-v2":
        raise ValueError(f"unexpected architecture for the base candidate: {architecture}")
    model.eval()
    batch_x, _ = collate_examples(train_windows[:2], torch.device("cpu"))
    with torch.inference_mode():
        logits, _, _ = model(batch_x)
    if not torch.isfinite(logits).all():
        raise RuntimeError("base model produced non-finite logits during SFT preflight")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    train_path = args.output_dir / "ptbr_v3_train.jsonl"
    valid_path = args.output_dir / "ptbr_v3_valid.jsonl"
    train_path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in train_rows), encoding="utf-8")
    valid_path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in valid_rows), encoding="utf-8")

    train_responses = len(train_coverage)
    validation_responses = len(valid_coverage)
    report = {
        "status": "PREFLIGHT_PASSED_NO_TRAINING_PERFORMED",
        "training_started": False,
        "weights_written": False,
        "authorization_id": AUTHORIZATION_ID,
        "authorization_scope": "internal_private_training_and_validation_only",
        "commercial_use": False,
        "checkpoint_distribution": False,
        "public_release_of_dataset": False,
        "public_release_of_derived_weights": False,
        "quality_review_status": authorization["quality_review"]["status"],
        "quality_review_limitation": "Batch approval by project owner; not independently reviewed item by item.",
        "dataset_records": len(validated),
        "dataset_sha256": dataset_sha256,
        "category_counts": dict(sorted(category_counts.items())),
        "duplicate_audit": duplicate_audit,
        "train_conversations": len(train_rows),
        "validation_conversations": len(valid_rows),
        "train_assistant_responses": train_responses,
        "validation_assistant_responses": validation_responses,
        "all_assistant_responses": len(answer_coverage),
        "lossless_answer_count": sum(item["lossless"] for item in answer_coverage),
        "answer_truncations": [],
        "train_windows": len(train_windows),
        "validation_windows": len(valid_windows),
        "answer_coverage": answer_coverage,
        "base_checkpoint_sha256": base_sha256,
        "base_checkpoint_step": checkpoint.get("step"),
        "base_model_architecture": architecture,
        "model_config": config.to_dict(),
        "tokenizer_type": tokenizer_metadata.get("type", "utf8-byte"),
        "tokenizer_vocab_size": tokenizer_vocab,
        "context_block_size": config.block_size,
        "train_split_sha256": sha256_file(train_path),
        "validation_split_sha256": sha256_file(valid_path),
        "forward_pass": "finite_logits",
        "limitations": [
            "The v3 authoring batch has batch-level approval and was not independently reviewed item by item.",
            "The batch is private-only synthetic instruction data; it is not a broad contemporary Portuguese corpus.",
            "SFT loss and validation loss do not prove conversational quality.",
            "Derived weights must remain private and must not be deployed or distributed without a new approval.",
        ],
    }
    (args.output_dir / "preflight-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({key: report[key] for key in (
        "status", "dataset_records", "train_conversations", "validation_conversations",
        "train_assistant_responses", "validation_assistant_responses", "lossless_answer_count",
        "answer_truncations", "train_windows", "validation_windows", "base_checkpoint_sha256",
        "base_model_architecture", "quality_review_limitation",
    )}, ensure_ascii=False))


if __name__ == "__main__":
    main()
