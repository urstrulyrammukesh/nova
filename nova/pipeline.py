"""High-level entry points that run the whole NOVA pipeline."""

from __future__ import annotations

from .errors import NovaError
from .interpreter import Interpreter
from .parser import parse
from .semantic import Analyzer


def check_source(source: str, file: str = "<input>") -> list[NovaError]:
    """Lex, parse and analyze. Returns a list of diagnostics (empty = OK)."""
    try:
        program = parse(source, file)
    except NovaError as e:
        return [e]
    return Analyzer(file).analyze(program)


def run_source(source: str, file: str = "<input>", stdout=None, stdin=None):
    """Check and run a program. Raises the first NovaError on failure."""
    program = parse(source, file)
    errors = Analyzer(file).analyze(program)
    if errors:
        raise errors[0]
    Interpreter(file, stdout=stdout, stdin=stdin).run(program)
