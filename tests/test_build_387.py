"""Build 387: long boxes are spoken whole; Enter works in a message box; commands say so when no file is loaded; text guide reader."""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _run(code):
    env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
    return subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)


class Build387(unittest.TestCase):
    def test_long_text_is_spoken_whole(self):
        import inspect
        import speech
        self.assertIn("limit", inspect.signature(speech.Speaker.speak).parameters)
        t = speech.clean_text(speech.LAYOUT_TEXT, 3000)
        self.assertGreater(len(t), 800)
        self.assertEqual(t.split()[-1], speech.LAYOUT_TEXT.split()[-1])

    def test_box_enter(self):
        if not sys.platform.startswith("linux"):
            self.skipTest("the message box is the system's own window here")
        code = (
            "import tkinter as tk, gui\n"
            "from tkinter import messagebox\n"
            "try:\n"
            "    root = tk.Tk()\n"
            "except tk.TclError:\n"
            "    print('NODISPLAY'); raise SystemExit\n"
            "root.geometry('200x100'); root.update()\n"
            "gui._APP_ROOT[0] = root\n"
            "out = []\n"
            "def poke():\n"
            "    out.append(gui._box_keys(root))\n"
            "    root.tk.eval('event generate .__tk__messagebox <Return>')\n"
            "root.after(500, poke)\n"
            "root.after(4000, lambda: (out.append('timeout'), root.tk.eval('.__tk__messagebox.ok invoke')))\n"
            "gui.messagebox.showinfo('T', 'No tracks.', parent=root)\n"
            "print(out)\n"
        )
        r = _run(code)
        if "NODISPLAY" in r.stdout:
            self.skipTest("no display")
        self.assertIn("[True]", r.stdout, r.stdout + r.stderr)

    def test_guard_names_wrapped(self):
        import gui
        for nm in gui._NEEDS_A_SONG:
            self.assertTrue(getattr(getattr(gui.MidisoftStudio, nm), "_needs_song", False), nm)

    def test_guard_says_so(self):
        code = (
            "import gui\n"
            "shown = []\n"
            "gui.messagebox.showinfo = lambda *a, **k: shown.append(a)\n"
            "class S: tracks = []\n"
            "class R: pass\n"
            "r = R(); r.song = S(); r.root = None\n"
            "gui.MidisoftStudio._easy_play(r)\n"
            "print(len(shown), shown[0][0])\n"
        )
        r = _run(code)
        self.assertIn("1 Open a file first", r.stdout, r.stdout + r.stderr)

    def test_text_reader_exists(self):
        g = open(os.path.join(ROOT, "gui.py"), encoding="utf-8").read()
        self.assertIn("def _view_text_file(self, path, title, anchor=None):", g)
        self.assertIn('elif ext == "txt" and sys.platform != "darwin":', g)
