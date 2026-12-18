"""Small, guarded HTTP gateway for the Qwen3 llama.cpp server.

The public gateway exposes only health and OpenAI-compatible chat completions.
The llama.cpp process stays bound to loopback and is never exposed directly.
No prompt/response bodies are written to logs or persistent storage.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import threading
import time
from collections import OrderedDict, defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

LOCAL_SERVER = "http://127.0.0.1:8081"
MODEL_ID = os.getenv("QWEN_MODEL_ID", "Qwen3-0.6B-Q4_K_M")
MODEL_PATH = Path(os.getenv("QWEN_MODEL_PATH", "/models/qwen3-0.6b-q4_k_m.gguf"))
CONTEXT_TOKENS = max(512, min(1024, int(os.getenv("QWEN_CONTEXT_TOKENS", "1024"))))
MAX_OUTPUT_TOKENS = max(32, min(128, int(os.getenv("QWEN_MAX_TOKENS", "128"))))
ALLOWED_ORIGIN = os.getenv("QWEN_ALLOWED_ORIGIN", "https://rizikloop-creator.github.io").strip()
MAX_BODY_BYTES = 48 * 1024
MAX_MESSAGES = 12
MAX_CHAT_CHARS = 3200
RATE_LIMIT = 5
RATE_WINDOW_SECONDS = 60
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,64}$")
IDEMPOTENCY_TTL_SECONDS = 600
IDEMPOTENCY_CACHE_LIMIT = 128
IDEMPOTENCY_CACHE: OrderedDict[tuple[str, str], tuple[float, int, bytes, str]] = OrderedDict()
IDEMPOTENCY_CACHE_LOCK = threading.Lock()
MODEL_PROCESS: subprocess.Popen | None = None
MODEL_LOCK = threading.Lock()


class RequestRateLimiter:
    def __init__(self, maximum: int = RATE_LIMIT, window_seconds: int = RATE_WINDOW_SECONDS):
        self.maximum = maximum
        self.window_seconds = window_seconds
        self.events: dict[str, deque[float]] = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        current = time.monotonic() if now is None else float(now)
        cutoff = current - self.window_seconds
        with self.lock:
            events = self.events[key]
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= self.maximum:
                return False
            events.append(current)
            if len(self.events) > 4096:
                stale = [item for item, values in self.events.items() if not values or values[-1] <= cutoff]
                for item in stale[:2048]:
                    self.events.pop(item, None)
            return True


def valid_request_id(value: str | None) -> bool:
    """Accept only a short opaque identifier; never trust it as a path or SQL value."""
    return bool(value and REQUEST_ID_PATTERN.fullmatch(value))


def cached_completion(
    client_key: str,
    request_id: str,
    payload_digest: str,
    now: float | None = None,
) -> tuple[int, bytes] | None:
    current = time.monotonic() if now is None else float(now)
    cache_key = (client_key, request_id)
    with IDEMPOTENCY_CACHE_LOCK:
        expired = [
            key for key, (created, _status, _body, _digest) in IDEMPOTENCY_CACHE.items()
            if current - created > IDEMPOTENCY_TTL_SECONDS
        ]
        for key in expired:
            IDEMPOTENCY_CACHE.pop(key, None)
        entry = IDEMPOTENCY_CACHE.get(cache_key)
        if entry is None:
            return None
        created, status, body, saved_digest = entry
        if current - created > IDEMPOTENCY_TTL_SECONDS:
            IDEMPOTENCY_CACHE.pop(cache_key, None)
            return None
        if saved_digest != payload_digest:
            raise ValueError("Este identificador já foi usado com outro conteúdo.")
        IDEMPOTENCY_CACHE.move_to_end(cache_key)
        return status, body


def is_replayable_completion(body: bytes) -> bool:
    """Only cache syntactically valid, non-empty text replies."""
    try:
        payload = json.loads(body.decode("utf-8"))
        content = payload["choices"][0]["message"]["content"]
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, IndexError, TypeError):
        return False
    if isinstance(content, str):
        return bool(content.strip())
    if isinstance(content, list):
        return any(
            isinstance(part, dict) and isinstance(part.get("text"), str) and part["text"].strip()
            for part in content
        )
    return False


def remember_completion(
    client_key: str,
    request_id: str,
    payload_digest: str,
    status: int,
    body: bytes,
    now: float | None = None,
) -> None:
    """Cache only successful, readable replies for this client and exact payload."""
    if (
        not valid_request_id(request_id)
        or int(status) != 200
        or not is_replayable_completion(body)
    ):
        return
    current = time.monotonic() if now is None else float(now)
    cache_key = (client_key, request_id)
    with IDEMPOTENCY_CACHE_LOCK:
        IDEMPOTENCY_CACHE[cache_key] = (current, 200, bytes(body), payload_digest)
        IDEMPOTENCY_CACHE.move_to_end(cache_key)
        while len(IDEMPOTENCY_CACHE) > IDEMPOTENCY_CACHE_LIMIT:
            IDEMPOTENCY_CACHE.popitem(last=False)




def is_allowed_origin(origin: str | None) -> bool:
    return bool(origin) and origin.strip() == ALLOWED_ORIGIN


def validate_chat_request(raw: object) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("O corpo da solicitação precisa ser um objeto JSON.")
    messages = raw.get("messages")
    if not isinstance(messages, list) or not messages or len(messages) > MAX_MESSAGES:
        raise ValueError(f"Envie de 1 a {MAX_MESSAGES} mensagens.")
    clean_messages: list[dict[str, str]] = []
    total_chars = 0
    has_user = False
    allowed_roles = {"system", "user", "assistant"}
    for item in messages:
        if not isinstance(item, dict):
            raise ValueError("Cada mensagem precisa ter papel e conteúdo.")
        role = item.get("role")
        content = item.get("content")
        if role not in allowed_roles or not isinstance(content, str) or not content.strip():
            raise ValueError("Mensagem inválida: use system, user ou assistant com texto.")
        total_chars += len(content)
        if total_chars > MAX_CHAT_CHARS:
            raise ValueError(f"A conversa excede o limite inicial de {MAX_CHAT_CHARS} caracteres.")
        has_user = has_user or role == "user"
        clean_messages.append({"role": role, "content": content.strip()})
    if not has_user:
        raise ValueError("A conversa precisa conter uma mensagem do usuário.")

    def bounded_number(name: str, default: float, minimum: float, maximum: float) -> float:
        try:
            value = float(raw.get(name, default))
        except (TypeError, ValueError):
            value = default
        if not (value == value and abs(value) != float("inf")):
            value = default
        return max(minimum, min(maximum, value))

    try:
        requested_tokens = int(raw.get("max_tokens", MAX_OUTPUT_TOKENS))
    except (TypeError, ValueError):
        requested_tokens = MAX_OUTPUT_TOKENS
    max_tokens = max(1, min(MAX_OUTPUT_TOKENS, requested_tokens))
    try:
        top_k = int(raw.get("top_k", 20))
    except (TypeError, ValueError):
        top_k = 20

    return {
        "model": MODEL_ID,
        "messages": clean_messages,
        "max_tokens": max_tokens,
        "temperature": bounded_number("temperature", 0.7, 0.1, 1.1),
        "top_p": bounded_number("top_p", 0.8, 0.1, 1.0),
        "top_k": max(1, min(40, top_k)),
        "repeat_penalty": bounded_number("repeat_penalty", 1.05, 1.0, 1.3),
        # Qwen3 otherwise spends the small output budget in hidden reasoning
        # and may return an empty user-facing content field.
        "chat_template_kwargs": {"enable_thinking": False},
        "stream": False,
    }


def start_model() -> subprocess.Popen:
    if not MODEL_PATH.is_file():
        raise RuntimeError(f"Arquivo de modelo não encontrado: {MODEL_PATH}")
    command = [
        "/app/llama-server",
        "--model", str(MODEL_PATH),
        "--ctx-size", str(CONTEXT_TOKENS),
        "--n-predict", str(MAX_OUTPUT_TOKENS),
        "--threads", "1",
        "--threads-batch", "1",
        "--parallel", "1",
        "--batch-size", "64",
        "--ubatch-size", "32",
        "--cache-type-k", "q8_0",
        "--cache-type-v", "q8_0",
        "--jinja",
        "--no-webui",
        "--cors-origins", "localhost",
        "--host", "127.0.0.1",
        "--port", "8081",
        "--log-verbosity", "2",
    ]
    print(
        json.dumps({
            "event": "starting_qwen3",
            "model": MODEL_ID,
            "context_tokens": CONTEXT_TOKENS,
            "max_output_tokens": MAX_OUTPUT_TOKENS,
            "device": "cpu",
            "quantization": "Q4_K_M",
        }),
        flush=True,
    )
    return subprocess.Popen(command, cwd="/app")


def read_local_health() -> tuple[bool, dict]:
    if MODEL_PROCESS is not None and MODEL_PROCESS.poll() is not None:
        return False, {"ready": False, "error": "O processo do modelo encerrou.", "exit_code": MODEL_PROCESS.returncode}
    request = Request(LOCAL_SERVER + "/health", headers={"Accept": "application/json"})
    try:
        with urlopen(request, timeout=3) as response:
            body = response.read(16 * 1024)
            payload = json.loads(body.decode("utf-8"))
            return response.status == 200, payload if isinstance(payload, dict) else {}
    except HTTPError as error:
        try:
            payload = json.loads(error.read(16 * 1024).decode("utf-8"))
        except Exception:
            payload = {}
        return False, payload if isinstance(payload, dict) else {}
    except (URLError, TimeoutError, OSError, ValueError):
        return False, {"ready": False, "loading": True, "error": "O modelo ainda está iniciando."}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    rate_limiter = RequestRateLimiter()
    inference_slot = threading.BoundedSemaphore(1)

    def log_message(self, format: str, *args) -> None:
        # Do not log prompts, responses, tokens, or request bodies.
        super().log_message(format, *args)

    def client_key(self) -> str:
        forwarded = self.headers.get("X-Forwarded-For", "")
        return forwarded.split(",")[-1].strip() if forwarded else self.client_address[0]

    def cors_headers(self) -> dict[str, str]:
        origin = self.headers.get("Origin", "")
        if is_allowed_origin(origin):
            return {
                "Access-Control-Allow-Origin": ALLOWED_ORIGIN,
                "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type, X-Request-ID",
                "Access-Control-Expose-Headers": "Retry-After, X-Request-ID",
                "Access-Control-Max-Age": "600",
                "Vary": "Origin",
            }
        return {}

    def send_json(self, status: int, payload: dict, extra_headers: dict | None = None) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in self.cors_headers().items():
            self.send_header(key, value)
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:
        if not is_allowed_origin(self.headers.get("Origin")):
            self.send_json(403, {"error": "origin_not_allowed"})
            return
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        for key, value in self.cors_headers().items():
            self.send_header(key, value)
        self.end_headers()

    def do_GET(self) -> None:
        if self.path == "/live":
            if MODEL_PROCESS is None or MODEL_PROCESS.poll() is not None:
                self.send_json(503, {"ok": False, "error": "model_process_exited"})
            else:
                self.send_json(200, {"ok": True})
            return
        if self.path != "/health":
            self.send_json(404, {"error": "not_found"})
            return
        ready, local = read_local_health()
        if ready:
            self.send_json(200, {
                "ready": True,
                "provider": "qwen3",
                "model_id": MODEL_ID,
                "model_source": "lmstudio-community/Qwen3-0.6B-GGUF",
                "model_file": "Qwen3-0.6B-Q4_K_M.gguf",
                "quantization": "Q4_K_M",
                "context_tokens": CONTEXT_TOKENS,
                "max_output_tokens": MAX_OUTPUT_TOKENS,
                "device": "cpu",
                "backend": "llama.cpp",
                "experimental": True,
                "quality_status": "not_project_benchmarked",
                "generation_enabled": True,
            })
        else:
            self.send_json(503, {
                "ready": False,
                "loading": True,
                "provider": "qwen3",
                "model_id": MODEL_ID,
                "context_tokens": CONTEXT_TOKENS,
                "error": local.get("error", local.get("message", "O Qwen3 ainda está carregando.")),
            })

    def send_completion(self, status: int, body: bytes, request_id: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if request_id:
            self.send_header("X-Request-ID", request_id)
        for key, value in self.cors_headers().items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        if self.path != "/v1/chat/completions":
            self.send_json(404, {"error": "not_found"})
            return
        if not is_allowed_origin(self.headers.get("Origin")):
            self.send_json(403, {"error": "origin_not_allowed"})
            return

        request_id = self.headers.get("X-Request-ID", "").strip() or None
        if request_id and not valid_request_id(request_id):
            self.send_json(400, {"error": "invalid_request_id", "message": "Identificador de envio inválido."})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length < 1 or length > MAX_BODY_BYTES:
            self.send_json(413, {"error": "invalid_request_size"})
            return
        try:
            raw = json.loads(self.rfile.read(length).decode("utf-8"))
            payload = validate_chat_request(raw)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
            self.send_json(400, {"error": "invalid_request", "message": str(error)})
            return

        encoded_payload = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        payload_digest = hashlib.sha256(encoded_payload).hexdigest()
        client_key = self.client_key()

        # A completed response is returned from memory when Safari retries after
        # a connection drop. The cache is isolated by client and exact payload.
        if request_id:
            try:
                cached = cached_completion(client_key, request_id, payload_digest)
            except ValueError as error:
                self.send_json(409, {"error": "idempotency_conflict", "message": str(error)})
                return
            if cached is not None:
                self.send_completion(cached[0], cached[1], request_id)
                return

        # Never run two generations on this 512 MB instance. A busy response is
        # safe to retry with the same request ID and does not consume rate quota.
        if not self.inference_slot.acquire(blocking=False):
            self.send_json(
                429,
                {"error": "model_busy", "message": "A HARUNEXU está terminando outra resposta."},
                {"Retry-After": "8", **({"X-Request-ID": request_id} if request_id else {})},
            )
            return

        try:
            if not self.rate_limiter.allow(client_key):
                self.send_json(
                    429,
                    {"error": "rate_limited", "message": "Limite temporário de mensagens atingido. Aguarde um pouco."},
                    {"Retry-After": "30", **({"X-Request-ID": request_id} if request_id else {})},
                )
                return

            request = Request(
                LOCAL_SERVER + "/v1/chat/completions",
                data=encoded_payload,
                headers={"Content-Type": "application/json", "Accept": "application/json"},
                method="POST",
            )
            try:
                with urlopen(request, timeout=200) as response:
                    result = response.read(96 * 1024)
                    status = response.status
                    if status == 200 and request_id:
                        remember_completion(client_key, request_id, payload_digest, status, result)
                    self.send_completion(status, result, request_id)
            except HTTPError as error:
                result = error.read(16 * 1024)
                self.send_completion(error.code, result, request_id)
            except (URLError, TimeoutError, OSError) as error:
                print(json.dumps({"event": "local_inference_error", "kind": type(error).__name__}), flush=True)
                self.send_json(
                    503,
                    {"error": "model_unavailable", "message": "O servidor não conseguiu concluir a geração. Sua pergunta continua salva; tente novamente."},
                    {"Retry-After": "10", **({"X-Request-ID": request_id} if request_id else {})},
                )
        finally:
            self.inference_slot.release()



def main() -> None:
    global MODEL_PROCESS
    MODEL_PROCESS = start_model()
    port = int(os.getenv("PORT", "10000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    server.daemon_threads = True
    print(json.dumps({"event": "qwen3_gateway_ready", "port": port, "origin": ALLOWED_ORIGIN}), flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
        MODEL_PROCESS.terminate()
        try:
            MODEL_PROCESS.wait(timeout=10)
        except subprocess.TimeoutExpired:
            MODEL_PROCESS.kill()


if __name__ == "__main__":
    main()
