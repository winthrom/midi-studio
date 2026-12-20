"""The concept of operations exists and has its parts (documents only)."""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Conops(unittest.TestCase):
    def test_sections(self):
        t = open(os.path.join(ROOT, "docs", "CONOPS.md"), encoding="utf-8").read()
        for h in ("## 1. Purpose", "## 5. A typical session",
                  "## 6. What the program must say",
                  "## 7. The open design question", "## 8. Gaps",
                  "## 9. How we know it works", "## 10. Out of scope"):
            self.assertIn(h, t)

    def test_readme_points_to_it(self):
        t = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
        self.assertIn("docs/CONOPS.md", t)
