FROM ghcr.io/ggml-org/llama.cpp:server

USER root

ARG QWEN_MODEL_URL="https://huggingface.co/tensorblock/Qwen_Qwen3-0.6B-GGUF/resolve/main/Qwen3-0.6B-Q2_K.gguf"
ARG QWEN_MODEL_SHA256="d82888bc9ce32781a98e3bf5acd5472917a9ee075d41520698662bf353dcdb73"

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 ca-certificates curl \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /models \
    && curl --fail --location --retry 5 --retry-delay 2 --output /models/qwen3-0.6b-q2_k.gguf "$QWEN_MODEL_URL" \
    && echo "$QWEN_MODEL_SHA256  /models/qwen3-0.6b-q2_k.gguf" | sha256sum --check -

COPY gateway.py /app/gateway.py

ENV QWEN_MODEL_PATH=/models/qwen3-0.6b-q2_k.gguf \
    QWEN_MODEL_ID=Qwen3-0.6B-Q2_K \
    QWEN_CONTEXT_TOKENS=1024 \
    QWEN_MAX_TOKENS=128 \
    QWEN_ALLOWED_ORIGIN=https://rizikloop-creator.github.io \
    PORT=10000

EXPOSE 10000

ENTRYPOINT ["python3", "/app/gateway.py"]
