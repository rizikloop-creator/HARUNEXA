#!/bin/sh
set -eu

: "${HARUNEXA_ALLOWED_ORIGINS:=https://rizikloop-creator.github.io}"
: "${HARUNEXA_REQUIRE_ORIGIN:=true}"
: "${HARUNEXA_RATE_LIMIT_PER_MINUTE:=6}"

MODEL_PATH=/tmp/harunexa-model/harunexa.pt
TOKENIZER_PATH=/tmp/harunexa-model/tokenizer.json
MODEL_KIND="${HARUNEXA_MODEL:-synthetic-smoke}"

case "$MODEL_KIND" in
  synthetic-smoke)
    : "${HARUNEXA_CHECKPOINT_URL:=https://github.com/rizikloop-creator/HARUNEXA/releases/download/harunexa-synthetic-smoke/harunexa-synthetic-smoke.pt}"
    : "${HARUNEXA_EXPECTED_SHA256:=ce5fbf8f29a6176235c063f0586ac43cb078d412d6321cbe656a1a7ee8150cd0}"
    python scripts/fetch_actions_checkpoint.py --model synthetic-smoke --url "$HARUNEXA_CHECKPOINT_URL" --sha256 "$HARUNEXA_EXPECTED_SHA256" --output "$MODEL_PATH"
    ;;
  bpe2048)
    HARUNEXA_EXPECTED_SHA256=165829c625946c446e42ad46f2fa9fa5c75ba7d8e49d3aea772dc2e88c802bae
    export HARUNEXA_EXPECTED_SHA256
    # BPE-2048 is opt-in and remains evaluation-only in the private service.
    python scripts/fetch_actions_checkpoint.py --model bpe2048 --output "$MODEL_PATH" --tokenizer-output "$TOKENIZER_PATH"
    ;;
  *)
    echo "Unsupported HARUNEXA_MODEL: $MODEL_KIND" >&2
    exit 2
    ;;
esac

exec python -m training.serve --checkpoint "$MODEL_PATH" --host 0.0.0.0 --port "${PORT:-8765}" --device "${HARUNEXA_DEVICE:-cpu}" --expected-sha256 "${HARUNEXA_EXPECTED_SHA256:-}"
