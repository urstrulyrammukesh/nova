"""Recursive-descent parser for NOVA. Produces an ast_nodes.Program.

The grammar is documented in docs/language-reference.md; each parse_* method
below corresponds to one grammar rule.
"""

from __future__ import annotations

from . import ast_nodes as ast
from .errors import NovaSyntaxError
from .lexer import tokenize
from .tokens import Token, TokenType as T

# Words from other languages that people often type, mapped to NOVA's spelling.
FOREIGN_KEYWORDS = {
    "if": "when",
    "else": "otherwise",
    "elif": "otherwise when",
    "elseif": "otherwise when",
    "def": "function",
    "fn": "function",
    "func": "function",
    "fun": "function",
    "var": "let",
    "loop": "while / repeat",
}

COMPARISON_OPS = {T.EQ: "==", T.NE: "!=", T.LT: "<", T.GT: ">", T.LE: "<=", T.GE: ">="}
ASSIGN_OPS = {T.ASSIGN: "=", T.PLUS_ASSIGN: "+=", T.MINUS_ASSIGN: "-=",
              T.STAR_ASSIGN: "*=", T.SLASH_ASSIGN: "/="}
# Tokens that can legitimately follow a name at the start of a statement.
NAME_FOLLOWERS = set(ASSIGN_OPS) | {T.LPAREN, T.LBRACKET, T.DOT, T.NEWLINE, T.EOF}


