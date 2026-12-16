#!/usr/bin/env python3
"""Fail-closed preflight for the owner-authorized private pt-BR v3 SFT batch."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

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

EXPECTED_COUNT = 1200
EXPECTED_AUTHORIZATION_ID = "harunexa-ptbr-instructions-v3-private-only-2026-12-15"
EXPECTED_REVIEWER = "project_owner_confirmed"
EXPECTED_REVIEW_DATE = "2026-12-15"
EXPECTED_LICENSE = "INTERNAL-PRIVATE-TRAINING"
EXPECTED_RIGHTS = "user_authorized_synthetic"
EXPECTED_CATEGORIES = {
    "lingua", "matematica", "programacao", "raciocinio", "incerteza", "ciencias",
    "dados", "seguranca", "instrucao", "dialogo", "planejamento", "verificacao",
}
EXPECTED_CHECKPOINT_SHA256 = "f641a68aa1bd1ca8c7d6b74b07e90771e8e1deb19057188b5485696b80e53d25"


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON at {path}:{number}") from exc
    return rows


def stratified_split(
    rows: list[dict[str, Any]], *, validation_per_category: int = 10, seed: int = 42
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Select a deterministic holdout from every category without group leakage."""
    if validation_per_category < 1:
        raise ValueError("validation_per_category must be positive")
    categories: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        category = row.get("category")
        if not isinstance(category, str) or not category:
            raise ValueError("every row must have a non-empty category")
        categories.setdefault(category, []).append(row)
    validation_ids: set[str] = set()
    for category, members in sorted(categories.items()):
        if len(members) <= validation_per_category:
            raise ValueError(f"category {category!r} cannot supply the requested holdout")
        ordered = sorted(
            members,
            key=lambda row: hashlib.sha256(
                f"{seed}:{category}:{row['group_id']}".encode("utf-8")
            ).hexdigest(),
        )
        validation_ids.update(row["id"] for row in ordered[:validation_per_category])
    train_rows = [row for row in rows if row["id"] not in validation_ids]
    valid_rows = [row for row in rows if row["id"] in validation_ids]
    assert_disjoint_splits(train_rows, valid_rows)
    return train_rows, valid_rows


