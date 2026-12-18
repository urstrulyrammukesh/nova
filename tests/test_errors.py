"""Semantic analysis and diagnostic rendering."""

import unittest

from helpers import check, lines
from nova.errors import NovaRuntimeError, NovaTypeError


def messages(source):
    return [e.message for e in check(source)]


class SemanticTests(unittest.TestCase):
    def test_clean_program_has_no_errors(self):
        src = lines('let name = "NOVA"',
                    "function greet(person):",
                    '    show("Welcome to " + person)',
                    "greet(name)")
        self.assertEqual(check(src), [])

    def test_undefined_variable_with_suggestion(self):
        (err,) = check('let username = "a"\nshow(usernme)')
        self.assertEqual(err.message, "Undefined variable 'usernme'")
        self.assertEqual(err.hint, "Did you mean 'username'?")
        self.assertEqual((err.line, err.column), (2, 6))

    def test_foreign_builtin_hint(self):
        (err,) = check('print("hi")')
        self.assertIn("show", err.hint)

    def test_all_errors_reported(self):
        self.assertEqual(len(check("show(a)\nshow(b)\nshow(c)")), 3)

    def test_duplicate_declaration(self):
        self.assertIn("'x' is already declared in this scope", messages("let x = 1\nlet x = 2"))
        # Shadowing in an inner block is allowed
        self.assertEqual(check("let x = 1\nwhen true:\n    let x = 2"), [])

    def test_assign_to_constant_or_function(self):
        self.assertIn("Cannot assign to constant 'pi'", messages("const pi = 3\npi = 4"))
        self.assertIn("Cannot assign to function 'f'", messages("function f():\n    pass\nf = 1"))
        self.assertIn("Cannot assign to builtin 'show'", messages("show = 1"))

    def test_assign_to_undeclared(self):
        (err,) = check("total = 5")
        self.assertIn("undeclared", err.message)
        self.assertIn("let total", err.hint)

    def test_variable_used_before_declaration(self):
        self.assertIn("Undefined variable 'y'", messages("show(y)\nlet y = 1"))

    def test_function_body_sees_later_globals(self):
        self.assertEqual(check("function f():\n    return limit\nlet limit = 3\nshow(f())"), [])

    def test_return_break_continue_placement(self):
        self.assertIn("'return' can only be used inside a function", messages("return 1"))
        self.assertIn("'break' can only be used inside a loop", messages("break"))
        self.assertIn("'continue' can only be used inside a loop",
                      messages("function f():\n    continue"))
        # A loop outside a function does not make 'break' valid inside it
        self.assertIn("'break' can only be used inside a loop",
                      messages("while true:\n    function f():\n        break\n    break"))

    def test_argument_count(self):
        self.assertIn("'add' expects 2 arguments, but got 1",
                      messages("function add(a, b):\n    return a\nadd(1)"))
        self.assertIn("'length' expects 1 argument, but got 2", messages("length(1, 2)"))
        self.assertIn("'math.sqrt' expects 1 argument, but got 0", messages("import math\nmath.sqrt()"))

    def test_duplicate_parameter(self):
        self.assertIn("Duplicate parameter 'a' in function 'f'", messages("function f(a, a):\n    pass"))

    def test_imports(self):
        (err,) = check("import maths")
        self.assertEqual(err.kind, "Import error")
        self.assertIn("math", err.hint)
        self.assertIn("Module 'math' has no member 'sqr'", messages("import math\nmath.sqr(4)"))

    def test_unknown_type(self):
        (err,) = check("let x: Integer = 1")
        self.assertIn("Unknown type 'Integer'", err.message)

    def test_literal_type_mismatch(self):
        (err,) = check('let n: Int = "x"')
        self.assertIsInstance(err, NovaTypeError)
        self.assertEqual(check("let f: Float = 1"), [])  # Int widens to Float
        self.assertTrue(check('let n: Int = 1\nn = "two"'))

    def test_syntax_error_returned_as_diagnostic(self):
        (err,) = check("let = 1")
        self.assertEqual(err.kind, "Syntax error")


class RenderTests(unittest.TestCase):
    def test_render_includes_location_and_caret(self):
        src = 'let username = "a"\nshow(usernme)'
        text = check(src)[0].render(src)
        self.assertIn("Error: Undefined variable 'usernme'", text)
        self.assertIn("Did you mean 'username'?", text)
        self.assertIn("Line: 2", text)
        self.assertIn("Column: 6", text)
        self.assertIn("  2 | show(usernme)", text)
        caret_line = text.splitlines()[-1]
        self.assertEqual(caret_line.index("^"), text.splitlines()[-2].index("usernme"))

    def test_render_collapses_recursive_frames(self):
        from nova.errors import Frame
        err = NovaRuntimeError("boom", 1, 1)
        err.stack = [Frame("f", "x.nova", 2)] * 50
        text = err.render()
        self.assertIn("repeated 49 more times", text)
        self.assertLess(len(text.splitlines()), 15)

    def test_to_dict(self):
        d = check("show(q)")[0].to_dict()
        self.assertEqual((d["line"], d["column"], d["kind"]), (1, 6, "Error"))


if __name__ == "__main__":
    unittest.main()
