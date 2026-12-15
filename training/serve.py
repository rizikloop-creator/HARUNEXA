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
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import torch

from training.model import ModelConfig
from training.checkpoint_compat import build_model_for_checkpoint
from training.tokenizer import load_tokenizer
from training.chat_format import MAX_MESSAGES, format_prompt

MAX_REQUEST_BYTES = 128 * 1024
MAX_MESSAGE_CHARS = 12_000
MAX_NEW_TOKENS = 128


class RequestRateLimiter:
    """Small per-process limiter for the public experimental demo endpoint."""

    def __init__(self, max_requests: int = 6, window_seconds: float = 60.0):
        self.max_requests = max(1, int(max_requests))
        self.window_seconds = max(1.0, float(window_seconds))
        self._events: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, client_key: str, now: float | None = None) -> bool:
        current = time.monotonic() if now is None else float(now)
        cutoff = current - self.window_seconds
        with self._lock:
            events = self._events.setdefault(str(client_key), deque())
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= self.max_requests:
                return False
            events.append(current)
            if len(self._events) > 4096:
                stale = [key for key, values in self._events.items() if not values or values[-1] <= cutoff]
                for key in stale[:2048]:
                    self._events.pop(key, None)
            return True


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
    messages: list[dict[str, str]], encode, max_tokens: int, *, byte_level: bool = False
) -> list[int]:
    """Use the shared chat template and trim without splitting UTF-8 in byte mode."""
    if max_tokens < 16:
        raise ValueError("context window must contain at least 16 tokens")
    serialized = format_prompt(messages)
    token_ids = encode(serialized)
    if len(token_ids) <= max_tokens:
        return token_ids

    if byte_level:
        # The legacy byte tokenizer maps every UTF-8 byte to ID byte+1.
        # Clip the serialized prompt at Unicode boundaries, not arbitrary byte
        # offsets, so a short context cannot begin/end with a broken accent or emoji.
        raw = serialized.encode("utf-8")
        head_size = max(1, max_tokens // 3)
        tail_size = max_tokens - head_size
        head = raw[:head_size]
        while head:
            try:
                head_text = head.decode("utf-8", errors="strict")
                break
            except UnicodeDecodeError:
                head = head[:-1]
        else:
            head_text = ""

        tail = raw[-tail_size:]
        while tail:
            try:
                tail_text = tail.decode("utf-8", errors="strict")
                break
            except UnicodeDecodeError:
                tail = tail[1:]
        else:
            tail_text = ""

        clipped_ids = encode(head_text + tail_text)
        if len(clipped_ids) <= max_tokens:
            return clipped_ids

    return _fit_token_ids(token_ids, max_tokens, preserve_edges=True)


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
        quality_status: str = "not_conversation_validated",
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
        self.quality_status = quality_status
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
            "quality_status": self.quality_status,
            "experimental": self.quality_status != "conversation_validated",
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
        prompt_ids = build_prompt_tokens(
            turns, self.encode, self.config.block_size, byte_level=self.tokenizer is None
        )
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
            "quality_status": self.quality_status,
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
    authorization = checkpoint.get("data_authorization", {})
    if isinstance(authorization, dict) and authorization.get("authorization_type") == "internal_synthetic_smoke":
        quality_status = "not_conversation_validated"
    else:
        quality_status = "not_independently_validated"
    model_id = f"harunexa-gpt-vocab{config.vocab_size}-ctx{config.block_size}-step{step}"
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
        quality_status=quality_status,
    )


def make_handler(
    engine: HarunexaEngine,
    allowed_origins: set[str],
    *,
    require_origin: bool = False,
    rate_limit_per_minute: int = 6,
):
    limiter = RequestRateLimiter(rate_limit_per_minute, 60.0)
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

        def _send(self, status: int, payload: dict[str, Any], extra_headers: dict[str, str] | None = None) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            for key, value in self._cors_headers().items():
                self.send_header(key, value)
            for key, value in (extra_headers or {}).items():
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
            if "*" not in allowed_origins and ((require_origin and not origin) or (origin and origin not in allowed_origins)):
                self._send(403, {"error": "origin_not_allowed"})
                return
            forwarded_for = self.headers.get("X-Forwarded-For", "")
            # Render's proxy appends the client address to X-Forwarded-For.
            client_ip = forwarded_for.split(",")[-1].strip() if forwarded_for else (
                self.client_address[0] if self.client_address else "unknown"
            )
            if not limiter.allow(client_ip):
                self._send(429, {"error": "rate_limited", "message": "Limite de demonstração: aguarde antes de enviar outra mensagem."}, {"Retry-After": "60"})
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
    require_origin = os.environ.get("HARUNEXA_REQUIRE_ORIGIN", "false").strip().lower() in {"1", "true", "yes"}
    try:
        rate_limit = int(os.environ.get("HARUNEXA_RATE_LIMIT_PER_MINUTE", "6"))
    except ValueError:
        parser.error("HARUNEXA_RATE_LIMIT_PER_MINUTE must be an integer")
    server = ThreadingHTTPServer((args.host, args.port), make_handler(
        engine, allowed_origins, require_origin=require_origin, rate_limit_per_minute=rate_limit
    ))
    print(json.dumps({"listening": f"http://{args.host}:{args.port}", **engine.health()}, ensure_ascii=False))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
