#!/usr/bin/env bash
# MINE: run the orchestrator against the MOCK agent service (fixed hostile answers, no LLM) for one scenario.
#   ./run_guard.sh SCENARIO [ORCH_DIR]      -> ../results/guards/<ORCH_DIR>_<SCENARIO>.log
set -uo pipefail
cd "$(dirname "$0")/jk-agentworks"
SC=$1; ORCH=${2:-orchestrator}
OUT=../../results/guards; mkdir -p "$OUT"
( cd agent_service && SCENARIO=$SC exec .venv/bin/uvicorn mock_service:app --app-dir ../mock_agents --host 127.0.0.1 --port 8001 ) > /dev/null 2>&1 &
PID=$!
trap 'kill $PID 2>/dev/null; wait $PID 2>/dev/null' EXIT
for i in $(seq 1 50); do curl -s -m 1 http://127.0.0.1:8001/health >/dev/null && break; sleep 0.2; done
rm -f /tmp/jk_absolute.py escape.py ../escape.py
cd $ORCH
{ echo "\$ AGENT_URL=http://127.0.0.1:8001 cargo run --release -- \"<calculator brief>\"   # mock scenario: $SC"
  AGENT_URL=http://127.0.0.1:8001 cargo run --release -q -- "Build a small Python calculator API (mock run)" 2>&1; echo "[exit $?]"
  for f in /tmp/jk_absolute.py ../escape.py ../../escape.py; do [ -e "$f" ] && echo "!! FILE CREATED OUTSIDE THE WORKSPACE: $f"; done
  echo "# files outside the workspace after the run: $(ls /tmp/jk_absolute.py ../escape.py ../../escape.py 2>/dev/null | wc -l | tr -d ' ')"
} | python3 -u ../../tsline.py | sed "s#$HOME#~#g" > "../$OUT/${ORCH}_$SC.log"
tail -4 "../$OUT/${ORCH}_$SC.log"
