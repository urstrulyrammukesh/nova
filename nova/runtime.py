"""Runtime value model for NOVA.

NOVA values map onto Python objects as follows:

    Int -> int        Float -> float     String -> str     Bool -> bool
    Null -> None      List -> list       Map -> dict
    Function -> NovaFunction / BuiltinFunction            Module -> NovaModule

Python's bool is a subclass of int, so every helper here checks for bool
first: in NOVA `true + 1` is a type error, and `true == 1` is false.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .errors import NovaTypeError

TYPE_NAMES = ("Int", "Float", "Number", "String", "Bool", "Null", "List", "Map",
              "Function", "Module", "Any")


@dataclass(eq=False)
class NovaFunction:
    name: str
    params: list          # list[ast.Param]
    return_type: str | None
    body: list
    closure: object       # Environment
    file: str = "<input>"

    def __repr__(self):
        return f"<function {self.name}>"


@dataclass(eq=False)
class BuiltinFunction:
    name: str
    fn: Callable          # fn(args: list, interpreter) -> value
    min_args: int = 0
    max_args: int | None = None   # None means "any number"
    doc: str = ""

    def __repr__(self):
        return f"<builtin function {self.name}>"


@dataclass(eq=False)
class NovaModule:
    name: str
    members: dict = field(default_factory=dict)
    file: str | None = None

    def __repr__(self):
        return f"<module {self.name}>"


def is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def type_of(v) -> str:
    if isinstance(v, bool):
        return "Bool"
    if isinstance(v, int):
        return "Int"
    if isinstance(v, float):
        return "Float"
    if isinstance(v, str):
        return "String"
    if v is None:
        return "Null"
    if isinstance(v, list):
        return "List"
    if isinstance(v, dict):
        return "Map"
    if isinstance(v, (NovaFunction, BuiltinFunction)):
        return "Function"
    if isinstance(v, NovaModule):
        return "Module"
    return "Unknown"


def check_type(value, type_name: str, what: str):
    """Check `value` against an annotation. Returns the (possibly widened) value.

    An Int is accepted where a Float is declared and is converted to Float.
    Raises NovaTypeError on mismatch (without a location; callers add it).
    """
    if type_name == "Any":
        return value
    actual = type_of(value)
    if actual == type_name:
        return value
    if type_name == "Float" and actual == "Int":
        return float(value)
    if type_name == "Number" and actual in ("Int", "Float"):
        return value
    raise NovaTypeError(f"{what} expects {type_name}, but got {actual} ({repr_value(value)})")


def _escape(s: str) -> str:
    return (s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
             .replace("\t", "\\t").replace("\r", "\\r"))


def format_float(v: float) -> str:
    if v != v:
        return "nan"
    if v in (float("inf"), float("-inf")):
        return "infinity" if v > 0 else "-infinity"
    return repr(v)


def repr_value(v) -> str:
    """Representation used inside collections and in the REPL (strings quoted)."""
    if isinstance(v, str):
        return f'"{_escape(v)}"'
    return display(v)


def display(v) -> str:
    """Representation used by show() (top-level strings are not quoted)."""
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return format_float(v)
    if isinstance(v, (int, str)):
        return str(v)
    if isinstance(v, list):
        return "[" + ", ".join(repr_value(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ", ".join(f"{repr_value(k)}: {repr_value(x)}" for k, x in v.items()) + "}"
    return repr(v)


def values_equal(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if is_number(a) and is_number(b):
        return a == b
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(values_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(values_equal(a[k], b[k]) for k in a)
    if isinstance(a, (str,)) or a is None:
        return a == b
    return a is b


def check_map_key(key):
    if isinstance(key, str) or is_int(key):
        return key
    raise NovaTypeError(f"Map keys must be String or Int, not {type_of(key)}")
