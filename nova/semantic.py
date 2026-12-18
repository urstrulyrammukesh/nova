"""Semantic analysis: checks a parsed program before it runs.

Checks performed (all errors are collected, not just the first):
  * undefined names, with "did you mean" suggestions
  * duplicate declarations in the same scope
  * assignment to constants, functions, builtins and modules
  * assignment to names that were never declared
  * argument counts for calls to known functions, builtins and module members
  * `return` outside a function, `break` / `continue` outside a loop
  * duplicate parameter names
  * unknown modules in `import`, and unknown members of imported modules
  * unknown type names in annotations
  * literal values that contradict a type annotation (e.g. let n: Int = "x")

Function declarations are hoisted within their block (so functions may call
functions declared later), and function bodies are analyzed after the block
that contains them, matching how the interpreter executes them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import ast_nodes as ast
from .builtins import BUILTINS, FOREIGN_NAMES
from .errors import NovaError, NovaImportError, NovaTypeError, SemanticError, suggest
from .modules import resolve
from .runtime import TYPE_NAMES, BuiltinFunction, type_of
from .stdlib import stdlib_names


@dataclass
class Symbol:
    kind: str                     # variable, constant, function, builtin, module, parameter
    arity: tuple | None = None    # (min, max) - max None means variadic
    exports: dict | None = None   # module members: name -> Symbol (None = unknown)
    type_name: str | None = None


class Scope:
    def __init__(self, parent: "Scope | None" = None):
        self.symbols: dict[str, Symbol] = {}
        self.parent = parent

    def lookup(self, name):
        s = self
        while s is not None:
            if name in s.symbols:
                return s.symbols[name]
            s = s.parent
        return None

    def visible(self):
        names, s = set(), self
        while s is not None:
            names.update(s.symbols)
            s = s.parent
        return names


def _symbol_for_value(value) -> Symbol:
    if isinstance(value, BuiltinFunction):
        return Symbol("builtin", (value.min_args, value.max_args))
    return Symbol("constant")


def _literal_type(expr):
    if isinstance(expr, ast.Literal):
        return type_of(expr.value)
    if isinstance(expr, ast.ListLiteral):
        return "List"
    if isinstance(expr, ast.MapLiteral):
        return "Map"
    return None


def _type_accepts(declared, actual):
    return (declared in ("Any", actual) or (declared == "Float" and actual == "Int")
            or (declared == "Number" and actual in ("Int", "Float")))


_export_cache: dict = {}


def module_exports(kind, payload) -> dict | None:
    if kind == "native":
        return {name: _symbol_for_value(v) for name, v in payload.items()}
    path = Path(payload).resolve()
    if path in _export_cache:
        return _export_cache[path]
    from .parser import parse  # local import avoids a cycle
    try:
        program = parse(path.read_text(encoding="utf-8"), str(path))
    except (NovaError, OSError):
        return None  # the interpreter reports the real problem on import
    exports = {}
    for stmt in program.body:
        if isinstance(stmt, ast.FunctionDecl):
            exports[stmt.name] = Symbol("function", (len(stmt.params), len(stmt.params)))
        elif isinstance(stmt, ast.LetStmt):
            exports[stmt.name] = Symbol("constant" if stmt.constant else "variable", type_name=stmt.type_name)
        elif isinstance(stmt, ast.ImportStmt):
            exports[stmt.alias or stmt.module] = Symbol("module")
    _export_cache[path] = exports
    return exports


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


class Analyzer:
    def __init__(self, file: str = "<input>", repl: bool = False):
        self.file = file
        self.repl = repl
        builtin_scope = Scope()
        for name, b in BUILTINS.items():
            builtin_scope.symbols[name] = Symbol("builtin", (b.min_args, b.max_args))
        self.global_scope = Scope(builtin_scope)
        self.errors: list[NovaError] = []
        self.in_function = False
        self.loop_depth = 0

    # -- entry point -------------------------------------------------------
    def analyze(self, program: ast.Program) -> list[NovaError]:
        self.errors = []
        self.block(program.body, self.global_scope)
        self.errors.sort(key=lambda e: (e.line or 0, e.column or 0))
        return self.errors

    def error(self, message, node, hint=None, cls=SemanticError):
        self.errors.append(cls(message, node.line, node.column, hint=hint, file=self.file))

    # -- blocks and declarations ---------------------------------------------
    def declare(self, scope, name, symbol, node, what):
        if name in scope.symbols and not self.repl and scope is not self._builtin_scope():
            self.error(f"'{name}' is already declared in this scope", node,
                       hint=f"Use '{name} = ...' to change it, or pick a different name for the new {what}.")
            return
        scope.symbols[name] = symbol

    def _builtin_scope(self):
        return self.global_scope.parent

    def block(self, stmts, scope):
        for s in stmts:
            if isinstance(s, ast.FunctionDecl):
                self.declare(scope, s.name, Symbol("function", (len(s.params), len(s.params))), s, "function")
        pending = []
        for s in stmts:
            self.stmt(s, scope, pending)
        for decl in pending:
            self.function_body(decl, scope)

    def function_body(self, decl: ast.FunctionDecl, scope):
        saved = (self.in_function, self.loop_depth)
        self.in_function, self.loop_depth = True, 0
        inner = Scope(scope)
        for p in decl.params:
            if p.name in inner.symbols:
                self.error(f"Duplicate parameter '{p.name}' in function '{decl.name}'", decl)
            self.check_type_name(p.type_name, decl)
            inner.symbols[p.name] = Symbol("parameter", type_name=p.type_name)
        self.check_type_name(decl.return_type, decl)
        self.block(decl.body, inner)
        self.in_function, self.loop_depth = saved

    def loop_body(self, body, scope, loop_var=None):
        inner = Scope(scope)
        if loop_var:
            inner.symbols[loop_var] = Symbol("variable")
        self.loop_depth += 1
        self.block(body, inner)
        self.loop_depth -= 1

    def check_type_name(self, type_name, node):
        if type_name and type_name not in TYPE_NAMES:
            self.error(f"Unknown type '{type_name}'", node,
                       hint=suggest(type_name, TYPE_NAMES) or "Known types: " + ", ".join(TYPE_NAMES))

    # -- statements -----------------------------------------------------------
    def stmt(self, s, scope, pending):
        if isinstance(s, ast.LetStmt):
            self.expr(s.value, scope)
            self.check_type_name(s.type_name, s)
            actual = _literal_type(s.value)
            if s.type_name in TYPE_NAMES and actual and not _type_accepts(s.type_name, actual):
                self.error(f"'{s.name}' is declared as {s.type_name}, but is given a {actual}", s.value,
                           cls=NovaTypeError)
            kind = "constant" if s.constant else "variable"
            self.declare(scope, s.name, Symbol(kind, type_name=s.type_name), s, kind)
        elif isinstance(s, ast.AssignStmt):
            self.expr(s.value, scope)
            if isinstance(s.target, ast.Name):
                self.assign_name(s, scope)
            else:
                self.expr(s.target, scope)
        elif isinstance(s, ast.ExprStmt):
            self.expr(s.expr, scope)
        elif isinstance(s, ast.FunctionDecl):
            pending.append(s)
        elif isinstance(s, ast.ReturnStmt):
            if not self.in_function:
                self.error("'return' can only be used inside a function", s)
            if s.value is not None:
                self.expr(s.value, scope)
        elif isinstance(s, (ast.BreakStmt, ast.ContinueStmt)):
            if self.loop_depth == 0:
                word = "break" if isinstance(s, ast.BreakStmt) else "continue"
                self.error(f"'{word}' can only be used inside a loop", s)
        elif isinstance(s, ast.WhenStmt):
            for cond, body in s.branches:
                self.expr(cond, scope)
                self.block(body, Scope(scope))
            if s.otherwise is not None:
                self.block(s.otherwise, Scope(scope))
        elif isinstance(s, ast.WhileStmt):
            self.expr(s.condition, scope)
            self.loop_body(s.body, scope)
        elif isinstance(s, ast.RepeatStmt):
            self.expr(s.count, scope)
            self.loop_body(s.body, scope)
        elif isinstance(s, ast.ForStmt):
            self.expr(s.iterable, scope)
            self.loop_body(s.body, scope, s.var)
        elif isinstance(s, ast.ImportStmt):
            self.import_stmt(s, scope)
        elif isinstance(s, ast.PassStmt):
            pass
        else:  # pragma: no cover - every node type is handled above
            raise AssertionError(f"unhandled statement {type(s).__name__}")

    def assign_name(self, s: ast.AssignStmt, scope):
        name = s.target.name
        sym = scope.lookup(name)
        if sym is None:
            hint = suggest(name, scope.visible()) or f"Declare it first: let {name} = ..."
            self.error(f"Cannot assign to undeclared variable '{name}'", s.target, hint=hint)
            return
        if sym.kind in ("constant", "function", "builtin", "module"):
            self.error(f"Cannot assign to {sym.kind} '{name}'", s.target,
                       hint="Declare it with 'let' instead of 'const' if it needs to change."
                       if sym.kind == "constant" else None)
            return
        actual = _literal_type(s.value)
        if s.op == "=" and sym.type_name in TYPE_NAMES and actual and not _type_accepts(sym.type_name, actual):
            self.error(f"'{name}' is declared as {sym.type_name}, but is assigned a {actual}", s.value,
                       cls=NovaTypeError)

    def import_stmt(self, s: ast.ImportStmt, scope):
        found = resolve(s.module, self.file)
        exports = None
        if found is None:
            self.error(f"Module '{s.module}' not found", s,
                       hint=suggest(s.module, stdlib_names()) or
                       f"Standard modules: {', '.join(stdlib_names())}. "
                       f"Local modules are looked up as '{s.module}.nova' next to this file.",
                       cls=NovaImportError)
        else:
            exports = module_exports(*found)
        self.declare(scope, s.alias or s.module, Symbol("module", exports=exports), s, "import")

    # -- expressions ---------------------------------------------------------
    def expr(self, e, scope):
        if isinstance(e, ast.Literal):
            return
        if isinstance(e, ast.Name):
            if scope.lookup(e.name) is None:
                hint = suggest(e.name, scope.visible())
                if hint is None and e.name in FOREIGN_NAMES and FOREIGN_NAMES[e.name]:
                    hint = f"NOVA uses '{FOREIGN_NAMES[e.name]}' instead."
                self.error(f"Undefined variable '{e.name}'", e, hint=hint)
            return
        if isinstance(e, ast.ListLiteral):
            for item in e.items:
                self.expr(item, scope)
        elif isinstance(e, ast.MapLiteral):
            for k, v in e.entries:
                self.expr(k, scope)
                self.expr(v, scope)
        elif isinstance(e, ast.Unary):
            self.expr(e.operand, scope)
        elif isinstance(e, (ast.Binary, ast.Logical)):
            self.expr(e.left, scope)
            self.expr(e.right, scope)
        elif isinstance(e, ast.Index):
            self.expr(e.target, scope)
            self.expr(e.index, scope)
        elif isinstance(e, ast.Member):
            self.member(e, scope)
        elif isinstance(e, ast.Call):
            self.expr(e.callee, scope)
            for a in e.args:
                self.expr(a, scope)
            self.check_arity(e, scope)

    def member(self, e: ast.Member, scope):
        self.expr(e.target, scope)
        if isinstance(e.target, ast.Name):
            sym = scope.lookup(e.target.name)
            if sym and sym.kind == "module" and sym.exports is not None and e.name not in sym.exports:
                self.error(f"Module '{e.target.name}' has no member '{e.name}'", e,
                           hint=suggest(e.name, sym.exports), cls=NovaImportError)

    def _callee_symbol(self, callee, scope):
        if isinstance(callee, ast.Name):
            return callee.name, scope.lookup(callee.name)
        if isinstance(callee, ast.Member) and isinstance(callee.target, ast.Name):
            mod = scope.lookup(callee.target.name)
            if mod and mod.kind == "module" and mod.exports:
                return f"{callee.target.name}.{callee.name}", mod.exports.get(callee.name)
        return None, None

    def check_arity(self, call: ast.Call, scope):
        name, sym = self._callee_symbol(call.callee, scope)
        if not sym or not sym.arity:
            return
        lo, hi = sym.arity
        n = len(call.args)
        if lo <= n and (hi is None or n <= hi):
            return
        if hi is None:
            expected = f"at least {plural(lo, 'argument')}"
        elif lo == hi:
            expected = plural(lo, "argument")
        else:
            expected = f"{lo} to {hi} arguments"
        self.error(f"'{name}' expects {expected}, but got {n}", call, cls=NovaTypeError)


def analyze(program: ast.Program, file: str = "<input>") -> list[NovaError]:
    return Analyzer(file).analyze(program)
