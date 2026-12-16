#!/usr/bin/env bash
# MINE: one recorded run of the company. Starts the agent service (127.0.0.1 only), checks /health, runs the
# orchestrator with the script's calculator brief, saves the log + report + generated workspace, stops the service.
#   ./run_demo.sh LABEL MODEL ORCH_DIR        e.g. ./run_demo.sh v1_run1 qwen2.5-coder:7b orchestrator
set -uo pipefail
cd "$(dirname "$0")/jk-agentworks"
LABEL=$1; MODEL=$2; ORCH=${3:-orchestrator}; SVC=${4:-agent_service}
OUT=../../results/runs/$LABEL; mkdir -p "$OUT"
BRIEF="Build a small Python calculator API with addition, subtraction, multiplication, division, input validation, clear error messages, and unit tests. Use only Python standard library if possible."
( cd $SVC && OLLAMA_MODEL=$MODEL exec .venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000 ) > "$OUT/service.log" 2>&1 &
SVC_PID=$!
trap 'kill $SVC_PID 2>/dev/null; wait $SVC_PID 2>/dev/null' EXIT
for i in $(seq 1 50); do curl -s -m 1 http://127.0.0.1:8000/health >/dev/null && break; sleep 0.2; done
{ echo '$ curl http://127.0.0.1:8000/health'; curl -s http://127.0.0.1:8000/health; echo; } > "$OUT/health.txt"
curl -s http://127.0.0.1:11434/api/generate -d "{\"model\":\"$MODEL\",\"prompt\":\"\",\"keep_alive\":\"15m\"}" >/dev/null   # load the model first (not timed)
rm -f reports/latest-run.json
cd $ORCH
{ echo "\$ cargo run --release -- \"$BRIEF\""; cargo run --release -q -- "$BRIEF" 2>&1; echo "[exit $?]"; } \
  | python3 -u ../../tsline.py | sed "s#$HOME#~#g" > "../$OUT/run.log"
cd ..
[ -f reports/latest-run.json ] && cp reports/latest-run.json "$OUT/report.json"
[ -d workspace/current ] && { rm -rf "$OUT/workspace"; cp -R workspace/current "$OUT/workspace"; }
tail -3 "$OUT/run.log"
