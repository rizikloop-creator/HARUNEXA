"""Supervised fine-tuning for HARUNEXA with response-only loss and rights gates.

This script never downloads data and never overwrites its base checkpoint.
Training starts only when both the base checkpoint provenance and every
instruction example carry explicit human rights/review approval.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

import torch
import torch.nn.functional as F

from training.data import EOS_ID
from training.model import ModelConfig
from training.checkpoint_compat import build_model_for_checkpoint, forward_with_optional_cache
from training.tokenizer import load_tokenizer
from training.sft_integrity import validate_train_validation_splits


class SFTDataError(ValueError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _valid_date(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def validate_base_provenance(path: Path, checkpoint_path: Path) -> dict:
    if not path.is_file():
        raise SFTDataError(f"base provenance file not found: {path}")
    try:
        provenance = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SFTDataError(f"invalid base provenance JSON: {exc}") from exc
    review = provenance.get("rights_review") if isinstance(provenance, dict) else None
    if not isinstance(review, dict) or review.get("status") != "approved":
        raise SFTDataError("base checkpoint is blocked: independent rights_review.status must be 'approved'")
    if not isinstance(review.get("reviewer"), str) or not review["reviewer"].strip():
        raise SFTDataError("base rights review must identify the reviewer")
    if not _valid_date(review.get("reviewed_at")):
        raise SFTDataError("base rights review must contain a valid reviewed_at date")
    expected = provenance.get("checkpoint", {}).get("sha256")
    actual = sha256_file(checkpoint_path)
    if not isinstance(expected, str) or expected.lower() != actual.lower():
        raise SFTDataError("base provenance SHA-256 does not match the checkpoint")
    return provenance


def _encode(tokenizer, text: str) -> list[int]:
    if tokenizer is not None:
        return tokenizer.encode(text, add_eos=False)
    return [byte + 1 for byte in text.encode("utf-8")]


def build_sft_example(
    prompt: str,
    response: str,
    tokenizer,
    block_size: int,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Return input tokens and labels; only assistant response tokens have loss."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise SFTDataError("prompt must be non-empty text")
    if not isinstance(response, str) or not response.strip():
        raise SFTDataError("response must be non-empty text")
    if block_size < 16:
        raise SFTDataError("block_size must be at least 16")
    prefix = (
        "INSTRUÇÕES:\nVocê é HARUNEXA, uma IA independente com modelo próprio. "
        "Responda com clareza; não invente fatos ou fontes.\n\nUSUÁRIO:\n"
    )
    assistant_marker = "\n\nHARUNEXA:\n"
    prompt_ids = _encode(tokenizer, prefix + prompt.strip() + assistant_marker)
    response_ids = _encode(tokenizer, response.strip()) + [EOS_ID]
    max_total = block_size + 1

    # Reserve room for a response. When a prompt is too long, keep its opening
    # instruction marker and the end of the user's request.
    prompt_budget = max(8, max_total - min(24, max_total // 4))
    if len(prompt_ids) > prompt_budget:
        head = min(16, max(4, prompt_budget // 3))
        prompt_ids = prompt_ids[:head] + prompt_ids[-(prompt_budget - head):]

    available = max_total - len(prompt_ids)
    if available < 1:
        prompt_ids = prompt_ids[-(max_total - 1):]
        available = 1
    if len(response_ids) > available:
        raise SFTDataError(
            "response would be silently truncated; use training.train_sft.prepare_examples "
            "to split long answers into lossless windows"
        )
    if not response_ids:
        raise SFTDataError("response was truncated to zero tokens")

    all_ids = prompt_ids + response_ids
    inputs = torch.tensor(all_ids[:-1], dtype=torch.long)
    labels = torch.tensor(all_ids[1:], dtype=torch.long)
    # At y[position=len(prompt)-1], the first assistant token is predicted.
    labels[: max(0, len(prompt_ids) - 1)] = -100
    if not bool((labels != -100).any()):
        raise SFTDataError("example has no supervised response tokens")
    return inputs, labels


def load_approved_rows(path: Path) -> list[dict]:
    """Load approved prompt/response rows without tokenizing or touching model weights."""
    if not path.is_file():
        raise SFTDataError(f"dataset file not found: {path}")
    rows: list[dict] = []
    seen: set[str] = set()
    with path.open("r", encoding="utf-8") as stream:
        for line_number, raw in enumerate(stream, start=1):
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise SFTDataError(f"invalid JSON at {path}:{line_number}") from exc
            required = (
                "id", "prompt", "response", "source", "source_id", "group_id",
                "category", "families", "license", "rights_status",
                "review_status", "reviewer", "reviewed_at",
            )
            if not isinstance(row, dict) or any(
                not isinstance(row.get(key), str) or not row[key].strip()
                for key in required if key != "families"
            ):
                raise SFTDataError(
                    f"{path}:{line_number} is missing required approval/provenance/family fields"
                )
            family_map = row.get("families")
            if not isinstance(family_map, dict) or any(
                not isinstance(family_map.get(dimension), str)
                or not family_map[dimension].strip()
                for dimension in ("origin", "authorship", "task", "structure")
            ):
                raise SFTDataError(
                    f"{path}:{line_number} requires stable families.origin/authorship/task/structure IDs"
                )
            if row["id"] in seen:
                raise SFTDataError(f"duplicate example id at {path}:{line_number}: {row['id']}")
            seen.add(row["id"])
            if row["rights_status"] != "approved" or row["review_status"] != "approved":
                raise SFTDataError(f"unapproved training example blocked at {path}:{line_number}")
            if not _valid_date(row["reviewed_at"]):
                raise SFTDataError(f"invalid reviewed_at date at {path}:{line_number}")
            rows.append(row)
    if not rows:
        raise SFTDataError(f"no approved examples found in {path}")
    return rows


def validate_instruction_sft_splits(
    train_rows: list[dict], valid_rows: list[dict]
) -> dict:
    """Apply the same prompt, family, and category gates to legacy prompt/response rows."""
    def to_conversations(rows: list[dict]) -> list[dict]:
        return [
            {
                "id": row["id"],
                "group_id": row["group_id"],
                "source_id": row["source_id"],
                "category": row["category"],
                "families": row["families"],
                "messages": [
                    {"role": "user", "content": row["prompt"]},
                    {"role": "assistant", "content": row["response"]},
                ],
            }
            for row in rows
        ]

    return validate_train_validation_splits(
        to_conversations(train_rows), to_conversations(valid_rows)
    )


def encode_approved_examples(rows: list[dict], tokenizer, block_size: int) -> list[dict]:
    examples: list[dict] = []
    for row in rows:
        x, y = build_sft_example(row["prompt"], row["response"], tokenizer, block_size)
        examples.append({
            "id": row["id"],
            "input_ids": x,
            "labels": y,
            "source": row["source"],
            "license": row["license"],
        })
    return examples


def load_approved_examples(path: Path, tokenizer, block_size: int) -> list[dict]:
    return encode_approved_examples(load_approved_rows(path), tokenizer, block_size)

def validate_split_ids(train: list[dict], valid: list[dict]) -> None:
    train_ids = {row["id"] for row in train}
    valid_ids = {row["id"] for row in valid}
    overlap = train_ids & valid_ids
    if overlap:
        raise SFTDataError("train/validation example leakage: " + ", ".join(sorted(overlap)[:5]))


def make_batch(examples: list[dict], indices: list[int], device: torch.device):
    selected = [examples[index] for index in indices]
    width = max(row["input_ids"].numel() for row in selected)
    inputs = torch.zeros((len(selected), width), dtype=torch.long)
    labels = torch.full((len(selected), width), -100, dtype=torch.long)
    for index, row in enumerate(selected):
        length = row["input_ids"].numel()
        inputs[index, :length] = row["input_ids"]
        labels[index, :length] = row["labels"]
    return inputs.to(device), labels.to(device)


@torch.no_grad()
def evaluate(model, examples: list[dict], batch_size: int, device: torch.device) -> float:
    was_training = model.training
    model.eval()
    total_loss = 0.0
    total_targets = 0
    try:
        for start in range(0, len(examples), batch_size):
            indices = list(range(start, min(start + batch_size, len(examples))))
            inputs, labels = make_batch(examples, indices, device)
            _, loss, _ = forward_with_optional_cache(model, inputs, labels)
            count = int((labels != -100).sum().item())
            total_loss += float(loss.item()) * count
            total_targets += count
    finally:
        model.train(was_training)
    if not total_targets:
        raise SFTDataError("validation split contains no response targets")
    return total_loss / total_targets


def atomic_checkpoint(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    os.close(fd)
    try:
        torch.save(payload, temp_name)
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def choose_device(name: str) -> torch.device:
    if name != "auto":
        return torch.device(name)
    if torch.cuda.is_available():
        return torch.device("cuda")
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def run_sft(
    base_path: Path,
    base_provenance_path: Path,
    train_path: Path,
    valid_path: Path,
    output_path: Path,
    *,
    steps: int = 1000,
    batch_size: int = 4,
    learning_rate: float = 2e-5,
    eval_interval: int = 100,
    seed: int = 42,
    device_name: str = "auto",
) -> dict:
    if base_path.resolve() == output_path.resolve():
        raise SFTDataError("output checkpoint must not overwrite the base checkpoint")
    if min(steps, batch_size, eval_interval) < 1 or learning_rate <= 0:
        raise SFTDataError("steps, batch_size, eval_interval and learning_rate must be positive")
    # Validate both data splits before reading checkpoint weights. A legacy
    # prompt/response file cannot bypass the conversational integrity contract.
    train_rows = load_approved_rows(train_path)
    valid_rows = load_approved_rows(valid_path)
    integrity_report = validate_instruction_sft_splits(train_rows, valid_rows)

    base_provenance = validate_base_provenance(base_provenance_path, base_path)
    base_sha = sha256_file(base_path)
    device = choose_device(device_name)
    checkpoint = torch.load(base_path, map_location=device, weights_only=True)
    if not isinstance(checkpoint, dict) or not {"model_state_dict", "model_config"}.issubset(checkpoint):
        raise SFTDataError("base checkpoint is missing model_state_dict or model_config")
    config = ModelConfig(**checkpoint["model_config"])
    config.validate()
    tokenizer_meta = checkpoint.get("tokenizer", {"type": "utf8-byte"})
    tokenizer = load_tokenizer(tokenizer_meta)
    model, model_architecture = build_model_for_checkpoint(
        config, checkpoint["model_state_dict"], device=device
    )
    train_examples = encode_approved_examples(train_rows, tokenizer, config.block_size)
    valid_examples = encode_approved_examples(valid_rows, tokenizer, config.block_size)

    random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=0.01)
    best_valid = math.inf
    history = []
    for step in range(1, steps + 1):
        model.train()
        indices = random.choices(range(len(train_examples)), k=batch_size)
        inputs, labels = make_batch(train_examples, indices, device)
        optimizer.zero_grad(set_to_none=True)
        _, loss, _ = forward_with_optional_cache(model, inputs, labels)
        if not torch.isfinite(loss):
            raise RuntimeError(f"non-finite SFT loss at step {step}")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()

        if step % eval_interval == 0 or step == steps:
            valid_loss = evaluate(model, valid_examples, batch_size, device)
            row = {"step": step, "train_loss": float(loss.item()), "validation_loss": valid_loss}
            history.append(row)
            if valid_loss < best_valid:
                best_valid = valid_loss
                payload = dict(checkpoint)
                payload.update({
                    "model_state_dict": model.state_dict(),
                    "optimizer_state_dict": optimizer.state_dict(),
                    "training_stage": "supervised-finetuning",
                    "model_architecture": model_architecture,
                    "sft_base_checkpoint_sha256": base_sha,
                    "sft_steps": step,
                    "sft_best_validation_loss": best_valid,
                    "sft_training": {
                        "steps": steps,
                        "batch_size": batch_size,
                        "learning_rate": learning_rate,
                        "seed": seed,
                        "train_examples": len(train_examples),
                        "validation_examples": len(valid_examples),
                        "train_data_sha256": sha256_file(train_path),
                        "validation_data_sha256": sha256_file(valid_path),
                        "base_rights_review": base_provenance["rights_review"],
                        "integrity_report": integrity_report,
                    },
                })
                atomic_checkpoint(output_path, payload)

    report = {
        "stage": "supervised-finetuning",
        "base_checkpoint_sha256": base_sha,
        "output_checkpoint_sha256": sha256_file(output_path),
        "base_training_step": checkpoint.get("step"),
        "sft_steps": steps,
        "model_config": config.to_dict(),
        "tokenizer_type": tokenizer_meta.get("type", "utf8-byte"),
        "model_architecture": model_architecture,
        "device": str(device),
        "train_examples": len(train_examples),
        "validation_examples": len(valid_examples),
        "best_validation_loss": best_valid,
        "integrity_report": integrity_report,
        "history": history,
        "limitations": [
            "This stage only improves behavior represented in the approved instruction dataset.",
            "A lower SFT validation loss does not prove broad reasoning or factual accuracy.",
            "Run the held-out capability evaluator and human review before deployment.",
        ],
    }
    output_path.with_suffix(".sft-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, type=Path)
    parser.add_argument("--base-provenance", required=True, type=Path)
    parser.add_argument("--train", required=True, type=Path)
    parser.add_argument("--valid", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--steps", type=int, default=1000)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--learning-rate", type=float, default=2e-5)
    parser.add_argument("--eval-interval", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--device", default="auto")
    args = parser.parse_args()
    try:
        report = run_sft(
            args.base, args.base_provenance, args.train, args.valid, args.output,
            steps=args.steps, batch_size=args.batch_size, learning_rate=args.learning_rate,
            eval_interval=args.eval_interval, seed=args.seed, device_name=args.device,
        )
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
        parser.error(f"SFT failed: {exc}")
    print(json.dumps({key: value for key, value in report.items() if key != "history"},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
