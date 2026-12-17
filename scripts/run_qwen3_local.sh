#!/usr/bin/env sh
# Run Qwen3-0.6B as a local-only auxiliary model through llama.cpp.
# The port is deliberately bound to 127.0.0.1; do not expose this server publicly.
set -eu

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker is required. Install Docker Desktop/Engine or run llama-server manually." >&2
  exit 1
fi

QWEN_IMAGE="${QWEN_IMAGE:-ghcr.io/ggml-org/llama.cpp:server}"
QWEN_MODEL="${QWEN_MODEL:-Qwen/Qwen3-0.6B-GGUF:Q8_0}"
QWEN_PORT="${QWEN_PORT:-8081}"
QWEN_CONTEXT="${QWEN_CONTEXT:-220}"
QWEN_THREADS="${QWEN_THREADS:-2}"

case "$QWEN_PORT:$QWEN_CONTEXT:$QWEN_THREADS" in
  *[!0-9:]*|:*|*::*|*:) echo "QWEN_PORT, QWEN_CONTEXT and QWEN_THREADS must be positive integers." >&2; exit 2 ;;
esac
if [ "$QWEN_PORT" -lt 1 ] || [ "$QWEN_PORT" -gt 65535 ] || [ "$QWEN_CONTEXT" -lt 128 ] || [ "$QWEN_THREADS" -lt 1 ]; then
  echo "Invalid port, context length or thread count." >&2
  exit 2
fi

echo "Starting $QWEN_MODEL on 127.0.0.1:$QWEN_PORT (CPU mode)."
echo "The first run downloads the GGUF model. Press Ctrl+C to stop."
exec docker run --rm --name harunexa-qwen3-local \
  --publish "127.0.0.1:${QWEN_PORT}:8081" \
  --volume harunexa-qwen3-cache:/root/.cache/llama.cpp \
  "$QWEN_IMAGE" \
  -hf "$QWEN_MODEL" \
  --host 0.0.0.0 \
  --port 8081 \
  -c "$QWEN_CONTEXT" \
  -t "$QWEN_THREADS" \
  --reasoning off \
  --reasoning-budget 0 \
  --reasoning-format none \
  -ngl 0
