"""NOVA standard library.

Modules come in two kinds:
  * native modules, implemented in Python (see native.py), and
  * modules written in NOVA itself (the *.nova files in this folder).
"""

from pathlib import Path

from .native import NATIVE_MODULES

STDLIB_DIR = Path(__file__).parent


def nova_stdlib_path(name: str):
    """Path of a standard-library module written in NOVA, or None."""
    path = STDLIB_DIR / f"{name}.nova"
    return path if path.is_file() else None


def stdlib_names() -> list:
    return sorted(set(NATIVE_MODULES) | {p.stem for p in STDLIB_DIR.glob("*.nova")})
