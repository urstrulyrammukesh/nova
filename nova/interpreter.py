"""Tree-walking interpreter for NOVA."""

from __future__ import annotations

import sys
from pathlib import Path

from . import ast_nodes as ast
from .builtins import BUILTINS
from .environment import Environment
from .errors import (Frame, NovaError, NovaImportError, NovaRuntimeError, NovaTypeError,
                     suggest)
from .modules import resolve
from .runtime import (BuiltinFunction, NovaFunction, NovaModule, check_map_key, check_type,
                      display, is_int, is_number, repr_value, type_of, values_equal)

MAX_CALL_DEPTH = 1000


class ReturnSignal(Exception):
    __slots__ = ("value",)

    def __init__(self, value):
        self.value = value


class BreakSignal(Exception):
    pass


class ContinueSignal(Exception):
    pass


class Interpreter:
    def __init__(self, file: str = "<input>", stdout=None, stdin=None, repl: bool = False):
        self.file = file
        self.stdout = stdout if stdout is not None else sys.stdout
        self.stdin = stdin if stdin is not None else sys.stdin
        self.builtins = Environment()
        for name, b in BUILTINS.items():
            self.builtins.define(name, b, constant=True)
        self.globals = Environment(self.builtins, allow_redeclare=repl)
        self.call_stack: list[Frame] = []
        self.modules: dict = {}         # resolved path or native name -> NovaModule
        self.loading: set = set()       # modules currently being imported (cycle detection)
        self._exec = {
            ast.LetStmt: self.exec_let,
            ast.AssignStmt: self.exec_assign,
            ast.ExprStmt: self.exec_expr_stmt,
            ast.FunctionDecl: self.exec_function_decl,
            ast.ReturnStmt: self.exec_return,
            ast.WhenStmt: self.exec_when,
            ast.WhileStmt: self.exec_while,
            ast.RepeatStmt: self.exec_repeat,
            ast.ForStmt: self.exec_for,
            ast.BreakStmt: self.exec_break,
            ast.ContinueStmt: self.exec_continue,
            ast.PassStmt: lambda s, env: None,
            ast.ImportStmt: self.exec_import,
        }
        self._eval = {
            ast.Literal: lambda e, env: e.value,
            ast.Name: self.eval_name,
            ast.ListLiteral: self.eval_list,
            ast.MapLiteral: self.eval_map,
            ast.Unary: self.eval_unary,
            ast.Binary: self.eval_binary,
            ast.Logical: self.eval_logical,
            ast.Call: self.eval_call,
            ast.Index: self.eval_index,
            ast.Member: self.eval_member,
        }

    # -- I/O used by builtins --------------------------------------------------
    def write(self, text: str):
        self.stdout.write(text)

    def read_line(self, prompt: str):
        if prompt:
            self.write(prompt)
            self.stdout.flush()
        line = self.stdin.readline()
        if line == "":
            return None  # end of input
        return line.rstrip("\n")

    # -- errors ----------------------------------------------------------------
    def fail(self, cls, message, node, hint=None):
        err = cls(message, node.line, node.column, hint=hint, file=self.file)
        err.stack = list(self.call_stack)
        return err

    def locate(self, err: NovaError, node):
        """Attach a location to an error raised without one (e.g. by a builtin)."""
        if err.line is None:
            err.line, err.column, err.file = node.line, node.column, self.file
            err.stack = list(self.call_stack)
        return err

    # -- running ---------------------------------------------------------------
    def run(self, program: ast.Program, env: Environment | None = None):
        """Execute a program. Returns the value of a trailing expression statement
        (used by the REPL), otherwise None."""
        env = env or self.globals
        old_limit = sys.getrecursionlimit()
        sys.setrecursionlimit(max(old_limit, MAX_CALL_DEPTH * 40))
        try:
            return self.exec_block(program.body, env, last_value=True)
        except RecursionError:
            raise NovaRuntimeError("Stack overflow: too much nested recursion",
                                   hint=f"NOVA allows at most {MAX_CALL_DEPTH} nested function calls.",
                                   file=self.file) from None
        finally:
            sys.setrecursionlimit(old_limit)

    def exec_block(self, stmts, env, last_value=False):
        # Hoist function declarations so functions can call each other in any order.
        for s in stmts:
            if type(s) is ast.FunctionDecl:
                self.declare(env, s.name, self.make_function(s, env), s, constant=True)
        result = None
        execute = self._exec
        for s in stmts:
            if type(s) is ast.FunctionDecl:
                continue
            if last_value and type(s) is ast.ExprStmt:
                result = self.evaluate(s.expr, env)
            else:
                result = None
                execute[type(s)](s, env)
        return result

    def evaluate(self, e, env):
        return self._eval[type(e)](e, env)

    def declare(self, env, name, value, node, constant=False, type_name=None):
        if env.declared_here(name) and not env.allow_redeclare:
            raise self.fail(NovaRuntimeError, f"'{name}' is already declared in this scope", node)
        env.define(name, value, constant, type_name)

    def make_function(self, decl: ast.FunctionDecl, env):
        return NovaFunction(decl.name, decl.params, decl.return_type, decl.body, env, self.file)

    # -- statements --------------------------------------------------------------
    def exec_let(self, s: ast.LetStmt, env):
        value = self.evaluate(s.value, env)
        if s.type_name:
            value = self.checked(value, s.type_name, f"'{s.name}'", s.value)
        self.declare(env, s.name, value, s, s.constant, s.type_name)

    def checked(self, value, type_name, what, node):
        try:
            return check_type(value, type_name, what)
        except NovaTypeError as e:
            raise self.locate(e, node)

    def exec_assign(self, s: ast.AssignStmt, env):
        value = self.evaluate(s.value, env)
        target = s.target
        if type(target) is ast.Name:
            name = target.name
            scope = env.find(name)
            if scope is None:
                raise self.fail(NovaRuntimeError, f"Cannot assign to undeclared variable '{name}'", target,
                                hint=suggest(name, env.visible_names()) or f"Declare it first: let {name} = ...")
            if name in scope.constants:
                raise self.fail(NovaRuntimeError, f"Cannot assign to constant '{name}'", target)
            if s.op != "=":
                value = self.binary_op(s.op[0], scope.values[name], value, s)
            declared = scope.types.get(name)
            if declared:
                value = self.checked(value, declared, f"'{name}'", s.value)
            scope.values[name] = value
            return
        # Index assignment: items[i] = v / scores["amy"] += 1
        container = self.evaluate(target.target, env)
        key = self.evaluate(target.index, env)
        if s.op != "=":
            value = self.binary_op(s.op[0], self.index_value(container, key, target), value, s)
        if isinstance(container, list):
            idx = self.list_index(container, key, target)
            container[idx] = value
        elif isinstance(container, dict):
            try:
                container[check_map_key(key)] = value
            except NovaError as e:
                raise self.locate(e, target.index)
        else:
            raise self.fail(NovaTypeError, f"Cannot assign by index into a {type_of(container)}", target,
                            hint="Only List items and Map entries can be assigned with [...]. "
                                 "Strings cannot be changed in place.")

    def exec_expr_stmt(self, s, env):
        self.evaluate(s.expr, env)

    def exec_function_decl(self, s, env):  # hoisted by exec_block; nothing to do here
        pass

    def exec_return(self, s, env):
        raise ReturnSignal(None if s.value is None else self.evaluate(s.value, env))

    def condition(self, expr, env, what):
        value = self.evaluate(expr, env)
        if not isinstance(value, bool):
            raise self.fail(NovaTypeError, f"The {what} must be a Bool (true or false), but got {type_of(value)}",
                            expr, hint="Use a comparison, for example: when count > 0:")
        return value

    def exec_when(self, s: ast.WhenStmt, env):
        for cond, body in s.branches:
            if self.condition(cond, env, "condition of 'when'"):
                self.exec_block(body, Environment(env))
                return
        if s.otherwise is not None:
            self.exec_block(s.otherwise, Environment(env))

    def exec_while(self, s: ast.WhileStmt, env):
        while self.condition(s.condition, env, "condition of 'while'"):
            try:
                self.exec_block(s.body, Environment(env))
            except BreakSignal:
                break
            except ContinueSignal:
                continue

    def exec_repeat(self, s: ast.RepeatStmt, env):
        count = self.evaluate(s.count, env)
        if not is_int(count):
            raise self.fail(NovaTypeError, f"'repeat' needs an Int count, but got {type_of(count)}", s.count)
        if count < 0:
            raise self.fail(NovaRuntimeError, f"'repeat' count cannot be negative ({count})", s.count)
        for _ in range(count):
            try:
                self.exec_block(s.body, Environment(env))
            except BreakSignal:
                break
            except ContinueSignal:
                continue

    def exec_for(self, s: ast.ForStmt, env):
        iterable = self.evaluate(s.iterable, env)
        if isinstance(iterable, list):
            items = list(iterable)      # iterate over a snapshot; changing the list is safe
        elif isinstance(iterable, str):
            items = list(iterable)
        elif isinstance(iterable, dict):
            items = list(iterable.keys())
        else:
            raise self.fail(NovaTypeError, f"Cannot loop over a {type_of(iterable)}", s.iterable,
                            hint="'for' works with a List, a String (its characters) or a Map (its keys). "
                                 "To count, use range(n).")
        for item in items:
            loop_env = Environment(env)
            loop_env.define(s.var, item)
            try:
                self.exec_block(s.body, loop_env)
            except BreakSignal:
                break
            except ContinueSignal:
                continue

    def exec_break(self, s, env):
        raise BreakSignal()

    def exec_continue(self, s, env):
        raise ContinueSignal()

    def exec_import(self, s: ast.ImportStmt, env):
        module = self.load_module(s.module, s)
        self.declare(env, s.alias or s.module, module, s, constant=True)

    def load_module(self, name, node) -> NovaModule:
        found = resolve(name, self.file)
        if found is None:
            raise self.fail(NovaImportError, f"Module '{name}' not found", node)
        kind, payload = found
        if kind == "native":
            if name not in self.modules:
                self.modules[name] = NovaModule(name, dict(payload))
            return self.modules[name]
        path = Path(payload).resolve()
        if path in self.modules:
            return self.modules[path]
        if path in self.loading:
            raise self.fail(NovaImportError, f"Circular import of module '{name}'", node,
                            hint="Two modules import each other. Move the shared code into a third module.")
        from .parser import parse
        from .semantic import Analyzer
        source = path.read_text(encoding="utf-8")
        program = parse(source, str(path))
        errors = Analyzer(str(path)).analyze(program)
        if errors:
            raise errors[0]
        self.loading.add(path)
        saved_file = self.file
        self.file = str(path)
        module_env = Environment(self.builtins)
        try:
            self.exec_block(program.body, module_env)
        finally:
            self.file = saved_file
            self.loading.discard(path)
        module = NovaModule(name, dict(module_env.values), str(path))
        self.modules[path] = module
        return module

    # -- expressions -------------------------------------------------------------
    def eval_name(self, e: ast.Name, env):
        scope = env
        name = e.name
        while scope is not None:
            values = scope.values
            if name in values:
                return values[name]
            scope = scope.parent
        raise self.fail(NovaRuntimeError, f"Undefined variable '{name}'", e,
                        hint=suggest(name, env.visible_names()))

    def eval_list(self, e, env):
        return [self.evaluate(item, env) for item in e.items]

    def eval_map(self, e, env):
        result = {}
        for k, v in e.entries:
            key = self.evaluate(k, env)
            try:
                result[check_map_key(key)] = self.evaluate(v, env)
            except NovaError as err:
                raise self.locate(err, k)
        return result

    def eval_unary(self, e: ast.Unary, env):
        v = self.evaluate(e.operand, env)
        if e.op == "not":
            if not isinstance(v, bool):
                raise self.fail(NovaTypeError, f"'not' needs a Bool, but got {type_of(v)}", e)
            return not v
        if not is_number(v):
            raise self.fail(NovaTypeError, f"Unary '{e.op}' needs a number, but got {type_of(v)}", e)
        return -v if e.op == "-" else v

    def eval_logical(self, e: ast.Logical, env):
        left = self.evaluate(e.left, env)
        if not isinstance(left, bool):
            raise self.fail(NovaTypeError, f"'{e.op}' needs Bool values, but the left side is {type_of(left)}", e.left)
        if e.op == "and" and not left:
            return False
        if e.op == "or" and left:
            return True
        right = self.evaluate(e.right, env)
        if not isinstance(right, bool):
            raise self.fail(NovaTypeError, f"'{e.op}' needs Bool values, but the right side is {type_of(right)}", e.right)
        return right

    def eval_binary(self, e: ast.Binary, env):
        return self.binary_op(e.op, self.evaluate(e.left, env), self.evaluate(e.right, env), e)

    def binary_op(self, op, a, b, node):
        num = is_number(a) and is_number(b)
        if op == "+":
            if num:
                return a + b
            if isinstance(a, str) and isinstance(b, str):
                return a + b
            if isinstance(a, list) and isinstance(b, list):
                return a + b
            hint = None
            if isinstance(a, str) or isinstance(b, str):
                hint = "Convert the other value with to_text(...) first, e.g. \"Age: \" + to_text(age)"
            raise self.type_mismatch("add", a, b, node, hint)
        if op == "-":
            if num:
                return a - b
            raise self.type_mismatch("subtract", a, b, node)
        if op == "*":
            if num:
                return a * b
            if (isinstance(a, (str, list)) and is_int(b)) or (is_int(a) and isinstance(b, (str, list))):
                return a * b
            raise self.type_mismatch("multiply", a, b, node)
        if op in ("/", "//", "%"):
            if not num:
                raise self.type_mismatch("divide", a, b, node)
            if b == 0:
                raise self.fail(NovaRuntimeError, "Division by zero", node)
            if op == "/":
                return a / b
            return a // b if op == "//" else a % b
        if op == "**":
            if not num:
                raise self.type_mismatch("raise", a, b, node)
            if is_int(b) and b > 100_000:
                raise self.fail(NovaRuntimeError, f"Exponent {b} is too large", node)
            try:
                return a ** b
            except ZeroDivisionError:
                raise self.fail(NovaRuntimeError, "Cannot raise 0 to a negative power", node) from None
            except OverflowError:
                raise self.fail(NovaRuntimeError, "Number too large", node) from None
        if op == "==":
            return values_equal(a, b)
        if op == "!=":
            return not values_equal(a, b)
        if op in ("<", ">", "<=", ">="):
            if not (num or (isinstance(a, str) and isinstance(b, str))):
                raise self.fail(NovaTypeError, f"Cannot compare {type_of(a)} and {type_of(b)} with '{op}'", node,
                                hint="Ordering comparisons work between two numbers or two Strings.")
            if op == "<":
                return a < b
            if op == ">":
                return a > b
            return a <= b if op == "<=" else a >= b
        if op in ("in", "not in"):
            if isinstance(b, list):
                found = any(values_equal(a, x) for x in b)
            elif isinstance(b, str):
                if not isinstance(a, str):
                    raise self.fail(NovaTypeError, f"'in' with a String needs a String on the left, not {type_of(a)}", node)
                found = a in b
            elif isinstance(b, dict):
                found = (isinstance(a, str) or is_int(a)) and a in b
            else:
                raise self.fail(NovaTypeError, f"Cannot use 'in' with a {type_of(b)}", node)
            return found if op == "in" else not found
        raise self.fail(NovaRuntimeError, f"Unknown operator '{op}'", node)  # pragma: no cover

    def type_mismatch(self, verb, a, b, node, hint=None):
        return self.fail(NovaTypeError, f"Cannot {verb} {type_of(a)} and {type_of(b)}", node, hint=hint)

    def eval_index(self, e: ast.Index, env):
        return self.index_value(self.evaluate(e.target, env), self.evaluate(e.index, env), e)

    def list_index(self, seq, key, node):
        if not is_int(key):
            raise self.fail(NovaTypeError, f"List indexes must be Int, not {type_of(key)}", node)
        n = len(seq)
        if not -n <= key < n:
            raise self.fail(NovaRuntimeError, f"Index {key} is out of range (length is {n})", node,
                            hint=f"Valid indexes are 0 to {n - 1}." if n else "The list is empty.")
        return key

    def index_value(self, container, key, node):
        if isinstance(container, (list, str)):
            return container[self.list_index(container, key, node)]
        if isinstance(container, dict):
            if (isinstance(key, str) or is_int(key)) and key in container:
                return container[key]
            if not (isinstance(key, str) or is_int(key)):
                raise self.fail(NovaTypeError, f"Map keys must be String or Int, not {type_of(key)}", node)
            hint = suggest(key, [k for k in container if isinstance(k, str)]) if isinstance(key, str) else None
            raise self.fail(NovaRuntimeError, f"Key {repr_value(key)} not found in map", node,
                            hint=hint or "Check with has_key(map, key) before reading.")
        raise self.fail(NovaTypeError, f"Cannot index into a {type_of(container)}", node)

    def eval_member(self, e: ast.Member, env):
        target = self.evaluate(e.target, env)
        if isinstance(target, NovaModule):
            if e.name in target.members:
                return target.members[e.name]
            raise self.fail(NovaImportError, f"Module '{target.name}' has no member '{e.name}'", e,
                            hint=suggest(e.name, target.members))
        hint = None
        if isinstance(target, dict):
            hint = f'To read a map entry, write map["{e.name}"].'
        raise self.fail(NovaTypeError, f"A {type_of(target)} has no member '{e.name}'", e, hint=hint)

    def eval_call(self, e: ast.Call, env):
        callee = self.evaluate(e.callee, env)
        args = [self.evaluate(a, env) for a in e.args]
        return self.call(callee, args, e)

    def call(self, fn, args, node):
        if isinstance(fn, NovaFunction):
            return self.call_nova(fn, args, node)
        if isinstance(fn, BuiltinFunction):
            n = len(args)
            if n < fn.min_args or (fn.max_args is not None and n > fn.max_args):
                raise self.fail(NovaTypeError, f"'{fn.name}' expects {self.arity_text(fn)}, but got {n}", node)
            try:
                return fn.fn(args, self)
            except NovaError as err:
                raise self.locate(err, node)
            except RecursionError:
                raise
            except (ValueError, OverflowError, MemoryError) as exc:
                raise self.fail(NovaRuntimeError, f"{fn.name}() failed: {exc}", node) from None
        raise self.fail(NovaTypeError, f"A {type_of(fn)} is not a function and cannot be called", node)

    @staticmethod
    def arity_text(fn: BuiltinFunction) -> str:
        if fn.max_args is None:
            return f"at least {fn.min_args} argument" + ("" if fn.min_args == 1 else "s")
        if fn.min_args == fn.max_args:
            return f"{fn.min_args} argument" + ("" if fn.min_args == 1 else "s")
        return f"{fn.min_args} to {fn.max_args} arguments"

    def call_nova(self, fn: NovaFunction, args, node):
        params = fn.params
        if len(args) != len(params):
            expected = f"{len(params)} argument" + ("" if len(params) == 1 else "s")
            raise self.fail(NovaTypeError, f"'{fn.name}' expects {expected}, but got {len(args)}", node)
        if len(self.call_stack) >= MAX_CALL_DEPTH:
            raise self.fail(NovaRuntimeError, "Stack overflow: too much nested recursion", node,
                            hint=f"NOVA allows at most {MAX_CALL_DEPTH} nested function calls. "
                                 "Check that your recursive function has a base case.")
        env = Environment(fn.closure)
        for p, value in zip(params, args):
            if p.type_name:
                value = self.checked(value, p.type_name, f"Parameter '{p.name}' of '{fn.name}'", node)
            env.values[p.name] = value
        self.call_stack.append(Frame(fn.name, self.file, node.line))
        saved_file = self.file
        self.file = fn.file
        try:
            self.exec_block(fn.body, env)
            result = None
        except ReturnSignal as r:
            result = r.value
        finally:
            self.file = saved_file
            self.call_stack.pop()
        if fn.return_type:
            result = self.checked(result, fn.return_type, f"Function '{fn.name}'", node)
        return result


def show_value(value) -> str:
    """How the REPL echoes an expression's value."""
    return repr_value(value) if not isinstance(value, (NovaFunction, BuiltinFunction, NovaModule)) else display(value)
