# JK AgentWorks: the code

Five agents (CEO, Developer, Tester, Security, Deployment). A Python FastAPI service does the LLM work through
Ollama. A Rust orchestrator holds the state, writes files, runs Docker and stops at a human approval gate. Nothing
here deploys or publishes anything. Every service listens on 127.0.0.1 only.

## jk-agentworks/

| folder | what |
|---|---|
| `agent_service/` | SCRIPT: the script's agent service, verbatim (`../script_main.py.orig` is the original text) |
| `orchestrator/` | SCRIPT + FIX 1: the script's Rust orchestrator plus one line, `-e PYTHONPYCACHEPREFIX=/tmp/pycache`. Without it, the read-only mount makes `compileall` fail on every project. `../script_main.rs.orig` is the original |
| `agent_service_v2/` | V2: the repair loop gets the failure log, the stdlib-only rule, and the reviewer sees file contents + a Bandit report + only unittest's structured result lines (V2b) |
| `orchestrator_v2/` | V2: deterministic gates before any generated code runs, one bounded repair, timeouts, bounded output, `--memory-swap`, `docker build --network none`, per-stage timings. Changes are marked `V2:` |
| `mock_agents/` | MINE: a fake agent service with fixed, hostile answers (no LLM): traversal, absolute, sandbox probes, memory, obfuscated eval, clean |
| `workspace/`, `reports/` | the orchestrator's working folders (each run's copy is saved in `../results/runs/`) |

`orchestrator_script/` (the script's code without FIX 1) is created by `run_all.sh` when it reproduces
`v1_script_run1`.

## Scripts (all MINE)

| file | what |
|---|---|
| `run_all.sh` | reproduces every result in `../results` in recorded order. `./run_all.sh guards` runs only the fast part |
| `run_demo.sh LABEL MODEL ORCH [SVC]` | one recorded run: starts the service, runs the brief, saves log + report + workspace |
| `batch.sh PREFIX MODEL ORCH N [SVC]` | N runs, one after another (never in parallel: they share Ollama) |
| `run_guard.sh SCENARIO [ORCH]` | the orchestrator against the mock agents |
| `injection_test.py` | can one sentence in the project talk the reviewer into PASS? |
| `timeout_probe.py` | the same prompts sent straight to Ollama with a 900 s limit: why runs hit the 180 s timeout |
| `bandit_check.py` | does Bandit catch the hidden eval? (static analysis, nothing is executed) |
| `summarize.py` | parses `../results/runs` into `07_runs_summary.{txt,json}` |
| `tsline.py` | prefixes output lines with elapsed seconds |

## Requirements

Docker running, Ollama on 127.0.0.1:11434 with `qwen2.5-coder:7b` and `qwen3:8b`, Rust (tested 1.96.0), uv,
and the `python:3.12-slim` image. LLM output is not deterministic: a rerun gives different plans, files and
failures.

Generated code is untrusted. It only runs inside Docker with `--network none --read-only --cap-drop ALL`, memory,
CPU and process limits. One gap remains in V1: the deployment step runs `docker build` on the model's Dockerfile
with network access. V2 closes it.
