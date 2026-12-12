"""The Separate Hands window keeps its content inside its window (v22ze-355).  Source checks only."""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Squeeze(unittest.TestCase):
    def test_the_window_drops_its_grey_hints_when_it_is_too_short_for_its_content(self):
        with open(os.path.join(ROOT, "gui.py"), encoding="utf-8") as f:
            src = f.read()
        i = src.index("def _ask_separate_hands_options(")
        body = src[i:src.index("    def _let_browser_in_front(", i)]
        self.assertIn("def _squeeze():", body)
        self.assertIn("dlg.winfo_reqheight() <= dlg.winfo_height() + 2", body)
        self.assertIn("dlg.after(_ms, _squeeze)", body)
        self.assertIn('not str(c.cget("textvariable"))', body)   # the line that says what the split pitch means stays


if __name__ == "__main__":
    unittest.main()
