#!/usr/bin/env python3
"""Generate a reproducible, human-reviewable pt-BR capability evaluation report."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import random
import time
from pathlib import Path

import torch

from training.data import EOS_ID, decode_tokens
from training.chat_format import encode_bounded_prompt
from training.model import ModelConfig
from training.checkpoint_compat import build_model_for_checkpoint
from training.tokenizer import load_tokenizer


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_tasks(path: Path) -> list[dict]:
    tasks = []
    seen = set()
    with path.open("r", encoding="utf-8") as stream:
        for line_number, raw in enumerate(stream, start=1):
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON on line {line_number}") from exc
            required = ("id", "category", "prompt", "review_criteria")
            if not isinstance(row, dict) or any(
                not isinstance(row.get(key), str) or not row[key].strip()
                for key in required
            ):
                raise ValueError(f"line {line_number} must contain non-empty string fields: {required}")
            if row["id"] in seen:
                raise ValueError(f"duplicate task id on line {line_number}: {row['id']}")
            seen.add(row["id"])
            tasks.append(row)
    if not tasks:
        raise ValueError("evaluation task file is empty")
    return tasks


def build_task_prompt_tokens(prompt: str, tokenizer, block_size: int) -> list[int]:
    """Format benchmark prompts exactly like SFT/inference, including context trimming."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("task prompt must be non-empty text")
    encode = (
        (lambda value: tokenizer.encode(value, add_eos=False))
        if tokenizer is not None
        else (lambda value: [byte + 1 for byte in value.encode("utf-8")])
    )
    return encode_bounded_prompt(
        [{"role": "user", "content": prompt}],
        encode,
        block_size,
        byte_level=tokenizer is None,
    )


def decode_completion(completion: list[int], tokenizer) -> tuple[str | None, dict]:
    """Decode without hiding malformed UTF-8; preserve a traceable failure in reports."""
    try:
        response = tokenizer.decode(completion) if tokenizer is not None else decode_tokens(completion)
    except UnicodeDecodeError as exc:
        invalid = exc.object[exc.start:exc.end]
        return None, {
            "status": "invalid_utf8",
            "byte_offset": exc.start,
            "reason": exc.reason,
            "invalid_bytes_hex": invalid.hex(),
        }
    return response, {"status": "valid_utf8", "byte_offset": None, "reason": None, "invalid_bytes_hex": None}



def generation_diagnostics(completion: list[int], max_new_tokens: int) -> dict:
    """Record how a response ended; do not infer a stop reason from decoded text."""
    if max_new_tokens < 1:
        raise ValueError("max_new_tokens must be positive")
    if any(not isinstance(token, int) or token < 0 for token in completion):
        raise ValueError("completion tokens must be non-negative integers")
    try:
        eos_index = completion.index(EOS_ID)
    except ValueError:
        eos_index = None
    return {
        "generated_token_count_including_eos": len(completion),
        "eos_emitted": eos_index is not None,
        "eos_token_index": eos_index,
        "tokens_before_eos": eos_index if eos_index is not None else len(completion),
        "reached_max_new_tokens": eos_index is None and len(completion) >= max_new_tokens,
        "stop_reason": "eos" if eos_index is not None else (
            "max_new_tokens" if len(completion) >= max_new_tokens else "unknown"
        ),
    }


