"""The book runs every example while building; make sure it still builds."""

import subprocess
import sys
import unittest

from helpers import ROOT


class BookTests(unittest.TestCase):
    def test_book_examples_still_run(self):
        r = subprocess.run([sys.executable, str(ROOT / "book" / "build.py"), "--check"],
                           capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("examples run", r.stdout)


if __name__ == "__main__":
    unittest.main()
