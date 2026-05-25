#!/bin/bash
# Full ModernBench run against qwen3.6-27b on the local vLLM
#
#   q1-q12:    direct HTTP (openai) — reasoning / fake-premise / real-hard
#   q13-q19:   OpenCode CLI (opencode) — tool-use + coding (needs SQLite + filesystem)
#   Dashboard auto-starts on port 8866
#
set -euo pipefail

MODEL=qwen3.6-27b
OPENCODE_MODEL=DragonCave/qwen3.6-27b
ENDPOINT=http://192.168.1.8:8000/v1
TIMEOUT=600
WAIT=5400  # 90 min wall clock for the whole run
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
echo "  Run group: check the session selector in the dashboard"
echo "============================================================"
