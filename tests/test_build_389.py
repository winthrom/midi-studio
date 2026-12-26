"""Build 389: with speech on the User Guide opens in the program's own reader, at the section asked for."""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CODE = r"""
import tkinter as tk, gui, tempfile, os
try:
    root = tk.Tk()
except tk.TclError:
    print('NODISPLAY'); raise SystemExit
root.withdraw()
p = os.path.join(tempfile.mkdtemp(), 'g.txt')
open(p, 'w').write('Guide\n\nContents\n\n-   Save It\n\nSave It\n\nwords here\n')
class S: pass
s = S(); s.root = root
w = gui.MidisoftStudio._view_text_file(s, p, 'User Guide', 'save-it')
root.update()
print('LINE', w.winfo_children()[1].index('insert'))
"""


class Build389(unittest.TestCase):
    def test_anchor_line(self):
        import speech
        lines = ["Guide", "", "Contents", "-   Easy to Play (hand over hand)", "", "Easy to Play (hand over hand)", "body"]
        self.assertEqual(speech.anchor_line(lines, "easy-to-play-hand-over-hand"), 5)
        self.assertIsNone(speech.anchor_line(lines, "nothing-here"))
        self.assertIsNone(speech.anchor_line(lines, ""))

    def test_real_guide_has_its_headings(self):
        import speech
        with open(os.path.join(ROOT, "docs", "MIDI-Studio-User-Guide.txt"), encoding="utf-8") as f:
            lines = f.read().split("\n")
        self.assertIsNotNone(speech.anchor_line(lines, "easy-to-play-hand-over-hand"))

    def test_open_user_guide_prefers_the_reader_with_speech(self):
        g = open(os.path.join(ROOT, "gui.py"), encoding="utf-8").read()
        i = g.index("def _open_user_guide(self, anchor=None):")
        j = g.index("MIDI-Studio-User-Guide.pdf", i)
        k = g.index("self._view_text_file(tpath", i)
        self.assertLess(k, j)

    def test_reader_window(self):
        env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
        r = subprocess.run([sys.executable, "-c", CODE], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
        if "NODISPLAY" in r.stdout:
            self.skipTest("no display")
        self.assertIn("LINE 7.0", r.stdout, r.stdout + r.stderr)
