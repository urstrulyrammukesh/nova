import unittest

from helpers import lines, run
from nova.errors import NovaRuntimeError, NovaTypeError


class ExpressionTests(unittest.TestCase):
    def test_arithmetic(self):
        self.assertEqual(run("show(1 + 2 * 3, (1 + 2) * 3, 7 // 2, 7 % 3, 2 ** 10)"), "7 9 3 1 1024\n")

    def test_division_always_float(self):
        self.assertEqual(run("show(6 / 3, 7 / 2)"), "2.0 3.5\n")

    def test_unary_and_power(self):
        self.assertEqual(run("show(-2 ** 2, 2 ** -1, -(3 - 5))"), "-4 0.5 2\n")

    def test_int_float_mix(self):
        self.assertEqual(run("show(1 + 0.5, 0.1 + 0.2 == 0.3, 2 == 2.0)"), "1.5 false true\n")

    def test_strings(self):
        self.assertEqual(run('show("ab" + "cd", "ha" * 3, "b" in "abc")'), "abcd hahaha true\n")

    def test_comparisons(self):
        self.assertEqual(run('show(1 < 2, "a" < "b", 3 >= 3, 1 != 2, 1 == "1")'),
                         "true true true true false\n")

    def test_bool_is_not_int(self):
        self.assertEqual(run("show(true == 1, false == 0)"), "false false\n")
        with self.assertRaises(NovaTypeError):
            run("show(true + 1)")

    def test_logical_short_circuit(self):
        # The right side would fail (division by zero) if it were evaluated.
        self.assertEqual(run("show(false and 1 / 0 == 1, true or 1 / 0 == 1)"), "false true\n")

    def test_logical_requires_bool(self):
        with self.assertRaises(NovaTypeError):
            run("show(1 and true)")
        with self.assertRaises(NovaTypeError):
            run("show(not 0)")

    def test_display_formats(self):
        self.assertEqual(run('show(null, true, 3.0, [1, "a", null], {"k": [true]})'),
                         'null true 3.0 [1, "a", null] {"k": [true]}\n')

    def test_big_integers(self):
        self.assertEqual(run("show(2 ** 100)"), "1267650600228229401496703205376\n")


class VariableTests(unittest.TestCase):
    def test_let_and_reassign(self):
        self.assertEqual(run("let x = 1\nx = x + 1\nx += 10\nx *= 2\nshow(x)"), "24\n")

    def test_block_scope(self):
        src = lines("let x = 1",
                    "when true:",
                    "    let x = 2",
                    "    show(x)",
                    "show(x)")
        self.assertEqual(run(src), "2\n1\n")

    def test_inner_block_can_update_outer(self):
        self.assertEqual(run("let n = 0\nrepeat 3:\n    n += 1\nshow(n)"), "3\n")

    def test_type_annotations_checked_at_runtime(self):
        self.assertEqual(run("let price: Float = 99\nshow(price)"), "99.0\n")
        with self.assertRaises(NovaTypeError):
            run('let n: Int = 1\nn = to_text(5)')
        with self.assertRaises(NovaTypeError):
            run('function f(x: String):\n    return x\nf(1 + 1)')
        with self.assertRaises(NovaTypeError):
            run('function f() -> Int:\n    return "x"\nf()')


