import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import ROOT, lines, run
from nova.errors import NovaError, NovaSyntaxError
from nova.formatter import FormatError, Formatter, format_source


def fmt(*source_lines):
    return format_source(lines(*source_lines))


class StyleTests(unittest.TestCase):
    def test_spacing(self):
        self.assertEqual(fmt("let   x=1+2*3", "x+=1", "show( x ,[1,2] , {'a':1})"),
                         lines("let x = 1 + 2 * 3", "x += 1", "show(x, [1, 2], {'a': 1})"))

    def test_annotations_and_keywords(self):
        self.assertEqual(fmt("const  n:Int=5", "function f( a:Int,b )->Bool :", "  return not a==b"),
                         lines("const n: Int = 5", "", "function f(a: Int, b) -> Bool:",
                               "    return not a == b"))

    def test_reindents_to_four_spaces(self):
        self.assertEqual(fmt("while true:", "  when 1 < 2:", "        break"),
                         lines("while true:", "    when 1 < 2:", "        break"))

    def test_expands_single_line_blocks(self):
        self.assertEqual(fmt('when ok: show("yes")', "otherwise: pass"),
                         lines("when ok:", '    show("yes")', "otherwise:", "    pass"))

    def test_otherwise_when_chain(self):
        src = lines("when a:", "    pass", "otherwise when b:", "    pass", "otherwise:", "    pass")
        self.assertEqual(format_source(src), src)

    def test_keeps_literals_exactly(self):
        src = lines("let a = 1_000_000", "let b = 2e3", "let c = 'single'", r'let d = "tab\there"', "let e = 3.50")
        self.assertEqual(format_source(src), src)

    def test_keeps_user_parentheses(self):
        self.assertEqual(fmt("let x = (1+2)*3", "let y = not (a in b)"),
                         lines("let x = (1 + 2) * 3", "let y = not (a in b)"))

    def test_unary_and_member(self):
        self.assertEqual(fmt("let x = - 5", "show(math.pi ** -1)"),
                         lines("let x = -5", "show(math.pi ** -1)"))

    def test_blank_lines(self):
        self.assertEqual(fmt("let a = 1", "", "", "", "let b = 2", "let c = 3"),
                         lines("let a = 1", "", "let b = 2", "let c = 3"))
        # No blank line at the start of a block
        self.assertEqual(fmt("repeat 2:", "", "    pass"), lines("repeat 2:", "    pass"))

    def test_top_level_functions_get_blank_lines(self):
        self.assertEqual(fmt("let a = 1", "function f():", "    pass", "show(a)"),
                         lines("let a = 1", "", "function f():", "    pass", "", "show(a)"))

    def test_comment_stays_attached_to_function(self):
        self.assertEqual(fmt("let a = 1", "# does f", "function f():", "    pass"),
                         lines("let a = 1", "", "# does f", "function f():", "    pass"))

    def test_multiline_collections_one_item_per_line(self):
        self.assertEqual(fmt("let m = {'a': 1,", "  'b': 2}"),
                         lines("let m = {", "    'a': 1,", "    'b': 2,", "}"))
        self.assertEqual(fmt("show(", "1, 2)"), lines("show(", "    1,", "    2,", ")"))

    def test_single_line_collection_stays_single_line(self):
        self.assertEqual(fmt("let xs = [1,", "2]")[:9], "let xs = ")
        self.assertEqual(fmt("let xs = [1, 2,", "]"), lines("let xs = [1, 2]"))

    def test_empty_inputs(self):
        self.assertEqual(format_source(""), "")
        self.assertEqual(format_source("\n\n"), "")
        self.assertEqual(format_source("# only a comment"), "# only a comment\n")

    def test_crlf_input(self):
        self.assertEqual(format_source("let a=1\r\nshow(a)\r\n"), lines("let a = 1", "show(a)"))


class CommentTests(unittest.TestCase):
    def test_trailing_comments(self):
        self.assertEqual(fmt("let x=1   # one", "when x>0:  # check", "    show(x)#print"),
                         lines("let x = 1  # one", "when x > 0:  # check", "    show(x)  #print"))

    def test_trailing_comment_on_single_line_block_goes_to_body(self):
        self.assertEqual(fmt("when ok: show(1)  # note"), lines("when ok:", "    show(1)  # note"))

    def test_comments_inside_collections(self):
        src = lines("let data = {",
                    '    "name": "Ada",  # who',
                    "    # the age",
                    '    "age": 36,',
                    "    # nothing after",
                    "}")
        self.assertEqual(format_source(src), src)

    def test_own_line_comment_forces_one_item_per_line(self):
        self.assertEqual(fmt("let xs = [1, 2", "  # more later", "]"),
                         lines("let xs = [", "    1,", "    2,", "    # more later", "]"))

    def test_end_of_line_comment_in_short_list_moves_to_line_end(self):
        self.assertEqual(fmt("let xs = [1, 2  # two", "]"), lines("let xs = [1, 2]  # two"))

    def test_end_of_block_comments_keep_their_level(self):
        src = lines("function f():",
                    "    when true:",
                    "        show(1)",
                    "        # inner tail",
                    "    # function tail",
                    "",
                    "# top level",
                    "show(2)")
        out = format_source(src)
        self.assertIn("        # inner tail\n", out)
        self.assertIn("    # function tail\n", out)
        self.assertIn("\n# top level\nshow(2)\n", out)

    def test_comments_between_branches(self):
        src = lines("when a:", "    pass", "    # still in when", "otherwise:", "    # in otherwise", "    pass")
        self.assertEqual(format_source(src), src)

    def test_header_and_footer_comments(self):
        src = lines("# header", "", "show(1)", "", "# footer")
        self.assertEqual(format_source(src), src)


