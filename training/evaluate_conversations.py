"""Run reproducible multi-turn conversation evaluations on a real HARUNEXA checkpoint."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import random
import time
from pathlib import Path

import torch

from training.serve import load_engine


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_conversation_tasks(path: Path) -> list[dict]:
    tasks, seen = [], set()
    with path.open("r", encoding="utf-8") as stream:
        for line_number, raw in enumerate(stream, start=1):
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON on line {line_number}") from exc
            required = ("id", "category", "messages", "review_criteria")
            if not isinstance(row, dict) or any(key not in row for key in required):
                raise ValueError(f"line {line_number} is missing required fields")
            if any(not isinstance(row.get(key), str) or not row[key].strip()
                   for key in ("id", "category", "review_criteria")):
                raise ValueError(f"line {line_number} contains empty metadata")
            if row["id"] in seen:
                raise ValueError(f"duplicate conversation id: {row['id']}")
            seen.add(row["id"])
            if not isinstance(row["messages"], list) or len(row["messages"]) < 2:
                raise ValueError(f"line {line_number} requires a multi-turn messages list")
            if not any(isinstance(item, dict) and item.get("role") == "user"
                       for item in row["messages"]):
                raise ValueError(f"line {line_number} has no user turn")
            tasks.append(row)
    if not tasks:
        raise ValueError("conversation evaluation set is empty")
    return tasks


def evaluate_conversations(
    checkpoint: Path,
    tasks_path: Path,
    output: Path,
    *,
    device_name: str = "cpu",
    seed: int = 42,
    max_new_tokens: int = 64,
    temperature: float = 0.2,
    top_k: int = 40,
    top_p: float = 1.0,
) -> dict:
    if max_new_tokens < 1 or temperature <= 0 or top_k < 1 or not 0 < top_p <= 1:
        raise ValueError("invalid generation parameters")
    tasks = load_conversation_tasks(tasks_path)
    engine = load_engine(checkpoint, device_name=device_name)
    results = []
    for index, task in enumerate(tasks):
        random.seed(seed + index)
        torch.manual_seed(seed + index)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed + index)
        started = time.perf_counter()
        try:
            generated = engine.generate(
                task["messages"],
                {
                    "max_new_tokens": max_new_tokens,
                    "temperature": temperature,
                    "top_k": top_k,
                    "top_p": top_p,
                    "repetition_penalty": 1.05,
                },
                allow_unvalidated_for_evaluation=True,
            )
            results.append({
                "id": task["id"],
                "category": task["category"],
                "messages": task["messages"],
                "reference_answer": task.get("reference_answer"),
                "response": generated["response"],
                "review_criteria": task["review_criteria"],
                "generated_tokens": generated["generated_tokens"],
                "generation_seconds": generated["generation_seconds"],
                "status": "generated",
                "generation_error": None,
                "manual_score": None,
                "review_notes": None,
            })
        except Exception as exc:
            # Preserve diagnostic evidence when a weak checkpoint emits EOS
            # immediately or otherwise fails one case; do not discard the other cases.
            results.append({
                "id": task["id"],
                "category": task["category"],
                "messages": task["messages"],
                "reference_answer": task.get("reference_answer"),
                "response": "",
                "review_criteria": task["review_criteria"],
                "generated_tokens": 0,
                "generation_seconds": round(time.perf_counter() - started, 4),
                "status": "generation_error",
                "generation_error": f"{type(exc).__name__}: {exc}",
                "manual_score": 0,
                "review_notes": "Generation failed; human evaluation not applicable.",
            })

    report = {
        "benchmark": "harunexa-multiturn-conversations-v1",
        "checkpoint_sha256": sha256_file(checkpoint),
        "checkpoint_step": engine.checkpoint_step,
        "model_architecture": engine.model_architecture,
        "model_config": engine.config.to_dict(),
        "tokenizer_type": "utf8-byte" if engine.tokenizer is None else "fast-byte-bpe",
        "device": str(engine.device),
        "torch_version": torch.__version__,
        "python_version": platform.python_version(),
        "tasks_sha256": sha256_file(tasks_path),
        "task_count": len(results),
        "successful_generations": sum(row["status"] == "generated" for row in results),
        "generation_errors": sum(row["status"] == "generation_error" for row in results),
        "generation": {
            "seed": seed, "max_new_tokens": max_new_tokens,
            "temperature": temperature, "top_k": top_k, "top_p": top_p,
        },
        "results": results,
        "evaluation_mode": "offline_only_unvalidated_checkpoint_allowed",
        "public_serving_enabled": engine.quality_status == "conversation_validated",
        "evaluation_policy": (
            "This offline evaluator may inspect unvalidated checkpoints. The public HTTP service remains fail-closed. "
            "Responses are unscored; human review is required for factuality, instruction following, language quality and multi-turn consistency."
        ),
        "limitations": [
            "The same evaluator supports legacy and current RoPE/RMSNorm checkpoints; each report identifies its architecture.",
            "A short multi-turn set is a smoke evaluation, not a representative benchmark.",
            "The task set is for evaluation only and must not be merged into training data.",
            "This does not authorize distribution of checkpoints or corpus-derived outputs.",
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-new-tokens", type=int, default=64)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--top-k", type=int, default=40)
    parser.add_argument("--top-p", type=float, default=1.0)
    args = parser.parse_args()
    report = evaluate_conversations(
        args.checkpoint, args.tasks, args.output,
        device_name=args.device, seed=args.seed,
        max_new_tokens=args.max_new_tokens,
        temperature=args.temperature, top_k=args.top_k, top_p=args.top_p,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
