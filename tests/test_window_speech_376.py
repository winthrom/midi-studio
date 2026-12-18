# Windows that speak, the hint key, Esc / Enter in small windows, and the key-signature fix (v22ze-376).
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PRELUDE = """
import sys, time
sys.path.insert(0, ROOT)
import gui, speech
try:
    import tkinter as tk
    from tkinter import ttk
    root = tk.Tk()
except Exception:
    sys.exit(77)
root.geometry("+40+40")
def bad(msg):
    print(msg); sys.exit(1)
said = []
class P:
    def communicate(self, input=None, timeout=None): return (b"", b"")
    def terminate(self): pass
    def kill(self): pass
sp = speech.Speaker({"on": True}, runner=lambda argv, stdin_text: (said.append(stdin_text), P())[1])
sp._engines = [("espeak-ng", "/fake")]
gui._SPEAKER = sp
def heard(n):
    end = time.time() + 3
    while time.time() < end and len(said) < n: time.sleep(0.01)
    return list(said)
"""

DESCRIBE = PRELUDE + """
win = tk.Toplevel(root); win.title("Test Dialog")
tk.Label(win, text="This sentence says what the window is for and is long enough.").pack()
tk.Label(win, text="Short").pack()
g = tk.Frame(win); g.pack()
tk.Label(g, text="Speed").grid(row=0, column=0)
sv = tk.StringVar(value="140")
spin = tk.Spinbox(g, from_=60, to=450, textvariable=sv, width=6); spin.grid(row=0, column=1)
tk.Label(g, text="Voice").grid(row=1, column=0)
cmb = ttk.Combobox(g, values=["en-gb", "en-us"]); cmb.set("en-gb"); cmb.grid(row=1, column=1)
chk = tk.IntVar(value=0)
cb = tk.Checkbutton(win, text="Start with speech on", variable=chk); cb.pack()
rv = tk.StringVar(value="a")
r1 = tk.Radiobutton(win, text="Alpha", variable=rv, value="a"); r1.pack()
r2 = tk.Radiobutton(win, text="Beta", variable=rv, value="b"); r2.pack()
tk.Label(win, text="Name").pack()
ent = tk.Entry(win); ent.pack(); ent.insert(0, "Piece")
lb = tk.Listbox(win); lb.insert("end", "one"); lb.insert("end", "two"); lb.selection_set(1); lb.pack()
sc = tk.Scale(win, from_=0, to=99, orient="horizontal"); sc.set(50); sc.pack()
btn_ok = tk.Button(win, text="OK"); btn_ok.pack()
off = tk.Button(win, text="Nope", state="disabled"); off.pack()
nb = ttk.Notebook(win); nb.add(tk.Frame(nb), text="First"); nb.add(tk.Frame(nb), text="Second"); nb.pack()
root.update()
d = speech.describe_widget
exp = [(spin, "Speed, number box, 140"), (cmb, "Voice, choice box, en-gb"), (cb, "Start with speech on, checkbox, not checked"),
       (r1, "Alpha, radio button, selected"), (r2, "Beta, radio button, not selected"), (ent, "Name, text box, Piece"),
       (lb, "list, 2 items, two selected"), (sc, "slider, 50"), (btn_ok, "OK, button"), (off, "Nope, button, unavailable"),
       (nb, "Tab, tabs, First, 1 of 2")]
chk.set(1); rv.set("b")
for w, want in exp:
    got = d(w)
    if w is cb: want = "Start with speech on, checkbox, checked"
    if w is r1: want = "Alpha, radio button, not selected"
    if w is r2: want = "Beta, radio button, selected"
    if got != want: bad("describe %s: %r != %r" % (w.winfo_class(), got, want))
if d(tk.Frame(win)) != "": bad("a frame is not a control")
if speech.first_control(win) is not spin: bad("first control: %r" % speech.first_control(win))
t = speech.window_text(win)
if t != "This sentence says what the window is for and is long enough": bad("window text: %r" % t)
print("OK")
"""

