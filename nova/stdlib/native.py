"""Standard-library modules implemented in Python.

Each module is a dict of BuiltinFunction / constant values. A module is only
reachable from NOVA code after an explicit `import <name>`, which keeps
sensitive capabilities (filesystem, time) visible in the source.
"""

from __future__ import annotations

import datetime as _dt
import json as _json
import math as _math
import os as _os
import random as _random
import time as _time
from decimal import ROUND_HALF_UP, Decimal

from ..builtins import expect
from ..errors import NovaRuntimeError, NovaTypeError
from ..runtime import BuiltinFunction, is_number, repr_value, type_of, values_equal

NUM = ("Int", "Float")


_SAME = object()


def B(name, fn, lo, hi=_SAME, doc=""):
    """Build a builtin. hi defaults to lo (fixed arity); hi=None means variadic."""
    return BuiltinFunction(name, fn, lo, lo if hi is _SAME else hi, doc)


# ------------------------------------------------------------------- math

def _sqrt(a, _):
    x = expect(a[0], NUM, "sqrt", 1)
    if x < 0:
        raise NovaRuntimeError(f"sqrt() of a negative number ({x})")
    return _math.sqrt(x)


def _power(a, _):
    base, exp = expect(a[0], NUM, "power", 1), expect(a[1], NUM, "power", 2)
    try:
        return base ** exp
    except (OverflowError, ZeroDivisionError) as e:
        raise NovaRuntimeError(f"power({base}, {exp}) failed: {e}") from None


def _round(a, _):
    x = expect(a[0], NUM, "round", 1)
    digits = expect(a[1], ("Int",), "round", 2) if len(a) > 1 else 0
    # Round half away from zero (2.5 -> 3), which is what most people expect.
    q = Decimal(1).scaleb(-digits)
    result = Decimal(repr(x)).quantize(q, rounding=ROUND_HALF_UP)
    return int(result) if len(a) == 1 else float(result)


def _minmax(name, pick):
    def fn(a, _):
        items = a[0] if len(a) == 1 and isinstance(a[0], list) else a
        if not items:
            raise NovaRuntimeError(f"{name}() needs at least one value")
        for i, v in enumerate(items, 1):
            expect(v, NUM, name, i)
        return pick(items)
    return fn


def _random_int(a, _):
    lo, hi = expect(a[0], ("Int",), "random_int", 1), expect(a[1], ("Int",), "random_int", 2)
    if lo > hi:
        raise NovaRuntimeError(f"random_int(): {lo} is greater than {hi}")
    return _random.randint(lo, hi)


MATH = {
    "pi": _math.pi,
    "e": _math.e,
    "sqrt": B("sqrt", _sqrt, 1, doc="Square root."),
    "power": B("power", _power, 2, doc="base raised to exponent."),
    "abs": B("abs", lambda a, _: abs(expect(a[0], NUM, "abs", 1)), 1, doc="Absolute value."),
    "round": B("round", _round, 1, 2, doc="Round half away from zero; optional digits."),
    "floor": B("floor", lambda a, _: _math.floor(expect(a[0], NUM, "floor", 1)), 1, doc="Round down to an Int."),
    "ceil": B("ceil", lambda a, _: _math.ceil(expect(a[0], NUM, "ceil", 1)), 1, doc="Round up to an Int."),
    "random": B("random", lambda a, _: _random.random(), 0, doc="Random Float in [0, 1)."),
    "random_int": B("random_int", _random_int, 2, doc="Random Int between low and high, inclusive."),
    "min": B("min", _minmax("min", min), 1, None, doc="Smallest of several numbers or of a list."),
    "max": B("max", _minmax("max", max), 1, None, doc="Largest of several numbers or of a list."),
}


# ---------------------------------------------------------------- strings

def _s(a, i, fn):
    return expect(a[i], ("String",), fn, i + 1)


def _split(a, _):
    s = _s(a, 0, "split")
    if len(a) == 1:
        return s.split()
    sep = _s(a, 1, "split")
    if sep == "":
        return list(s)
    return s.split(sep)


def _join(a, _):
    items = expect(a[0], ("List",), "join", 1)
    sep = _s(a, 1, "join") if len(a) > 1 else ""
    for i, item in enumerate(items):
        if not isinstance(item, str):
            raise NovaTypeError(f"join() needs a list of Strings, but item {i} is {type_of(item)}",
                                hint="Convert items first with to_text().")
    return sep.join(items)


