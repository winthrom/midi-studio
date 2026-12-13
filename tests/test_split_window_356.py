"""The Split pitch window is separate from Separate Hands (v22ze-356).  Source checks, and one real window where a display exists."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _src():
    with open(os.path.join(ROOT, "gui.py"), encoding="utf-8") as f:
        return f.read()


class SplitWindow(unittest.TestCase):
    def test_the_function_exists_and_has_the_keyboard_the_entry_and_both_ways_out(self):
        src = _src()
        i = src.index("def _split_pitch_dialog(")
        body = src[i:src.index("def _hand_split_apply(", i)]
        for need in ("tk.Canvas(", "tk.Entry(", '"Auto"', '"OK"', '"Cancel"', "_split_text_to_midi", "_split_midi_to_text"):
            self.assertIn(need, body, need)

    def test_the_separate_hands_window_has_no_keyboard_of_its_own_and_no_extra_rows(self):
        src = _src()
        i = src.index("def _ask_separate_hands_options(")
        body = src[i:src.index("    def _let_browser_in_front(", i)]
        self.assertNotIn("tk.Canvas(", body)
        self.assertNotIn("tk.Entry(", body)

    def test_the_window_opens_picks_a_key_and_returns_it(self):
        # run in its own process: other tests replace tkinter pieces with mocks, and a real window needs the real thing
        import subprocess
        code = (
            "import sys, tkinter as tk\n"
            "sys.path.insert(0, %r)\n"
            "try:\n    root = tk.Tk()\nexcept Exception:\n    print('NODISPLAY'); raise SystemExit\n"
            "import gui\n"
            "def walk(w):\n    yield w\n    for c in w.winfo_children():\n        yield from walk(c)\n"
            "def drive():\n"
            "    win = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)][-1]\n"
            "    cv = [w for w in walk(win) if w.winfo_class() == 'Canvas'][0]\n"
            "    win.update()\n"
            "    cv.event_generate('<Button-1>', x=16 * 8 + 3, y=40)\n"
            "    win.update()\n"
            "    [b for b in walk(win) if b.winfo_class() == 'Button' and b.cget('text') == 'OK'][0].invoke()\n"
            "root.after(300, drive)\n"
            "print('RESULT', gui._split_pitch_dialog(root, 0, ('#0d1117', '#e6edf3', '#8b949e')))\n"
        ) % ROOT
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
        if "NODISPLAY" in r.stdout or ("RESULT" not in r.stdout and "display" in (r.stderr or "").lower()):
            raise unittest.SkipTest("no display")
        self.assertIn("RESULT 62", r.stdout, r.stdout + r.stderr[-500:])


if __name__ == "__main__":
    unittest.main()
