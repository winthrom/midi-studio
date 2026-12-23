"""Build 394: Fix Chords and Separate Hands start from the hand size you chose in Auto; the 'nothing to fix' message says the size;
'Back to ...' is not said over an open message box."""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SIZE = r"""
import time, types
import tkinter as tk
import gui
try:
    root = tk.Tk()
except tk.TclError:
    print('NODISPLAY'); raise SystemExit
root.geometry('300x200'); root.update()
gui._APP_ROOT[0] = root
gui._say = lambda *a, **k: None
seen = {}

def poke():
    tops = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
    d = tops[0]
    sp = [c for c in gui.speech.walk(d) if c.winfo_class() == 'Spinbox']
    seen['span'] = sp[0].get()
    seen['notes'] = sp[1].get()
    seen['label'] = any('last choice' in str(getattr(c, 'cget', lambda k: '')('text')) for c in gui.speech.walk(d) if c.winfo_class() == 'Label')
    for c in gui.speech.walk(d):
        if c.winfo_class() == 'Button' and c.cget('text') == 'Continue':
            c.invoke()
            break

s = types.SimpleNamespace(root=root, _auto_span=15, _auto_notes=4, _dialog_help_button=lambda *a, **k: None)
root.after(600, poke)
res = gui.MidisoftStudio._ask_separate_hands_options(s, thin=True)
print('SEEN', seen)
print('RESULT', res)
s2 = types.SimpleNamespace(root=root, _dialog_help_button=lambda *a, **k: None)
root.after(600, poke)
res2 = gui.MidisoftStudio._ask_separate_hands_options(s2, thin=True)
print('FRESH', seen['span'], seen['label'], res2, getattr(s2, '_auto_span', None))
"""

BACK = r"""
import tkinter as tk
import gui
try:
    root = tk.Tk()
except tk.TclError:
    print('NODISPLAY'); raise SystemExit
root.geometry('300x200'); root.update()
gui._APP_ROOT[0] = root
said = []
gui._say = lambda t, interrupt=True, limit=600: said.append(t)
def poke():
    gui._speech_back()
    print('WHILE_BOX_OPEN', said)
    root.tk.eval('.__tk__messagebox.ok invoke')
root.after(600, poke)
root.tk.eval('tk_messageBox -parent . -title T -message {Hello} -type ok')
gui._speech_back()
print('AFTER', len(said))
"""


class Build394(unittest.TestCase):
    def _go(self, code):
        if not sys.platform.startswith("linux"):
            self.skipTest("real windows are only tested on Linux")
        env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
        if "NODISPLAY" in r.stdout:
            self.skipTest("no display")
        return r.stdout + "\n" + r.stderr

    def test_hand_size_is_remembered(self):
        o = self._go(SIZE)
        self.assertIn("'span': '15'", o, o)
        self.assertIn("'notes': '4'", o, o)
        self.assertIn("'label': True", o, o)
        self.assertIn("RESULT (15, 4)", o, o)
        self.assertIn("FRESH 12 False (12, 5) 12", o, o)

    def test_back_is_not_said_over_a_message_box(self):
        o = self._go(BACK)
        self.assertIn("WHILE_BOX_OPEN []", o, o)
        self.assertIn("AFTER 1", o, o)

    def test_nothing_to_fix_says_the_size(self):
        g = open(os.path.join(ROOT, "gui.py"), encoding="utf-8").read()
        self.assertIn("Every chord can already be played by one hand of %d semitones and %d notes", g)
