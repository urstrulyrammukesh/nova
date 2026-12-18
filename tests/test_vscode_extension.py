"""Static checks of the VS Code extension (it is plain JS with no build step)."""

import json
import re
import unittest

from helpers import ROOT
from nova.builtins import BUILTINS
from nova.runtime import TYPE_NAMES
from nova.stdlib import stdlib_names
from nova.tokens import KEYWORDS

EXT = ROOT / "editor" / "vscode-extension"


class ExtensionTests(unittest.TestCase):
    def load(self, rel):
        return json.loads((EXT / rel).read_text(encoding="utf-8"))

    def test_manifest(self):
        pkg = self.load("package.json")
        lang = pkg["contributes"]["languages"][0]
        self.assertEqual(lang["id"], "nova")
        self.assertEqual(lang["extensions"], [".nova"])
        commands = {c["command"] for c in pkg["contributes"]["commands"]}
        self.assertEqual(commands, {"nova.runFile", "nova.checkFile"})
        for rel in (pkg["main"], lang["configuration"], pkg["contributes"]["grammars"][0]["path"],
                    pkg["contributes"]["snippets"][0]["path"]):
            self.assertTrue((EXT / rel).is_file(), rel)

    def test_grammar_regexes_compile(self):
        def walk(node):
            if isinstance(node, dict):
                for k, v in node.items():
                    if k in ("match", "begin", "end"):
                        re.compile(v)
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)
        walk(self.load("syntaxes/nova.tmLanguage.json"))

    def test_grammar_highlights_every_keyword_and_type(self):
        text = (EXT / "syntaxes" / "nova.tmLanguage.json").read_text()
        for word in list(KEYWORDS) + list(TYPE_NAMES):
            self.assertRegex(text, rf"\b{word}\b", f"'{word}' is not highlighted")

    def test_completion_lists_match_the_language(self):
        js = (EXT / "extension.js").read_text()
        for word in KEYWORDS:
            self.assertIn(f'"{word}"', js, f"keyword '{word}' missing from completion")
        for name in BUILTINS:
            self.assertIn(f"{name}:", js, f"builtin '{name}' missing from completion")
        for module in stdlib_names():
            self.assertIn(f'"{module}"', js, f"module '{module}' missing from completion")

    def test_snippets_are_valid(self):
        for name, snip in self.load("snippets/nova.json").items():
            self.assertIn("prefix", snip, name)
            self.assertIn("body", snip, name)


if __name__ == "__main__":
    unittest.main()
