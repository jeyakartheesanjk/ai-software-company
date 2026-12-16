#!/usr/bin/env bash
# MINE: N recorded runs of one variant, one after another (never in parallel: they share Ollama).
#   ./batch.sh PREFIX MODEL ORCH_DIR N [SVC_DIR]
set -u
cd "$(dirname "$0")"
for i in $(seq 1 $4); do echo "== $1_run$i"; ./run_demo.sh "$1_run$i" "$2" "$3" "${5:-agent_service}"; done
