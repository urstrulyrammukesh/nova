"""AST node definitions for NOVA.

Every node records the line and column where it starts so later stages
(semantic analysis, interpreter, a future bytecode compiler) can report
precise locations.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields


@dataclass
class Node:
    line: int
    column: int

    def to_dict(self):
        """Plain-data form of the tree (used by `nova ast`)."""
        out = {"node": type(self).__name__}
        for f in fields(self):
            if f.name in ("line", "column", "end_line", "otherwise_line"):
                continue
            out[f.name] = _plain(getattr(self, f.name))
        out["at"] = f"{self.line}:{self.column}"
        return out


def _plain(value):
    if isinstance(value, Node):
        return value.to_dict()
    if isinstance(value, list):
        return [_plain(v) for v in value]
    if isinstance(value, tuple):
        return [_plain(v) for v in value]
    if isinstance(value, Param):
        return {"param": value.name, "type": value.type_name}
    return value


# ---------------------------------------------------------------- expressions

@dataclass
class Expr(Node):
    pass


@dataclass
class Literal(Expr):
    value: object  # int, float, str, bool or None


@dataclass
class Name(Expr):
    name: str


@dataclass
class ListLiteral(Expr):
    items: list
    end_line: int = 0   # line of the closing ']'


@dataclass
class MapLiteral(Expr):
    entries: list  # list of (key Expr, value Expr)
    end_line: int = 0   # line of the closing '}'


@dataclass
class Unary(Expr):
    op: str
    operand: Expr


@dataclass
class Binary(Expr):
    op: str
    left: Expr
    right: Expr


@dataclass
class Logical(Expr):
    op: str  # "and" / "or"
    left: Expr
    right: Expr


@dataclass
class Call(Expr):
    callee: Expr
    args: list
    end_line: int = 0   # line of the closing ')'


@dataclass
class Index(Expr):
    target: Expr
    index: Expr


@dataclass
class Member(Expr):
    target: Expr
    name: str


# ----------------------------------------------------------------- statements

@dataclass
class Stmt(Node):
    pass


@dataclass
class Param:
    name: str
    type_name: str | None = None


@dataclass
class LetStmt(Stmt):
    name: str
    type_name: str | None
    value: Expr
    constant: bool = False


@dataclass
class AssignStmt(Stmt):
    target: Expr  # Name, Index
    op: str       # "=", "+=", "-=", "*=", "/="
    value: Expr


@dataclass
class ExprStmt(Stmt):
    expr: Expr


@dataclass
class FunctionDecl(Stmt):
    name: str
    params: list  # list[Param]
    return_type: str | None
    body: list


@dataclass
class ReturnStmt(Stmt):
    value: Expr | None


@dataclass
class WhenStmt(Stmt):
    branches: list            # list of (condition Expr, body list)
    otherwise: list | None = None
    otherwise_line: int = 0


@dataclass
class WhileStmt(Stmt):
    condition: Expr
    body: list


@dataclass
class RepeatStmt(Stmt):
    count: Expr
    body: list


@dataclass
class ForStmt(Stmt):
    var: str
    iterable: Expr
    body: list


@dataclass
class BreakStmt(Stmt):
    pass


@dataclass
class ContinueStmt(Stmt):
    pass


@dataclass
class PassStmt(Stmt):
    pass


@dataclass
class ImportStmt(Stmt):
    module: str
    alias: str | None = None


@dataclass
class Program(Node):
    body: list = field(default_factory=list)
