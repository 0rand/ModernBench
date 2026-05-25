#!/bin/bash
set -euo pipefail

MODEL=nemotron3-super
OPENCODE_MODEL=DragonForce/nemotron3-super
ENDPOINT=http://192.168.1.88:8000
TIMEOUT=600
WAIT=7200
MAX_TOKENS=8000
TEMPERATURE=0.0

cd "$(dirname "$0")"

echo "============================================================"
echo "  ModernBench — Full run against ${MODEL}"
echo "  q1-q12:    openai (direct HTTP) via ${ENDPOINT}"
echo "  q13-q19:   opencode (CLI) via ${OPENCODE_MODEL}"
echo "============================================================"
echo ""

timeout "${WAIT}" python3 -u bench.py run \
  -M "${MODEL}" \
  --opencode-model "${OPENCODE_MODEL}" \
  -u "${ENDPOINT}" \
  --questions questions.md \
  --references references.json \
  -m mixed \
  --max-tokens "${MAX_TOKENS}" \
  --temperature "${TEMPERATURE}" \
  --timeout "${TIMEOUT}" \
  --dashboard

echo ""
echo "============================================================"
echo "  Done! Dashboard at http://0.0.0.0:8866/dashboard"
echo "============================================================"