def evaluate_tasks(
    checkpoint_path: Path,
    tasks_path: Path,
    output_path: Path,
    device_name: str = "auto",
    max_new_tokens: int = 160,
    temperature: float = 0.2,
    top_k: int = 40,
    seed: int = 42,
    limit: int | None = None,
) -> dict:
    if max_new_tokens < 1 or temperature <= 0 or top_k < 1:
        raise ValueError("generation parameters must be positive")
    tasks = load_tasks(tasks_path)
    if limit is not None:
        if limit < 1:
            raise ValueError("limit must be positive")
        tasks = tasks[:limit]

    if device_name == "auto":
        device = torch.device(
            "cuda" if torch.cuda.is_available()
            else "mps" if hasattr(torch.backends, "mps") and torch.backends.mps.is_available()
            else "cpu"
        )
    else:
        device = torch.device(device_name)

    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=True)
    if not isinstance(checkpoint, dict) or not {"model_state_dict", "model_config"}.issubset(checkpoint):
        raise ValueError("checkpoint is missing model_state_dict or model_config")
    config = ModelConfig(**checkpoint["model_config"])
    model, model_architecture = build_model_for_checkpoint(
        config, checkpoint["model_state_dict"], device=device
    )
    model.eval()

    tokenizer_meta = checkpoint.get("tokenizer", {"type": "utf8-byte"})
    tokenizer = load_tokenizer(tokenizer_meta)
    torch.manual_seed(seed)
    random.seed(seed)

    results = []
    for task in tasks:
        prompt_tokens = build_task_prompt_tokens(
            task["prompt"], tokenizer, config.block_size
        )
        if not prompt_tokens:
            raise ValueError(f"task {task['id']} has an empty encoded prompt")
        started = time.perf_counter()
        with torch.inference_mode():
            generated = model.generate(
                torch.tensor([prompt_tokens], dtype=torch.long, device=device),
                max_new_tokens=max_new_tokens,
                temperature=temperature,
                top_k=top_k,
            )
        elapsed = time.perf_counter() - started
        completion = generated[0, len(prompt_tokens):].tolist()
        response, decode_diagnostic = decode_completion(completion, tokenizer)
        termination = generation_diagnostics(completion, max_new_tokens)
        results.append({
            "id": task["id"],
            "category": task["category"],
            "difficulty": task.get("difficulty"),
            "prompt": task["prompt"],
            "reference_answer": task.get("reference_answer"),
            "response": response,
            "response_decode": decode_diagnostic,
            "generation_termination": termination,
            "decoded_characters": len(response) if response is not None else None,
            "review_criteria": task["review_criteria"],
            "generation_seconds": round(elapsed, 6),
            "manual_score": None,
            "review_notes": None,
        })

    report = {
        "benchmark": "harunexa-ptbr-capabilities-v2" if any("difficulty" in task for task in tasks) else "harunexa-ptbr-capability-smoke-v1",
        "checkpoint_sha256": sha256_file(checkpoint_path),
        "tasks_sha256": sha256_file(tasks_path),
        "checkpoint_step": checkpoint.get("step"),
        "model_config": config.to_dict(),
        "model_architecture": model_architecture,
        "tokenizer_type": tokenizer_meta.get("type", "utf8-byte"),
        "prompt_format": "training.chat_format.format_prompt",
        "prompt_truncation": "training.chat_format.encode_bounded_prompt",
        "device": str(device),
        "torch_version": torch.__version__,
        "python_version": platform.python_version(),
        "generation": {
            "max_new_tokens": max_new_tokens,
            "temperature": temperature,
            "top_k": top_k,
            "seed": seed,
        },
        "task_count": len(results),
        "results": results,
        "evaluation_policy": (
            "Outputs are unscored. A human reviewer must score each task against review_criteria. "
            "This smoke set is not a representative test set and must not be used as training data."
        ),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--tasks", type=Path, default=Path("data/evaluation/ptbr_smoke_v1.jsonl"))
    parser.add_argument("--output", type=Path, default=Path("evaluation-ptbr-report.json"))
    parser.add_argument("--device", default="auto")
    parser.add_argument("--max-new-tokens", type=int, default=160)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--top-k", type=int, default=40)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    if not args.checkpoint.is_file() or not args.tasks.is_file():
        parser.error("checkpoint and tasks files must exist")
    try:
        report = evaluate_tasks(
            args.checkpoint, args.tasks, args.output, args.device,
            args.max_new_tokens, args.temperature, args.top_k, args.seed, args.limit,
        )
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
        parser.error(f"evaluation failed: {exc}")
    print(json.dumps({key: value for key, value in report.items() if key != "results"}, ensure_ascii=False, indent=2))
    print(f"Report written to {args.output}")


if __name__ == "__main__":
    main()
