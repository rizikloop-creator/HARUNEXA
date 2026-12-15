"""Minimal HTTP inference service for the native HARUNEXA checkpoint.

This service runs the repository's own PyTorch Transformer. It does not call an
external LLM. The checkpoint and its tokenizer must be supplied as one artifact.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import torch

from training.model import ModelConfig
from training.checkpoint_compat import build_model_for_checkpoint
from training.tokenizer import load_tokenizer

EXPECTED_BPE2048_SHA256 = "3aace016a29f7e2a257707a99f6dc49ef18171c0a3924b0b01b196e11f938b35"
MAX_REQUEST_BYTES = 128 * 1024
MAX_MESSAGES = 24
MAX_MESSAGE_CHARS = 12_000
MAX_NEW_TOKENS = 128


class EngineConfigurationError(RuntimeError):
    pass


class InvalidRequestError(ValueError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def choose_device(requested: str = "auto") -> torch.device:
    if requested != "auto":
        return torch.device(requested)
    if torch.cuda.is_available():
        return torch.device("cuda")
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def validate_messages(messages: Any) -> list[dict[str, str]]:
    if not isinstance(messages, list) or not messages or len(messages) > MAX_MESSAGES:
        raise InvalidRequestError(f"messages must be a list with 1..{MAX_MESSAGES} entries")
    validated: list[dict[str, str]] = []
    for index, item in enumerate(messages):
        if not isinstance(item, dict):
            raise InvalidRequestError(f"messages[{index}] must be an object")
        role, content = item.get("role"), item.get("content")
        if role not in {"system", "user", "assistant"}:
            raise InvalidRequestError(f"messages[{index}].role is unsupported")
        if not isinstance(content, str) or not content.strip():
            raise InvalidRequestError(f"messages[{index}].content must be non-empty text")
        if len(content) > MAX_MESSAGE_CHARS:
            raise InvalidRequestError(f"messages[{index}].content exceeds the character limit")
        validated.append({"role": role, "content": content.strip()})
    if not any(item["role"] == "user" for item in validated):
        raise InvalidRequestError("at least one user message is required")
    return validated


def validate_generation_options(options: Any) -> dict[str, Any]:
    if options is None:
        options = {}
    if not isinstance(options, dict):
        raise InvalidRequestError("options must be an object")
    try:
        max_new_tokens = int(options.get("max_new_tokens", 72))
        temperature = float(options.get("temperature", 0.8))
        top_k = int(options.get("top_k", 50))
        top_p = float(options.get("top_p", 0.95))
        repetition_penalty = float(options.get("repetition_penalty", 1.08))
    except (TypeError, ValueError) as exc:
        raise InvalidRequestError("generation options have invalid types") from exc
    if not 1 <= max_new_tokens <= MAX_NEW_TOKENS:
        raise InvalidRequestError(f"max_new_tokens must be between 1 and {MAX_NEW_TOKENS}")
    if not 0.1 <= temperature <= 1.5:
        raise InvalidRequestError("temperature must be between 0.1 and 1.5")
    if not 1 <= top_k <= 256:
        raise InvalidRequestError("top_k must be between 1 and 256")
    if not 0.1 <= top_p <= 1.0:
        raise InvalidRequestError("top_p must be between 0.1 and 1.0")
    if not 1.0 <= repetition_penalty <= 1.5:
        raise InvalidRequestError("repetition_penalty must be between 1.0 and 1.5")
    return {"max_new_tokens": max_new_tokens, "temperature": temperature, "top_k": top_k,
            "top_p": top_p, "repetition_penalty": repetition_penalty}


def _fit_token_ids(token_ids: list[int], limit: int, preserve_edges: bool = False) -> list[int]:
    if limit <= 0:
        return []
    if len(token_ids) <= limit:
        return token_ids
    if not preserve_edges or limit < 4:
        return token_ids[-limit:]
    head = max(1, limit // 3)
    return token_ids[:head] + token_ids[-(limit - head):]


def build_prompt_tokens(
    messages: list[dict[str, str]], encode, max_tokens: int
) -> list[int]:
    """Fit a prompt while preserving system guidance and the latest user turn."""
    if max_tokens < 16:
        raise ValueError("context window must contain at least 16 tokens")
    system = next((row["content"] for row in messages if row["role"] == "system"), "")
    user_rows = [row for row in messages if row["role"] == "user"]
    if not user_rows:
        raise InvalidRequestError("at least one user message is required")
    latest_user = user_rows[-1]["content"]
    prefix = encode("INSTRUÇÕES:\n")
    suffix = encode("\n\nHARUNEXA:")
    budget = max_tokens - len(prefix) - len(suffix)
    if budget < 8:
        raise ValueError("context window is too small for prompt markers")
    system_budget = max(4, budget // 4)
    user_budget = max(4, budget // 2)
    history_budget = max(0, budget - system_budget - user_budget)
    system_ids = _fit_token_ids(encode(system), system_budget, preserve_edges=True)
    user_ids = _fit_token_ids(encode("USUÁRIO:\n" + latest_user), user_budget)
    history_ids: list[int] = []
    if history_budget:
        previous = [row for row in messages if row["role"] in {"user", "assistant"}]
        previous = previous[:-1]
        history_text = "\n".join(
            ("USUÁRIO:" if row["role"] == "user" else "HARUNEXA:") + "\n" + row["content"]
            for row in previous[-4:]
        )
        if history_text:
            history_ids = _fit_token_ids(encode(history_text), history_budget)
    result = prefix + system_ids + history_ids + user_ids + suffix
    return result[-max_tokens:]


def format_prompt(messages: list[dict[str, str]]) -> str:
    """Format chat turns for the base next-token model; this is not SFT."""
    sections = [
        "Você é HARUNEXA, um modelo de linguagem experimental próprio. "
        "Responda em português brasileiro quando adequado. Seja útil e honesto; "
        "não invente fatos e admita quando não souber."
    ]
    role_names = {"system": "INSTRUÇÕES", "user": "USUÁRIO", "assistant": "HARUNEXA"}
    for item in messages[-MAX_MESSAGES:]:
        sections.append(f'{role_names[item["role"]]}:\n{item["content"]}')
    sections.append("HARUNEXA:")
    return "\n\n".join(sections)


class HarunexaEngine:
    def __init__(
        self,
        model: Any,
        tokenizer: Any,
        config: ModelConfig,
        *,
        checkpoint_sha256: str,
        checkpoint_step: int,
        model_id: str,
        device: torch.device,
        sft_steps: int = 0,
        model_architecture: str = "rope-rmsnorm-v2",
        tokenizer_type: str = "utf8-byte",
    ):
        self.model = model
        self.tokenizer = tokenizer
        self.config = config
        self.checkpoint_sha256 = checkpoint_sha256
        self.checkpoint_step = checkpoint_step
        self.model_id = model_id
        self.device = device
        self.sft_steps = int(sft_steps)
        self.model_architecture = model_architecture
        self.tokenizer_type = tokenizer_type
        self._lock = threading.RLock()

    def health(self) -> dict[str, Any]:
        return {
            "ready": True,
            "provider": "own-model",
            "model_id": self.model_id,
            "checkpoint_step": self.checkpoint_step,
            "sft_steps": self.sft_steps,
            "model_architecture": self.model_architecture,
            "checkpoint_sha256": self.checkpoint_sha256,
            "tokenizer_type": self.tokenizer_type,
            "vocab_size": self.config.vocab_size,
            "context_tokens": self.config.block_size,
            "device": str(self.device),
        }

    def encode(self, text: str) -> list[int]:
        if self.tokenizer is not None:
            return self.tokenizer.encode(text, add_eos=False)
        return [byte + 1 for byte in text.encode("utf-8")]

    def decode(self, token_ids: list[int]) -> str:
        if self.tokenizer is not None:
            return self.tokenizer.decode(token_ids)
        raw = bytearray()
        for token in token_ids:
            if token == 0:
                break
            if not 1 <= token <= 256:
                raise ValueError(f"byte token outside vocabulary: {token}")
            raw.append(token - 1)
        return raw.decode("utf-8", errors="replace")

    def generate(self, messages: Any, options: Any = None) -> dict[str, Any]:
        turns = validate_messages(messages)
        settings = validate_generation_options(options)
        prompt_ids = build_prompt_tokens(turns, self.encode, self.config.block_size)
        if not prompt_ids:
            raise InvalidRequestError("the encoded prompt is empty")
        input_tokens = torch.tensor([prompt_ids], dtype=torch.long, device=self.device)
        started = time.perf_counter()
        with self._lock, torch.inference_mode():
            was_training = self.model.training
            self.model.eval()
            try:
                generated = self.model.generate(
                    input_tokens,
                    max_new_tokens=settings["max_new_tokens"],
                    temperature=settings["temperature"],
                    top_k=min(settings["top_k"], self.config.vocab_size),
                    top_p=settings["top_p"],
                    repetition_penalty=settings["repetition_penalty"],
                )
            finally:
                self.model.train(was_training)
        new_ids = generated[0, len(prompt_ids):].tolist()
        response = self.decode(new_ids)
        # Do not return a continuation that starts narrating the next role.
        for marker in ("\nUSUÁRIO:", "\nHARUNEXA:", "\nUSER:", "\nASSISTANT:"):
            if marker in response:
                response = response.split(marker, 1)[0]
        response = response.strip()
        if not response:
            raise RuntimeError("the model generated an empty response")
        return {
            "response": response,
            "model_id": self.model_id,
            "checkpoint_step": self.checkpoint_step,
            "generated_tokens": len(new_ids),
            "generation_seconds": round(time.perf_counter() - started, 4),
        }


def load_engine(
    checkpoint_path: Path,
    *,
    device_name: str = "auto",
    expected_sha256: str | None = None,
) -> HarunexaEngine:
    if not checkpoint_path.is_file():
        raise FileNotFoundError(f"checkpoint not found: {checkpoint_path}")
    digest = sha256_file(checkpoint_path)
    if expected_sha256 and digest.lower() != expected_sha256.lower():
        raise EngineConfigurationError(
            f"checkpoint SHA-256 mismatch: expected {expected_sha256}, got {digest}"
        )
    device = choose_device(device_name)
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=True)
    if not isinstance(checkpoint, dict) or not {"model_state_dict", "model_config"}.issubset(checkpoint):
        raise EngineConfigurationError("checkpoint is missing model_state_dict or model_config")
    config = ModelConfig(**checkpoint["model_config"])
    tokenizer_meta = checkpoint.get("tokenizer", {"type": "utf8-byte"})
    tokenizer = load_tokenizer(tokenizer_meta)
    tokenizer_vocab = getattr(tokenizer, "vocab_size", 257) if tokenizer is not None else 257
    if tokenizer_vocab != config.vocab_size:
        raise EngineConfigurationError(
            f"tokenizer vocabulary {tokenizer_vocab} does not match model vocabulary {config.vocab_size}"
        )
    model, model_architecture = build_model_for_checkpoint(
        config, checkpoint["model_state_dict"], device=device
    )
    model.eval()
    step = checkpoint.get("step")
    if not isinstance(step, int) or step < 1:
        raise EngineConfigurationError("checkpoint does not contain a valid training step")
    sft_steps = int(checkpoint.get("sft_steps", 0))
    model_id = f"harunexa-gpt-bpe{config.vocab_size}-ctx{config.block_size}-step{step}"
    if sft_steps:
        model_id += f"-sft{sft_steps}"
    return HarunexaEngine(
        model,
        tokenizer,
        config,
        checkpoint_sha256=digest,
        checkpoint_step=step,
        model_id=model_id,
        device=device,
        sft_steps=sft_steps,
        model_architecture=model_architecture,
        tokenizer_type=tokenizer_meta.get("type", "utf8-byte"),
    )


def make_handler(engine: HarunexaEngine, allowed_origins: set[str]):
    class Handler(BaseHTTPRequestHandler):
        server_version = "HARUNEXA/0.1"

        def log_message(self, fmt: str, *args: Any) -> None:
            # Avoid logging request bodies or prompts.
            return

        def _cors_headers(self) -> dict[str, str]:
            origin = self.headers.get("Origin", "")
            if "*" in allowed_origins:
                permitted = "*"
            elif origin in allowed_origins:
                permitted = origin
            else:
                permitted = ""
            headers = {"Vary": "Origin"}
            if permitted:
                headers["Access-Control-Allow-Origin"] = permitted
                headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
                headers["Access-Control-Allow-Headers"] = "Content-Type"
            return headers

        def _send(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            for key, value in self._cors_headers().items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            for key, value in self._cors_headers().items():
                self.send_header(key, value)
            self.end_headers()

        def do_GET(self) -> None:
            if urlsplit(self.path).path != "/health":
                self._send(404, {"error": "not_found"})
                return
            self._send(200, engine.health())

        def do_POST(self) -> None:
            if urlsplit(self.path).path != "/generate":
                self._send(404, {"error": "not_found"})
                return
            origin = self.headers.get("Origin", "")
            if allowed_origins and "*" not in allowed_origins and origin and origin not in allowed_origins:
                self._send(403, {"error": "origin_not_allowed"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 1 or length > MAX_REQUEST_BYTES:
                    raise InvalidRequestError("request body size is invalid")
                raw = self.rfile.read(length)
                payload = json.loads(raw.decode("utf-8"))
                if not isinstance(payload, dict):
                    raise InvalidRequestError("request body must be a JSON object")
                result = engine.generate(payload.get("messages"), payload.get("options"))
                self._send(200, result)
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send(400, {"error": "invalid_json"})
            except InvalidRequestError as exc:
                self._send(400, {"error": "invalid_request", "message": str(exc)})
            except Exception:
                self._send(500, {"error": "generation_failed", "message": "HARUNEXA não conseguiu gerar uma resposta."})

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--expected-sha256", default=None)
    parser.add_argument(
        "--allow-origin",
        action="append",
        default=None,
        help="Allowed browser origin; repeat for multiple origins. Defaults to HARUNEXA_ALLOWED_ORIGINS or * for local development.",
    )
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    try:
        engine = load_engine(
            args.checkpoint,
            device_name=args.device,
            expected_sha256=args.expected_sha256,
        )
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
        parser.error(f"could not load HARUNEXA checkpoint: {exc}")

    configured = args.allow_origin
    if configured is None:
        env_origins = os.environ.get("HARUNEXA_ALLOWED_ORIGINS", "").strip()
        configured = [item.strip() for item in env_origins.split(",") if item.strip()] or ["*"]
    allowed_origins = set(configured)
    server = ThreadingHTTPServer((args.host, args.port), make_handler(engine, allowed_origins))
    print(json.dumps({"listening": f"http://{args.host}:{args.port}", **engine.health()}, ensure_ascii=False))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
