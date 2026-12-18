"""End-to-end tests of the `nova` command, run as a real subprocess."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import ROOT

EXAMPLES = ROOT / "examples"


def nova(*args, stdin=""):
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    return subprocess.run([sys.executable, "-m", "nova", *args], input=stdin, capture_output=True,
                          text=True, env=env, cwd=ROOT, timeout=60)


class CliTests(unittest.TestCase):
    def test_run_hello(self):
        r = nova("run", "examples/hello.nova")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "Welcome to NOVA\n")
        self.assertIn("Program executed successfully.", r.stderr)

    def test_run_quiet(self):
        r = nova("run", "examples/hello.nova", "--quiet")
        self.assertEqual(r.stderr, "")

    def test_all_examples_run(self):
        inputs = {"calculator.nova": "6\n*\n7\n"}
        for path in sorted(EXAMPLES.glob("*.nova")):
            with self.subTest(example=path.name):
                r = nova("run", str(path), "--quiet", stdin=inputs.get(path.name, ""))
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertNotIn("Traceback", r.stderr)

    def test_run_error_exit_code_and_message(self):
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d, "bad.nova")
            bad.write_text('let username = "x"\nshow(usernme)\n')
            r = nova("run", str(bad))
            self.assertEqual(r.returncode, 1)
            self.assertIn("Undefined variable 'usernme'", r.stderr)
            self.assertIn("Did you mean 'username'?", r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    def test_runtime_error_keeps_earlier_output(self):
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d, "bad.nova")
            bad.write_text('show("before")\nshow(1 / 0)\n')
            r = nova("run", str(bad))
            self.assertEqual(r.returncode, 1)
            self.assertEqual(r.stdout, "before\n")
            self.assertIn("Division by zero", r.stderr)

    def test_missing_file(self):
        r = nova("run", "nope.nova")
        self.assertEqual(r.returncode, 1)
        self.assertIn("not found", r.stderr)

    def test_check(self):
        r = nova("check", "examples/hello.nova")
        self.assertEqual(r.returncode, 0)
        self.assertIn("No problems found", r.stdout)

    def test_check_json(self):
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d, "bad.nova")
            bad.write_text("show(x)\nshow(y)\n")
            r = nova("check", str(bad), "--json")
            self.assertEqual(r.returncode, 1)
            data = json.loads(r.stdout)
            self.assertEqual([e["line"] for e in data["errors"]], [1, 2])

    def test_version_and_help(self):
        self.assertIn("NOVA 0.2.0", nova("version").stdout)
        out = nova("help").stdout
        for cmd in ("run", "check", "repl", "version", "help"):
            self.assertIn(f"nova {cmd}", out)

    def test_unknown_and_planned_commands(self):
        self.assertEqual(nova("frobnicate").returncode, 2)
        r = nova("build")
        self.assertEqual(r.returncode, 2)
        self.assertIn("not implemented yet", r.stderr)

    def test_tokens_and_ast(self):
        r = nova("tokens", "examples/hello.nova")
        self.assertIn("LET", r.stdout)
        r = nova("ast", "examples/hello.nova")
        self.assertEqual(json.loads(r.stdout)["node"], "Program")


class ReplTests(unittest.TestCase):
    def test_repl_session(self):
        session = "\n".join([
            'show("Hello NOVA")',
            "let x = 40",
            "x + 2",
            "function sq(n):",
            "    return n * n",
            "",
            "sq(9)",
            "show(undefined_name)",
            "let x = 1",          # redeclaring is allowed in the REPL
            "x",
            "let items = [1,",
            "  2]",
            "items",
            "exit",
        ]) + "\n"
        r = nova("repl", stdin=session)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("NOVA Interactive Shell", r.stdout)
        self.assertIn("Hello NOVA\n", r.stdout)
        self.assertIn("42\n", r.stdout)
        self.assertIn("81\n", r.stdout)
        self.assertIn("[1, 2]\n", r.stdout)
        self.assertIn("Undefined variable 'undefined_name'", r.stderr)
        self.assertIn("Goodbye!", r.stdout)

    def test_repl_eof_exits(self):
        r = nova("repl", stdin="")
        self.assertEqual(r.returncode, 0)


class LauncherTests(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "shell launcher is for macOS/Linux")
    def test_bin_launcher(self):
        r = subprocess.run([str(ROOT / "bin" / "nova"), "run", "examples/hello.nova"],
                           capture_output=True, text=True, cwd=ROOT, timeout=60)
        self.assertEqual(r.stdout, "Welcome to NOVA\n")


if __name__ == "__main__":
    unittest.main()
