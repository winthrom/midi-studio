"""v22ze-384: Enter presses a focused button; choices are said."""
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import speech


class Phrases(unittest.TestCase):
    def test_box_phrase(self):
        self.assertEqual(speech.box_phrase("showinfo"), "Press Enter for OK.")
        self.assertEqual(speech.box_phrase("askyesno"), "Choices: Yes, No. Yes is selected. Tab moves to the next choice and Enter chooses.")
        self.assertIn("No is selected", speech.box_phrase("askyesno", "no"))
        self.assertIn("Choices: Yes, No, Cancel.", speech.box_phrase("askyesnocancel"))
        self.assertIn("Retry is selected", speech.box_phrase("askretrycancel"))
        self.assertEqual(speech.box_phrase("nothing"), "")


CODE = """
import sys, time, types
sys.path.insert(0, ROOT)
import gui, speech
import tkinter as tk
from tkinter import messagebox
try:
    root = tk.Tk()
except Exception:
    sys.exit(77)
def bad(m):
    print(m); sys.exit(1)
said = []
class P:
    def communicate(self, input=None, timeout=None): return (b"", b"")
    def terminate(self): pass
    def kill(self): pass
sp = speech.Speaker({"on": True}, runner=lambda argv, stdin_text: (said.append(stdin_text), P())[1])
sp._engines = [("espeak-ng", "/fake")]
gui._SPEAKER = sp
def heard():
    end = time.time() + 3
    while time.time() < end and not said: time.sleep(0.01)
    time.sleep(0.05)
    out = said[-1].strip() if said else None
    said.clear()
    return out

# Enter presses the button (a disabled one stays still)
ran = []
b = tk.Button(root, text="Go", command=lambda: ran.append(1)); b.pack()
if gui._enter_presses_button(types.SimpleNamespace(widget=b)) != "break" or ran != [1]: bad("Enter must press the button")
b.configure(state="disabled")
gui._enter_presses_button(types.SimpleNamespace(widget=b))
if ran != [1]: bad("a disabled button must not run")

# a message box says its choices
calls = []
box = gui._speaking_box("askyesno", lambda t, m, *a, **k: calls.append((t, m)) or True)
if box("Fix Chords", "Change 12 chords?") is not True: bad("the box result is passed on")
if heard() != "Fix Chords. Change 12 chords?. Choices: Yes, No. Yes is selected. Tab moves to the next choice and Enter chooses.": bad("box text")
box("Fix Chords", "Change 12 chords?", default="no")
if "No is selected" not in heard(): bad("default no")

# a small choice window says its choices, and the keyboard starts on the button Enter would press
win = tk.Toplevel(root); win.title("Replace notes")
tk.Label(win, text="Replace the notes that are there now?").pack()
no = tk.Button(win, text="No", command=lambda: ran.append("no")); no.pack(side="left")
yes = tk.Button(win, text="Yes", command=lambda: ran.append("yes")); yes.pack(side="left")
root.update()
if speech.choice_buttons(win) != ["No", "Yes"]: bad("choice_buttons: %r" % speech.choice_buttons(win))
win.focus_get = lambda: win
said.clear()
gui._speech_window_ready(win)
t = heard()
if not t or "Choices: No, Yes." not in t or "Yes, button" not in t or "No, button" in t: bad("window text: %r" % t)
win2 = tk.Toplevel(root); win2.title("Name"); tk.Entry(win2).pack(); tk.Button(win2, text="OK").pack(); tk.Button(win2, text="Cancel").pack()
root.update()
if speech.choice_buttons(win2) != []: bad("a window with a box to type in is not a plain choice")
print("OK")
"""


class EnterAndChoices(unittest.TestCase):
    def test_real_widgets(self):
        env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
        p = subprocess.run([sys.executable, "-c", "ROOT = %r\n" % ROOT + CODE], capture_output=True, text=True, timeout=120, env=env)
        if p.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(p.returncode, 0, (p.stdout + p.stderr)[-1500:])
        self.assertIn("OK", p.stdout)

    def test_source_binds_enter_for_both_button_kinds(self):
        g = open(os.path.join(ROOT, "gui.py"), encoding="utf-8").read()
        self.assertIn('for _cls in ("Button", "TButton")', g)
        self.assertIn('("<Return>", "<KP_Enter>")', g)
