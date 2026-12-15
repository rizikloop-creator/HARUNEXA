#!/usr/bin/env python3
"""Prepare and preflight the approved 33-dialogue private pt-BR SFT batch.

This command NEVER trains or writes model weights. It creates a deterministic
conversation-group split and verifies authorization, TSV sign-off, tokenizer,
checkpoint compatibility, context fit and a finite forward pass.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import torch

from training.train_sft import (
    assert_disjoint_splits,
    collate_examples,
    encode_no_eos,
    prepare_conversation_examples,
    sha256_file,
    validate_conversation,
)
from training.checkpoint_compat import build_model_for_checkpoint
from training.model import ModelConfig
from training.tokenizer import load_tokenizer

EXPECTED_IDS = {f"ptbr-v2-{i:03d}" for i in range(1, 34)}
EXPECTED_REVIEWER = "project_owner_confirmed"
EXPECTED_REVIEW_DATE = "2026-12-15"


def read_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as stream:
        for n, line in enumerate(stream, 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSON at {path}:{n}") from exc
    return rows


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--review-tsv", type=Path, required=True)
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--expected-checkpoint-sha256", required=True)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    rows = read_jsonl(args.input)
    if len(rows) != 33:
        raise ValueError(f"Expected exactly 33 conversations, found {len(rows)}")
    ids = [r.get("id") for r in rows]
    if set(ids) != EXPECTED_IDS or len(set(ids)) != len(ids):
        raise ValueError("Dataset IDs must match the exact approved ptbr-v2-001..033 set")

    auth = json.loads(args.authorization.read_text(encoding="utf-8"))
    if auth.get("authorization_id") != "harunexa-ptbr-instructions-v2-private-only-2026-12-15":
        raise PermissionError("Unexpected authorization ID")
    if auth.get("dataset", {}).get("record_count") != 33 or set(auth["dataset"].get("ids", [])) != EXPECTED_IDS:
        raise PermissionError("Authorization scope does not exactly match the 33 conversations")
    permissions = auth.get("permissions", {})
    if not (permissions.get("internal_private_training") is True and permissions.get("validation_for_internal_private_training") is True):
        raise PermissionError("Private training and validation are not authorized")
    for key in ("commercial_use", "checkpoint_distribution", "public_release_of_dataset", "public_release_of_derived_weights", "sublicensing_or_transfer"):
        if permissions.get(key) is not False:
            raise PermissionError(f"Restricted permission {key} must remain false")
    quality = auth.get("quality_review", {})
    if quality.get("human_quality_review_approved_records") != 33 or quality.get("reviewer") != EXPECTED_REVIEWER or quality.get("reviewed_at") != EXPECTED_REVIEW_DATE:
        raise PermissionError("Recorded project-owner review does not match expected sign-off")

    with args.review_tsv.open(encoding="utf-8", newline="") as stream:
        review_rows = list(csv.DictReader(stream, delimiter="\t"))
    review_by_id = {r.get("id"): r for r in review_rows}
    if len(review_by_id) != 33 or set(review_by_id) != EXPECTED_IDS:
        raise ValueError("TSV review rows must match all 33 approved IDs exactly")

    validated = []
    for i, row in enumerate(rows, 1):
        validate_conversation(row, i)
        if row.get("review_status") != "approved" or row.get("reviewer") != EXPECTED_REVIEWER or row.get("reviewed_at") != EXPECTED_REVIEW_DATE:
            raise PermissionError(f"{row['id']} lacks the recorded human sign-off")
        if row.get("rights_status") != "user_authorized_synthetic" or row.get("license") != "INTERNAL-PRIVATE-TRAINING":
            raise PermissionError(f"{row['id']} is outside the approved private synthetic scope")
        if row.get("training_permission") != "yes" or row.get("commercial_use_permission") != "no" or row.get("checkpoint_distribution_permission") != "no":
            raise PermissionError(f"{row['id']} has permissions outside private-only training")
        review = review_by_id[row["id"]]
        if review.get("final_decision") != "approved" or review.get("quality_review_status") != "APPROVED":
            raise PermissionError(f"{row['id']} is not approved in the human-review TSV")
        for field in ("factual_accuracy", "ptbr_clarity_and_naturalness", "multi_turn_coherence", "safety_and_privacy", "evidence_check"):
            if review.get(field) != "pass":
                raise PermissionError(f"{row['id']} review criterion {field} is not pass")
        if review.get("reviewer") != EXPECTED_REVIEWER or review.get("reviewed_at") != EXPECTED_REVIEW_DATE:
            raise PermissionError(f"{row['id']} TSV reviewer/date mismatch")
        validated.append(row)

    # Hold out one whole conversation from each of the six largest multi-record categories.
    category_groups: dict[str, list[dict]] = {}
    for row in validated:
        category_groups.setdefault(row["category"], []).append(row)
    eligible = sorted(
        ((len(group), category) for category, group in category_groups.items() if len(group) >= 2),
        key=lambda item: (-item[0], item[1]),
    )
    if len(eligible) < 6:
        raise ValueError("Need at least six categories with two or more conversations for a balanced holdout")
    validation_ids = set()
    for _, category in eligible[:6]:
        candidate = min(
            category_groups[category],
            key=lambda row: sha256_text(f"{args.seed}:{category}:{row['group_id']}"),
        )
        validation_ids.add(candidate["id"])
    train_rows = [r for r in validated if r["id"] not in validation_ids]
    valid_rows = [r for r in validated if r["id"] in validation_ids]
    assert_disjoint_splits(train_rows, valid_rows)
    if len(train_rows) != 27 or len(valid_rows) != 6:
        raise AssertionError("Expected 27 train and 6 validation conversations")

    checkpoint_sha = sha256_file(args.checkpoint)
    if checkpoint_sha != args.expected_checkpoint_sha256.lower():
        raise ValueError(f"Base checkpoint SHA mismatch: got {checkpoint_sha}")
    checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    if not isinstance(checkpoint, dict) or not {"model_state_dict", "model_config"}.issubset(checkpoint):
        raise ValueError("Checkpoint missing model_state_dict/model_config")
    config = ModelConfig(**checkpoint["model_config"])
    config.validate()
    tokenizer_meta = checkpoint.get("tokenizer", {"type": "utf8-byte"})
    tokenizer = load_tokenizer(tokenizer_meta)
    tokenizer_vocab = getattr(tokenizer, "vocab_size", 257) if tokenizer is not None else 257
    if tokenizer_vocab != config.vocab_size:
        raise ValueError("Tokenizer vocabulary does not match checkpoint model config")

    train_examples, valid_examples = [], []
    answer_coverage = []
    response_counts = {"train": 0, "validation": 0}
    for split_name, split_rows, target in (
        ("train", train_rows, train_examples),
        ("validation", valid_rows, valid_examples),
    ):
        for row in split_rows:
            responses = [
                message["content"]
                for message in row["messages"]
                if message["role"] == "assistant"
            ]
            windows = prepare_conversation_examples(
                row["messages"], tokenizer, config.block_size
            )
            response_counts[split_name] += len(responses)
            if {window["response_index"] for window in windows} != set(range(len(responses))):
                raise AssertionError(f"{row['id']}: one or more assistant responses have no windows")
            for response_index, answer in enumerate(responses):
                answer_tokens = encode_no_eos(answer, tokenizer)
                response_windows = [
                    window for window in windows
                    if window["response_index"] == response_index
                ]
                covered = [
                    token
                    for window in response_windows
                    for token in window["answer_token_ids"]
                ]
                if covered != answer_tokens:
                    raise AssertionError(
                        f"{row['id']} response {response_index}: answer token coverage mismatch"
                    )
                if any(len(window["input_ids"]) > config.block_size for window in response_windows):
                    raise AssertionError(
                        f"{row['id']} response {response_index}: window exceeds model context"
                    )
                answer_coverage.append({
                    "id": row["id"], "response_index": response_index,
                    "split": split_name, "answer_tokens": len(answer_tokens),
                    "windows": len(response_windows),
                    "covered_answer_tokens": len(covered),
                    "lossless": covered == answer_tokens,
                })
            target.extend(windows)
    if response_counts != {"train": 81, "validation": 18}:
        raise AssertionError(f"Expected 81 train and 18 validation responses, got {response_counts}")
    if len(answer_coverage) != 99 or any(not item["lossless"] for item in answer_coverage):
        raise AssertionError("all 99 assistant responses must be fully covered without loss")

    model, architecture = build_model_for_checkpoint(config, checkpoint["model_state_dict"], device=torch.device("cpu"))
    model.eval()
    x, y = collate_examples(train_examples[:2], torch.device("cpu"))
    with torch.inference_mode():
        logits, _, _ = model(x)
    if not torch.isfinite(logits).all():
        raise RuntimeError("Checkpoint forward pass produced non-finite logits")
    target_tokens = sum(sum(token != -100 for token in item["target_ids"]) for item in train_examples + valid_examples)
    if target_tokens <= 0:
        raise ValueError("No assistant target tokens survived preprocessing")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    train_path = args.output_dir / "ptbr_train.jsonl"
    valid_path = args.output_dir / "ptbr_valid.jsonl"
    train_text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in train_rows)
    valid_text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in valid_rows)
    train_path.write_text(train_text, encoding="utf-8")
    valid_path.write_text(valid_text, encoding="utf-8")
    report = {
        "status": "PREFLIGHT_PASSED_NO_TRAINING_PERFORMED",
        "training_started": False,
        "weights_written": False,
        "dataset_records": len(validated),
        "train_conversations": len(train_rows),
        "validation_conversations": len(valid_rows),
        "assistant_responses": sum(response_counts.values()),
        "train_assistant_responses": response_counts["train"],
        "validation_assistant_responses": response_counts["validation"],
        "train_group_ids": sorted(r["group_id"] for r in train_rows),
        "validation_group_ids": sorted(r["group_id"] for r in valid_rows),
        "category_counts": dict(Counter(r["category"] for r in validated)),
        "validation_categories": sorted({r["category"] for r in valid_rows}),
        "train_sha256": sha256_file(train_path),
        "validation_sha256": sha256_file(valid_path),
        "base_checkpoint_sha256": checkpoint_sha,
        "base_checkpoint_step": checkpoint.get("step"),
        "model_architecture": architecture,
        "model_config": config.to_dict(),
        "tokenizer_type": tokenizer_meta.get("type", "utf8-byte"),
        "context_block_size": config.block_size,
        "assistant_target_tokens": target_tokens,
        "answer_truncations": [],
        "answer_coverage": answer_coverage,
        "train_windows": len(train_examples),
        "validation_windows": len(valid_examples),
        "forward_pass": "finite_logits",
        "limitations": [
            "33 short dialogues are a pilot set, not a broad language corpus.",
            "Every assistant response is supervised; earlier turns provide context for each response.",
            "The checkpoint is a 120-step synthetic smoke model, not a capable conversational base.",
            "A passed preflight does not establish model quality or justify deployment.",
            "All derived weights remain restricted to internal private use; no distribution or commercial use."
        ],
    }
    (args.output_dir / "preflight-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
