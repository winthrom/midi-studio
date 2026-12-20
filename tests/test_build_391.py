"""Build 391: Ctrl+K in any window lists that window's controls by name."""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CODE = r"""
import time, types
import tkinter as tk
from tkinter import ttk
import gui, speech
try:
    root = tk.Tk()
except tk.TclError:
    print('NODISPLAY'); raise SystemExit
root.geometry('300x200'); root.update()
dlg = tk.Toplevel(root); dlg.title('Fix Chords')
hit = []
lf = tk.LabelFrame(dlg, text='Hands'); lf.pack()
b1 = tk.Button(lf, text='Apply all', command=lambda: hit.append('apply')); b1.pack()
b2 = tk.Button(lf, text='Stop', state='disabled'); b2.pack()
e1 = tk.Entry(dlg); e1.pack()
cv = tk.IntVar(value=1)
c1 = tk.Checkbutton(dlg, text='Fix', variable=cv); c1.pack()
nb = ttk.Notebook(dlg); nb.add(tk.Frame(nb), text='Select'); nb.add(tk.Frame(nb), text='Chords'); nb.pack()
dlg.wait_visibility()
dlg.update()
ctl = gui._window_controls(dlg)
names = [c['name'] for c in ctl]
print('NAMES', names)
print('GROUPS', [c['path'] for c in ctl][:2])
print('DISABLED_LEFT_OUT', not any('Stop' in n for n in names))
print('TABS', [n for n in names if n.startswith('Tab ')])

class S:
    pass
s = S(); s.root = root; s._palette = None
calls = []
s._command_palette = lambda e=None, **k: calls.append(k) or 'break'
s._commands = lambda: []
gui.MidisoftStudio._ctrl_k(s, types.SimpleNamespace(widget=e1))
print('DIALOG_TITLE', calls[-1].get('title'))
gui.MidisoftStudio._ctrl_k(s, types.SimpleNamespace(widget=root))
print('MAIN_PLAIN', 'cmds' not in calls[-1])

p = S(); p.root = root; p._palette = None; p._commands = lambda: []
dlg.grab_set() if False else None
gui.MidisoftStudio._command_palette(p, None, cmds=ctl, title='Controls in Fix Chords', prev=e1, master=dlg, hint='x')
root.update()
print('PALETTE_PARENT_IS_DIALOG', str(p._palette.master) == str(dlg))
api = p._palette._palette_api
api['var'].set('apply')
root.update()
print('FILTERED', [speech.command_label(c) for c in api['shown']][:2])
api['run']()
t0 = time.time()
while time.time() - t0 < 0.5:
    root.update(); time.sleep(0.02)
print('RAN', hit)
"""


class Build391(unittest.TestCase):
    def test_window_controls_and_palette(self):
        env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
        r = subprocess.run([sys.executable, "-c", CODE], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
        if "NODISPLAY" in r.stdout:
            self.skipTest("no display")
        o = r.stdout
        self.assertIn("DISABLED_LEFT_OUT True", o, o + r.stderr)
        self.assertIn("'Apply all, button'", o, o + r.stderr)
        self.assertIn("GROUPS ['Hands'", o, o + r.stderr)
        self.assertIn("TABS ['Tab Select', 'Tab Chords']", o, o + r.stderr)
        self.assertIn("DIALOG_TITLE Controls in Fix Chords", o, o + r.stderr)
        self.assertIn("MAIN_PLAIN True", o, o + r.stderr)
        self.assertIn("PALETTE_PARENT_IS_DIALOG True", o, o + r.stderr)
        self.assertIn("RAN ['apply']", o, o + r.stderr)

    def test_binding_is_global_and_beats_the_text_box_kill_line(self):
        g = open(os.path.join(ROOT, "gui.py"), encoding="utf-8").read()
        self.assertIn("_safe_bind(root.bind_all, _seq, self._ctrl_k)", g)
        self.assertIn("root.bind_class(c, s, f)", g[g.index("self._ctrl_k)"):g.index("self._ctrl_k)") + 900])

    def test_group_name(self):
        import speech
        self.assertTrue(callable(speech.group_name))
