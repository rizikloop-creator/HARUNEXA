"""Load the pinned checkpoint and test the real HTTP endpoint with a two-turn conversation."""
from __future__ import annotations
import argparse, json, random, threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen

import torch
from training.serve import EXPECTED_BPE2048_SHA256, load_engine, make_handler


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
    parser.add_argument("--expected-sha256", default=EXPECTED_BPE2048_SHA256)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--max-new-tokens", type=int, default=20)
    args = parser.parse_args()
    if not 1 <= args.max_new_tokens <= 64:
        parser.error("max-new-tokens must be between 1 and 64")
    torch.set_num_threads(1)
    torch.manual_seed(42)
    random.seed(42)
    engine = load_engine(args.checkpoint, device_name=args.device, expected_sha256=args.expected_sha256)
    expected = engine.health()
    if expected["checkpoint_step"] != 15000 or expected["vocab_size"] != 2048 or expected["context_tokens"] != 220:
        raise SystemExit("unexpected checkpoint training step or architecture: " + json.dumps(expected))
    if expected["tokenizer_type"] != "fast-byte-bpe":
        raise SystemExit("the checkpoint's fast-byte-bpe tokenizer was not loaded")

    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(engine, {"*"}))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = "http://127.0.0.1:" + str(server.server_address[1])
    try:
        health = json_request(base_url + "/health")
        first = json_request(base_url + "/generate", {
            "messages": [{"role": "user", "content": "Olá, HARUNEXA. Apresente-se em uma frase."}],
            "options": {"max_new_tokens": args.max_new_tokens, "temperature": 0.8, "top_k": 40},
        })
        second = json_request(base_url + "/generate", {
            "messages": [
                {"role": "user", "content": "Olá, HARUNEXA. Apresente-se em uma frase."},
                {"role": "assistant", "content": first["response"]},
                {"role": "user", "content": "Agora explique brevemente o que você consegue fazer."},
            ],
            "options": {"max_new_tokens": args.max_new_tokens, "temperature": 0.8, "top_k": 40},
        })
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    if health.get("checkpoint_sha256") != args.expected_sha256:
        raise SystemExit("HTTP health endpoint reported an unexpected checkpoint hash")
    if not first.get("response", "").strip() or not second.get("response", "").strip():
        raise SystemExit("two-turn HTTP conversation produced an empty response")
    report = {
        "test": "harunexa-native-http-conversation-smoke-v1",
        "passed": True,
        "engine": health,
        "conversation_turns": [
            {"turn": 1, "response": first["response"], "generated_tokens": first["generated_tokens"]},
            {"turn": 2, "response": second["response"], "generated_tokens": second["generated_tokens"]},
        ],
        "limitations": [
            "This confirms real checkpoint loading, the HTTP API and two-turn context transport.",
            "It does not establish coherent instruction following or ChatGPT-level quality.",
            "The checkpoint was trained on the Machado literary pilot; rights review remains pending.",
            "This smoke test does not authorize checkpoint redistribution or public deployment.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