class ControlFlowTests(unittest.TestCase):
    def test_when_chain(self):
        src = lines("function grade(s):",
                    "    when s >= 90:",
                    '        return "A"',
                    "    otherwise when s >= 80:",
                    '        return "B"',
                    "    otherwise:",
                    '        return "C"',
                    "show(grade(95), grade(85), grade(10))")
        self.assertEqual(run(src), "A B C\n")

    def test_repeat(self):
        self.assertEqual(run('repeat 3:\n    show("NOVA")'), "NOVA\nNOVA\nNOVA\n")
        self.assertEqual(run('repeat 0:\n    show("never")'), "")
        with self.assertRaises(NovaRuntimeError):
            run("repeat -1:\n    pass")
        with self.assertRaises(NovaTypeError):
            run("repeat 2.5:\n    pass")

    def test_while_break_continue(self):
        src = lines("let i = 0",
                    "while true:",
                    "    i += 1",
                    "    when i % 2 == 0: continue",
                    "    when i > 7: break",
                    "    show(i)")
        self.assertEqual(run(src), "1\n3\n5\n7\n")

    def test_for_over_list_string_map(self):
        src = lines('for x in [1, 2]: show(x)',
                    'for c in "hi": show(c)',
                    'for k in {"a": 1, "b": 2}: show(k)')
        self.assertEqual(run(src), "1\n2\nh\ni\na\nb\n")

    def test_for_iterates_snapshot(self):
        src = "let xs = [1, 2]\nfor x in xs:\n    append(xs, x)\nshow(xs)"
        self.assertEqual(run(src), "[1, 2, 1, 2]\n")

    def test_condition_must_be_bool(self):
        with self.assertRaises(NovaTypeError):
            run("when 1:\n    pass")
        with self.assertRaises(NovaTypeError):
            run('while "yes":\n    pass')

    def test_for_over_non_iterable(self):
        with self.assertRaises(NovaTypeError):
            run("for x in 5:\n    pass")


class CollectionTests(unittest.TestCase):
    def test_list_indexing(self):
        self.assertEqual(run("let xs = [10, 20, 30]\nshow(xs[0], xs[-1])\nxs[1] = 99\nshow(xs)"),
                         "10 30\n[10, 99, 30]\n")

    def test_list_errors(self):
        with self.assertRaises(NovaRuntimeError) as cm:
            run("let xs = [1]\nshow(xs[3])")
        self.assertIn("out of range", cm.exception.message)
        with self.assertRaises(NovaTypeError):
            run('let xs = [1]\nshow(xs["0"])')

    def test_maps(self):
        src = lines('let m = {"name": "Alex", 1: "one"}',
                    'm["age"] = 20',
                    'm["age"] += 1',
                    'show(m["name"], m[1], m["age"], length(m))',
                    'show(has_key(m, "age"), "zip" in m)')
        self.assertEqual(run(src), "Alex one 21 3\ntrue false\n")

    def test_missing_key_suggests(self):
        with self.assertRaises(NovaRuntimeError) as cm:
            run('let m = {"name": 1}\nshow(m["nme"])')
        self.assertIn("name", cm.exception.hint)

    def test_invalid_map_keys(self):
        with self.assertRaises(NovaTypeError):
            run("let m = {true: 1}")
        with self.assertRaises(NovaTypeError):
            run("let m = {}\nm[1.5] = 2")

    def test_strings_are_immutable(self):
        with self.assertRaises(NovaTypeError):
            run('let s = "abc"\ns[0] = "x"')

    def test_equality_is_structural(self):
        self.assertEqual(run('show([1, [2]] == [1, [2]], {"a": 1} == {"a": 1}, [1] == [2])'),
                         "true true false\n")

    def test_list_concat_and_membership(self):
        self.assertEqual(run("show([1] + [2], 2 in [1, 2], 3 not in [1, 2])"), "[1, 2] true true\n")


class RuntimeErrorTests(unittest.TestCase):
    def test_division_by_zero(self):
        for src in ("show(1 / 0)", "show(1 // 0)", "show(1 % 0)"):
            with self.subTest(src=src), self.assertRaises(NovaRuntimeError):
                run(src)

    def test_string_plus_int(self):
        with self.assertRaises(NovaTypeError) as cm:
            run('show("Age: " + 5)')
        self.assertIn("to_text", cm.exception.hint)

    def test_ordering_mixed_types(self):
        with self.assertRaises(NovaTypeError):
            run('show(1 < "2")')

    def test_member_on_map_hint(self):
        with self.assertRaises(NovaTypeError) as cm:
            run('let m = {"name": 1}\nshow(m.name)')
        self.assertIn('m["name"]', cm.exception.hint.replace("map", "m"))

    def test_calling_non_function(self):
        with self.assertRaises(NovaTypeError):
            run("let x = 5\nx()")

    def test_error_location(self):
        with self.assertRaises(NovaRuntimeError) as cm:
            run("let a = 1\nlet b = 0\nshow(a / b)")
        self.assertEqual((cm.exception.line, cm.exception.column), (3, 8))


if __name__ == "__main__":
    unittest.main()
