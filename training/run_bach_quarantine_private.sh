#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

# Execute locally only. Never run this workflow in GitHub Actions or another
# shared/public runner: the resulting quarantine contains conversation text.
: "${PRIVATE_QUARANTINE_DIR:?Set PRIVATE_QUARANTINE_DIR to a private directory outside the HARUNEXA checkout}"

HARUNEXA_ROOT="$(git rev-parse --show-toplevel)"
mkdir -p "$PRIVATE_QUARANTINE_DIR"
PRIVATE_DIR="$(cd "$PRIVATE_QUARANTINE_DIR" && pwd -P)"
case "$PRIVATE_DIR/" in
  "$HARUNEXA_ROOT/"*)
    echo "ERROR: quarantine directory must be outside the HARUNEXA checkout." >&2
    exit 2
    ;;
esac

if [[ -e "$PRIVATE_DIR/bach-v4-quarantine.jsonl" || -e "$PRIVATE_DIR/bach-v4-quarantine-report.json" ]]; then
  echo "ERROR: output already exists; choose a new private directory. Nothing overwritten." >&2
  exit 3
fi

WORK="$(mktemp -d)"
cleanup() { rm -rf "$WORK"; }
trap cleanup EXIT

BACH_URL="${BACH_REPOSITORY_URL:-https://github.com/rizikshelby-spec/RIZIK-IA.git}"
git clone --quiet --depth 1 "$BACH_URL" "$WORK/BACH"

python "$HARUNEXA_ROOT/training/import_bach_quarantine.py" \
  --data "$WORK/BACH/corpus_conversas/conversas.jsonl" \
  --manifest "$WORK/BACH/corpus_conversas/fontes.json" \
  --output "$PRIVATE_DIR/bach-v4-quarantine.jsonl" \
  --report "$PRIVATE_DIR/bach-v4-quarantine-report.json"

chmod 600 "$PRIVATE_DIR/bach-v4-quarantine.jsonl" "$PRIVATE_DIR/bach-v4-quarantine-report.json"

python - "$PRIVATE_DIR/bach-v4-quarantine-report.json" <<'PY'
import json, sys
from pathlib import Path
report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
assert report.get("status") == "QUARANTINE_CREATED_NOT_TRAINABLE", report
assert report.get("training_eligible_records") == 0, report
assert report.get("split_created") is False, report
print(json.dumps({
    "status": report["status"],
    "records": report["records"],
    "training_eligible_records": report["training_eligible_records"],
    "split_created": report["split_created"],
    "quarantine_path": str(Path(sys.argv[1]).with_name("bach-v4-quarantine.jsonl")),
}, ensure_ascii=False))
PY
