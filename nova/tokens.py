"""Token definitions for the NOVA language."""

from dataclasses import dataclass
from enum import Enum, auto


class TokenType(Enum):
    # Literals and names
    INT = auto()
    FLOAT = auto()
    STRING = auto()
    IDENT = auto()

    # Keywords
    LET = auto()
    CONST = auto()
    FUNCTION = auto()
    RETURN = auto()
    WHEN = auto()
    OTHERWISE = auto()
    WHILE = auto()
    REPEAT = auto()
    FOR = auto()
    IN = auto()
    BREAK = auto()
    CONTINUE = auto()
    PASS = auto()
    IMPORT = auto()
    AS = auto()
    TRUE = auto()
    FALSE = auto()
    NULL = auto()
    AND = auto()
    OR = auto()
    NOT = auto()

    # Operators
    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    DSLASH = auto()
    PERCENT = auto()
    POWER = auto()
    EQ = auto()          # ==
    NE = auto()          # !=
    LT = auto()
    GT = auto()
    LE = auto()
    GE = auto()
    ASSIGN = auto()      # =
    PLUS_ASSIGN = auto()
    MINUS_ASSIGN = auto()
    STAR_ASSIGN = auto()
    SLASH_ASSIGN = auto()
    ARROW = auto()       # ->

    # Punctuation
    LPAREN = auto()
    RPAREN = auto()
    LBRACKET = auto()
    RBRACKET = auto()
    LBRACE = auto()
    RBRACE = auto()
    COMMA = auto()
    COLON = auto()
    DOT = auto()

    # Layout
    NEWLINE = auto()
    INDENT = auto()
    DEDENT = auto()
    EOF = auto()


KEYWORDS = {
    "let": TokenType.LET,
    "const": TokenType.CONST,
    "function": TokenType.FUNCTION,
    "return": TokenType.RETURN,
    "when": TokenType.WHEN,
    "otherwise": TokenType.OTHERWISE,
    "while": TokenType.WHILE,
    "repeat": TokenType.REPEAT,
    "for": TokenType.FOR,
    "in": TokenType.IN,
    "break": TokenType.BREAK,
    "continue": TokenType.CONTINUE,
    "pass": TokenType.PASS,
    "import": TokenType.IMPORT,
    "as": TokenType.AS,
    "true": TokenType.TRUE,
    "false": TokenType.FALSE,
    "null": TokenType.NULL,
    "and": TokenType.AND,
    "or": TokenType.OR,
    "not": TokenType.NOT,
}

# Longest operators first so the lexer can match greedily.
OPERATORS = [
    ("**", TokenType.POWER),
    ("//", TokenType.DSLASH),
    ("==", TokenType.EQ),
    ("!=", TokenType.NE),
    ("<=", TokenType.LE),
    (">=", TokenType.GE),
    ("+=", TokenType.PLUS_ASSIGN),
    ("-=", TokenType.MINUS_ASSIGN),
    ("*=", TokenType.STAR_ASSIGN),
    ("/=", TokenType.SLASH_ASSIGN),
    ("->", TokenType.ARROW),
    ("+", TokenType.PLUS),
    ("-", TokenType.MINUS),
    ("*", TokenType.STAR),
    ("/", TokenType.SLASH),
    ("%", TokenType.PERCENT),
    ("<", TokenType.LT),
    (">", TokenType.GT),
    ("=", TokenType.ASSIGN),
    ("(", TokenType.LPAREN),
    (")", TokenType.RPAREN),
    ("[", TokenType.LBRACKET),
    ("]", TokenType.RBRACKET),
    ("{", TokenType.LBRACE),
    ("}", TokenType.RBRACE),
    (",", TokenType.COMMA),
    (":", TokenType.COLON),
    (".", TokenType.DOT),
]

# Operators people commonly bring from other languages, with the NOVA spelling.
FOREIGN_OPERATORS = {
    "&&": "and",
    "||": "or",
    "!": "not",
    "===": "==",
    "!==": "!=",
}


@dataclass(frozen=True)
class Token:
    type: TokenType
    value: object
    line: int
    column: int

    def describe(self) -> str:
        """Human-readable description used in error messages."""
        if self.type == TokenType.NEWLINE:
            return "end of line"
        if self.type == TokenType.EOF:
            return "end of file"
        if self.type == TokenType.INDENT:
            return "indentation"
        if self.type == TokenType.DEDENT:
            return "end of block"
        if self.type == TokenType.STRING:
            return f'string "{self.value}"'
        if self.type == TokenType.IDENT:
            return f"name '{self.value}'"
        return f"'{self.value}'"
