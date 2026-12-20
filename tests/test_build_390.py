"""Build 390: Enter presses OK in a message box even with the program's Enter-on-a-button key active."""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CODE = r"""
import tkinter as tk, gui
try:
    root = tk.Tk()
except tk.TclError:
    print('NODISPLAY'); raise SystemExit
root.geometry('200x100'); root.update()
for c in ('Button', 'TButton'):
    root.bind_class(c, '<Return>', gui._enter_presses_button)
out = []
def poke():
    b = '.__tk__messagebox.ok'
    root.tk.eval('focus -force ' + b)
    root.tk.eval('event generate ' + b + ' <Return>')
def late():
    out.append('TIMEOUT')
    root.tk.eval('.__tk__messagebox.ok invoke')
root.after(500, poke)
root.after(4000, late)
root.tk.eval('tk_messageBox -parent . -title T -message {No tracks.} -type ok')
print('RESULT', out)
"""


class Build390(unittest.TestCase):
    def test_enter_closes_a_message_box(self):
        if not sys.platform.startswith("linux"):
            self.skipTest("the message box is the system's own window here")
        env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
        r = subprocess.run([sys.executable, "-c", CODE], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
        if "NODISPLAY" in r.stdout:
            self.skipTest("no display")
        self.assertIn("RESULT []", r.stdout, r.stdout + r.stderr)

    def test_widget_given_as_a_path_is_not_swallowed(self):
        import gui
        self.assertIsNone(gui._enter_presses_button(type("E", (), {"widget": ".x.ok"})()))
