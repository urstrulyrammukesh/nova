"""Lexical environments (scopes) used by the interpreter.

Each block (function body, loop body, `when` branch) gets its own
Environment whose parent is the enclosing one, giving NOVA block scoping.
"""

from __future__ import annotations


class Environment:
    __slots__ = ("values", "constants", "types", "parent", "allow_redeclare")

    def __init__(self, parent: "Environment | None" = None, allow_redeclare: bool = False):
        self.values: dict = {}
        self.constants: set = set()
        self.types: dict = {}        # name -> declared type annotation
        self.parent = parent
        self.allow_redeclare = allow_redeclare

    def declared_here(self, name: str) -> bool:
        return name in self.values

    def define(self, name: str, value, constant: bool = False, type_name: str | None = None):
        self.values[name] = value
        if constant:
            self.constants.add(name)
        else:
            self.constants.discard(name)
        if type_name:
            self.types[name] = type_name
        else:
            self.types.pop(name, None)

    def find(self, name: str) -> "Environment | None":
        env = self
        while env is not None:
            if name in env.values:
                return env
            env = env.parent
        return None

    def visible_names(self) -> set:
        names = set()
        env = self
        while env is not None:
            names.update(env.values)
            env = env.parent
        return names
