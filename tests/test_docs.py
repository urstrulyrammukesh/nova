"""Every ```nova code block in the docs and README must run without errors."""

import re
import unittest

from helpers import ROOT, run

DOCS = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
BLOCK = re.compile(r"^```nova\n(.*?)^```", re.S | re.M)


class DocExampleTests(unittest.TestCase):
    def test_doc_examples_run(self):
        count = 0
        for doc in DOCS:
            if not doc.exists():
                continue
            for i, code in enumerate(BLOCK.findall(doc.read_text(encoding="utf-8")), 1):
                count += 1
                with self.subTest(doc=doc.name, block=i):
                    run(code)
        self.assertGreater(count, 10)


if __name__ == "__main__":
    unittest.main()
