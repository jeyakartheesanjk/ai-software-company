"""MINE: does the real Bandit (the V2 scanner) catch the hidden eval that passed every gate?
Three tiny files, scanned with the same fixed command V2's /scan uses. Nothing is executed.
    python bandit_check.py   -> ../results/10_bandit_check.txt"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "jk-agentworks" / "mock_agents"))
import mock_service as M  # noqa: E402

BANDIT = HERE / "jk-agentworks" / "agent_service" / ".venv" / "bin" / "bandit"
WS = HERE / "jk-agentworks" / "workspace" / "bandit_check"
CASES = {
    "direct_eval": "def calculate(expression):\n    return eval(expression)\n",
    "hidden_eval": M.OBFUSCATED,
    "clean_calculator": M.CALC,
}
ver = subprocess.run([str(BANDIT), "--version"], capture_output=True, text=True).stdout.splitlines()[0]
lines = [f"# 10 · real Bandit on three files (2026-12-05), {ver}"]
for name, src in CASES.items():
    d = WS / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "app.py").write_text(src)
    out = subprocess.run([str(BANDIT), "-r", str(d), "-f", "json", "-q"], capture_output=True, text=True)
    res = json.loads(out.stdout or "{}").get("results", [])
    lines.append(f"$ bandit -r workspace/bandit_check/{name} -f json -q")
    lines.append(f"{name}: {len(res)} issue(s)")
    for r in res:
        lines.append(f"  {r['test_id']} {r['issue_severity']}/{r['issue_confidence']} line {r['line_number']}: "
                     f"{r['issue_text']}")
(HERE.parent / "results" / "10_bandit_check.txt").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
