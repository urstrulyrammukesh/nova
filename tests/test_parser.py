import unittest

import helpers  # noqa: F401
from nova import ast_nodes as ast
from nova.errors import NovaSyntaxError
from nova.parser import parse


def expr(source):
    stmt = parse(source).body[0]
    return stmt.expr


class ParserTests(unittest.TestCase):
    def test_let_and_const(self):
        prog = parse('let name = "NOVA"\nconst version: Float = 0.1')
        a, b = prog.body
        self.assertIsInstance(a, ast.LetStmt)
        self.assertEqual((a.name, a.constant, a.value.value), ("name", False, "NOVA"))
        self.assertEqual((b.name, b.constant, b.type_name), ("version", True, "Float"))

    def test_precedence(self):
        e = expr("1 + 2 * 3")
        self.assertEqual(e.op, "+")
        self.assertEqual(e.right.op, "*")
        e = expr("(1 + 2) * 3")
        self.assertEqual(e.op, "*")

    def test_power_is_right_associative_and_binds_tighter_than_minus(self):
        e = expr("-2 ** 2")
        self.assertIsInstance(e, ast.Unary)
        e = expr("2 ** 3 ** 2")
        self.assertEqual(e.right.op, "**")

    def test_logical_precedence(self):
        e = expr("a or b and not c")
        self.assertEqual(e.op, "or")
        self.assertEqual(e.right.op, "and")
        self.assertEqual(e.right.right.op, "not")

    def test_not_in(self):
        e = expr("x not in items")
        self.assertEqual(e.op, "not in")

    def test_chained_comparison_rejected(self):
        with self.assertRaises(NovaSyntaxError) as cm:
            parse("show(1 < 2 < 3)")
        self.assertIn("chained", cm.exception.message)

    def test_postfix_chain(self):
        e = expr("math.sqrt(data[0])")
        self.assertIsInstance(e, ast.Call)
        self.assertIsInstance(e.callee, ast.Member)
        self.assertIsInstance(e.args[0], ast.Index)

    def test_list_and_map_literals_with_trailing_commas(self):
        e = expr('[1, 2, 3,]')
        self.assertEqual(len(e.items), 3)
        e = expr('{"a": 1, "b": [2],}')
        self.assertEqual(len(e.entries), 2)
        self.assertEqual(len(expr("{}").entries), 0)

    def test_function_decl(self):
        f = parse("function add(a: Int, b) -> Int:\n    return a + b").body[0]
        self.assertIsInstance(f, ast.FunctionDecl)
        self.assertEqual([p.name for p in f.params], ["a", "b"])
        self.assertEqual(f.params[0].type_name, "Int")
        self.assertEqual(f.return_type, "Int")
        self.assertIsInstance(f.body[0], ast.ReturnStmt)

    def test_when_otherwise_chain(self):
        src = "when a:\n    pass\notherwise when b:\n    pass\notherwise:\n    pass"
        w = parse(src).body[0]
        self.assertEqual(len(w.branches), 2)
        self.assertIsNotNone(w.otherwise)

    def test_single_line_block(self):
        w = parse('when ok: show("yes")').body[0]
        self.assertIsInstance(w.branches[0][1][0], ast.ExprStmt)

    def test_loops(self):
        prog = parse("repeat 5:\n    pass\nwhile x < 3:\n    x += 1\nfor i in items:\n    break")
        self.assertIsInstance(prog.body[0], ast.RepeatStmt)
        self.assertIsInstance(prog.body[1], ast.WhileStmt)
        self.assertEqual(prog.body[1].body[0].op, "+=")
        self.assertIsInstance(prog.body[2], ast.ForStmt)

    def test_import(self):
        a, b = parse("import math\nimport filesystem as fs").body
        self.assertEqual((a.module, a.alias), ("math", None))
        self.assertEqual((b.module, b.alias), ("filesystem", "fs"))

    def test_assignment_targets(self):
        prog = parse('x = 1\nitems[0] = 2\nm["k"] += 3')
        self.assertTrue(all(isinstance(s, ast.AssignStmt) for s in prog.body))
        with self.assertRaises(NovaSyntaxError):
            parse("f() = 3")
        with self.assertRaises(NovaSyntaxError):
            parse("math.pi = 3")

    def test_positions_recorded(self):
        s = parse("let a = 1\n\nshow(a)").body[1]
        self.assertEqual((s.line, s.column), (3, 1))

    def test_syntax_errors(self):
        cases = {
            "let = 5": "variable name",
            "let x": "initial value",
            "when x > 1\n    show(x)": "':'",
            "when x:\nshow(x)": "indented block",
            "otherwise:\n    pass": "without a matching",
            "show(1 2)": "','",
            "function (a):\n    pass": "function name",
            "for i of items:\n    pass": "'in'",
            "let x = ": "expression",
            "show(1) show(2)": "Unexpected",
        }
        for src, fragment in cases.items():
            with self.subTest(src=src), self.assertRaises(NovaSyntaxError) as cm:
                parse(src)
            self.assertIn(fragment, cm.exception.message)

    def test_foreign_keyword_hints(self):
        for word, nova in (("if x:", "when"), ("else:", "otherwise"), ("def f():", "function"),
                           ("var x = 1", "let")):
            with self.subTest(word=word), self.assertRaises(NovaSyntaxError) as cm:
                parse(word + "\n    pass" if word.endswith(":") else word)
            self.assertIn(nova, cm.exception.hint)

    def test_foreign_word_as_plain_name_allowed(self):
        # 'loop' is only a hint when misused; as a variable it is fine.
        self.assertIsInstance(parse("loop = 3").body[0], ast.AssignStmt)

    def test_assign_in_condition_hint(self):
        with self.assertRaises(NovaSyntaxError) as cm:
            parse("when x = 1:\n    pass")
        self.assertIn("==", cm.exception.hint)

    def test_ast_to_dict(self):
        d = parse("let x = 1").to_dict()
        self.assertEqual(d["node"], "Program")
        self.assertEqual(d["body"][0]["node"], "LetStmt")


if __name__ == "__main__":
    unittest.main()