STRINGS = {
    "uppercase": B("uppercase", lambda a, _: _s(a, 0, "uppercase").upper(), 1),
    "lowercase": B("lowercase", lambda a, _: _s(a, 0, "lowercase").lower(), 1),
    "split": B("split", _split, 1, 2, doc="Split on a separator (default: whitespace)."),
    "join": B("join", _join, 1, 2, doc="Join a list of Strings with a separator."),
    "replace": B("replace", lambda a, _: _s(a, 0, "replace").replace(_s(a, 1, "replace"), _s(a, 2, "replace")), 3),
    "trim": B("trim", lambda a, _: _s(a, 0, "trim").strip(), 1, doc="Remove surrounding whitespace."),
    "contains": B("contains", lambda a, _: _s(a, 1, "contains") in _s(a, 0, "contains"), 2),
    "starts_with": B("starts_with", lambda a, _: _s(a, 0, "starts_with").startswith(_s(a, 1, "starts_with")), 2),
    "ends_with": B("ends_with", lambda a, _: _s(a, 0, "ends_with").endswith(_s(a, 1, "ends_with")), 2),
    "find": B("find", lambda a, _: _s(a, 0, "find").find(_s(a, 1, "find")), 2,
              doc="Index of the first occurrence, or -1."),
    "repeat_text": B("repeat_text", lambda a, _: _s(a, 0, "repeat_text") * expect(a[1], ("Int",), "repeat_text", 2), 2),
}


# ------------------------------------------------------------------ lists

def _l(a, fn):
    return expect(a[0], ("List",), fn, 1)


def _remove(a, _):
    items = _l(a, "remove")
    for i, item in enumerate(items):
        if values_equal(item, a[1]):
            del items[i]
            return True
    return False


def _remove_at(a, _):
    items = _l(a, "remove_at")
    i = expect(a[1], ("Int",), "remove_at", 2)
    if not -len(items) <= i < len(items):
        raise NovaRuntimeError(f"remove_at(): index {i} is out of range for a list of length {len(items)}")
    return items.pop(i)


def _insert(a, _):
    items = _l(a, "insert")
    i = expect(a[1], ("Int",), "insert", 2)
    items.insert(i, a[2])
    return None


def _sort(a, _):
    items = list(_l(a, "sort"))
    if not items:
        return items
    kinds = {"Number" if is_number(x) else type_of(x) for x in items}
    if len(kinds) > 1 or kinds - {"Number", "String"}:
        raise NovaTypeError(
            "sort() needs a list of only numbers or only Strings, but found " + ", ".join(sorted(kinds)))
    return sorted(items)


def _index_of(a, _):
    for i, item in enumerate(_l(a, "index_of")):
        if values_equal(item, a[1]):
            return i
    return -1


def _pop(a, _):
    items = _l(a, "pop")
    if not items:
        raise NovaRuntimeError("pop() from an empty list")
    return items.pop()


LISTS = {
    "append": B("append", lambda a, _: _l(a, "append").append(a[1]), 2, doc="Add to the end (in place)."),
    "remove": B("remove", _remove, 2, doc="Remove the first equal item (in place); true if found."),
    "remove_at": B("remove_at", _remove_at, 2, doc="Remove and return the item at an index."),
    "insert": B("insert", _insert, 3, doc="Insert an item at an index (in place)."),
    "pop": B("pop", _pop, 1, doc="Remove and return the last item."),
    "sort": B("sort", _sort, 1, doc="Return a new sorted list."),
    "reverse": B("reverse", lambda a, _: list(reversed(_l(a, "reverse"))), 1, doc="Return a new reversed list."),
    "length": B("length", lambda a, _: len(_l(a, "length")), 1),
    "contains": B("contains", lambda a, _: any(values_equal(x, a[1]) for x in _l(a, "contains")), 2),
    "index_of": B("index_of", _index_of, 2, doc="Index of the first equal item, or -1."),
    "copy": B("copy", lambda a, _: list(_l(a, "copy")), 1, doc="Shallow copy of a list."),
}


# ------------------------------------------------------------- filesystem
# Paths are resolved relative to the current working directory. These
# functions touch the real filesystem: they are only reachable through an
# explicit `import filesystem`.

