import unittest

import helpers  # noqa: F401  (sets up the import path)
from nova.errors import LexError
from nova.lexer import tokenize
from nova.tokens import TokenType as T


def types(source):
    return [t.type for t in tokenize(source)]


class LexerTests(unittest.TestCase):
    def test_simple_let(self):
        toks = tokenize('let name = "NOVA"')
        self.assertEqual([t.type for t in toks], [T.LET, T.IDENT, T.ASSIGN, T.STRING, T.NEWLINE, T.EOF])
        self.assertEqual(toks[1].value, "name")
        self.assertEqual(toks[3].value, "NOVA")

    def test_positions(self):
        toks = tokenize("let x = 1\n  \nshow(x)")
        show = toks[5]
        self.assertEqual((show.type, show.line, show.column), (T.IDENT, 3, 1))
        self.assertEqual((toks[3].line, toks[3].column), (1, 9))

    def test_numbers(self):
        toks = tokenize("42 3.14 1_000 2e3 7.")
        self.assertEqual(toks[0].value, 42)
        self.assertEqual(toks[1].value, 3.14)
        self.assertEqual(toks[2].value, 1000)
        self.assertEqual((toks[3].type, toks[3].value), (T.FLOAT, 2000.0))
        self.assertEqual([toks[4].type, toks[5].type], [T.INT, T.DOT])

    def test_invalid_numbers(self):
        for bad in ("12abc", "1.2.3", "1__0", "5_"):
            with self.subTest(bad=bad), self.assertRaises(LexError):
                tokenize(bad)

    def test_keywords_vs_identifiers(self):
        toks = tokenize("when otherwise lets functional")
        self.assertEqual([t.type for t in toks[:4]], [T.WHEN, T.OTHERWISE, T.IDENT, T.IDENT])

    def test_operators_longest_match(self):
        self.assertEqual(types("a ** b // c <= d != e += 1 -> x")[:-2],
                         [T.IDENT, T.POWER, T.IDENT, T.DSLASH, T.IDENT, T.LE, T.IDENT, T.NE, T.IDENT,
                          T.PLUS_ASSIGN, T.INT, T.ARROW, T.IDENT])

    def test_string_escapes_and_quotes(self):
        toks = tokenize(r'"a\nb" ' + r"'it\'s'")
        self.assertEqual(toks[0].value, "a\nb")
        self.assertEqual(toks[1].value, "it's")

    def test_unterminated_string(self):
        with self.assertRaises(LexError) as cm:
            tokenize('show("hi)')
        self.assertEqual((cm.exception.line, cm.exception.column), (1, 6))

    def test_unknown_escape(self):
        with self.assertRaises(LexError):
            tokenize(r'"\q"')

    def test_comments_ignored(self):
        self.assertEqual(types("# full line\nlet x = 1  # trailing\n"),
                         [T.LET, T.IDENT, T.ASSIGN, T.INT, T.NEWLINE, T.EOF])

    def test_indent_dedent(self):
        src = "when true:\n    show(1)\n    show(2)\nshow(3)\n"
        ts = types(src)
        self.assertEqual(ts.count(T.INDENT), 1)
        self.assertEqual(ts.count(T.DEDENT), 1)
        self.assertLess(ts.index(T.INDENT), ts.index(T.DEDENT))

    def test_dedents_closed_at_eof(self):
        ts = types("when true:\n    when true:\n        show(1)")
        self.assertEqual(ts.count(T.DEDENT), 2)
        self.assertEqual(ts[-1], T.EOF)

    def test_newlines_ignored_inside_brackets(self):
        ts = types('let m = {\n  "a": 1,\n  "b": [1,\n 2]\n}\nshow(m)')
        self.assertEqual(ts.count(T.NEWLINE), 2)
        self.assertNotIn(T.INDENT, ts)

    def test_unexpected_indent_reported_by_parser(self):
        from nova.errors import NovaSyntaxError
        from nova.parser import parse
        with self.assertRaises(NovaSyntaxError) as cm:
            parse("let x = 1\n    show(x)")
        self.assertIn("Unexpected indentation", cm.exception.message)

    def test_inconsistent_dedent(self):
        with self.assertRaises(LexError):
            tokenize("when true:\n    show(1)\n  show(2)")

    def test_tabs_rejected(self):
        with self.assertRaises(LexError) as cm:
            tokenize("when true:\n\tshow(1)")
        self.assertIn("Tabs", cm.exception.message)

    def test_unclosed_and_mismatched_brackets(self):
        with self.assertRaises(LexError) as cm:
            tokenize("show(1, 2")
        self.assertIn("never closed", cm.exception.message)
        with self.assertRaises(LexError):
            tokenize("show(1]")
        with self.assertRaises(LexError):
            tokenize("show 1)")

    def test_foreign_operators(self):
        for op, replacement in (("&&", "and"), ("||", "or"), ("!", "not")):
            with self.subTest(op=op), self.assertRaises(LexError) as cm:
                tokenize(f"a {op} b")
            self.assertIn(replacement, cm.exception.hint)
        # but != is fine
        self.assertIn(T.NE, types("a != b"))

    def test_unexpected_character(self):
        with self.assertRaises(LexError) as cm:
            tokenize("let x = 5 @ 3")
        self.assertEqual(cm.exception.column, 11)

    def test_crlf_line_endings(self):
        self.assertEqual(types("let x = 1\r\nshow(x)\r\n").count(T.NEWLINE), 2)


if __name__ == "__main__":
    unittest.main()
