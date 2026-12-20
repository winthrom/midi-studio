"""v22ze-385: plainer button names, Escape closes windows without a Close button, the screen layout, a short wait before "Speech on"."""
import os, subprocess, sys, types, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import speech


class W:
    def __init__(self, text, master=None):
        self.t = text; self.master = master
    def cget(self, k):
        return {"text": self.t}.get(k, "")


class Names(unittest.TestCase):
    def test_toolbar_names(self):
        bar = types.SimpleNamespace(_midi_toolbar=True)
        other = types.SimpleNamespace()
        for text, want in (("\u266c Roll", "Piano roll"), ("\U0001f4cb List", "MIDI actions list"), ("\u25b6 Sel", "Play selection"),
                           ("\u23fa  Rec", "Record"), ("Click: OFF", "Metronome click, off"), ("Click: ON", "Metronome click, on"),
                           ("\u266b Score", "Score"), ("\U0001f39a Mixer", "Mixer"), ("\u25b6  Play", "Play"), ("+ Track", "Add Track")):
            self.assertEqual(speech._label_text(W(text, bar)), want, text)
        self.assertEqual(speech._label_text(W("\U0001f4cb List", other)), "List")      # only the main button row is renamed

    def test_layout_text(self):
        t = speech.LAYOUT_TEXT
        for w in ("five bands", "menu bar", "piano roll", "MIDI actions list", "Score", "track list", "mixer", "F6", "Escape"):
            self.assertIn(w, t)
        guide = open(os.path.join(ROOT, "docs", "USER_GUIDE.md"), encoding="utf-8").read()
        self.assertIn(t, guide)                  # the guide says the same words


CODE = """
import sys, time, types
sys.path.insert(0, ROOT)
import gui, speech
import tkinter as tk
try:
    root = tk.Tk()
except Exception:
    sys.exit(77)
def bad(m):
    print(m); sys.exit(1)
closed = []
class Roll(tk.Toplevel):
    pass
w = Roll(root); w.title("Piano Roll - x")
w.protocol("WM_DELETE_WINDOW", lambda: (closed.append("roll"), w.destroy()))
gui._dialog_keys(w)
if not w.bind("<Escape>"): bad("a window with no Close button must close on Escape")
gui._esc_stop_close(w)
if closed != ["roll"]: bad("Escape must use the window's own close handler: %r" % closed)
# a window with its own Escape is left alone; a floated pane is never closed by Escape
w2 = Roll(root); w2.bind("<Escape>", lambda e: None); before = w2.bind("<Escape>"); gui._dialog_keys(w2)
if w2.bind("<Escape>") != before: bad("an Escape binding of the window itself must stay")
w3 = tk.Toplevel(root); w3._pane_shell = True; gui._dialog_keys(w3)
if w3.bind("<Escape>"): bad("Escape must not dock a floated pane")
w4 = tk.Toplevel(root); tk.Label(w4, text="Some information for you to read.").pack(); gui._dialog_keys(w4)
if not w4.bind("<Escape>"): bad("a plain window with no button closes on Escape")
w5 = tk.Toplevel(root); tk.Button(w5, text="Close").pack(); gui._dialog_keys(w5)
if not w5.bind("<Escape>"): bad("a window with a Close button still has Escape")

for _w in (w2, w3, w4, w5):
    _w.destroy()
root.update()
# Alt+A waits before "Speech on"
said = []
class P:
    def communicate(self, input=None, timeout=None): return (b"", b"")
    def terminate(self): pass
    def kill(self): pass
sp = speech.Speaker({"on": False}, runner=lambda argv, stdin_text: (said.append(stdin_text), P())[1])
sp._engines = [("espeak-ng", "/fake")]
sp.engines = lambda refresh=False: sp._engines   # the toggle looks for engines again; this machine may have none
gui._SPEAKER = sp
class A: pass
app = A(); app.root = root
for n in ("_toggle_speech", "_speech_key_name"):
    setattr(app, n, types.MethodType(getattr(gui.MidisoftStudio, n), app))
app._toggle_speech()
time.sleep(0.3)
if said: bad("nothing may be said at once: %r" % said)
end = time.time() + 1.5
while time.time() < end and not said:
    root.update(); time.sleep(0.02)
time.sleep(0.1)
if not said or not said[-1].startswith("Speech on."): bad("Speech on after the wait: %r" % said)
print("OK")
"""


class Windows(unittest.TestCase):
    def test_escape_and_wait(self):
        env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
        p = subprocess.run([sys.executable, "-c", "ROOT = %r\n" % ROOT + CODE], capture_output=True, text=True, timeout=120, env=env)
        if p.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(p.returncode, 0, (p.stdout + p.stderr)[-1500:])
        self.assertIn("OK", p.stdout)

    def test_help_menu_has_the_layout_item(self):
        g = open(os.path.join(ROOT, "gui.py"), encoding="utf-8").read()
        self.assertIn('label="Describe the screen layout"', g)
        self.assertIn('"Describe the screen layout":', g)