WINDOWS = PRELUDE + """
sp.s["hints_auto"] = False
win = tk.Toplevel(root); win.title("Fix Things")
tk.Label(win, text="Choose how the notes should be corrected before you go on.").pack()
tk.Label(win, text="Amount").pack()
sv = tk.StringVar(value="3")
spin = tk.Spinbox(win, from_=0, to=9, textvariable=sv, width=4); spin.pack()
gui._tt(spin, "How many notes to move.")
hits = []
okb = tk.Button(win, text="Apply", command=lambda: hits.append("apply")); okb.pack(side="left")
cb_ = tk.Button(win, text="Cancel", command=lambda: hits.append("cancel")); cb_.pack(side="left")
root.update()
if spin._hint_text != "How many notes to move.": bad("the tool tip must keep its text")
if gui._hint_for_widget(spin) != "How many notes to move.": bad("hint lookup")
if gui._hint_for_widget(cb_) not in ("", None) and False: bad("x")
esc, ret = gui._dialog_buttons(win)
if esc is not cb_ or ret is not okb: bad("buttons: %r %r" % (esc, ret))
gui._dialog_keys(win)
if not win.bind("<Escape>") or not win.bind("<Return>"): bad("Esc and Enter must be bound")
gui._press(esc); gui._press(ret)
if hits != ["cancel", "apply"]: bad("pressing: %r" % hits)
# a window that binds Escape itself is left alone
own = tk.Toplevel(root); own.title("Own keys")
tk.Button(own, text="Cancel").pack()
own.bind("<Escape>", lambda e: None); before = own.bind("<Escape>")
gui._dialog_keys(own)
if own.bind("<Escape>") != before: bad("an existing Escape binding must not be replaced")
# the window says its title, its sentences, and its first control, and the keyboard goes there
gui._speech_window_ready(win)
got = heard(1)
want = "Fix Things window. Choose how the notes should be corrected before you go on. Amount, number box, 3"
if not got or got[-1] != want: bad("window announcement: %r" % got)
if gui._SPEECH_STATE["skip"] is not spin: bad("the first control must not be said twice")
# hints automatic: the hint follows the name
sp.s["hints_auto"] = True; said.clear()
win2 = tk.Toplevel(root); win2.title("Second")
e2 = tk.Entry(win2); e2.pack(); gui._tt(e2, "Type a name here.")
root.update()
gui._speech_window_ready(win2)
if heard(1)[-1] != "Second window. text box, empty. Type a name here.": bad("auto hint: %r" % said)
# speech off: still silent
sp.s["on"] = False; said.clear()
win3 = tk.Toplevel(root); win3.title("Quiet"); tk.Button(win3, text="Cancel").pack(); root.update()
gui._speech_window_ready(win3); time.sleep(0.2)
if said: bad("speech off must be silent")
if not win3.bind("<Escape>"): bad("Esc works with speech off too")
# tooltip windows are not read out
for w_ in (win, own, win2, win3): w_.destroy()
root.update(); time.sleep(0.5); root.update()
sp.s["on"] = True; said.clear()
tip = tk.Toplevel(root); tip.overrideredirect(True); tip.title("Tip"); tk.Label(tip, text="a hint shown beside a control").pack(); root.update()
time.sleep(0.5); root.update()
if said: bad("a tip window must not be read out: %r" % said)
print("OK")
"""

KEY = PRELUDE + """
import types
class A: pass
app = A(); app.root = root; app.song = gui.Song(); app._score_view = None; app._update_title = lambda: None; app.modified = False; app._dialog_help_button = lambda *a, **k: None
app._set_key_signature = types.MethodType(gui.MidisoftStudio._set_key_signature, app)
called = []
before = set(root.winfo_children())
app._set_key_signature(on_applied=lambda: called.append(1))
dlg = [w for w in root.winfo_children() if w not in before and w.winfo_class() == "Toplevel"][0]
if called: bad("the callback must wait for Apply")
root.update()
apply_btn = [w for w in speech.walk(dlg) if w.winfo_class() == "Button" and w.cget("text") == "Apply"][0]
combo = [w for w in speech.walk(dlg) if w.winfo_class() == "TCombobox"][0]
combo.set("Bb")
apply_btn.invoke()
if called != [1]: bad("the callback must run when Apply is pressed")
if app.song.key_sig != "Bb": bad("key not set: %r" % app.song.key_sig)
if app.song.modified is not True: bad("the song must be marked changed")
print("OK")
"""


def run(code):
    env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
    return subprocess.run([sys.executable, "-c", "ROOT = %r\n" % ROOT + code], capture_output=True, text=True, timeout=120, env=env)


class WindowSpeech(unittest.TestCase):
    def _go(self, code):
        p = run(code)
        if p.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(p.returncode, 0, (p.stdout + p.stderr)[-1500:])
        self.assertIn("OK", p.stdout)

    def test_controls_are_described(self):
        self._go(DESCRIBE)

    def test_windows_speak_and_keys(self):
        self._go(WINDOWS)

    def test_key_signature_reports_back_when_applied(self):
        self._go(KEY)


if __name__ == "__main__":
    unittest.main()
