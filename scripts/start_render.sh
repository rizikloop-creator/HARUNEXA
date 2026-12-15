#!/bin/sh
set -eu

: "${HARUNEXA_CHECKPOINT_URL:=https://github.com/rizikloop-creator/HARUNEXA/releases/download/harunexa-synthetic-smoke/harunexa-synthetic-smoke.pt}"
: "${HARUNEXA_EXPECTED_SHA256:=ce5fbf8f29a6176235c063f0586ac43cb078d412d6321cbe656a1a7ee8150cd0}"
: "${HARUNEXA_ALLOWED_ORIGINS:=https://rizikloop-creator.github.io}"
: "${HARUNEXA_REQUIRE_ORIGIN:=true}"
: "${HARUNEXA_RATE_LIMIT_PER_MINUTE:=6}"

MODEL_PATH=/tmp/harunexa-model/harunexa.pt
python scripts/fetch_actions_checkpoint.py --url "$HARUNEXA_CHECKPOINT_URL" --sha256 "$HARUNEXA_EXPECTED_SHA256" --output "$MODEL_PATH"

exec python -m training.serve --checkpoint "$MODEL_PATH" --host 0.0.0.0 --port "${PORT:-8765}" --device "${HARUNEXA_DEVICE:-cpu}" --expected-sha256 "$HARUNEXA_EXPECTED_SHA256"
