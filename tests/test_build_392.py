"""Build 392: Ctrl+F in the guide reader; Enter and Escape on the splash page and the MIDI Output dialog."""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PRE = r"""
import time, types, tempfile
import tkinter as tk
import gui
try:
    root = tk.Tk()
except tk.TclError:
    print('NODISPLAY'); raise SystemExit
root.geometry('300x200'); root.update()
said = []
gui._say = lambda text, interrupt=True, limit=600: said.append(text)
def pump(sec=0.3):
    t0 = time.time()
    while time.time() - t0 < sec:
        root.update(); time.sleep(0.02)
"""

FIND = PRE + r"""
p = tempfile.mkdtemp() + '/g.txt'
open(p, 'w').write('alpha\n\nbeta\n\nalpha beta\n\ngamma\n')
s = types.SimpleNamespace(root=root)
w = gui.MidisoftStudio._view_text_file(s, p, 'User Guide')
pump()
t = [c for c in w.winfo_children() if c.winfo_class() == 'Text'][0]
t.focus_force(); root.update()
t.event_generate('<Control-f>'); pump(0.1)
ents = [c for c in gui.speech.walk(w) if c.winfo_class() == 'Entry']
print('BAR', len(ents))
e = ents[0]
e.focus_force(); e.insert(0, 'alpha'); root.update()
e.event_generate('<Return>'); pump(0.1)
print('FIRST', t.index('insert'))
e.event_generate('<Return>'); pump(0.1)
print('SECOND', t.index('insert'))
e.event_generate('<Shift-Return>'); pump(0.1)
print('BACK', t.index('insert'))
print('SAID', [x for x in said if x.startswith('Match')])
e.delete(0, 'end'); e.insert(0, 'zzz'); e.event_generate('<Return>'); pump(0.1)
print('MISS', [x for x in said if x.startswith('Not found')])
e.event_generate('<Escape>'); pump(0.1)
print('WINDOW_STILL', bool(w.winfo_exists()), 'BAR_GONE', not any(c.winfo_ismapped() for c in ents))
"""

SPLASH = PRE + r"""
sp = gui.SplashScreen(root, types.SimpleNamespace())
pump(0.4)
sp.event_generate('<Return>'); pump(0.2)
print('RETURN_CLOSED', not sp.winfo_exists())
sp2 = gui.SplashScreen(root, types.SimpleNamespace())
pump(0.4)
sp2.event_generate('<Escape>'); pump(0.2)
print('ESC_CLOSED', not sp2.winfo_exists())
"""

OUTPUT = PRE + r"""
gui._APP_ROOT[0] = root
gui.mido.get_output_names = lambda: ['Port A', 'Port B']
import midi_io
chosen = []
midi_io.select_output = lambda n: chosen.append(n)
s = types.SimpleNamespace(root=root, _update_status=lambda: None)
gui.MidisoftStudio._choose_midi_output(s)
pump(0.8)
d = [x for x in root.winfo_children() if isinstance(x, tk.Toplevel)][0]
sc = [c for c in gui.speech.walk(d) if c.winfo_class() == 'Scale'][0]
sc.focus_force(); root.update()
sc.event_generate('<Return>'); pump(0.3)
print('ENTER_ON_SLIDER', chosen, not d.winfo_exists())
gui.MidisoftStudio._choose_midi_output(s)
pump(0.8)
d = [x for x in root.winfo_children() if isinstance(x, tk.Toplevel)][0]
d.event_generate('<Escape>'); pump(0.3)
print('ESC_CLOSED', not d.winfo_exists())
"""


def _run(code):
    env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
    return r


class Build392(unittest.TestCase):
    def _go(self, code):
        if not sys.platform.startswith("linux"):
            self.skipTest("real key events are only tested on Linux")
        r = _run(code)
        if "NODISPLAY" in r.stdout:
            self.skipTest("no display")
        return r.stdout + "\n" + r.stderr

    def test_find_in_reader(self):
        o = self._go(FIND)
        for want in ("BAR 1", "FIRST 1.0", "SECOND 5.0", "BACK 1.0", "Match 2 of 2", "MISS ['Not found", "WINDOW_STILL True BAR_GONE True"):
            self.assertIn(want, o, o)

    def test_splash_keys(self):
        o = self._go(SPLASH)
        self.assertIn("RETURN_CLOSED True", o, o)
        self.assertIn("ESC_CLOSED True", o, o)

    def test_output_dialog_keys(self):
        o = self._go(OUTPUT)
        self.assertIn("ENTER_ON_SLIDER ['Port A'] True", o, o)
        self.assertIn("ESC_CLOSED True", o, o)
