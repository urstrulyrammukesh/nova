"""Core built-in functions, available in every NOVA program without an import."""

from __future__ import annotations

from .errors import NovaRuntimeError, NovaTypeError
from .runtime import (BuiltinFunction, check_map_key, display, is_int, is_number,
                      repr_value, type_of)


def expect(value, kinds: tuple, fn: str, position: int):
    """Raise a NOVA type error unless type_of(value) is one of `kinds`."""
    actual = type_of(value)
    if actual not in kinds:
        wanted = " or ".join(kinds)
        raise NovaTypeError(
            f"{fn}() argument {position} must be {wanted}, but got {actual} ({repr_value(value)})")
    return value


def _show(args, interp):
    interp.write(" ".join(display(a) for a in args) + "\n")
    return None


def _ask(args, interp):
    prompt = ""
    if args:
        prompt = display(args[0])
    return interp.read_line(prompt)


def _length(args, interp):
    v = expect(args[0], ("String", "List", "Map"), "length", 1)
    return len(v)


def _type_of(args, interp):
    return type_of(args[0])


def _to_text(args, interp):
    return display(args[0])


def _to_int(args, interp):
    v = args[0]
    if is_int(v):
        return v
    if isinstance(v, float):
        if v != v or v in (float("inf"), float("-inf")):
            raise NovaRuntimeError(f"Cannot convert {display(v)} to Int")
        return int(v)
    if isinstance(v, str):
        try:
            return int(v.strip().replace("_", ""))
        except ValueError:
            raise NovaRuntimeError(f"Cannot convert {repr_value(v)} to Int",
                                   hint="The text must contain a whole number, like \"42\".") from None
    if isinstance(v, bool):
        return 1 if v else 0
    raise NovaTypeError(f"Cannot convert {type_of(v)} to Int")


def _to_float(args, interp):
    v = args[0]
    if is_number(v):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v.strip().replace("_", ""))
        except ValueError:
            raise NovaRuntimeError(f"Cannot convert {repr_value(v)} to Float",
                                   hint="The text must contain a number, like \"3.14\".") from None
    raise NovaTypeError(f"Cannot convert {type_of(v)} to Float")


def _range(args, interp):
    for i, a in enumerate(args, start=1):
        expect(a, ("Int",), "range", i)
    if len(args) == 3 and args[2] == 0:
        raise NovaRuntimeError("range() step cannot be 0")
    result = list(range(*args))
    if len(result) > 10_000_000:
        raise NovaRuntimeError("range() would create more than 10,000,000 items")
    return result


def _append(args, interp):
    expect(args[0], ("List",), "append", 1).append(args[1])
    return None


def _keys(args, interp):
    return list(expect(args[0], ("Map",), "keys", 1).keys())


def _values(args, interp):
    return list(expect(args[0], ("Map",), "values", 1).values())


def _has_key(args, interp):
    m = expect(args[0], ("Map",), "has_key", 1)
    return check_map_key(args[1]) in m


def _assert(args, interp):
    cond = expect(args[0], ("Bool",), "assert", 1)
    if not cond:
        message = display(args[1]) if len(args) > 1 else "Assertion failed"
        raise NovaRuntimeError(message)
    return None


CORE_BUILTINS = [
    BuiltinFunction("show", _show, 0, None, "Print values separated by spaces."),
    BuiltinFunction("ask", _ask, 0, 1, "Read a line of text from the user, with an optional prompt."),
    BuiltinFunction("length", _length, 1, 1, "Number of items in a String, List or Map."),
    BuiltinFunction("type_of", _type_of, 1, 1, "Name of a value's type, e.g. \"Int\"."),
    BuiltinFunction("to_text", _to_text, 1, 1, "Convert any value to a String."),
    BuiltinFunction("to_int", _to_int, 1, 1, "Convert a Float, String or Bool to an Int."),
    BuiltinFunction("to_float", _to_float, 1, 1, "Convert an Int or String to a Float."),
    BuiltinFunction("range", _range, 1, 3, "List of Ints: range(end), range(start, end), range(start, end, step)."),
    BuiltinFunction("append", _append, 2, 2, "Add an item to the end of a list."),
    BuiltinFunction("keys", _keys, 1, 1, "List of a map's keys."),
    BuiltinFunction("values", _values, 1, 1, "List of a map's values."),
    BuiltinFunction("has_key", _has_key, 2, 2, "true if the map contains the key."),
    BuiltinFunction("assert", _assert, 1, 2, "Stop with an error if the condition is false."),
]

BUILTINS = {b.name: b for b in CORE_BUILTINS}

# Names users often bring from other languages -> NOVA equivalents.
FOREIGN_NAMES = {
    "print": "show",
    "println": "show",
    "console": "show",
    "input": "ask",
    "len": "length",
    "str": "to_text",
    "string": "to_text",
    "int": "to_int",
    "float": "to_float",
    "type": "type_of",
    "typeof": "type_of",
    "True": "true",
    "False": "false",
    "None": "null",
    "nil": "null",
    "undefined": "null",
    "self": None,
}
