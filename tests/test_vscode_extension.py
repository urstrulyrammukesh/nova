"""Static checks of the VS Code extension (it is plain JS with no build step)."""

import json
import pathlib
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
        self.assertTrue({"nova.runFile", "nova.checkFile", "nova.formatFile", "nova.newFile",
                         "nova.openRepl", "nova.openBook"} <= commands)
        js = (EXT / pkg["main"]).read_text(encoding="utf-8")
        for command in commands:
            self.assertIn(f'registerCommand("{command}"', js, f"{command} is never registered")
        for rel in (pkg["main"], lang["configuration"], pkg["contributes"]["grammars"][0]["path"],
                    pkg["contributes"]["snippets"][0]["path"]):
            self.assertTrue((EXT / rel).is_file(), rel)

    def test_activity_bar_panel(self):
        pkg = self.load("package.json")
        c = pkg["contributes"]
        container = c["viewsContainers"]["activitybar"][0]
        self.assertTrue((EXT / container["icon"]).is_file())
        view = c["views"][container["id"]][0]
        js = (EXT / pkg["main"]).read_text(encoding="utf-8")
        self.assertIn(f'registerTreeDataProvider("{view["id"]}"', js)
        icon = c["languages"][0]["icon"]
        for variant in ("light", "dark"):
            self.assertTrue((EXT / icon[variant]).is_file())
        for item in c["menus"]["view/title"]:
            self.assertIn(item["command"], {x["command"] for x in c["commands"]})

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

    def test_vsix_package_builds(self):
        import importlib.util, json, tempfile, zipfile
        from xml.dom import minidom
        spec = importlib.util.spec_from_file_location("package_vsix", ROOT / "editor" / "package_vsix.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as tmp:
            out = mod.build(pathlib.Path(tmp) / "nova.vsix")
            with zipfile.ZipFile(out) as z:
                names = set(z.namelist())
                for f in mod.FILES:
                    self.assertIn(f"extension/{f}", names)
                manifest = minidom.parseString(z.read("extension.vsixmanifest"))
                minidom.parseString(z.read("[Content_Types].xml"))
                pkg = json.loads(z.read("extension/package.json"))
        ident = manifest.getElementsByTagName("Identity")[0]
        self.assertEqual(ident.getAttribute("Version"), pkg["version"])
        self.assertEqual(ident.getAttribute("Id"), pkg["name"])

    def test_committed_vsix_matches_version(self):
        pkg = self.load("package.json")
        self.assertTrue((ROOT / "editor" / f"{pkg['name']}-{pkg['version']}.vsix").is_file(),
                        "rebuild with: python3 editor/package_vsix.py")


if __name__ == "__main__":
    unittest.main()