def validate_authorization(
    rows: list[dict[str, Any]], dataset_path: Path, auth_path: Path, review_path: Path
) -> dict[str, Any]:
    auth = json.loads(auth_path.read_text(encoding="utf-8"))
    if auth.get("authorization_id") != EXPECTED_AUTHORIZATION_ID:
        raise PermissionError("unexpected v3 authorization ID")
    dataset_meta = auth.get("dataset", {})
    if dataset_meta.get("path") != "data/conversations/review_queue/ptbr_instruction_candidates_v3.jsonl":
        raise PermissionError("authorization does not name the v3 dataset")
    if dataset_meta.get("record_count") != EXPECTED_COUNT or len(rows) != EXPECTED_COUNT:
        raise ValueError(f"expected exactly {EXPECTED_COUNT} authorized records")
    actual_sha = sha256_file(dataset_path)
    if dataset_meta.get("sha256") != actual_sha:
        raise PermissionError("dataset SHA-256 does not match the authorization record")
    if dataset_meta.get("id_range") != ["ptbr-v3-0001", "ptbr-v3-1200"]:
        raise PermissionError("authorization ID range does not match v3 records")

    permissions = auth.get("permissions", {})
    if permissions.get("internal_private_training") is not True or permissions.get("validation_for_internal_private_training") is not True:
        raise PermissionError("private training and validation are not both authorized")
    for key in (
        "commercial_use", "checkpoint_distribution", "public_release_of_dataset",
        "public_release_of_derived_weights", "sublicensing_or_transfer",
    ):
        if permissions.get(key) is not False:
            raise PermissionError(f"restricted permission {key} must remain false")
    if auth.get("license_marker") != EXPECTED_LICENSE or auth.get("rights_status") != EXPECTED_RIGHTS:
        raise PermissionError("authorization license/rights marker mismatch")

    quality = auth.get("quality_review", {})
    if quality.get("status") != "batch_approved_by_project_owner_request":
        raise PermissionError("unexpected v3 review mode")
    if quality.get("reviewer") != EXPECTED_REVIEWER or quality.get("reviewed_at") != EXPECTED_REVIEW_DATE:
        raise PermissionError("v3 owner review metadata mismatch")
    if "não houve leitura humana independente item a item" not in str(quality.get("note", "")).lower():
        raise PermissionError("batch-review limitation must remain explicit")

    expected_ids = {f"ptbr-v3-{number:04d}" for number in range(1, EXPECTED_COUNT + 1)}
    ids = [row.get("id") for row in rows]
    if set(ids) != expected_ids or len(set(ids)) != EXPECTED_COUNT:
        raise ValueError("v3 records must match the exact 0001..1200 ID range")

    review_by_id: dict[str, dict[str, str]] = {}
    with review_path.open("r", encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            record_id = row.get("id", "")
            if not record_id or record_id in review_by_id:
                raise ValueError("review TSV contains a blank or duplicate ID")
            review_by_id[record_id] = row
    if set(review_by_id) != expected_ids:
        raise ValueError("review TSV must contain exactly the 1200 v3 IDs")

    seen_groups: set[str] = set()
    seen_conversations: set[str] = set()
    categories: Counter[str] = Counter()
    validated: list[dict[str, Any]] = []
    criteria = (
        "factual_accuracy", "ptbr_clarity_and_naturalness", "multi_turn_coherence",
        "safety_and_privacy", "evidence_check",
    )
    for number, row in enumerate(rows, 1):
        item = validate_conversation(row, number)
        if item["language"] != "pt-BR" or len(item["messages"]) != 6:
            raise ValueError(f"{item['id']}: expected exactly three complete pt-BR exchanges")
        if item["rights_status"] != EXPECTED_RIGHTS or item["license"] != EXPECTED_LICENSE:
            raise PermissionError(f"{item['id']}: rights marker outside private v3 scope")
        if item["training_permission"] != "yes":
            raise PermissionError(f"{item['id']}: private training permission absent")
        if item["commercial_use_permission"] != "no" or item["checkpoint_distribution_permission"] != "no":
            raise PermissionError(f"{item['id']}: derived weights must remain private")
        if item["rights_evidence_url"] != auth.get("evidence"):
            raise PermissionError(f"{item['id']}: authorization evidence mismatch")
        if item["review_status"] != "approved" or item["reviewer"] != EXPECTED_REVIEWER or item["reviewed_at"] != EXPECTED_REVIEW_DATE:
            raise PermissionError(f"{item['id']}: owner batch-approval metadata mismatch")

        if item["group_id"] in seen_groups:
            raise ValueError(f"duplicate group_id: {item['group_id']}")
        seen_groups.add(item["group_id"])
        canonical = json.dumps(item["messages"], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        if canonical in seen_conversations:
            raise ValueError(f"duplicate conversation: {item['id']}")
        seen_conversations.add(canonical)
        categories[item["category"]] += 1

        review = review_by_id[item["id"]]
        if review.get("group_id") != item["group_id"] or review.get("category") != item["category"]:
            raise ValueError(f"{item['id']}: review TSV identity mismatch")
        if review.get("quality_review_status") != "APPROVED" or review.get("final_decision") != "approved":
            raise PermissionError(f"{item['id']}: TSV batch review decision not approved")
        if review.get("reviewer") != EXPECTED_REVIEWER or review.get("reviewed_at") != EXPECTED_REVIEW_DATE:
            raise PermissionError(f"{item['id']}: TSV reviewer/date mismatch")
        for criterion in criteria:
            if review.get(criterion) != "pass":
                raise PermissionError(f"{item['id']}: TSV criterion {criterion} is not pass")
        validated.append(item)

    if set(categories) != EXPECTED_CATEGORIES or any(count != 100 for count in categories.values()):
        raise ValueError(f"v3 category distribution mismatch: {dict(categories)}")
    return {
        "authorization": auth,
        "dataset_sha256": actual_sha,
        "review_tsv_sha256": sha256_file(review_path),
        "category_counts": dict(sorted(categories.items())),
        "validated_rows": validated,
        "review_mode": "batch approval by project owner; not independent item-by-item human review",
    }


def verify_answer_coverage(
    rows: list[dict[str, Any]], tokenizer: Any, block_size: int
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    all_windows: list[dict[str, Any]] = []
    responses = 0
    target_tokens = 0
    split_answers = 0
    for row in rows:
        answers = [m["content"] for m in row["messages"] if m["role"] == "assistant"]
        windows = prepare_conversation_examples(row["messages"], tokenizer, block_size)
        if {w["response_index"] for w in windows} != set(range(len(answers))):
            raise AssertionError(f"{row['id']}: assistant response windows missing")
        for index, answer in enumerate(answers):
            expected = encode_no_eos(answer, tokenizer)
            selected = sorted(
                (w for w in windows if w["response_index"] == index),
                key=lambda w: w["answer_start"],
            )
            covered = [token for window in selected for token in window["answer_token_ids"]]
            if not expected or covered != expected:
                raise AssertionError(f"{row['id']} response {index}: answer token coverage is not lossless")
            if any(len(w["input_ids"]) > block_size or len(w["target_ids"]) > block_size - 1 for w in selected):
                raise AssertionError(f"{row['id']} response {index}: window exceeds model context")
            target_tokens += len(expected)
            split_answers += int(len(selected) > 1)
            responses += 1
        all_windows.extend(windows)
    return all_windows, {
        "conversations": len(rows),
        "assistant_responses": responses,
        "assistant_answer_tokens": target_tokens,
        "answers_split_into_multiple_windows": split_answers,
        "windows": len(all_windows),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--review-tsv", type=Path, required=True)
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--benchmark", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--expected-checkpoint-sha256", default=EXPECTED_CHECKPOINT_SHA256)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--validation-per-category", type=int, default=10)
    args = parser.parse_args()

    rows = read_jsonl(args.input)
    verified = validate_authorization(rows, args.input, args.authorization, args.review_tsv)
    train_rows, valid_rows = stratified_split(
        verified["validated_rows"], validation_per_category=args.validation_per_category, seed=args.seed
    )
    if len(train_rows) != 1080 or len(valid_rows) != 120:
        raise AssertionError(f"expected 1080/120 split, got {len(train_rows)}/{len(valid_rows)}")

    benchmark_rows = read_jsonl(args.benchmark)
    benchmark_ids = {row.get("id") for row in benchmark_rows}
    if {row["id"] for row in verified["validated_rows"]} & benchmark_ids:
        raise ValueError("private SFT IDs overlap reserved benchmark IDs")
    benchmark_prompts = {row.get("prompt", "").strip() for row in benchmark_rows if isinstance(row.get("prompt"), str)}
    user_prompts = {
        message["content"].strip()
        for row in verified["validated_rows"]
        for message in row["messages"] if message["role"] == "user"
    }
    if benchmark_prompts & user_prompts:
        raise ValueError("exact benchmark prompt leakage detected")

    base_sha = sha256_file(args.checkpoint)
    if base_sha.lower() != args.expected_checkpoint_sha256.lower():
        raise ValueError(f"base checkpoint SHA mismatch: {base_sha}")
    checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    if not isinstance(checkpoint, dict) or not {"model_state_dict", "model_config"}.issubset(checkpoint):
        raise ValueError("checkpoint missing model_state_dict/model_config")
    step = checkpoint.get("step")
    config = ModelConfig(**checkpoint["model_config"])
    config.validate()
    if step != 14750 or config.vocab_size != 2048 or config.block_size != 220:
        raise ValueError(
            f"expected best-validation BPE-2048 checkpoint saved at step 14750 from the 15,000-step run; got step={step}, vocab={config.vocab_size}, context={config.block_size}"
        )
    tokenizer_meta = checkpoint.get("tokenizer", {})
    tokenizer = load_tokenizer(tokenizer_meta)
    tokenizer_vocab = getattr(tokenizer, "vocab_size", None) if tokenizer is not None else 257
    if tokenizer_vocab != config.vocab_size:
        raise ValueError("tokenizer vocabulary does not match candidate")
    model, architecture = build_model_for_checkpoint(
        config, checkpoint["model_state_dict"], device=torch.device("cpu")
    )
    if architecture != "rope-rmsnorm-v2":
        raise ValueError(f"unexpected architecture: {architecture}")
    model.eval()

    train_windows, train_counts = verify_answer_coverage(train_rows, tokenizer, config.block_size)
    valid_windows, valid_counts = verify_answer_coverage(valid_rows, tokenizer, config.block_size)
    if train_counts["assistant_responses"] != 3240 or valid_counts["assistant_responses"] != 360:
        raise AssertionError("expected all 3600 assistant responses in train/validation")
    x, _ = collate_examples(train_windows[:2], torch.device("cpu"))
    with torch.inference_mode():
        logits, _, _ = model(x)
    if not torch.isfinite(logits).all():
        raise RuntimeError("checkpoint forward pass produced non-finite logits")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    train_path = args.output_dir / "ptbr_v3_train.jsonl"
    valid_path = args.output_dir / "ptbr_v3_valid.jsonl"
    train_path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in train_rows), encoding="utf-8")
    valid_path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in valid_rows), encoding="utf-8")
    report = {
        "status": "PREFLIGHT_PASSED_NO_TRAINING_PERFORMED",
        "training_started": False,
        "weights_written": False,
        "dataset_records": len(verified["validated_rows"]),
        "authorization_id": verified["authorization"]["authorization_id"],
        "authorization_scope": "internal_private_training_and_validation_only",
        "commercial_use": False,
        "checkpoint_distribution": False,
        "public_dataset_release": False,
        "review_mode": verified["review_mode"],
        "reviewer": EXPECTED_REVIEWER,
        "reviewed_at": EXPECTED_REVIEW_DATE,
        "dataset_sha256": verified["dataset_sha256"],
        "review_tsv_sha256": verified["review_tsv_sha256"],
        "category_counts": verified["category_counts"],
        "train_conversations": len(train_rows),
        "validation_conversations": len(valid_rows),
        "train_sha256": sha256_file(train_path),
        "validation_sha256": sha256_file(valid_path),
        "train_answer_coverage": train_counts,
        "validation_answer_coverage": valid_counts,
        "answer_truncations": [],
        "exact_benchmark_prompt_overlap": 0,
        "benchmark_used_for_training": False,
        "base_checkpoint_sha256": base_sha,
        "base_checkpoint_step": step,
        "pretraining_run_steps": 15000,
        "base_checkpoint_selection": "best validation snapshot saved at step 14750 from the 15000-step pretraining run",
        "model_architecture": architecture,
        "model_config": config.to_dict(),
        "tokenizer_type": tokenizer_meta.get("type", "unknown"),
        "tokenizer_vocab_size": tokenizer_vocab,
        "context_block_size": config.block_size,
        "forward_pass": "finite_logits",
        "weights_distribution": False,
        "limitations": [
            "V3 has batch approval by owner request; there was no independent human review of every item.",
            "The 1200 conversations are synthetic instruction data, not a broad contemporary Portuguese corpus.",
            "Derived checkpoints remain private; no commercial use or distribution is authorized.",
            "A passed preflight does not establish conversation quality or authorize deployment.",
        ],
    }
    (args.output_dir / "preflight-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
