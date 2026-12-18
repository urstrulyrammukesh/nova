"""`nova format`: reprints a NOVA program in the canonical style.

Style rules:
  * 4 spaces per indentation level; single-line blocks are expanded.
  * One space around binary operators and `=`; `, ` between items; `key: value` in maps.
  * Grouping parentheses the author wrote are kept; nothing else is added.
  * Number and string literals are kept exactly as written (1_000, 'single quotes', escapes).
  * Runs of blank lines collapse to one; blocks never start with a blank line.
  * Top-level functions are separated from surrounding code by a blank line.
  * A list, map or call whose items the author put on separate lines (or that
    contains a comment) is printed one item per line with a trailing comma.
  * Every comment is kept. Comments on their own line stay on their own line;
    end-of-line comments stay at the end of the line they were on.

Safety: the result is parsed again and compared with the original syntax tree
and comment list. If anything differs, FormatError is raised and the caller
must leave the file unchanged. The formatter never wraps long lines.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import fields, is_dataclass

from . import ast_nodes as ast
from .errors import NovaError
from .lexer import Lexer
from .parser import Parser

INDENT = "    "
NUMBER_RE = re.compile(r"[0-9][0-9_]*(?:\.[0-9][0-9_]*)?(?:[eE][+-]?[0-9]+)?")


class FormatError(NovaError):
    kind = "Format error"


def last_line(node) -> int:
    """Highest source line covered by a node (including closing brackets)."""
    best = max(getattr(node, "line", 0) or 0, getattr(node, "end_line", 0) or 0,
               getattr(node, "otherwise_line", 0) or 0)
    if is_dataclass(node) and not isinstance(node, type):
        for f in fields(node):
            best = max(best, last_line(getattr(node, f.name)))
    elif isinstance(node, (list, tuple)):
        for item in node:
            best = max(best, last_line(item))
    return best


def _cat(a, b):
    """Join two rendered fragments: the last line of a continues with the first of b."""
    text, tag = a[-1]
    return a[:-1] + [(text + b[0][0], tag if tag is not None else b[0][1])] + b[1:]


def _lit(text, tag=None):
    return [(text, tag)]


def _parse(source: str, file: str):
    lexer = Lexer(source, file)
    tokens = lexer.tokenize()
    return Parser(tokens, file).parse_program(), lexer.comments


def _strip_positions(value):
    if isinstance(value, dict):
        return {k: _strip_positions(v) for k, v in value.items() if k != "at"}
    if isinstance(value, list):
        return [_strip_positions(v) for v in value]
    return value


class Formatter:
    def __init__(self, source: str, file: str = "<input>"):
        self.source = source.replace("\r\n", "\n").replace("\r", "\n")
        self.lines = self.source.split("\n")
        self.file = file
        self.program, comments = _parse(self.source, file)
        self.comments = comments
        self.own = [c for c in comments if c.own_line]
        self.trailing = {c.line: c.text for c in comments if not c.own_line}
        self.ci = 0                 # next own-line comment not yet printed
        self.consumed_max = 0       # highest source line of a printed comment
        self.out: list[tuple[str, int | None]] = []

    # -- comments --------------------------------------------------------------
    def _take(self, c):
        self.ci += 1
        self.consumed_max = max(self.consumed_max, c.line)
        return c

    def take_before(self, line):
        taken = []
        while self.ci < len(self.own) and self.own[self.ci].line < line:
            taken.append(self._take(self.own[self.ci]))
        return taken

    def take_tail(self, hi, header_col):
        taken = []
        while (self.ci < len(self.own) and self.own[self.ci].line <= hi
               and (header_col is None or self.own[self.ci].column > header_col)):
            taken.append(self._take(self.own[self.ci]))
        return taken

    def comments_between(self, lo, hi):
        return any(lo < c.line < hi for c in self.own[self.ci:])

    def blank_between(self, end, start):
        return any(self.lines[n - 1].strip() == "" for n in range(end + 1, start))

    # -- output ------------------------------------------------------------------
    def format(self) -> str:
        self.block(self.program.body, 0, hi=len(self.lines) + 1, header_col=None, top=True)
        self._attach_trailing()
        lines = [text.rstrip() for text, _ in self.out]
        while lines and lines[0] == "":
            lines.pop(0)
        while lines and lines[-1] == "":
            lines.pop()
        return "\n".join(lines) + "\n" if lines else ""

    def _attach_trailing(self):
        for line, text in sorted(self.trailing.items()):
            target = None
            for i, (_, tag) in enumerate(self.out):
                if tag == line:
                    target = i
            if target is None:
                for i, (_, tag) in enumerate(self.out):
                    if tag is not None and tag < line:
                        target = i
            if target is None:
                self.out.append((text, None))
                continue
            old, tag = self.out[target]
            self.out[target] = (f"{old}  {text}", tag)

    # -- blocks ------------------------------------------------------------------
    def block(self, stmts, depth, hi, header_col, top=False):
        pad = INDENT * depth
        prev = None  # (source end line, kind)

        def gap(start, kind, starts_group=False):
            if prev is None:
                return
            blank = self.blank_between(prev[0], start)
            if top and (prev[1] == "function" or (starts_group and prev[1] != "comment")):
                blank = True
            if blank:
                self.out.append(("", None))

        for i, s in enumerate(stmts):
            next_hi = stmts[i + 1].line - 1 if i + 1 < len(stmts) else hi
            is_func = isinstance(s, ast.FunctionDecl)
            leading = self.take_before(s.line)
            for k, c in enumerate(leading):
                attached = is_func and all(
                    not self.blank_between(leading[j].line, leading[j + 1].line)
                    for j in range(k, len(leading) - 1)) and not self.blank_between(leading[-1].line, s.line)
                gap(c.line, "comment", starts_group=attached)
                self.out.append((pad + c.text, None))
                prev = (c.line, "comment")
            kind = "function" if is_func else "statement"
            gap(s.line, kind, starts_group=is_func)
            self.consumed_max = 0
            self.stmt(s, depth, next_hi)
            prev = (max(last_line(s), self.consumed_max), kind)

        tail = self.take_tail(hi, None if top else header_col)
        for c in tail:
            gap(c.line, "comment")
            self.out.append((pad + c.text, None))
            prev = (c.line, "comment")

    # -- statements ------------------------------------------------------------
    def emit(self, fragment):
        self.out.extend(fragment)

    def stmt(self, s, depth, hi):
        pad = INDENT * depth
        if isinstance(s, ast.LetStmt):
            kw = "const" if s.constant else "let"
            annot = f": {s.type_name}" if s.type_name else ""
            self.emit(_cat(_lit(f"{pad}{kw} {s.name}{annot} = ", s.line), self.expr(s.value, depth)))
        elif isinstance(s, ast.AssignStmt):
            head = _cat(_lit(pad, s.line), self.expr(s.target, depth))
            self.emit(_cat(_cat(head, _lit(f" {s.op} ")), self.expr(s.value, depth)))
        elif isinstance(s, ast.ExprStmt):
            self.emit(_cat(_lit(pad, s.line), self.expr(s.expr, depth)))
        elif isinstance(s, ast.ReturnStmt):
            if s.value is None:
                self.emit(_lit(f"{pad}return", s.line))
            else:
                self.emit(_cat(_lit(f"{pad}return ", s.line), self.expr(s.value, depth)))
        elif isinstance(s, (ast.BreakStmt, ast.ContinueStmt, ast.PassStmt)):
            word = {ast.BreakStmt: "break", ast.ContinueStmt: "continue", ast.PassStmt: "pass"}[type(s)]
            self.emit(_lit(pad + word, s.line))
        elif isinstance(s, ast.ImportStmt):
            alias = f" as {s.alias}" if s.alias else ""
            self.emit(_lit(f"{pad}import {s.module}{alias}", s.line))
        elif isinstance(s, ast.FunctionDecl):
            params = ", ".join(p.name + (f": {p.type_name}" if p.type_name else "") for p in s.params)
            ret = f" -> {s.return_type}" if s.return_type else ""
            self.emit(_lit(f"{pad}function {s.name}({params}){ret}:", s.line))
            self.block(s.body, depth + 1, hi, s.column)
        elif isinstance(s, ast.WhenStmt):
            for i, (cond, body) in enumerate(s.branches):
                kw = "when " if i == 0 else "otherwise when "
                tag = s.line if i == 0 else cond.line
                self.emit(_cat(_cat(_lit(pad + kw, tag), self.expr(cond, depth)), _lit(":")))
                if i + 1 < len(s.branches):
                    branch_hi = s.branches[i + 1][0].line - 1
                elif s.otherwise is not None:
                    branch_hi = s.otherwise_line - 1
                else:
                    branch_hi = hi
                self.block(body, depth + 1, branch_hi, s.column)
            if s.otherwise is not None:
                self.emit(_lit(pad + "otherwise:", s.otherwise_line))
                self.block(s.otherwise, depth + 1, hi, s.column)
        elif isinstance(s, (ast.WhileStmt, ast.RepeatStmt, ast.ForStmt)):
            if isinstance(s, ast.WhileStmt):
                head, value = "while ", s.condition
            elif isinstance(s, ast.RepeatStmt):
                head, value = "repeat ", s.count
            else:
                head, value = f"for {s.var} in ", s.iterable
            self.emit(_cat(_cat(_lit(pad + head, s.line), self.expr(value, depth)), _lit(":")))
            self.block(s.body, depth + 1, hi, s.column)
        else:  # pragma: no cover
            raise FormatError(f"cannot format {type(s).__name__}", s.line, s.column, file=self.file)

    # -- expressions -------------------------------------------------------------
    def expr(self, e, depth):
        r = self._expr(e, depth)
        if getattr(e, "parens", False):
            r = _cat(_cat(_lit("(", e.line), r), _lit(")"))
        return r

    def _expr(self, e, depth):
        if isinstance(e, ast.Literal):
            return _lit(self.literal(e), e.line)
        if isinstance(e, ast.Name):
            return _lit(e.name, e.line)
        if isinstance(e, ast.Unary):
            op = "not " if e.op == "not" else e.op
            return _cat(_lit(op, e.line), self.expr(e.operand, depth))
        if isinstance(e, (ast.Binary, ast.Logical)):
            return _cat(_cat(self.expr(e.left, depth), _lit(f" {e.op} ")), self.expr(e.right, depth))
        if isinstance(e, ast.Call):
            items = [(a.line, (lambda d, a=a: self.expr(a, d))) for a in e.args]
            return _cat(self.expr(e.callee, depth), self.seq("(", ")", items, e.line, e.end_line, depth))
        if isinstance(e, ast.Index):
            inner = _cat(_cat(self.expr(e.target, depth), _lit("[")), self.expr(e.index, depth))
            return _cat(inner, _lit("]"))
        if isinstance(e, ast.Member):
            return _cat(self.expr(e.target, depth), _lit("." + e.name))
        if isinstance(e, ast.ListLiteral):
            items = [(x.line, (lambda d, x=x: self.expr(x, d))) for x in e.items]
            return self.seq("[", "]", items, e.line, e.end_line, depth)
        if isinstance(e, ast.MapLiteral):
            items = [(k.line, (lambda d, k=k, v=v: _cat(_cat(self.expr(k, d), _lit(": ")), self.expr(v, d))))
                     for k, v in e.entries]
            return self.seq("{", "}", items, e.line, e.end_line, depth)
        raise FormatError(f"cannot format {type(e).__name__}", e.line, e.column, file=self.file)  # pragma: no cover

    def seq(self, opener, closer, items, open_line, end_line, depth):
        if not items:
            return _lit(opener + closer, open_line)
        explode = any(line > open_line for line, _ in items) or self.comments_between(open_line, end_line + 1)
        if not explode:
            r = _lit(opener, open_line)
            for i, (_, render) in enumerate(items):
                if i:
                    r = _cat(r, _lit(", "))
                r = _cat(r, render(depth))
            return _cat(r, _lit(closer))
        inner = INDENT * (depth + 1)
        r = [(opener, open_line)]
        for line, render in items:
            for c in self.take_before(line):
                r.append((inner + c.text, None))
            piece = _cat(_lit(inner, line), render(depth + 1))
            r.extend(_cat(piece, _lit(",")))
        for c in self.take_before(end_line):
            r.append((inner + c.text, None))
        r.append((INDENT * depth + closer, end_line))
        return r

    def literal(self, e: ast.Literal) -> str:
        if e.value is True:
            return "true"
        if e.value is False:
            return "false"
        if e.value is None:
            return "null"
        text = self.lines[e.line - 1][e.column - 1:]
        if isinstance(e.value, str):
            quote, j = text[0], 1
            while j < len(text) and text[j] != quote:
                j += 2 if text[j] == "\\" else 1
            return text[:j + 1]
        return NUMBER_RE.match(text).group(0)


def format_source(source: str, file: str = "<input>") -> str:
    """Return the formatted program. Raises a NovaError for invalid input, or
    FormatError if the result would not mean exactly the same as the input."""
    formatter = Formatter(source, file)
    result = formatter.format()
    try:
        new_program, new_comments = _parse(result, file)
    except NovaError as e:
        raise FormatError(f"internal formatter error (output does not parse: {e.message}); "
                          "the file was left unchanged") from None
    if _strip_positions(new_program.to_dict()) != _strip_positions(formatter.program.to_dict()):
        raise FormatError("internal formatter error (program meaning would change); the file was left unchanged")
    if Counter(c.text for c in new_comments) != Counter(c.text for c in formatter.comments):
        raise FormatError("internal formatter error (a comment would be lost); the file was left unchanged")
    return result
