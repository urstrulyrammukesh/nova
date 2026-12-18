import tempfile
import unittest
from pathlib import Path

from helpers import lines, run
from nova.errors import NovaImportError, NovaRuntimeError, NovaTypeError


class FunctionTests(unittest.TestCase):
    def test_target_program(self):
        """The milestone program from the project brief."""
        src = lines('let name = "NOVA"',
                    "function greet(person):",
                    '    show("Welcome to " + person)',
                    "greet(name)")
        self.assertEqual(run(src), "Welcome to NOVA\n")

    def test_return_values(self):
        self.assertEqual(run("function add(a, b):\n    return a + b\nshow(add(10, 20))"), "30\n")

    def test_implicit_null_return(self):
        self.assertEqual(run("function f():\n    pass\nshow(f())"), "null\n")
        self.assertEqual(run("function f():\n    return\nshow(f())"), "null\n")

    def test_recursion(self):
        src = lines("function fib(n):",
                    "    when n < 2: return n",
                    "    return fib(n - 1) + fib(n - 2)",
                    "show(fib(20))")
        self.assertEqual(run(src), "6765\n")

    def test_deep_but_allowed_recursion(self):
        src = lines("function count(n):",
                    "    when n == 0: return 0",
                    "    return 1 + count(n - 1)",
                    "show(count(900))")
        self.assertEqual(run(src), "900\n")

    def test_stack_overflow_is_nova_error(self):
        with self.assertRaises(NovaRuntimeError) as cm:
            run("function f(n):\n    return f(n + 1)\nf(0)")
        self.assertIn("Stack overflow", cm.exception.message)
        self.assertTrue(cm.exception.stack)

    def test_hoisting_and_mutual_recursion(self):
        src = lines("show(is_even(10))",
                    "function is_even(n):",
                    "    when n == 0: return true",
                    "    return is_odd(n - 1)",
                    "function is_odd(n):",
                    "    when n == 0: return false",
                    "    return is_even(n - 1)")
        self.assertEqual(run(src), "true\n")

    def test_closures(self):
        src = lines("function make_counter():",
                    "    let count = 0",
                    "    function next():",
                    "        count += 1",
                    "        return count",
                    "    return next",
                    "let c = make_counter()",
                    "c()",
                    "c()",
                    "show(c())")
        self.assertEqual(run(src), "3\n")

    def test_functions_are_values(self):
        src = lines("function twice(f, x):",
                    "    return f(f(x))",
                    "function inc(x):",
                    "    return x + 1",
                    "show(twice(inc, 5))")
        self.assertEqual(run(src), "7\n")

    def test_wrong_argument_count_at_runtime(self):
        # Through a variable, so only the interpreter (not the analyzer) can see it.
        with self.assertRaises(NovaTypeError):
            run("function f(a):\n    return a\nlet g = f\ng(1, 2)")

    def test_return_inside_loop(self):
        src = lines("function first_even(xs):",
                    "    for x in xs:",
                    "        when x % 2 == 0: return x",
                    "    return null",
                    "show(first_even([1, 3, 4, 6]))")
        self.assertEqual(run(src), "4\n")

    def test_stack_trace_frames(self):
        src = lines("function inner():", "    return 1 / 0",
                    "function outer():", "    return inner()",
                    "outer()")
        with self.assertRaises(NovaRuntimeError) as cm:
            run(src)
        self.assertEqual([f.function for f in cm.exception.stack], ["outer", "inner"])


class BuiltinTests(unittest.TestCase):
    def test_conversions(self):
        self.assertEqual(run('show(to_int("42") + 1, to_float("2.5"), to_text(3) + "!", to_int(3.9))'),
                         "43 2.5 3! 3\n")
        with self.assertRaises(NovaRuntimeError):
            run('to_int("abc")')

    def test_type_of_and_length(self):
        self.assertEqual(run('show(type_of(1), type_of(1.0), type_of("s"), type_of(null), type_of(show))'),
                         "Int Float String Null Function\n")
        self.assertEqual(run('show(length("abc"), length([1, 2]), length({}))'), "3 2 0\n")
        with self.assertRaises(NovaTypeError):
            run("length(5)")

    def test_range(self):
        self.assertEqual(run("show(range(3), range(1, 4), range(10, 0, -5))"), "[0, 1, 2] [1, 2, 3] [10, 5]\n")

    def test_ask_reads_input(self):
        self.assertEqual(run('let n = ask("Name? ")\nshow("Hi " + n)', stdin="Ada\n"), "Name? Hi Ada\n")
        self.assertEqual(run("show(ask())", stdin=""), "null\n")

    def test_assert(self):
        run("assert(1 == 1)")
        with self.assertRaises(NovaRuntimeError) as cm:
            run('assert(1 == 2, "math is broken")')
        self.assertEqual(cm.exception.message, "math is broken")

    def test_builtin_errors_get_locations(self):
        with self.assertRaises(NovaTypeError) as cm:
            run("let x = 1\nshow(length(x))")
        self.assertEqual(cm.exception.line, 2)