class Parser:
    def __init__(self, tokens: list[Token], file: str = "<input>"):
        self.tokens = tokens
        self.pos = 0
        self.file = file

    # -- token helpers ---------------------------------------------------
    @property
    def tok(self) -> Token:
        return self.tokens[self.pos]

    def peek(self, offset=1) -> Token:
        idx = min(self.pos + offset, len(self.tokens) - 1)
        return self.tokens[idx]

    def check(self, *types) -> bool:
        return self.tok.type in types

    def advance(self) -> Token:
        tok = self.tok
        if tok.type != T.EOF:
            self.pos += 1
        return tok

    def match(self, *types):
        if self.tok.type in types:
            return self.advance()
        return None

    def error(self, message, tok=None, hint=None):
        tok = tok or self.tok
        return NovaSyntaxError(message, tok.line, tok.column, hint=hint, file=self.file)

    def expect(self, type_, message, hint=None) -> Token:
        if self.tok.type == type_:
            return self.advance()
        raise self.error(f"{message}, but found {self.tok.describe()}", hint=hint)

    # -- program and blocks ------------------------------------------------
    def parse_program(self) -> ast.Program:
        body = []
        while not self.check(T.EOF):
            if self.match(T.NEWLINE):
                continue
            body.append(self.parse_statement())
        return ast.Program(1, 1, body)

    def parse_block(self, what: str) -> list:
        self.expect(T.COLON, f"Expected ':' after {what}",
                    hint="Use '==' to compare values." if self.check(T.ASSIGN) else None)
        if self.match(T.NEWLINE):
            if not self.check(T.INDENT):
                raise self.error(f"Expected an indented block after {what}",
                                 hint="Indent the body of the block with spaces.")
            self.advance()
            body = []
            while not self.check(T.DEDENT, T.EOF):
                if self.match(T.NEWLINE):
                    continue
                body.append(self.parse_statement())
            self.match(T.DEDENT)
            return body
        # Single-line block: `when ready: show("go")`
        if self.check(T.WHEN, T.WHILE, T.REPEAT, T.FOR, T.FUNCTION):
            raise self.error("A block on the same line as ':' may only contain a simple statement",
                             hint="Move the nested block onto its own indented lines.")
        return [self.parse_simple_statement()]

    # -- statements ----------------------------------------------------------
    def parse_statement(self) -> ast.Stmt:
        t = self.tok.type
        if t == T.FUNCTION:
            return self.parse_function()
        if t == T.WHEN:
            return self.parse_when()
        if t == T.OTHERWISE:
            raise self.error("'otherwise' without a matching 'when'",
                             hint="'otherwise' must directly follow a 'when' block at the same indentation.")
        if t == T.WHILE:
            tok = self.advance()
            cond = self.parse_expression()
            return ast.WhileStmt(tok.line, tok.column, cond, self.parse_block("the while condition"))
        if t == T.REPEAT:
            tok = self.advance()
            count = self.parse_expression()
            return ast.RepeatStmt(tok.line, tok.column, count, self.parse_block("the repeat count"))
        if t == T.FOR:
            return self.parse_for()
        if t == T.INDENT:
            raise self.error("Unexpected indentation",
                             hint="Only the body of a block (after a line ending in ':') may be indented.")
        return self.parse_simple_statement()

    def parse_simple_statement(self) -> ast.Stmt:
        tok = self.tok
        t = tok.type
        if t in (T.LET, T.CONST):
            stmt = self.parse_let()
        elif t == T.RETURN:
            self.advance()
            value = None if self.check(T.NEWLINE, T.EOF) else self.parse_expression()
            stmt = ast.ReturnStmt(tok.line, tok.column, value)
        elif t == T.BREAK:
            self.advance()
            stmt = ast.BreakStmt(tok.line, tok.column)
        elif t == T.CONTINUE:
            self.advance()
            stmt = ast.ContinueStmt(tok.line, tok.column)
        elif t == T.PASS:
            self.advance()
            stmt = ast.PassStmt(tok.line, tok.column)
        elif t == T.IMPORT:
            stmt = self.parse_import()
        elif t in (T.WHEN, T.WHILE, T.REPEAT, T.FOR, T.FUNCTION):
            raise self.error(f"'{tok.value}' cannot appear here")
        else:
            if t == T.IDENT and tok.value in FOREIGN_KEYWORDS and self.peek().type not in NAME_FOLLOWERS:
                raise self.error(f"Unknown keyword '{tok.value}'",
                                 hint=f"NOVA uses '{FOREIGN_KEYWORDS[tok.value]}' instead.")
            expr = self.parse_expression()
            if self.tok.type in ASSIGN_OPS:
                op_tok = self.advance()
                if not isinstance(expr, (ast.Name, ast.Index)):
                    raise self.error("Cannot assign to this expression", tok,
                                     hint="You can assign to a variable, a list item or a map entry.")
                value = self.parse_expression()
                stmt = ast.AssignStmt(tok.line, tok.column, expr, ASSIGN_OPS[op_tok.type], value)
            else:
                stmt = ast.ExprStmt(tok.line, tok.column, expr)
        self.end_of_statement()
        return stmt

    def end_of_statement(self):
        if self.check(T.NEWLINE):
            self.advance()
        elif not self.check(T.EOF, T.DEDENT):
            hint = None
            if self.check(T.IDENT, T.STRING, T.INT, T.FLOAT):
                hint = "Put each statement on its own line, or check for a missing operator or comma."
            raise self.error(f"Unexpected {self.tok.describe()}", hint=hint)

    def parse_let(self) -> ast.LetStmt:
        kw = self.advance()
        constant = kw.type == T.CONST
        name = self.expect(T.IDENT, f"Expected a variable name after '{kw.value}'")
        type_name = None
        if self.match(T.COLON):
            type_name = self.expect(T.IDENT, "Expected a type name after ':'").value
        hint = "Use '=' to give the variable a value." if self.check(T.EQ) else None
        if self.check(T.NEWLINE, T.EOF):
            raise self.error(f"'{name.value}' needs an initial value",
                             hint=f"Write: {kw.value} {name.value} = <value>")
        self.expect(T.ASSIGN, f"Expected '=' after '{name.value}'", hint=hint)
        value = self.parse_expression()
        return ast.LetStmt(kw.line, kw.column, name.value, type_name, value, constant)

    def parse_function(self) -> ast.FunctionDecl:
        kw = self.advance()
        name = self.expect(T.IDENT, "Expected a function name after 'function'")
        self.expect(T.LPAREN, f"Expected '(' after function name '{name.value}'")
        params = []
        if not self.check(T.RPAREN):
            while True:
                p = self.expect(T.IDENT, "Expected a parameter name")
                ptype = None
                if self.match(T.COLON):
                    ptype = self.expect(T.IDENT, "Expected a type name after ':'").value
                params.append(ast.Param(p.value, ptype))
                if not self.match(T.COMMA) or self.check(T.RPAREN):
                    break
        self.expect(T.RPAREN, "Expected ')' after parameters")
        return_type = None
        if self.match(T.ARROW):
            return_type = self.expect(T.IDENT, "Expected a return type after '->'").value
        body = self.parse_block(f"the declaration of '{name.value}'")
        return ast.FunctionDecl(kw.line, kw.column, name.value, params, return_type, body)

    def parse_when(self) -> ast.WhenStmt:
        kw = self.advance()
        cond = self.parse_expression()
        branches = [(cond, self.parse_block("the condition"))]
        otherwise = None
        while self.check(T.OTHERWISE):
            self.advance()
            if self.match(T.WHEN):
                c = self.parse_expression()
                branches.append((c, self.parse_block("the condition")))
            else:
                otherwise_line = self.tokens[self.pos - 1].line
                otherwise = self.parse_block("'otherwise'")
                return ast.WhenStmt(kw.line, kw.column, branches, otherwise, otherwise_line)
        return ast.WhenStmt(kw.line, kw.column, branches, otherwise)

    def parse_for(self) -> ast.ForStmt:
        kw = self.advance()
        var = self.expect(T.IDENT, "Expected a loop variable name after 'for'")
        self.expect(T.IN, f"Expected 'in' after '{var.value}'",
                    hint="Write: for item in collection:")
        iterable = self.parse_expression()
        return ast.ForStmt(kw.line, kw.column, var.value, iterable, self.parse_block("the for loop"))

    def parse_import(self) -> ast.ImportStmt:
        kw = self.advance()
        name = self.expect(T.IDENT, "Expected a module name after 'import'")
        alias = None
        if self.match(T.AS):
            alias = self.expect(T.IDENT, "Expected a name after 'as'").value
        return ast.ImportStmt(kw.line, kw.column, name.value, alias)

    # -- expressions -----------------------------------------------------
    def parse_expression(self) -> ast.Expr:
        return self.parse_or()

    def parse_or(self):
        left = self.parse_and()
        while self.check(T.OR):
            op = self.advance()
            left = ast.Logical(op.line, op.column, "or", left, self.parse_and())
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.check(T.AND):
            op = self.advance()
            left = ast.Logical(op.line, op.column, "and", left, self.parse_not())
        return left

    def parse_not(self):
        if self.check(T.NOT):
            op = self.advance()
            return ast.Unary(op.line, op.column, "not", self.parse_not())
        return self.parse_comparison()

    def _comparison_op(self):
        if self.tok.type in COMPARISON_OPS:
            return COMPARISON_OPS[self.tok.type], 1
        if self.check(T.IN):
            return "in", 1
        if self.check(T.NOT) and self.peek().type == T.IN:
            return "not in", 2
        return None, 0

    def parse_comparison(self):
        left = self.parse_additive()
        op, width = self._comparison_op()
        if op:
            tok = self.tok
            for _ in range(width):
                self.advance()
            right = self.parse_additive()
            left = ast.Binary(tok.line, tok.column, op, left, right)
            if self._comparison_op()[0]:
                raise self.error("Comparisons cannot be chained",
                                 hint="Combine them with 'and', for example: a < b and b < c")
        return left

    def parse_additive(self):
        left = self.parse_multiplicative()
        while self.check(T.PLUS, T.MINUS):
            op = self.advance()
            left = ast.Binary(op.line, op.column, op.value, left, self.parse_multiplicative())
        return left

    def parse_multiplicative(self):
        left = self.parse_unary()
        while self.check(T.STAR, T.SLASH, T.DSLASH, T.PERCENT):
            op = self.advance()
            left = ast.Binary(op.line, op.column, op.value, left, self.parse_unary())
        return left

    def parse_unary(self):
        if self.check(T.MINUS, T.PLUS):
            op = self.advance()
            return ast.Unary(op.line, op.column, op.value, self.parse_unary())
        return self.parse_power()

    def parse_power(self):
        base = self.parse_postfix()
        if self.check(T.POWER):
            op = self.advance()
            return ast.Binary(op.line, op.column, "**", base, self.parse_unary())
        return base

    def parse_postfix(self):
        expr = self.parse_primary()
        while True:
            if self.check(T.LPAREN):
                self.advance()
                args = self.parse_sequence(T.RPAREN, "argument")
                expr = ast.Call(expr.line, expr.column, expr, args, self.tokens[self.pos - 1].line)
            elif self.check(T.LBRACKET):
                tok = self.advance()
                index = self.parse_expression()
                self.expect(T.RBRACKET, "Expected ']' after index")
                expr = ast.Index(tok.line, tok.column, expr, index)
            elif self.check(T.DOT):
                tok = self.advance()
                name = self.expect(T.IDENT, "Expected a name after '.'")
                expr = ast.Member(tok.line, tok.column, expr, name.value)
            else:
                return expr

    def parse_sequence(self, closer, what):
        items = []
        while not self.check(closer):
            items.append(self.parse_expression())
            if not self.match(T.COMMA):
                break
        closing = ")" if closer == T.RPAREN else "]"
        self.expect(closer, f"Expected ',' or '{closing}' in {what} list")
        return items

    def parse_primary(self):
        tok = self.tok
        t = tok.type
        if t in (T.INT, T.FLOAT, T.STRING):
            self.advance()
            return ast.Literal(tok.line, tok.column, tok.value)
        if t == T.TRUE:
            self.advance()
            return ast.Literal(tok.line, tok.column, True)
        if t == T.FALSE:
            self.advance()
            return ast.Literal(tok.line, tok.column, False)
        if t == T.NULL:
            self.advance()
            return ast.Literal(tok.line, tok.column, None)
        if t == T.IDENT:
            self.advance()
            return ast.Name(tok.line, tok.column, tok.value)
        if t == T.LPAREN:
            self.advance()
            expr = self.parse_expression()
            self.expect(T.RPAREN, "Expected ')'")
            expr.parens = True   # remembered so the formatter keeps the user's grouping
            return expr
        if t == T.LBRACKET:
            self.advance()
            items = self.parse_sequence(T.RBRACKET, "list")
            return ast.ListLiteral(tok.line, tok.column, items, self.tokens[self.pos - 1].line)
        if t == T.LBRACE:
            self.advance()
            entries = []
            while not self.check(T.RBRACE):
                key = self.parse_expression()
                self.expect(T.COLON, "Expected ':' between a map key and its value")
                entries.append((key, self.parse_expression()))
                if not self.match(T.COMMA):
                    break
            self.expect(T.RBRACE, "Expected ',' or '}' in map")
            return ast.MapLiteral(tok.line, tok.column, entries, self.tokens[self.pos - 1].line)
        if t in (T.NEWLINE, T.EOF):
            raise self.error("Expected an expression, but the line ended")
        raise self.error(f"Expected an expression, but found {tok.describe()}")


def parse(source: str, file: str = "<input>") -> ast.Program:
    return Parser(tokenize(source, file), file).parse_program()
