#!/bin/bash
# ModernBench run against mistral-small4 on Spark #2
#
#   q1-q12:    direct HTTP (openai)
#   q13-q19:   OpenCode CLI (opencode) — tool-use + coding
#   Working dir: /home/xraan/SourceGym/src2
#
set -euo pipefail

MODEL=mistral-small4
OPENCODE_MODEL=DragonForce/mistral-small4
ENDPOINT=http://192.168.1.88:8000/v1
TIMEOUT=600
WAIT=5400
MAX_TOKENS=8000
TEMPERATURE=0.0

cd "$(dirname "$0")"

echo "============================================================"
echo "  ModernBench — Full run against ${MODEL}"
echo "  q1-q12:    openai (direct HTTP) via ${ENDPOINT}"
echo "  q13-q19:   opencode (CLI) via ${OPENCODE_MODEL}"
echo "  Work dir:  /home/xraan/SourceGym/src2"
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
  --opencode-dir /home/xraan/SourceGym/src2

echo ""
echo "============================================================"
echo "  Done! Check dashboard at http://0.0.0.0:8866/dashboard"
echo "  Session: check run group selector for mistral-small4"
echo "============================================================"