def _fs_error(fn, path, e):
    reason = e.strerror or str(e)
    return NovaRuntimeError(f"{fn}(): cannot access '{path}': {reason}")


def _read_file(a, _):
    path = _s(a, 0, "read_file")
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        raise _fs_error("read_file", path, e) from None
    except UnicodeDecodeError:
        raise NovaRuntimeError(f"read_file(): '{path}' is not a UTF-8 text file") from None


def _write_file(a, _):
    path, text = _s(a, 0, "write_file"), _s(a, 1, "write_file")
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    except OSError as e:
        raise _fs_error("write_file", path, e) from None
    return None


def _append_file(a, _):
    path, text = _s(a, 0, "append_file"), _s(a, 1, "append_file")
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(text)
    except OSError as e:
        raise _fs_error("append_file", path, e) from None
    return None


def _list_directory(a, _):
    path = _s(a, 0, "list_directory") if a else "."
    try:
        return sorted(_os.listdir(path))
    except OSError as e:
        raise _fs_error("list_directory", path, e) from None


FILESYSTEM = {
    "read_file": B("read_file", _read_file, 1, doc="Read a whole UTF-8 text file."),
    "write_file": B("write_file", _write_file, 2, doc="Create or overwrite a text file."),
    "append_file": B("append_file", _append_file, 2, doc="Add text to the end of a file."),
    "exists": B("exists", lambda a, _: _os.path.exists(_s(a, 0, "exists")), 1),
    "list_directory": B("list_directory", _list_directory, 0, 1, doc="Sorted names in a directory."),
}


# ------------------------------------------------------------------- json

def _from_json(v):
    if isinstance(v, dict):
        return {k: _from_json(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_from_json(x) for x in v]
    return v


def _to_json(v, path="value"):
    if v is None or isinstance(v, (bool, int, float, str)):
        if isinstance(v, float) and (v != v or v in (float("inf"), float("-inf"))):
            raise NovaRuntimeError(f"encode_json(): {path} is not a finite number")
        return v
    if isinstance(v, list):
        return [_to_json(x, f"{path}[{i}]") for i, x in enumerate(v)]
    if isinstance(v, dict):
        return {str(k): _to_json(x, f"{path}[{repr_value(k)}]") for k, x in v.items()}
    raise NovaTypeError(f"encode_json(): {path} is a {type_of(v)}, which JSON cannot represent")


def _parse_json(a, _):
    text = _s(a, 0, "parse_json")
    try:
        return _from_json(_json.loads(text))
    except _json.JSONDecodeError as e:
        raise NovaRuntimeError(f"parse_json(): invalid JSON at line {e.lineno}, column {e.colno}: {e.msg}") from None


def _encode_json(a, _):
    indent = expect(a[1], ("Int",), "encode_json", 2) if len(a) > 1 else None
    return _json.dumps(_to_json(a[0]), indent=indent, ensure_ascii=False)


JSON = {
    "parse_json": B("parse_json", _parse_json, 1, doc="Parse JSON text into NOVA values."),
    "encode_json": B("encode_json", _encode_json, 1, 2, doc="Encode a value as JSON text; optional indent."),
}


# ------------------------------------------------------------------- time

def _sleep(a, _):
    seconds = expect(a[0], NUM, "sleep", 1)
    if seconds < 0:
        raise NovaRuntimeError("sleep() needs a non-negative number of seconds")
    _time.sleep(seconds)
    return None


TIME = {
    "current_time": B("current_time", lambda a, _: _dt.datetime.now().strftime("%H:%M:%S"), 0,
                      doc="Local time as \"HH:MM:SS\"."),
    "date": B("date", lambda a, _: _dt.date.today().isoformat(), 0, doc="Local date as \"YYYY-MM-DD\"."),
    "timestamp": B("timestamp", lambda a, _: _time.time(), 0, doc="Seconds since 1970-01-01 UTC, as a Float."),
    "sleep": B("sleep", _sleep, 1, doc="Pause for a number of seconds."),
}


NATIVE_MODULES = {
    "math": MATH,
    "strings": STRINGS,
    "lists": LISTS,
    "filesystem": FILESYSTEM,
    "json": JSON,
    "time": TIME,
}
