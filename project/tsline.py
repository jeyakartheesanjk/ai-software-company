"""MINE: prefix every line of a command's output with the elapsed seconds, so stage times come from the real run."""
import sys
import time

t0 = time.perf_counter()
for line in sys.stdin:
    sys.stdout.write(f"[{time.perf_counter() - t0:7.1f}s] {line}")
    sys.stdout.flush()
