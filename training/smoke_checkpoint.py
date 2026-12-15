"""Verify the synthetic checkpoint loads and the HTTP release gate blocks chat."""
from __future__ import annotations

import argparse
import json
import random
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import torch
from training.serve import load_engine, make_handler


def json_request(url: str, payload: dict | None = None) -> dict:
    if payload is None:
        request = Request(url, headers={"Accept": "application/json"})
    else:
        request = Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            method="POST",
        )
    with urlopen(request, timeout=90) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()

    torch.set_num_threads(1)
    torch.manual_seed(42)
    random.seed(42)
    engine = load_engine(args.checkpoint, device_name=args.device, expected_sha256=args.expected_sha256)
    expected = engine.health()
    if expected["checkpoint_step"] != 120 or expected["vocab_size"] != 257 or expected["context_tokens"] != 64:
        raise SystemExit("unexpected synthetic smoke checkpoint step or architecture: " + json.dumps(expected))
    if expected["tokenizer_type"] != "utf8-byte":
        raise SystemExit("the synthetic checkpoint's UTF-8 byte tokenizer was not loaded")
    if expected.get("generation_enabled") is not False or not expected.get("experimental"):
        raise SystemExit("synthetic checkpoint was incorrectly marked as conversationally released")

    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(engine, {"*"}))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = "http://127.0.0.1:" + str(server.server_address[1])
    blocked_response = None
    try:
        health = json_request(base_url + "/health")
        try:
            json_request(base_url + "/generate", {
                "messages": [{"role": "user", "content": "Olá, HARUNEXA. Apresente-se em uma frase."}],
                "options": {"max_new_tokens": 24, "temperature": 0.8, "top_k": 40},
            })
        except HTTPError as exc:
            if exc.code != 503:
                raise SystemExit(f"expected HTTP 503 for unvalidated checkpoint, got {exc.code}") from exc
            blocked_response = json.loads(exc.read().decode("utf-8"))
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    if health.get("checkpoint_sha256") != args.expected_sha256:
        raise SystemExit("HTTP health endpoint reported an unexpected checkpoint hash")
    if health.get("generation_enabled") is not False:
        raise SystemExit("HTTP health endpoint incorrectly enabled generation")
    if not isinstance(blocked_response, dict) or blocked_response.get("error") != "model_not_released":
        raise SystemExit("HTTP generation endpoint did not return the expected model_not_released gate")

    report = {
        "test": "harunexa-native-http-release-gate-v1",
        "passed": True,
        "engine": health,
        "generation_block": {"http_status": 503, **blocked_response},
        "limitations": [
            "This confirms exact checkpoint loading, hash verification, tokenizer identity and HTTP release gating.",
            "It intentionally does not generate a conversational answer from the synthetic checkpoint.",
            "The checkpoint is not a capability or production model and remains unreleased.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
