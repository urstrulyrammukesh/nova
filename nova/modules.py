"""Module resolution, shared by the semantic analyzer and the interpreter.

`import name` looks, in order, for:
  1. a native standard-library module (math, strings, ...),
  2. a standard-library module written in NOVA (nova/stdlib/name.nova),
  3. a file `name.nova` in the same folder as the importing file.
"""

from __future__ import annotations

from pathlib import Path

from .stdlib import NATIVE_MODULES, nova_stdlib_path


def resolve(name: str, importing_file: str | None):
    """Return ("native", dict) or ("file", Path), or None if not found."""
    if name in NATIVE_MODULES:
        return ("native", NATIVE_MODULES[name])
    path = nova_stdlib_path(name)
    if path:
        return ("file", path)
    base = Path(importing_file).resolve().parent if importing_file and not importing_file.startswith("<") else Path.cwd()
    local = base / f"{name}.nova"
    if local.is_file():
        return ("file", local)
    return None
