"""Supervised fine-tuning for approved Portuguese-Brazilian conversations.

This starts from an existing HARUNEXA checkpoint and writes a NEW checkpoint.
Prompt tokens are masked so loss is calculated only on assistant responses.
The loader refuses records without explicit rights and human-review approval.
"""
from __future__ import annotations

import argparse
import hashlib
from collections import Counter, defaultdict
import json
import math
import os
import random
import re
import unicodedata
import tempfile
import time
from datetime import date
from pathlib import Path
from typing import Any

import torch
import torch.nn.functional as F

from training.chat_format import encode_bounded_prompt
from training.data import BYTE_OFFSET, EOS_ID
from training.model import ModelConfig
from training.checkpoint_compat import build_model_for_checkpoint, forward_with_optional_cache
from training.tokenizer import load_tokenizer

IGNORE_INDEX = -100
ALLOWED_LICENSES = {"CC0-1.0", "Public-Domain", "INTERNAL-PRIVATE-TRAINING"}
REQUIRED_FIELDS = {
    "id", "group_id", "language", "messages", "source_id", "license", "rights_status",
    "rights_evidence_url", "training_permission", "commercial_use_permission",
    "checkpoint_distribution_permission", "attribution_obligations", "review_status",
    "reviewer", "reviewed_at",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_conversation(row: Any, line_number: int = 1) -> dict[str, Any]:
    """Validate one conversation, the pt-BR schema and its rights gate."""
    prefix = f"line {line_number}: "
    if not isinstance(row, dict):
        raise ValueError(prefix + "record must be a JSON object")
    missing = sorted(REQUIRED_FIELDS - row.keys())
    if missing:
        raise ValueError(prefix + "missing fields: " + ", ".join(missing))
    for field in ("id", "group_id", "source_id", "license", "rights_status", "reviewer", "reviewed_at", "attribution_obligations"):
        if not _nonempty(row.get(field)):
            raise ValueError(prefix + f"{field} must be non-empty text")
    if row["language"] != "pt-BR":
        raise ValueError(prefix + "language must be pt-BR")
    if row["license"] not in ALLOWED_LICENSES:
        raise ValueError(prefix + f"license must be one of {sorted(ALLOWED_LICENSES)}")
    if row["rights_status"] not in {"verified_public_domain", "verified_license", "user_authorized_synthetic"}:
        raise ValueError(prefix + "rights_status must be verified_public_domain, verified_license or user_authorized_synthetic")
    private_synthetic = row["rights_status"] == "user_authorized_synthetic"
    if private_synthetic and row["license"] != "INTERNAL-PRIVATE-TRAINING":
        raise ValueError(prefix + "user-authorized synthetic data must use INTERNAL-PRIVATE-TRAINING")
    if row["review_status"] != "approved":
        raise ValueError(prefix + "review_status must be approved")
    if row["training_permission"] != "yes":
        raise ValueError(prefix + "training_permission must be yes")
    if private_synthetic:
        if row["commercial_use_permission"] != "no" or row["checkpoint_distribution_permission"] != "no":
            raise ValueError(prefix + "private synthetic authorization forbids commercial use and checkpoint distribution")
        evidence = row["rights_evidence_url"]
        if not isinstance(evidence, str) or not evidence.startswith("user-authorization:"):
            raise ValueError(prefix + "private synthetic data requires a recorded user authorization")
    else:
        for field in ("commercial_use_permission", "checkpoint_distribution_permission"):
            if row[field] != "yes":
                raise ValueError(prefix + f"{field} must be yes")
        evidence = row["rights_evidence_url"]
        if not isinstance(evidence, str) or not evidence.startswith("https://"):
            raise ValueError(prefix + "rights_evidence_url must be an HTTPS URL")
    try:
        date.fromisoformat(row["reviewed_at"])
    except (TypeError, ValueError) as exc:
        raise ValueError(prefix + "reviewed_at must be an ISO date") from exc

    messages = row["messages"]
    if not isinstance(messages, list) or len(messages) < 2:
        raise ValueError(prefix + "messages must contain at least one user/assistant exchange")
    expected = "user"
    normalized: list[dict[str, str]] = []
    for index, item in enumerate(messages):
        if not isinstance(item, dict):
            raise ValueError(prefix + f"messages[{index}] must be an object")
        role, content = item.get("role"), item.get("content")
        if role not in {"user", "assistant"}:
            raise ValueError(prefix + f"messages[{index}].role must be user or assistant")
        if role != expected:
            raise ValueError(prefix + "messages must alternate user and assistant, starting with user")
        if not _nonempty(content):
            raise ValueError(prefix + f"messages[{index}].content must be non-empty text")
        normalized.append({"role": role, "content": content.strip()})
        expected = "assistant" if role == "user" else "user"
    if normalized[-1]["role"] != "assistant":
        raise ValueError(prefix + "the final message must be an assistant response")
    return {**row, "messages": normalized}


def load_sft_examples(path: Path) -> list[dict[str, Any]]:
    examples: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_conversations: set[str] = set()
    with path.open("r", encoding="utf-8") as stream:
        for line_number, raw in enumerate(stream, start=1):
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {line_number}: invalid JSON") from exc
            example = validate_conversation(row, line_number)
            canonical = json.dumps(example["messages"], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            if example["id"] in seen_ids:
                raise ValueError(f"line {line_number}: duplicate id {example['id']}")
            if canonical in seen_conversations:
                raise ValueError(f"line {line_number}: duplicate conversation")
            seen_ids.add(example["id"])
            seen_conversations.add(canonical)
            examples.append(example)
    if not examples:
        raise ValueError(f"no approved conversations found in {path}")
    return examples


def assert_disjoint_splits(train: list[dict[str, Any]], valid: list[dict[str, Any]]) -> None:
    train_ids = {row["id"] for row in train}
    valid_ids = {row["id"] for row in valid}
    if train_ids & valid_ids:
        raise ValueError("train/validation ID leakage detected")
    train_groups = {row["group_id"] for row in train}
    valid_groups = {row["group_id"] for row in valid}
    if train_groups & valid_groups:
        raise ValueError("conversation group leakage between train and validation")
    train_text = {json.dumps(row["messages"], ensure_ascii=False, sort_keys=True, separators=(",", ":")) for row in train}
    valid_text = {json.dumps(row["messages"], ensure_ascii=False, sort_keys=True, separators=(",", ":")) for row in valid}
    if train_text & valid_text:
        raise ValueError("exact conversation leakage between train and validation")


def encode_no_eos(text: str, tokenizer: Any) -> list[int]:
    if tokenizer is not None:
        return tokenizer.encode(text, add_eos=False)
    return [byte + BYTE_OFFSET for byte in text.encode("utf-8")]


def prepare_examples(messages: list[dict[str, str]], tokenizer: Any, block_size: int) -> list[dict[str, list[int]]]:
    """Create lossless answer windows; each answer token is supervised exactly once."""
    if block_size < 8:
        raise ValueError("block_size must be at least 8")
    if not messages or messages[-1].get("role") != "assistant":
        raise ValueError("messages must end with an assistant response")
    encode = lambda value: encode_no_eos(value, tokenizer)
    answer_ids = encode_no_eos(messages[-1]["content"], tokenizer)
    if not answer_ids:
        raise ValueError("assistant response must encode to tokens")
    # When the whole answer and the EOS token fit, use the same prompt budget
    # inference would have left over. Longer answers keep a smaller prompt so
    # every target token still lands in a window.
    single_window_budget = block_size - len(answer_ids) - 1
    if single_window_budget >= 4:
        prompt_budget = single_window_budget
    else:
        prompt_budget = max(4, min(block_size // 3, block_size - 4))
    prompt_ids = encode_bounded_prompt(messages[:-1], encode, prompt_budget, byte_level=tokenizer is None)
    if not prompt_ids:
        raise ValueError("encoded prompt is empty after context truncation")
    windows = []
    cursor = 0
    while cursor < len(answer_ids):
        prior = answer_ids[max(0, cursor - block_size // 4):cursor] if cursor else []
        # Keep the prompt and a bounded tail of prior assistant text in context.
        while len(prompt_ids) + len(prior) > block_size - 2:
            if prior:
                prior = prior[1:]
            elif len(prompt_ids) > 1:
                prompt_ids = prompt_ids[1:]
            else:
                raise ValueError("cannot fit prompt and continuation context")
        capacity = block_size - len(prompt_ids) - len(prior) - 1
        if capacity < 1:
            raise ValueError("no room remains for an assistant target token")
        chunk = answer_ids[cursor:cursor + capacity]
        final = cursor + len(chunk) == len(answer_ids)
        sequence = prompt_ids + prior + chunk + ([EOS_ID] if final else [])
        prefix_length = len(prompt_ids) + len(prior)
        input_ids, target_ids = sequence[:-1], sequence[1:]
        for index in range(len(target_ids)):
            if index + 1 < prefix_length:
                target_ids[index] = IGNORE_INDEX
        if not any(token != IGNORE_INDEX for token in target_ids):
            raise ValueError("window has no assistant target tokens")
        windows.append({"input_ids": input_ids, "target_ids": target_ids,
                        "answer_start": cursor, "answer_end": cursor + len(chunk),
                        "answer_token_ids": chunk})
        cursor += len(chunk)
    reconstructed = [token for window in windows for token in window["answer_token_ids"]]
    if reconstructed != answer_ids:
        raise AssertionError("answer windowing lost or reordered target tokens")
    return windows


def prepare_conversation_examples(
    messages: list[dict[str, str]], tokenizer: Any, block_size: int
) -> list[dict[str, Any]]:
    """Prepare every assistant turn; never silently discard earlier answers."""
    if not messages or len(messages) % 2 != 0:
        raise ValueError("conversation must contain complete user/assistant pairs")
    windows: list[dict[str, Any]] = []
    response_index = 0
    for message_index, message in enumerate(messages):
        if message.get("role") != "assistant":
            continue
        if message_index == 0 or messages[message_index - 1].get("role") != "user":
            raise ValueError("every assistant response must follow a user message")
        response_messages = messages[:message_index + 1]
        response_windows = prepare_examples(response_messages, tokenizer, block_size)
        response_text = message["content"]
        response_sha = hashlib.sha256(response_text.encode("utf-8")).hexdigest()
        for window in response_windows:
            windows.append({
                **window,
                "response_index": response_index,
                "response_sha256": response_sha,
            })
        response_index += 1
    if response_index == 0 or not windows:
        raise ValueError("conversation contains no assistant responses")
    return windows



def _normalized_response_prefix(text: str, words: int = 5) -> str:
    """Return a stable, accent-insensitive opening phrase for sampling balance."""
    normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    tokens = re.findall(r"[a-z0-9]+", normalized.lower())
    return " ".join(tokens[:words]) or text.strip().lower()


def prepare_balanced_training_windows(
    rows: list[dict[str, Any]],
    tokenizer: Any,
    block_size: int,
    *,
    prefix_words: int = 5,
    seed: int = 42,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Balance categories first, then weight repeated response openings inversely.

    Every complete assistant answer and all its windows remain available.
    Each category receives equal total sampling mass; inside each category,
    each normalized answer-prefix family receives equal mass. Repeated
    openings therefore cannot dominate while categories remain balanced.
    """
    if prefix_words < 1:
        raise ValueError("prefix_words must be positive")

    units: list[dict[str, Any]] = []
    prefix_counts: Counter[tuple[str, str]] = Counter()
    category_counts: Counter[str] = Counter()
    first_token_counts: Counter[str] = Counter()
    window_count = 0

    for row in rows:
        category = row.get("category")
        identifier = row.get("id")
        if not isinstance(category, str) or not category.strip():
            category = "__uncategorized__"
        if not isinstance(identifier, str) or not identifier:
            raise ValueError("every training conversation needs an id")

        messages = row["messages"]
        windows = prepare_conversation_examples(messages, tokenizer, block_size)
        grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for window in windows:
            grouped[int(window["response_index"])].append(window)

        for response_index, response_windows in grouped.items():
            message_index = response_index * 2 + 1
            if message_index >= len(messages) or messages[message_index].get("role") != "assistant":
                raise AssertionError("response_index does not map to an assistant message")
            response_text = messages[message_index]["content"]
            digest = response_windows[0].get("response_sha256")
            if not isinstance(digest, str) or any(
                item.get("response_sha256") != digest for item in response_windows
            ):
                raise AssertionError("response windows have inconsistent answer hashes")

            prefix = _normalized_response_prefix(response_text, prefix_words)
            first_token = prefix.split(" ", 1)[0] if prefix else "__empty__"
            prefix_key = (category, prefix)
            prefix_counts[prefix_key] += 1
            category_counts[category] += 1
            first_token_counts[first_token] += 1
            window_count += len(response_windows)
            units.append({
                "id": identifier + ":" + str(response_index),
                "category": category,
                "response_sha256": digest,
                "prefix": prefix,
                "first_token": first_token,
                "windows": response_windows,
            })

    total_responses = len(units)
    categories = sorted(category_counts)
    if not total_responses or not window_count or not categories:
        raise ValueError("no assistant responses available for weighted training")

    prefix_families_by_category: Counter[str] = Counter()
    for category, _ in prefix_counts:
        prefix_families_by_category[category] += 1

    category_mass = 1.0 / len(categories)
    train_examples: list[dict[str, Any]] = []
    category_effective_mass: Counter[str] = Counter()
    first_token_effective_mass: Counter[str] = Counter()
    category_prefix_mass: Counter[tuple[str, str]] = Counter()

    for unit in units:
        category = unit["category"]
        prefix_key = (category, unit["prefix"])
        family_count = prefix_counts[prefix_key]
        family_mass = category_mass / prefix_families_by_category[category]
        response_weight = family_mass / family_count
        per_window_weight = response_weight / len(unit["windows"])

        for window in unit["windows"]:
            train_examples.append({
                **window,
                "sampling_weight": per_window_weight,
                "response_prefix": unit["prefix"],
                "response_first_token": unit["first_token"],
                "category": category,
            })
        category_effective_mass[category] += response_weight
        first_token_effective_mass[unit["first_token"]] += response_weight
        category_prefix_mass[prefix_key] += response_weight

    for category in categories:
        if abs(category_effective_mass[category] - category_mass) > 1e-9:
            raise AssertionError(f"category sampling mass is not balanced: {category}")
        for prefix_key, mass in category_prefix_mass.items():
            if prefix_key[0] == category:
                expected = category_mass / prefix_families_by_category[category]
                if abs(mass - expected) > 1e-9:
                    raise AssertionError(f"prefix family sampling mass is not balanced: {prefix_key}")

    total_effective_mass = sum(first_token_effective_mass.values()) or 1.0
    first_token_share = {
        token: round(weight / total_effective_mass, 6)
        for token, weight in sorted(first_token_effective_mass.items())
    }
    raw_first_token_share = {
        token: round(count / total_responses, 6)
        for token, count in sorted(first_token_counts.items())
    }
    report = {
        "strategy": "equal_category_mass_then_inverse_frequency_by_category_prefix",
        "prefix_words": prefix_words,
        "category_count": len(categories),
        "train_response_occurrences_before_weighting": total_responses,
        "train_response_occurrences_after_weighting": total_responses,
        "train_response_occurrences_dropped": 0,
        "train_windows_before_weighting": window_count,
        "train_windows_after_weighting": len(train_examples),
        "unique_category_prefix_families": len(prefix_counts),
        "source_responses_preserved": True,
        "category_response_counts": dict(sorted(category_counts.items())),
        "prefix_families_by_category": dict(sorted(prefix_families_by_category.items())),
        "category_effective_sampling_mass": {
            key: round(value, 6) for key, value in sorted(category_effective_mass.items())
        },
        "raw_first_token_share": raw_first_token_share,
        "weighted_first_token_share": first_token_share,
        "raw_nao_first_token_share": raw_first_token_share.get("nao", 0.0),
        "weighted_nao_first_token_share": first_token_share.get("nao", 0.0),
        "top_raw_prefix_frequencies": [
            {"category": category, "prefix": prefix, "count": count}
            for (category, prefix), count in prefix_counts.most_common(30)
        ],
    }
    return train_examples, report


def prepare_example(messages: list[dict[str, str]], tokenizer: Any, block_size: int) -> dict[str, list[int]]:
    """Compatibility wrapper for short examples; refuses silent truncation."""
    windows = prepare_examples(messages, tokenizer, block_size)
    if len(windows) != 1:
        raise ValueError("answer exceeds one context window; use prepare_examples()")
    return {key: windows[0][key] for key in ("input_ids", "target_ids")}


def collate_examples(examples: list[dict[str, list[int]]], device: torch.device) -> tuple[torch.Tensor, torch.Tensor]:
    if not examples:
        raise ValueError("cannot collate an empty batch")
    width = max(len(item["input_ids"]) for item in examples)
    inputs, targets = [], []
    for item in examples:
        padding = width - len(item["input_ids"])
        inputs.append(item["input_ids"] + [EOS_ID] * padding)
        targets.append(item["target_ids"] + [IGNORE_INDEX] * padding)
    return torch.tensor(inputs, dtype=torch.long, device=device), torch.tensor(targets, dtype=torch.long, device=device)


@torch.no_grad()
def evaluate(model: torch.nn.Module, examples: list[dict[str, list[int]]], batch_size: int, device: torch.device) -> float:
    was_training = model.training
    model.eval()
    loss_sum, token_count = 0.0, 0
    try:
        for start in range(0, len(examples), batch_size):
            x, y = collate_examples(examples[start:start + batch_size], device)
            logits, _, _ = forward_with_optional_cache(model, x)
            loss_sum += float(F.cross_entropy(logits.reshape(-1, logits.size(-1)), y.reshape(-1), ignore_index=IGNORE_INDEX, reduction="sum").item())
            token_count += int((y != IGNORE_INDEX).sum().item())
    finally:
        model.train(was_training)
    if token_count == 0:
        raise ValueError("validation split contains no assistant target tokens")
    return loss_sum / token_count


def atomic_checkpoint(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    os.close(fd)
    try:
        torch.save(payload, temp_name)
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, type=Path, help="Existing HARUNEXA checkpoint; never overwritten")
    parser.add_argument("--train", required=True, type=Path, help="Approved conversational train.jsonl")
    parser.add_argument("--valid", required=True, type=Path, help="Approved conversational validation.jsonl")
    parser.add_argument("--output", type=Path, default=Path("checkpoints/harunexa-sft-ptbr.pt"))
    parser.add_argument("--steps", type=int, default=500)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--learning-rate", type=float, default=2e-5)
    parser.add_argument("--weight-decay", type=float, default=0.01)
    parser.add_argument("--prefix-words", type=int, default=5)
    parser.add_argument("--eval-interval", type=int, default=50)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--device", default="auto")
    args = parser.parse_args()
    if args.output.resolve() == args.checkpoint.resolve():
        parser.error("output must be a separate path; the source checkpoint is immutable")
    if args.prefix_words < 1:
        parser.error("--prefix-words must be positive")
    if min(args.steps, args.batch_size, args.eval_interval) < 1 or args.learning_rate <= 0:
        parser.error("steps, batch-size and eval-interval must be positive; learning-rate must be positive")
    if not args.checkpoint.is_file():
        parser.error(f"checkpoint not found: {args.checkpoint}")

    train_rows, valid_rows = load_sft_examples(args.train), load_sft_examples(args.valid)
    assert_disjoint_splits(train_rows, valid_rows)
    device_name = args.device
    if device_name == "auto":
        device_name = "cuda" if torch.cuda.is_available() else ("mps" if hasattr(torch.backends, "mps") and torch.backends.mps.is_available() else "cpu")
    device = torch.device(device_name)
    base_sha = sha256_file(args.checkpoint)
    checkpoint = torch.load(args.checkpoint, map_location=device, weights_only=True)
    if not isinstance(checkpoint, dict) or not {"model_state_dict", "model_config"}.issubset(checkpoint):
        parser.error("checkpoint must contain model_state_dict and model_config")
    raw_config = checkpoint["model_config"]
    if not isinstance(raw_config, dict):
        parser.error("checkpoint model_config must be a dictionary")
    supported_config_fields = set(ModelConfig.__dataclass_fields__)
    unknown_config_fields = sorted(set(raw_config) - supported_config_fields)
    if unknown_config_fields:
        parser.error(f"unsupported model_config fields: {unknown_config_fields}")
    config = ModelConfig(**raw_config)
    config.validate()
    tokenizer_meta = checkpoint.get("tokenizer", {"type": "utf8-byte"})
    tokenizer = load_tokenizer(tokenizer_meta)
    tokenizer_vocab = getattr(tokenizer, "vocab_size", 257) if tokenizer is not None else 257
    if tokenizer_vocab != config.vocab_size:
        parser.error("checkpoint tokenizer vocabulary does not match model config")

    train_examples, balance_report = prepare_balanced_training_windows(
        train_rows,
        tokenizer,
        config.block_size,
        prefix_words=args.prefix_words,
        seed=args.seed,
    )
    valid_examples = [window for row in valid_rows for window in prepare_conversation_examples(row["messages"], tokenizer, config.block_size)]
    train_responses = balance_report["train_response_occurrences_after_weighting"]
    train_responses_before_balance = balance_report["train_response_occurrences_before_weighting"]
    valid_responses = sum(sum(message["role"] == "assistant" for message in row["messages"]) for row in valid_rows)
    model, model_architecture = build_model_for_checkpoint(
        config, checkpoint["model_state_dict"], device=device
    )
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate, weight_decay=args.weight_decay)
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)

    train_sha, valid_sha = sha256_file(args.train), sha256_file(args.valid)
    metrics_path = args.output.with_suffix(".metrics.jsonl")
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    best_validation, base_step = math.inf, int(checkpoint.get("step", 0))
    base_sft_steps = int(checkpoint.get("sft_steps", checkpoint.get("sft_step", 0)) or 0)
    if base_sft_steps < 0:
        raise ValueError("checkpoint SFT step metadata cannot be negative")
    started = time.time()
    with metrics_path.open("w", encoding="utf-8") as metrics_file:
        for step in range(1, args.steps + 1):
            model.train()
            x, y = collate_examples(
                random.choices(
                    train_examples,
                    weights=[item["sampling_weight"] for item in train_examples],
                    k=args.batch_size,
                ),
                device,
            )
            logits, _, _ = forward_with_optional_cache(model, x)
            loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), y.reshape(-1), ignore_index=IGNORE_INDEX)
            if not torch.isfinite(loss):
                raise RuntimeError("non-finite SFT loss; aborting without publishing a checkpoint")
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            if step % args.eval_interval == 0 or step == args.steps:
                validation_loss = evaluate(model, valid_examples, args.batch_size, device)
                record = {
                    "sft_step": step, "base_step": base_step,
                    "train_batch_response_loss": float(loss.item()),
                    "validation_response_loss": validation_loss,
                    "validation_response_tokens": sum(sum(t != IGNORE_INDEX for t in row["target_ids"]) for row in valid_examples),
                    "train_responses": train_responses,
                    "validation_responses": valid_responses,
                    "train_windows": len(train_examples),
                    "validation_windows": len(valid_examples),
                    "elapsed_seconds": round(time.time() - started, 2),
                }
                metrics_file.write(json.dumps(record, ensure_ascii=False) + "\n")
                metrics_file.flush()
                print(json.dumps(record, ensure_ascii=False), flush=True)
                if validation_loss < best_validation:
                    best_validation = validation_loss
                    payload = dict(checkpoint)
                    payload.update({
                        "model_state_dict": model.state_dict(),
                        "optimizer_state_dict": optimizer.state_dict(),
                        "step": base_step + step,
                        "sft_step": step,
                        "sft_steps": base_sft_steps + step,
                        "best_validation_response_loss": best_validation,
                        "base_checkpoint_sha256": base_sha,
                        "task": "supervised-fine-tuning-pt-BR-conversations-v1",
                        "sft_data": {
                            "train_sha256": train_sha, "validation_sha256": valid_sha,
                            "train_examples": len(train_rows), "validation_examples": len(valid_rows),
                            "train_responses": train_responses, "train_responses_before_balance": train_responses_before_balance,
                            "validation_responses": valid_responses,
                            "train_windows": len(train_examples), "validation_windows": len(valid_examples),
                            "prefix_sampling": balance_report,
                        },
                        "sft_args": {
                            "steps": args.steps, "batch_size": args.batch_size,
                            "learning_rate": args.learning_rate, "weight_decay": args.weight_decay,
                            "prefix_words": args.prefix_words,
                            "eval_interval": args.eval_interval, "seed": args.seed, "device": str(device),
                        },
                    })
                    atomic_checkpoint(args.output, payload)
    if not args.output.is_file():
        raise RuntimeError("no checkpoint was saved; check validation and training data")
    print(json.dumps({
        "event": "sft_finished", "output_checkpoint": str(args.output),
        "base_checkpoint_sha256": base_sha, "best_validation_response_loss": best_validation,
        "train_examples": len(train_rows), "validation_examples": len(valid_rows),
        "train_responses": train_responses, "train_responses_before_balance": train_responses_before_balance,
        "validation_responses": valid_responses,
        "train_windows": len(train_examples), "validation_windows": len(valid_examples),
        "prefix_sampling": balance_report,
        "original_checkpoint_unchanged": True,
        "note": "SFT loss is only an optimization metric; human conversation evaluation remains required.",
    }, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()

# Private SFT experiment workflow trigger; no training behavior changed.
