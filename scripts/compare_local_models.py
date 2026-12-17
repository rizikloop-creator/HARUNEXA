#!/usr/bin/env python3
"""Blind, paired comparison of the local HARUNEXA and Qwen chat endpoints.

The benchmark reference answers are deliberately never sent to either model and
are never copied into the output. This script evaluates; it does not train.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


HARUNEXA_MAX_NEW_TOKENS = 128
DEFAULT_QWEN_MODEL = "Qwen/Qwen3-0.6B-GGUF:Q8_0"


def read_tasks(path: Path, limit: int | None = None) -> list[dict[str, str]]:
    tasks: list[dict[str, str]] = []
    seen: set[str] = set()
    with path.open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                source = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number}: invalid JSON: {exc}") from exc
            if not isinstance(source, dict):
                raise ValueError(f"{path}:{line_number}: each task must be a JSON object")
            task_id = str(source.get("id", "")).strip()
            prompt = source.get("prompt")
            if not task_id or not isinstance(prompt, str) or not prompt.strip():
                raise ValueError(f"{path}:{line_number}: task requires non-empty id and prompt")
            if task_id in seen:
                raise ValueError(f"{path}:{line_number}: duplicate task id {task_id!r}")
            seen.add(task_id)
            # Only prompt metadata is copied. reference_answer/review_criteria are excluded.
            tasks.append({
                "id": task_id,
                "category": str(source.get("category", "unspecified")),
                "difficulty": str(source.get("difficulty", "unspecified")),
                "prompt": prompt.strip(),
            })
            if limit is not None and len(tasks) >= limit:
                break
    if not tasks:
        raise ValueError(f"no evaluation tasks found in {path}")
    return tasks


def build_messages(prompt: str) -> list[dict[str, str]]:
    # Send the same explicit system instruction to both model backends.
    system = (
        "Responda em português brasileiro quando adequado. Seja útil, direto e honesto. "
        "Não invente fatos nem fontes; admita quando não souber."
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ]


def build_harunexa_payload(
    messages: list[dict[str, str]],
    *,
    max_tokens: int,
    temperature: float,
    top_k: int,
    top_p: float,
    repeat_penalty: float,
) -> dict[str, Any]:
    return {
        "messages": messages,
        "options": {
            "max_new_tokens": max_tokens,
            "temperature": temperature,
            "top_k": top_k,
            "top_p": top_p,
            "repetition_penalty": repeat_penalty,
        },
    }


def build_qwen_payload(
    messages: list[dict[str, str]],
    *,
    model: str,
    max_tokens: int,
    temperature: float,
    top_k: int,
    top_p: float,
    repeat_penalty: float,
) -> dict[str, Any]:
    # top_k and repeat_penalty are llama.cpp server extensions to chat completions.
    return {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "top_k": top_k,
        "top_p": top_p,
        "repeat_penalty": repeat_penalty,
        "stream": False,
    }


def post_json(url: str, payload: dict[str, Any], *, token: str | None, timeout: float) -> dict[str, Any]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(4 * 1024 * 1024 + 1)
    except urllib.error.HTTPError as exc:
        detail = exc.read(512).decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from model endpoint: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"could not reach model endpoint {url}: {exc.reason}") from exc
    if len(raw) > 4 * 1024 * 1024:
        raise RuntimeError(f"model endpoint response exceeded 4 MiB: {url}")
    try:
        result = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"model endpoint returned invalid JSON: {url}") from exc
    if not isinstance(result, dict):
        raise RuntimeError(f"model endpoint returned a non-object response: {url}")
    return result


def generate_harunexa(
    base_url: str,
    token: str,
    payload: dict[str, Any],
    *,
    timeout: float,
) -> str:
    result = post_json(
        base_url.rstrip("/") + "/personal-test",
        payload,
        token=token,
        timeout=timeout,
    )
    response = result.get("response")
    if isinstance(response, str) and response.strip():
        return response.strip()
    if isinstance(response, str):
        raise RuntimeError("HARUNEXA returned empty assistant content; this pair cannot be scored")
    if result.get("error") == "invalid_generated_utf8":
        diagnostic = result.get("diagnostic", {})
        offset = diagnostic.get("byte_offset", "unknown")
        reason = diagnostic.get("reason", "invalid UTF-8")
        return f"[SAÍDA REJEITADA: UTF-8 INVÁLIDO NO BYTE {offset}; {reason}]"
    raise RuntimeError("HARUNEXA response JSON did not contain a text 'response' field")


def extract_qwen_content(result: dict[str, Any]) -> str:
    """Read only the final public message content, never the reasoning channel."""
    try:
        choice = result["choices"][0]
        message = choice["message"]
        content = message["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("Qwen response did not contain choices[0].message.content") from exc
    if not isinstance(content, str):
        raise RuntimeError("Qwen response content was not text")
    # Some llama.cpp builds still wrap an empty reasoning block in message.content
    # even with reasoning disabled. Remove the wrapper; never expose its contents.
    content = re.sub(r"<think>.*?</think>", "", content, flags=re.IGNORECASE | re.DOTALL).strip()
    if not content:
        reasoning = message.get("reasoning_content")
        reasoning_chars = len(reasoning) if isinstance(reasoning, str) else 0
        finish_reason = choice.get("finish_reason", "unknown")
        raise RuntimeError(
            "Qwen final answer is empty after removing think tags "
            f"(finish_reason={finish_reason}, reasoning_channel_chars={reasoning_chars}); "
            "reasoning text is never accepted as a final answer."
        )
    return content


def generate_qwen(
    base_url: str,
    payload: dict[str, Any],
    *,
    timeout: float,
) -> str:
    result = post_json(
        base_url.rstrip("/") + "/v1/chat/completions",
        payload,
        token=None,
        timeout=timeout,
    )
    return extract_qwen_content(result)


def blind_pair(
    harunexa_text: str,
    qwen_text: str,
    *,
    harunexa_seconds: float,
    qwen_seconds: float,
    rng: random.Random,
    blind_id: str,
) -> tuple[dict[str, str], dict[str, Any]]:
    if rng.random() < 0.5:
        row = {"blind_id": blind_id, "response_a": harunexa_text, "response_b": qwen_text}
        key = {
            "blind_id": blind_id,
            "candidate_a": "HARUNEXA",
            "candidate_b": "Qwen3-0.6B",
            "harunexa_seconds": round(harunexa_seconds, 4),
            "qwen_seconds": round(qwen_seconds, 4),
        }
    else:
        row = {"blind_id": blind_id, "response_a": qwen_text, "response_b": harunexa_text}
        key = {
            "blind_id": blind_id,
            "candidate_a": "Qwen3-0.6B",
            "candidate_b": "HARUNEXA",
            "harunexa_seconds": round(harunexa_seconds, 4),
            "qwen_seconds": round(qwen_seconds, 4),
        }
    return row, key


def run_comparison(args: argparse.Namespace) -> tuple[Path, Path]:
    token = args.harunexa_token
    if not token or len(token) < 32:
        raise ValueError("set HARUNEXA_PERSONAL_TEST_TOKEN to the 32+ character token of an isolated evaluation service")
    if not 1 <= args.max_tokens <= HARUNEXA_MAX_NEW_TOKENS:
        raise ValueError(f"--max-tokens must be between 1 and {HARUNEXA_MAX_NEW_TOKENS}")
    if not 1 <= args.top_k <= 256 or not 0.1 <= args.top_p <= 1.0:
        raise ValueError("top-k or top-p is outside the supported range")
    if not 0.1 <= args.temperature <= 1.5 or not 1.0 <= args.repeat_penalty <= 1.5:
        raise ValueError("temperature or repeat-penalty is outside the supported range")

    tasks = read_tasks(args.tasks, args.limit)
    rng = random.Random(args.blind_seed)
    blind_rows: list[dict[str, str]] = []
    key_rows: list[dict[str, Any]] = []

    for index, task in enumerate(tasks, start=1):
        messages = build_messages(task["prompt"])
        harunexa_payload = build_harunexa_payload(
            messages,
            max_tokens=args.max_tokens,
            temperature=args.temperature,
            top_k=args.top_k,
            top_p=args.top_p,
            repeat_penalty=args.repeat_penalty,
        )
        qwen_payload = build_qwen_payload(
            messages,
            model=args.qwen_model,
            max_tokens=args.max_tokens,
            temperature=args.temperature,
            top_k=args.top_k,
            top_p=args.top_p,
            repeat_penalty=args.repeat_penalty,
        )

        # Randomize call order to reduce order/thermal bias on a shared CPU.
        if rng.random() < 0.5:
            started = time.perf_counter()
            qwen_text = generate_qwen(args.qwen_url, qwen_payload, timeout=args.timeout)
            qwen_seconds = time.perf_counter() - started
            started = time.perf_counter()
            harunexa_text = generate_harunexa(
                args.harunexa_url, token, harunexa_payload, timeout=args.timeout
            )
            harunexa_seconds = time.perf_counter() - started
        else:
            started = time.perf_counter()
            harunexa_text = generate_harunexa(
                args.harunexa_url, token, harunexa_payload, timeout=args.timeout
            )
            harunexa_seconds = time.perf_counter() - started
            started = time.perf_counter()
            qwen_text = generate_qwen(args.qwen_url, qwen_payload, timeout=args.timeout)
            qwen_seconds = time.perf_counter() - started

        blind_id = f"blind-{index:03d}"
        blind_row, key_row = blind_pair(
            harunexa_text,
            qwen_text,
            harunexa_seconds=harunexa_seconds,
            qwen_seconds=qwen_seconds,
            rng=rng,
            blind_id=blind_id,
        )
        blind_row.update({
            "category": task["category"],
            "difficulty": task["difficulty"],
            "prompt": task["prompt"],
        })
        blind_rows.append(blind_row)
        key_row["task_id"] = task["id"]
        key_rows.append(key_row)
        print(f"Completed paired task {index}/{len(tasks)}", file=sys.stderr)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as stream:
        for row in blind_rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")

    key_path = args.output.with_suffix(args.output.suffix + ".key.json")
    key_path.write_text(
        json.dumps({
            "warning": "PRIVATE: do not share this key with blind human reviewers.",
            "qwen_model": args.qwen_model,
            "qwen_url": args.qwen_url,
            "harunexa_url": args.harunexa_url,
            "generation": {
                "max_tokens": args.max_tokens,
                "temperature": args.temperature,
                "top_k": args.top_k,
                "top_p": args.top_p,
                "repeat_penalty": args.repeat_penalty,
                "seed": "not set by both servers; sampling is not guaranteed deterministic",
            },
            "task_count": len(key_rows),
            "mapping": key_rows,
            "benchmark_file_sha256": hashlib.sha256(args.tasks.read_bytes()).hexdigest(),
        }, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return args.output, key_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", type=Path, default=Path("data/evaluation/ptbr_capabilities_v2.jsonl"))
    parser.add_argument("--output", type=Path, required=True, help="Private output JSONL; no reference answers are copied")
    parser.add_argument("--harunexa-url", default="http://127.0.0.1:8765")
    parser.add_argument("--harunexa-token", default="", help="Prefer HARUNEXA_PERSONAL_TEST_TOKEN env var")
    parser.add_argument("--qwen-url", default="http://127.0.0.1:8081")
    parser.add_argument("--qwen-model", default=DEFAULT_QWEN_MODEL)
    parser.add_argument("--limit", type=int, default=None, help="Optional smoke-test task limit")
    parser.add_argument("--max-tokens", type=int, default=128)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--top-k", type=int, default=40)
    parser.add_argument("--top-p", type=float, default=0.95)
    parser.add_argument("--repeat-penalty", type=float, default=1.08)
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--blind-seed", type=int, default=20261217)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if not args.harunexa_token:
        import os
        args.harunexa_token = os.environ.get("HARUNEXA_PERSONAL_TEST_TOKEN", "")
    try:
        report, key_path = run_comparison(args)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print(f"Blind comparison: {report}")
    print(f"Private model identity key: {key_path}")


if __name__ == "__main__":
    main()
