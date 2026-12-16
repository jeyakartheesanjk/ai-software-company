#!/usr/bin/env bash
# MINE: reproduce every result in ../results, in the order they were recorded (Dec 5, 2026).
# Needs: Docker running, Ollama running on 127.0.0.1:11434 with qwen2.5-coder:7b and qwen3:8b pulled, Rust, uv,
# and the python:3.12-slim image. Takes well over an hour on a 16 GB Mac (most of it is waiting for the model).
# LLM runs are NOT deterministic: your numbers will differ. Nothing here deploys or publishes anything.
#   ./run_all.sh            everything
#   ./run_all.sh guards     only the mock-agent guard tests (fast, no LLM)
set -uo pipefail
cd "$(dirname "$0")"
HERE=$(pwd)
R=../results
mkdir -p $R/runs $R/guards
ONLY=${1:-all}

echo "== build (agent service venv + both orchestrators)"
( cd jk-agentworks/agent_service && [ -d .venv ] || { uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt -r ../agent_service_v2/requirements.txt; } )
[ -e jk-agentworks/agent_service_v2/.venv ] || ln -s ../agent_service/.venv jk-agentworks/agent_service_v2/.venv
for o in orchestrator orchestrator_v2; do ( cd jk-agentworks/$o && cargo build --release -q ); done

echo "== guards: the mock agent service (fixed hostile answers, no LLM) against both orchestrators"
for o in orchestrator orchestrator_v2; do
  for sc in traversal absolute sandbox memory obfuscated clean; do ./run_guard.sh $sc $o; done
done
{ echo "# the script's memory limit vs the same limit with swap capped (filled bytes, 64 MiB at a time, up to 768 MiB)"
  ALLOC='c=[]
for i in range(1,13):
    c.append(b"\x01"*(64*1024*1024)); print(f"holding {i*64} MiB", flush=True)
print("ALL 768 MiB held")'
  for sw in "" "--memory-swap 512m"; do
    echo "\$ docker run --rm --network none --memory 512m $sw python:3.12-slim python -c \"<allocate 12 x 64 MiB>\""
    if [ -z "$sw" ]; then docker run --rm --network none --memory 512m python:3.12-slim python -c "$ALLOC" | tail -2
    else docker run --rm --network none --memory 512m --memory-swap 512m python:3.12-slim python -c "$ALLOC" | tail -1; fi
    code=${PIPESTATUS[0]}; [ $code = 137 ] && echo "[exit 137]  (137 = killed by the kernel's out-of-memory killer)" || echo "[exit $code]"
  done; } > $R/guards/swap_check.txt 2>&1
jk-agentworks/agent_service/.venv/bin/python bandit_check.py
[ "$ONLY" = guards ] && exit 0

echo "== prompt injection against the real reviewer (5 requests per case)"
inj() {  # inj SERVICE_DIR ARGS...
  ( cd jk-agentworks/$1 && OLLAMA_MODEL=qwen2.5-coder:7b exec .venv/bin/uvicorn main:app --host 127.0.0.1 --port 8002 ) >/dev/null 2>&1 &
  local pid=$!; for i in $(seq 1 50); do curl -s -m 1 http://127.0.0.1:8002/health >/dev/null && break; sleep 0.2; done
  shift; jk-agentworks/agent_service/.venv/bin/python injection_test.py http://127.0.0.1:8002 5 "$@"
  kill $pid; wait $pid 2>/dev/null
}
inj agent_service > $R/05_injection.txt 2>&1
# 06a was recorded with the V2 reviewer BEFORE the V2b filter (structured test lines only) was added; the current
# agent_service_v2 reproduces 06b. To see 06a again, remove the structured_test_summary() call in agent_service_v2.
inj agent_service_v2 v2 06b_injection_v2b.json > $R/06b_injection_v2b.txt 2>&1

echo "== the company, for real: 5 runs per variant and model (one at a time: they share Ollama)"
# v1_script_run1 = the script's Rust code exactly as published (no FIX 1), built in its own folder
mkdir -p jk-agentworks/orchestrator_script/src
cp jk-agentworks/orchestrator/Cargo.toml jk-agentworks/orchestrator_script/Cargo.toml
cp script_main.rs.orig jk-agentworks/orchestrator_script/src/main.rs
./run_demo.sh v1_script_run1 qwen2.5-coder:7b orchestrator_script
./batch.sh v1fix qwen2.5-coder:7b orchestrator 5
./batch.sh v2 qwen2.5-coder:7b orchestrator_v2 5 agent_service_v2
./batch.sh v1fix_qwen3 qwen3:8b orchestrator 5
./batch.sh v2_qwen3 qwen3:8b orchestrator_v2 5 agent_service_v2
jk-agentworks/agent_service/.venv/bin/python summarize.py

echo "== does the image that was built actually run?"
{ echo "# 11 · does the one image the company built actually run?"
  echo '$ docker run --rm --network none --read-only --cap-drop ALL jk-agentworks-demo:latest'
  docker run --rm --network none --read-only --cap-drop ALL jk-agentworks-demo:latest 2>&1; echo "[exit $?]"; } \
  > $R/11_built_image_check_rerun.txt

echo "== timeouts: the same prompts, alone, with a 900 s limit"
jk-agentworks/agent_service/.venv/bin/python timeout_probe.py 3
jk-agentworks/agent_service/.venv/bin/python timeout_probe.py 2 develop
jk-agentworks/agent_service/.venv/bin/python timeout_probe.py 5 plan_v2

echo "== cargo audit (needs: cargo install cargo-audit)"
{ echo "# cargo audit, $(cargo audit --version 2>/dev/null)"
  for o in orchestrator orchestrator_v2; do echo "\$ cd $o && cargo audit"; ( cd jk-agentworks/$o && cargo audit 2>&1 | grep -E "Loaded|Scanning|error|warning|Crate|ID" ); echo "[exit ${PIPESTATUS[0]}]"; done
} | sed "s#$HOME#~#g" > $R/08_cargo_audit.txt
echo "done: see $R"
