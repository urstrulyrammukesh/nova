"""Reproducible benchmark: NOVA interpreter vs. the same program in CPython.

Usage: python3 benchmarks/run.py
Reports the best of 5 wall-clock runs, including process start-up.
"""
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = dict(os.environ, PYTHONPATH=str(ROOT))


def best(cmd, runs=5):
    times, out = [], None
    for _ in range(runs):
        start = time.perf_counter()
        r = subprocess.run(cmd, capture_output=True, text=True, env=ENV, check=True)
        times.append(time.perf_counter() - start)
        out = r.stdout.strip()
    return min(times), out


print(f"{platform.platform()} | Python {platform.python_version()} | {platform.machine()}")
for name in ("fib", "loop"):
    nova_t, nova_out = best([sys.executable, "-m", "nova", "run", f"benchmarks/{name}.nova", "--quiet"])
    py_t, py_out = best([sys.executable, f"benchmarks/{name}.py"])
    assert nova_out == py_out, (nova_out, py_out)
    print(f"{name:5}  NOVA {nova_t:7.3f}s   CPython {py_t:7.3f}s   ratio {nova_t / py_t:5.1f}x")
