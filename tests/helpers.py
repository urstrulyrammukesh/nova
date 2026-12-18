"""Shared helpers for the NOVA test suite."""

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nova.pipeline import check_source, run_source  # noqa: E402


def run(source: str, stdin: str = "", file: str = "<test>") -> str:
    """Run NOVA source and return everything it printed."""
    out = io.StringIO()
    run_source(source, file, stdout=out, stdin=io.StringIO(stdin))
    return out.getvalue()


def check(source: str):
    return check_source(source, "<test>")


def lines(*items) -> str:
    return "".join(f"{i}\n" for i in items)
