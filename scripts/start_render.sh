#!/bin/sh
set -eu

: "${HARUNEXA_ARTIFACT_ID:=16840578023}"
: "${HARUNEXA_ARTIFACT_SHA256:=3db7b7c88da573e2eb1d179ecab1dbccd5921a4c404349cb832a3ca21a703476}"
: "${HARUNEXA_EXPECTED_SHA256:=762152fddb5b6e659cee65381e7be9aa54caca9c92d681f1d01b1bdd19b2ab42}"
: "${HARUNEXA_ALLOWED_ORIGINS:=https://rizikloop-creator.github.io}"
: "${HARUNEXA_REQUIRE_ORIGIN:=true}"
: "${HARUNEXA_RATE_LIMIT_PER_MINUTE:=6}"

MODEL_PATH=/tmp/harunexa-model/harunexa.pt
python scripts/fetch_actions_checkpoint.py \
  --artifact-id "$HARUNEXA_ARTIFACT_ID" \
  --artifact-sha256 "$HARUNEXA_ARTIFACT_SHA256" \
  --sha256 "$HARUNEXA_EXPECTED_SHA256" \
  --output "$MODEL_PATH"

exec python -m training.serve --checkpoint "$MODEL_PATH" --host 0.0.0.0 --port "${PORT:-8765}" --device "${HARUNEXA_DEVICE:-cpu}" --expected-sha256 "$HARUNEXA_EXPECTED_SHA256"
