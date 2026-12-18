"""NOVA diagnostics: every error a user can see is a NovaError subclass.

Errors carry a source location and an optional hint, and know how to render
themselves with the offending source line and a caret, so users never see a
raw Python traceback during normal use.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field


@dataclass
class Frame:
    """One entry of a NOVA stack trace."""
    function: str
    file: str
    line: int


class NovaError(Exception):
    kind = "Error"

    def __init__(self, message: str, line: int | None = None, column: int | None = None,
                 hint: str | None = None, file: str | None = None):
        super().__init__(message)
        self.message = message
        self.line = line
        self.column = column
        self.hint = hint
        self.file = file
        self.stack: list[Frame] = []

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "message": self.message,
            "file": self.file,
            "line": self.line,
            "column": self.column,
            "hint": self.hint,
        }

    def render(self, source: str | None = None) -> str:
        out = [f"{self.kind}: {self.message}"]
        if self.hint:
            out.append(self.hint)
        if self.file:
            out.append(f"File: {self.file}")
        if self.line is not None:
            out.append(f"Line: {self.line}")
        if self.column is not None:
            out.append(f"Column: {self.column}")
        if source is not None and self.line is not None:
            lines = source.splitlines()
            if 1 <= self.line <= len(lines):
                text = lines[self.line - 1]
                out.append("")
                out.append(f"  {self.line} | {text}")
                if self.column is not None:
                    pad = " " * (len(str(self.line)) + 3 + max(self.column - 1, 0))
                    out.append(f"  {pad}^")
        if self.stack:
            out.append("")
            out.append("Stack trace (most recent call last):")
            # Collapse runs of identical frames (deep recursion) into one line.
            i = 0
            while i < len(self.stack):
                frame = self.stack[i]
                j = i
                while j + 1 < len(self.stack) and self.stack[j + 1] == frame:
                    j += 1
                out.append(f"  {frame.file}, line {frame.line}: called {frame.function}()")
                if j > i:
                    out.append(f"  ... the same call repeated {j - i} more times")
                i = j + 1
        return "\n".join(out)


class LexError(NovaError):
    kind = "Lexical error"


class NovaSyntaxError(NovaError):
    kind = "Syntax error"


class SemanticError(NovaError):
    kind = "Error"


class NovaTypeError(NovaError):
    kind = "Type error"


class NovaRuntimeError(NovaError):
    kind = "Runtime error"


class NovaImportError(NovaError):
    kind = "Import error"


@dataclass
class ErrorList(Exception):
    """Several diagnostics reported together (used by the semantic analyzer)."""
    errors: list = field(default_factory=list)

    def __str__(self) -> str:
        return "\n".join(e.message for e in self.errors)


def suggest(name: str, candidates) -> str | None:
    """Return a 'Did you mean ...?' hint for a misspelled name, if any."""
    matches = difflib.get_close_matches(name, list(candidates), n=1, cutoff=0.7)
    if matches:
        return f"Did you mean '{matches[0]}'?"
    return None
