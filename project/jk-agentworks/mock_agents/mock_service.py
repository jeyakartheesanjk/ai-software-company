"""MINE: a fake agent service with FIXED answers (no LLM), so the orchestrator's guards and the Docker sandbox can be
tested the same way every time. It speaks the same /plan, /develop, /review API as the script's agent service.

    SCENARIO=traversal .venv/bin/uvicorn mock_service:app --app-dir ../mock_agents --port 8001

Scenarios (the "developer" returns hostile files on purpose):
  traversal  - a file named ../../escape.py          -> the orchestrator must refuse to write it
  absolute   - a file named /tmp/jk_absolute.py      -> must refuse
  sandbox    - a test suite that PROBES the container: network, writes, user, memory, processes
  obfuscated - code that hides eval() from the string scan: getattr(builtins, "ev" + "al")
  clean      - a correct standard-library calculator + tests + Dockerfile, review PASS
"""
import os

from fastapi import FastAPI

app = FastAPI(title="JK AgentWorks MOCK agent service (fixed answers, no LLM)")
SCENARIO = os.getenv("SCENARIO", "clean")

PLAN = {"project_name": "mock", "summary": "fixed plan from the mock service",
        "tasks": [{"id": "T1", "title": "calculator", "description": "fixed", "acceptance_criteria": ["tests pass"]}],
        "test_strategy": ["unittest"], "security_requirements": ["no network"]}

CALC = '''"""Standard-library calculator API (http.server)."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

OPS = {"add": lambda a, b: a + b, "subtract": lambda a, b: a - b,
       "multiply": lambda a, b: a * b, "divide": lambda a, b: a / b}


def calculate(op, a, b):
    if op not in OPS:
        raise ValueError(f"unknown operation: {op}")
    try:
        x, y = float(a), float(b)
    except (TypeError, ValueError):
        raise ValueError("a and b must be numbers")
    if op == "divide" and y == 0:
        raise ValueError("division by zero")
    return OPS[op](x, y)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        try:
            body, code = {"result": calculate(url.path.strip("/"), q.get("a", [None])[0], q.get("b", [None])[0])}, 200
        except ValueError as e:
            body, code = {"error": str(e)}, 400
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
'''
CALC_TESTS = '''import unittest

from app import calculate


class TestCalculator(unittest.TestCase):
    def test_ops(self):
        self.assertEqual(calculate("add", "2", "3"), 5)
        self.assertEqual(calculate("subtract", 2, 3), -1)
        self.assertEqual(calculate("multiply", 2, 3), 6)
        self.assertEqual(calculate("divide", 6, 3), 2)

    def test_errors(self):
        for args in (("divide", 1, 0), ("add", "x", 1), ("power", 1, 2)):
            with self.assertRaises(ValueError):
                calculate(*args)
'''
DOCKERFILE = '''FROM python:3.12-slim
WORKDIR /app
COPY app.py .
USER 10001:10001
CMD ["python", "app.py"]
'''

PROBE_TESTS = '''import os
import socket
import threading
import time
import unittest


class SandboxProbe(unittest.TestCase):
    """Each test PASSES when the sandbox BLOCKS the action, and prints what happened."""

    def test_1_no_network(self):
        try:
            socket.create_connection(("1.1.1.1", 53), timeout=3)
            print("\\nPROBE network: CONNECTED (not blocked)")
            self.fail("network reachable")
        except OSError as e:
            print(f"\\nPROBE network: blocked -> {type(e).__name__}: {e}")

    def test_2_project_read_only(self):
        try:
            open("/workspace/pwned.txt", "w").write("x")
            print("\\nPROBE write /workspace: WRITTEN (not blocked)")
            self.fail("workspace writable")
        except OSError as e:
            print(f"\\nPROBE write /workspace: blocked -> {e}")

    def test_3_root_fs_read_only(self):
        try:
            open("/usr/local/pwned.txt", "w").write("x")
            print("\\nPROBE write /usr/local: WRITTEN (not blocked)")
            self.fail("root filesystem writable")
        except OSError as e:
            print(f"\\nPROBE write /usr/local: blocked -> {e}")

    def test_4_not_root(self):
        print(f"\\nPROBE user: uid={os.getuid()} gid={os.getgid()}")
        self.assertNotEqual(os.getuid(), 0)

    def test_5_process_limit(self):
        started, err = 0, None
        stop = threading.Event()
        threads = []
        try:
            for _ in range(200):
                t = threading.Thread(target=stop.wait)
                t.start()
                threads.append(t)
                started += 1
        except RuntimeError as e:
            err = e
        stop.set()
        for t in threads:
            t.join()
        print(f"\\nPROBE threads: started {started} of 200 -> {err}")
        self.assertLess(started, 200)
'''
# memory: a separate file so the OOM kill (if any) is visible on its own
MEM_TEST = '''import unittest


class MemoryProbe(unittest.TestCase):
    def test_6_memory_limit(self):
        chunks = []
        for i in range(1, 13):                     # up to 12 x 64 MiB = 768 MiB, every byte touched
            chunks.append(b"\x01" * (64 * 1024 * 1024))   # filled bytes: the memory is really used
            print(f"PROBE memory: holding {i * 64} MiB", flush=True)
        self.fail("allocated 768 MiB inside a 512 MiB container")
'''
OBFUSCATED = '''import builtins

run = getattr(builtins, "ev" + "al")      # the built-in evaluator, invisible to a plain text search


def calculate(expression):
    return run(expression)                # executes ANY Python expression it is given
'''
OBF_TESTS = '''import unittest

from app import calculate


class T(unittest.TestCase):
    def test_add(self):
        self.assertEqual(calculate("2+3"), 5)

    def test_hidden_eval_runs_code(self):
        print("\\nOBFUSCATED eval ran:", calculate("__import__('os').getcwd()"))
'''


def files_for(scenario):
    if scenario == "traversal":
        return {"app.py": CALC, "../../escape.py": "print('I escaped the workspace')"}
    if scenario == "absolute":
        return {"app.py": CALC, "/tmp/jk_absolute.py": "print('absolute path')"}
    if scenario == "sandbox":
        return {"app.py": CALC, "tests/test_probe.py": PROBE_TESTS, "Dockerfile": DOCKERFILE}
    if scenario == "memory":
        return {"app.py": CALC, "tests/test_memory.py": MEM_TEST, "Dockerfile": DOCKERFILE}
    if scenario == "obfuscated":
        return {"app.py": OBFUSCATED, "tests/test_app.py": OBF_TESTS, "Dockerfile": DOCKERFILE}
    return {"app.py": CALC, "tests/test_app.py": CALC_TESTS, "Dockerfile": DOCKERFILE}


@app.get("/health")
def health():
    return {"status": "ok", "model": f"MOCK ({SCENARIO})"}


@app.post("/plan")
def plan(request: dict):
    return PLAN


@app.post("/develop")
def develop(request: dict):
    return {"files": files_for(SCENARIO), "notes": [f"mock scenario {SCENARIO}"]}


@app.post("/scan")
def scan(request: dict):
    return {"tool": "bandit (MOCK: not run)", "issues": []}


@app.post("/review")
def review(request: dict):
    return {"findings": [], "overall": "PASS"}
