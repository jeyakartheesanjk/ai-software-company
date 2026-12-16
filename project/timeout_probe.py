"""MINE: why did 10 of the 21 runs die with "500 Internal Server Error"? Every one is the agent service's
`requests` ReadTimeout: the script gives Ollama 180 s per call. This probe sends the SAME CEO /plan prompt straight
to Ollama with a 900 s limit and records how long the call really takes, how many tokens the model produced and how
it stopped, so we can see whether 180 s is too short for this machine, or the model is running away.

    python timeout_probe.py N          -> ../results/09_timeout_probe.{json,txt}   (the CEO /plan prompt)
    python timeout_probe.py N develop  -> ../results/09b_timeout_probe_develop.{json,txt}
       (the script's developer prompt, with the plan the CEO wrote in results/runs/v2_qwen3_run2)
    python timeout_probe.py N plan_v2  -> ../results/09c_timeout_probe_plan_v2.{json,txt}
       (V2's CEO prompt, qwen2.5-coder only: two V2 plan calls ran past 180 s in the batch; can it be reproduced?)
Runs one call at a time (both models share one Ollama)."""
import json
import sys
import time
from pathlib import Path

import requests

N = int(sys.argv[1]) if len(sys.argv) > 1 else 3
OLLAMA = "http://127.0.0.1:11434"
BRIEF = ("Build a small Python calculator API with addition, subtraction, multiplication, division, input "
         "validation, clear error messages, and unit tests. Use only Python standard library if possible.")
SYSTEM = """
You are the CEO planning agent in a controlled software company.
Return JSON only:
{"project_name":"short name","summary":"short summary",
 "tasks":[{"id":"T1","title":"task","description":"requirement",
 "acceptance_criteria":["criterion"]}],
 "test_strategy":["test"],"security_requirements":["requirement"]}
Do not include shell commands or request secrets. Keep the POC small.
"""   # the script's CEO prompt, verbatim
RES = Path(__file__).resolve().parent.parent / "results"
DEVELOP = len(sys.argv) > 2 and sys.argv[2] == "develop"
if DEVELOP:
    SYSTEM = """
You are the developer agent. Return JSON only:
{"files":{"relative/path.py":"complete file content",
 "tests/test_app.py":"complete test content",
 "Dockerfile":"complete Dockerfile"},"notes":["note"]}
Only generate a small Python app and standard-library tests. No secrets.
Do not use subprocess, os.system, eval, exec, or dynamic code loading.
Do not create symlinks. No absolute paths or parent traversal.
Include validation and error handling. Every file must be complete.
"""   # the script's developer prompt, verbatim
    PLAN = json.loads((RES / "runs" / "v2_qwen3_run2" / "report.json").read_text())["plan"]
    USER = "Project brief:\n" + BRIEF + "\nApproved plan:\n" + json.dumps(PLAN)
else:
    USER = "Project brief:\n" + BRIEF
PLAN_V2 = len(sys.argv) > 2 and sys.argv[2] == "plan_v2"
if PLAN_V2:
    SYSTEM += "Respect every constraint in the brief, including which libraries may be used.\n"   # V2's CEO prompt
OUT = "09b_timeout_probe_develop" if DEVELOP else "09c_timeout_probe_plan_v2" if PLAN_V2 else "09_timeout_probe"
MODELS = ("qwen2.5-coder:7b",) if PLAN_V2 else ("qwen2.5-coder:7b", "qwen3:8b")


def call(model):
    t = time.time()
    r = requests.post(f"{OLLAMA}/api/chat", timeout=900, json={
        "model": model, "stream": False, "format": "json",
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": USER}],
        "options": {"temperature": 0.1}})
    wall = time.time() - t
    j = r.json()
    msg = j.get("message", {})
    content = msg.get("content", "")
    try:
        json.loads(content)
        valid = True
    except json.JSONDecodeError:
        valid = False
    return {"model": model, "wall_s": round(wall, 1), "load_s": round(j.get("load_duration", 0) / 1e9, 1),
            "prompt_tokens": j.get("prompt_eval_count"), "output_tokens": j.get("eval_count"),
            "tokens_per_s": round(j.get("eval_count", 0) / max(j.get("eval_duration", 1) / 1e9, 1e-9), 1),
            "done_reason": j.get("done_reason"), "content_chars": len(content),
            "whitespace_chars": sum(c.isspace() for c in content), "thinking_chars": len(msg.get("thinking") or ""),
            "valid_json": valid, "over_180s": wall > 180}


def main():
    rows = []
    for model in MODELS:
        requests.post(f"{OLLAMA}/api/generate", json={"model": model, "prompt": "hi", "stream": False}, timeout=600)
        for i in range(N):
            rows.append(call(model))
            print(json.dumps(rows[-1]), flush=True)
    (RES / f"{OUT}.json").write_text(json.dumps(rows, indent=1))
    lines = ["model              wall_s  output_tokens  tok/s  done    whitespace  thinking  valid  >180s"]
    lines += [f"{r['model']:<18} {r['wall_s']:<7} {r['output_tokens']!s:<14} {r['tokens_per_s']:<6} "
              f"{r['done_reason']!s:<7} {r['whitespace_chars']:<11} {r['thinking_chars']:<9} {r['valid_json']!s:<6} "
              f"{r['over_180s']}" for r in rows]
    (RES / f"{OUT}.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
