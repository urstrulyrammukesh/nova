"""The NOVA lexer: turns source text into a list of tokens.

Blocks are defined by indentation, so the lexer emits INDENT / DEDENT tokens
(in the style of Python). Line breaks inside (), [] and {} are ignored, which
lets lists, maps and argument lists span several lines.
"""

from __future__ import annotations

from .errors import LexError
from dataclasses import dataclass

from .tokens import FOREIGN_OPERATORS, KEYWORDS, OPERATORS, Token, TokenType


@dataclass(frozen=True)
class Comment:
    """A `#` comment. The parser ignores comments; the formatter needs them."""
    line: int
    column: int
    text: str        # including the leading '#', trailing spaces removed
    own_line: bool   # True if nothing but whitespace precedes it on its line

ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\", '"': '"', "'": "'"}
OPENERS = {"(": ")", "[": "]", "{": "}"}
CLOSERS = {")": "(", "]": "[", "}": "{"}


class Lexer:
    def __init__(self, source: str, file: str = "<input>"):
        self.source = source.replace("\r\n", "\n").replace("\r", "\n")
        self.file = file
        self.tokens: list[Token] = []
        self.indents = [0]
        self.brackets: list[tuple[str, int, int]] = []  # (char, line, column)
        self.pending = False  # tokens emitted since the last NEWLINE
        self.comments: list[Comment] = []

    # -- helpers ---------------------------------------------------------
    def error(self, message, line, column, hint=None):
        return LexError(message, line, column, hint=hint, file=self.file)

    def emit(self, type_, value, line, column):
        self.tokens.append(Token(type_, value, line, column))
        if type_ not in (TokenType.NEWLINE, TokenType.INDENT, TokenType.DEDENT):
            self.pending = True

    # -- main loop -------------------------------------------------------
    def tokenize(self) -> list[Token]:
        lines = self.source.split("\n")
        for lineno, line in enumerate(lines, start=1):
            start = 0
            if not self.brackets:
                stripped = line.strip()
                if stripped == "" or stripped.startswith("#"):
                    if stripped:
                        col = line.index("#") + 1
                        self.comments.append(Comment(lineno, col, stripped.rstrip(), True))
                    continue
                start = self._indentation(line, lineno)
            self._scan_line(line, lineno, start)
            if not self.brackets and self.pending:
                self.emit(TokenType.NEWLINE, "\\n", lineno, len(line) + 1)
                self.pending = False

        last_line = len(lines)
        if self.brackets:
            char, line, column = self.brackets[-1]
            raise self.error(f"'{char}' was never closed", line, column,
                             hint=f"Add a matching '{OPENERS[char]}'.")
        while len(self.indents) > 1:
            self.indents.pop()
            self.emit(TokenType.DEDENT, "", last_line + 1, 1)
        self.emit(TokenType.EOF, "", last_line + 1, 1)
        return self.tokens

    def _indentation(self, line: str, lineno: int) -> int:
        width = 0
        for ch in line:
            if ch == " ":
                width += 1
            elif ch == "\t":
                raise self.error("Tabs are not allowed for indentation", lineno, width + 1,
                                 hint="Indent with spaces (4 spaces per level is recommended).")
            else:
                break
        if width > self.indents[-1]:
            # Whether an indent is allowed here is decided by the parser, which
            # can then give a better message (e.g. "Expected ':'").
            self.indents.append(width)
            self.emit(TokenType.INDENT, "", lineno, 1)
        elif width < self.indents[-1]:
            while width < self.indents[-1]:
                self.indents.pop()
                self.emit(TokenType.DEDENT, "", lineno, 1)
            if width != self.indents[-1]:
                raise self.error("Indentation does not match any outer block", lineno, width + 1,
                                 hint="Line this up with the block it belongs to.")
        return width

    def _scan_line(self, line: str, lineno: int, i: int) -> None:
        n = len(line)
        while i < n:
            ch = line[i]
            col = i + 1
            if ch in " \t":
                i += 1
            elif ch == "#":
                last = self.tokens[-1] if self.tokens else None
                own = not (last and last.line == lineno and last.type not in
                           (TokenType.NEWLINE, TokenType.INDENT, TokenType.DEDENT))
                self.comments.append(Comment(lineno, col, line[i:].rstrip(), own))
                break
            elif ch.isdigit():
                i = self._number(line, lineno, i)
            elif ch.isalpha() or ch == "_":
                j = i
                while j < n and (line[j].isalnum() or line[j] == "_"):
                    j += 1
                word = line[i:j]
                self.emit(KEYWORDS.get(word, TokenType.IDENT), word, lineno, col)
                i = j
            elif ch in "\"'":
                i = self._string(line, lineno, i)
            else:
                i = self._operator(line, lineno, i)

    def _number(self, line: str, lineno: int, i: int) -> int:
        n = len(line)
        j = i
        is_float = False
        while j < n and (line[j].isdigit() or line[j] == "_"):
            j += 1
        if j + 1 < n and line[j] == "." and line[j + 1].isdigit():
            is_float = True
            j += 1
            while j < n and (line[j].isdigit() or line[j] == "_"):
                j += 1
        if j < n and line[j] in "eE":
            k = j + 1
            if k < n and line[k] in "+-":
                k += 1
            if k < n and line[k].isdigit():
                is_float = True
                j = k
                while j < n and line[j].isdigit():
                    j += 1
        text = line[i:j]
        # Reject things like 12abc, 1.2.3 and 1__0
        if j < n and (line[j].isalnum() or line[j] == "_" or
                      (line[j] == "." and j + 1 < n and line[j + 1].isdigit())):
            k = j
            while k < n and (line[k].isalnum() or line[k] in "._"):
                k += 1
            raise self.error(f"Invalid number '{line[i:k]}'", lineno, i + 1)
        if text.endswith("_") or "__" in text or "_." in text or "._" in text:
            raise self.error(f"Invalid number '{text}'", lineno, i + 1,
                             hint="Underscores may only appear between digits, like 1_000_000.")
        clean = text.replace("_", "")
        if is_float:
            self.emit(TokenType.FLOAT, float(clean), lineno, i + 1)
        else:
            self.emit(TokenType.INT, int(clean), lineno, i + 1)
        return j

    def _string(self, line: str, lineno: int, i: int) -> int:
        quote = line[i]
        j = i + 1
        chars = []
        n = len(line)
        while j < n:
            ch = line[j]
            if ch == quote:
                self.emit(TokenType.STRING, "".join(chars), lineno, i + 1)
                return j + 1
            if ch == "\\":
                if j + 1 >= n:
                    break
                esc = line[j + 1]
                if esc not in ESCAPES:
                    raise self.error(f"Unknown escape sequence '\\{esc}'", lineno, j + 1,
                                     hint="Valid escapes are \\n \\t \\r \\0 \\\\ \\\" and \\'.")
                chars.append(ESCAPES[esc])
                j += 2
                continue
            chars.append(ch)
            j += 1
        raise self.error("Unterminated string", lineno, i + 1,
                         hint=f"Close the string with a matching {quote} on the same line.")

    def _operator(self, line: str, lineno: int, i: int) -> int:
        col = i + 1
        for foreign in sorted(FOREIGN_OPERATORS, key=len, reverse=True):
            if line.startswith(foreign, i) and not (foreign == "!" and line.startswith("!=", i)):
                raise self.error(f"Unknown operator '{foreign}'", lineno, col,
                                 hint=f"NOVA uses '{FOREIGN_OPERATORS[foreign]}' instead.")
        for text, type_ in OPERATORS:
            if line.startswith(text, i):
                if text in OPENERS:
                    self.brackets.append((text, lineno, col))
                elif text in CLOSERS:
                    if not self.brackets:
                        raise self.error(f"Unmatched '{text}'", lineno, col)
                    opener, oline, ocol = self.brackets.pop()
                    if OPENERS[opener] != text:
                        raise self.error(
                            f"'{text}' does not match '{opener}' opened on line {oline}", lineno, col,
                            hint=f"Expected '{OPENERS[opener]}'.")
                self.emit(type_, text, lineno, col)
                return i + len(text)
        raise self.error(f"Unexpected character '{line[i]}'", lineno, col)


def tokenize(source: str, file: str = "<input>") -> list[Token]:
    return Lexer(source, file).tokenize()