class SafetyTests(unittest.TestCase):
    def corpus(self):
        files = [*ROOT.glob("examples/*.nova"), *ROOT.glob("nova/stdlib/*.nova"), *ROOT.glob("benchmarks/*.nova")]
        for path in files:
            yield path.name, path.read_text()
        block = re.compile(r"^```nova\n(.*?)^```", re.S | re.M)
        for doc in [ROOT / "README.md", *ROOT.glob("docs/*.md")]:
            for i, code in enumerate(block.findall(doc.read_text()), 1):
                yield f"{doc.name}#{i}", code

    def test_idempotent_on_every_program_we_have(self):
        for name, src in self.corpus():
            with self.subTest(program=name):
                once = format_source(src)
                self.assertEqual(format_source(once), once)

    def test_formatting_does_not_change_behavior(self):
        for name, src in self.corpus():
            if "ask(" in src:
                continue
            with self.subTest(program=name):
                self.assertEqual(run(format_source(src)), run(src))

    def test_repository_files_are_formatted(self):
        for path in [*ROOT.glob("examples/*.nova"), *ROOT.glob("nova/stdlib/*.nova")]:
            with self.subTest(file=path.name):
                src = path.read_text()
                self.assertEqual(format_source(src), src, f"run: nova format {path.relative_to(ROOT)}")

    def test_invalid_code_is_rejected(self):
        with self.assertRaises(NovaSyntaxError):
            format_source("let = 1")

    def test_detects_changed_meaning(self):
        with mock.patch.object(Formatter, "format", return_value="let x = 2\n"):
            with self.assertRaises(FormatError) as cm:
                format_source("let x = 1\n")
        self.assertIn("meaning", cm.exception.message)

    def test_detects_lost_comment(self):
        with mock.patch.object(Formatter, "format", return_value="let x = 1\n"):
            with self.assertRaises(FormatError) as cm:
                format_source("let x = 1  # keep me\n")
        self.assertIn("comment", cm.exception.message)

    def test_detects_unparsable_output(self):
        with mock.patch.object(Formatter, "format", return_value="let = \n"):
            with self.assertRaises(FormatError):
                format_source("let x = 1\n")

    def test_format_error_is_a_nova_error(self):
        self.assertTrue(issubclass(FormatError, NovaError))


def nova(*args, stdin=""):
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    return subprocess.run([sys.executable, "-m", "nova", *args], input=stdin, capture_output=True,
                          text=True, env=env, cwd=ROOT, timeout=60)


class FormatCliTests(unittest.TestCase):
    def test_format_in_place_and_check(self):
        with tempfile.TemporaryDirectory() as d:
            messy = Path(d, "messy.nova")
            messy.write_text("let  a=1\nshow( a )\n")
            r = nova("format", "--check", d)
            self.assertEqual(r.returncode, 1)
            self.assertIn("would reformat", r.stdout)
            self.assertEqual(messy.read_text(), "let  a=1\nshow( a )\n")  # --check never writes
            r = nova("format", str(messy))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(messy.read_text(), "let a = 1\nshow(a)\n")
            self.assertEqual(nova("format", "--check", str(messy)).returncode, 0)

    def test_invalid_file_left_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d, "bad.nova")
            bad.write_text("let = 1\n")
            r = nova("format", str(bad))
            self.assertEqual(r.returncode, 1)
            self.assertIn("Syntax error", r.stderr)
            self.assertEqual(bad.read_text(), "let = 1\n")

    def test_stdin_to_stdout(self):
        r = nova("format", "-", stdin="show( 1 )\n")
        self.assertEqual((r.returncode, r.stdout), (0, "show(1)\n"))

    def test_stdout_flag_does_not_write(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "a.nova")
            f.write_text("show( 1 )\n")
            r = nova("format", str(f), "--stdout")
            self.assertEqual(r.stdout, "show(1)\n")
            self.assertEqual(f.read_text(), "show( 1 )\n")

    def test_usage(self):
        self.assertEqual(nova("format").returncode, 2)

    def test_extension_registers_formatter(self):
        js = (ROOT / "editor" / "vscode-extension" / "extension.js").read_text()
        self.assertIn("registerDocumentFormattingEditProvider", js)
        self.assertIn('"format", "-"', js)


if __name__ == "__main__":
    unittest.main()