class StdlibTests(unittest.TestCase):
    def test_math(self):
        src = lines("import math",
                    "show(math.sqrt(16), math.power(2, 8), math.abs(-3), math.round(2.5), math.round(3.14159, 2))",
                    "show(math.min(3, 1, 2), math.max([4, 9, 2]), math.floor(2.7), math.ceil(2.1))",
                    "let r = math.random()",
                    "show(r >= 0 and r < 1)",
                    "let d = math.random_int(1, 6)",
                    "show(d >= 1 and d <= 6)")
        self.assertEqual(run(src), "4.0 256 3 3 3.14\n1 9 2 3\ntrue\ntrue\n")

    def test_math_errors(self):
        with self.assertRaises(NovaRuntimeError):
            run("import math\nmath.sqrt(-1)")
        with self.assertRaises(NovaTypeError):
            run('import math\nmath.sqrt("4")')

    def test_strings(self):
        src = lines("import strings",
                    'show(strings.uppercase("nova"), strings.lowercase("NoVa"), strings.trim("  x  "))',
                    'show(strings.split("a,b,c", ","), strings.join(["a", "b"], "-"))',
                    'show(strings.replace("hello", "l", "L"), strings.contains("abc", "b"))')
        self.assertEqual(run(src), 'NOVA nova x\n["a", "b", "c"] a-b\nheLLo true\n')

    def test_lists(self):
        src = lines("import lists",
                    "let xs = [3, 1, 2]",
                    "lists.append(xs, 0)",
                    "show(lists.sort(xs), xs)",
                    "show(lists.reverse(xs), lists.length(xs))",
                    "show(lists.remove(xs, 1), xs, lists.index_of(xs, 2))")
        self.assertEqual(run(src), "[0, 1, 2, 3] [3, 1, 2, 0]\n[0, 2, 1, 3] 4\ntrue [3, 2, 0] 1\n")
        with self.assertRaises(NovaTypeError):
            run('import lists\nlists.sort([1, "a"])')

    def test_json_roundtrip(self):
        src = lines("import json",
                    'let data = json.parse_json("{\\"a\\": [1, 2.5, true, null]}")',
                    'show(data["a"])',
                    "show(json.encode_json(data))")
        self.assertEqual(run(src), '[1, 2.5, true, null]\n{"a": [1, 2.5, true, null]}\n')
        with self.assertRaises(NovaRuntimeError):
            run('import json\njson.parse_json("{bad")')

    def test_time(self):
        out = run("import time\nshow(length(time.date()), length(time.current_time()))\ntime.sleep(0)")
        self.assertEqual(out, "10 8\n")

    def test_filesystem(self):
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "note.txt").replace("\\", "/")
            src = lines("import filesystem as fs",
                        f'fs.write_file("{path}", "hello")',
                        f'show(fs.exists("{path}"), fs.read_file("{path}"))',
                        f'show(fs.list_directory("{d}"))')
            self.assertEqual(run(src), 'true hello\n["note.txt"]\n')
            with self.assertRaises(NovaRuntimeError):
                run(f'import filesystem\nfilesystem.read_file("{d}/missing.txt")')

    def test_collections_module_written_in_nova(self):
        src = lines("import collections",
                    "function double(x):",
                    "    return x * 2",
                    "function big(x):",
                    "    return x > 2",
                    "let xs = [1, 2, 3, 4]",
                    "show(collections.sum(xs), collections.average(xs))",
                    "show(collections.map_list(xs, double), collections.filter_list(xs, big))",
                    "show(collections.unique([1, 1, 2]), collections.flatten([[1], [2, 3]]))")
        self.assertEqual(run(src), "10 2.5\n[2, 4, 6, 8] [3, 4]\n[1, 2] [1, 2, 3]\n")

    def test_module_members_need_import(self):
        with self.assertRaises(Exception):
            run("show(math.sqrt(4))")


class ImportTests(unittest.TestCase):
    def test_local_module(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "helpers_mod.nova").write_text(
                'const greeting = "Hi"\nfunction greet(n):\n    return greeting + " " + n\n')
            main = Path(d, "main.nova")
            src = 'import helpers_mod\nshow(helpers_mod.greet("Ana"))'
            self.assertEqual(run(src, file=str(main)), "Hi Ana\n")

    def test_circular_import(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.nova").write_text("import b\n")
            Path(d, "b.nova").write_text("import a\n")
            with self.assertRaises(NovaImportError) as cm:
                run("import a", file=str(Path(d, "main.nova")))
            self.assertIn("Circular", cm.exception.message)

    def test_module_is_constant(self):
        from helpers import check
        errors = check("import math\nmath = 1")
        self.assertTrue(errors)


if __name__ == "__main__":
    unittest.main()
