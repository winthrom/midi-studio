"""v22ze-381: keys for the main window (F6, Ctrl+K, Ctrl+Tab, F1, Space on a button, track names).  Nothing makes a sound."""
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import speech


class Fake:
    def __init__(self, text, var=""):
        self.t = text; self.v = var
    def cget(self, k):
        return {"text": self.t, "textvariable": self.v}.get(k, "")
    def winfo_class(self):
        return "Button"


class PureSpeech(unittest.TestCase):
    def test_button_names(self):
        n = speech.spoken_name
        self.assertEqual(n("\u23ee"), "Rewind to start")
        self.assertEqual(n("\u25c0\u25c0"), "Back one measure")
        self.assertEqual(n("\u25b6\u25b6"), "Forward one measure")
        self.assertEqual(n("\u25b6  Play"), "Play")
        self.assertEqual(n("\u23f9  Stop"), "Stop")
        self.assertEqual(n("+ Track"), "Add Track")
        self.assertEqual(n("Delete Selected"), "Delete Selected")
        self.assertEqual(n("Save List\u2026"), "Save List")
        self.assertEqual(n("(none)"), "(none)")
        self.assertEqual(speech._label_text(Fake("\u25b6  Play")), "Play")

    def test_filter_and_phrase(self):
        cmds = [{"name": "Open", "path": "File menu", "accel": "Ctrl+O"},
                {"name": "Export LilyPond", "path": "File menu, Export", "accel": ""},
                {"name": "Save", "path": "File menu", "accel": "Ctrl+S"},
                {"name": "Fix Chords", "path": "Fix File menu", "accel": ""}]
        self.assertEqual([c["name"] for c in speech.filter_commands(cmds, "")], ["Open", "Export LilyPond", "Save", "Fix Chords"])
        self.assertEqual([c["name"] for c in speech.filter_commands(cmds, "lily")], ["Export LilyPond"])
        self.assertEqual([c["name"] for c in speech.filter_commands(cmds, "file ex")], ["Export LilyPond"])
        self.assertEqual([c["name"] for c in speech.filter_commands(cmds, "fix")], ["Fix Chords"])
        self.assertEqual([c["name"] for c in speech.filter_commands(cmds, "xyz")], [])
        self.assertEqual([c["name"] for c in speech.filter_commands(cmds, "s")][0], "Save")   # starts with the word: first
        self.assertEqual(speech.command_phrase(cmds[0]), "Open, in File menu, Control O")
        self.assertEqual(speech.command_phrase({"name": "Play", "path": "", "accel": ""}), "Play")
        self.assertIn("Export LilyPond  \u2013  File menu, Export", speech.command_label(cmds[1]))


CODE = """
import sys, time, types
sys.path.insert(0, ROOT)
import gui, speech
import tkinter as tk
from tkinter import ttk
try:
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
def heard():
    end = time.time() + 3
    while time.time() < end and not said: time.sleep(0.01)
    time.sleep(0.05)
    out = said[-1].strip() if said else None
    said.clear()
    return out
def pump(sec=0.3):
    end = time.time() + sec
    while time.time() < end:
        root.update(); time.sleep(0.01)

class A: pass
app = A(); app.root = root
for n in ("_within", "_regions", "_f6", "_ctrl_tab", "_track_phrase", "_speech_track_selected", "_speech_keys", "_commands",
          "_command_palette", "_speech_key_name", "_help_f1"):
    setattr(app, n, types.MethodType(getattr(gui.MidisoftStudio, n), app))

# the playback row
tb = tk.Frame(root); tb.pack(fill="x"); app._toolbar = tb
ran = []
tk.Button(tb, text="\\u23ee", command=lambda: ran.append("rewind")).pack(side="left")
app.play_btn = tk.Button(tb, text="\\u25b6  Play", command=lambda: ran.append("play")); app.play_btn.pack(side="left")
# the score: tool tabs and a canvas
sv = tk.Frame(root); sv.pack(fill="both", expand=True)
nb = ttk.Notebook(sv); sv._tool_nb = nb
for t in ("One", "Two", "Three"): nb.add(tk.Frame(nb), text=t)
nb.pack(fill="x")
sv.canvas = tk.Canvas(sv, height=60); sv.canvas.pack(fill="both", expand=True)
app._score_view = sv
# the tracks
class Tr:
    def __init__(self, n, mute=False): self.notes = [0] * n; self.mute = mute; self.solo = False; self.program = 0
app.song = types.SimpleNamespace(tracks=[Tr(3), Tr(1, True)], lyrics=None)
app.visible_tracks = lambda: [(0, app.song.tracks[0], "Right hand"), (1, app.song.tracks[1], "Left hand")]
app._rec_armed = -1
app._track_list_map = [0, 1]
app.track_list = tk.Listbox(root, height=3); app.track_list.insert("end", "a"); app.track_list.insert("end", "b"); app.track_list.pack(fill="x")
# the mixer
mc = tk.Frame(root); tk.Scale(mc, from_=0, to=10, orient="horizontal").pack(); mc.pack(fill="x")
app._mixer_pane = types.SimpleNamespace(content=mc)
root.update()

# F6 goes round the areas and says each name
names = []
for _ in range(6):
    app._f6(None, 1); names.append(heard())
want = ["Playback buttons. Play, button", "Score tools. Tab, tabs, One, 1 of 3", "Score",
        "Tracks. 2 tracks. Up and Down choose one", "Mixer. slider, 0", "Playback buttons. Play, button"]
if names != want: bad("F6 forwards: %r" % names)
back = []
for _ in range(2):
    app._f6(None, -1); back.append(heard())
if back != ["Mixer. slider, 0", "Tracks. 2 tracks. Up and Down choose one"]: bad("Shift+F6: %r" % back)
if app._regions()[-2][0] != "Tracks": bad("regions")

# choosing a track says what it is
app.track_list.selection_set(0); app._speech_track_selected()
if heard() != "Right hand, %s, 3 notes" % gui.GM_INSTRUMENTS[0]: bad("track 1")
app.track_list.selection_clear(0, "end"); app.track_list.selection_set(1); app._speech_track_selected()
if heard() != "Left hand, %s, 1 note, muted" % gui.GM_INSTRUMENTS[0]: bad("track 2")

# Ctrl+Tab changes tab and says which
got = []
for st in (1, 1, 1, -1):
    r = app._ctrl_tab(None, st); got.append((r, heard()))
if got != [("break", "Two, tab 2 of 3"), ("break", "Three, tab 3 of 3"), ("break", "One, tab 1 of 3"), ("break", "Three, tab 3 of 3")]: bad("Ctrl+Tab: %r" % got)
nb.select(0); nb.tab(1, state="disabled")
app._ctrl_tab(None, 1)
if heard() != "Three, tab 2 of 2": bad("a disabled tab is skipped")

# the command list: menus, submenus, radio items and the playback buttons
mb = gui.TkMenuBar(root); fm = gui.TkPopupMenu(mb, tearoff=0); mb.add_cascade(label="File", menu=fm)
fm.add_command(label="Open\\u2026\\tCtrl+O", command=lambda: ran.append("open"), accelerator="Ctrl+O")
fm.add_separator()
xm = gui.TkPopupMenu(fm, tearoff=0); fm.add_cascade(label="Export", menu=xm)
xm.add_command(label="LilyPond (.ly)\\u2026", command=lambda: ran.append("ly"))
iv = tk.IntVar(value=0)
fm.add_radiobutton(label="On (kept here)", value=1, variable=iv, command=lambda: ran.append("radio"))
app._menubar = mb
cmds = app._commands()
by = {c["name"]: c for c in cmds}
if "Open" not in by or by["Open"]["path"] != "File menu" or by["Open"]["accel"] != "Ctrl+O": bad("Open: %r" % by.get("Open"))
if by["LilyPond (.ly)"]["path"] != "File menu, Export": bad("submenu path")
if "Play" not in by or "Rewind to start" not in by: bad("playback buttons: %r" % sorted(by))
dlg_before = set(root.winfo_children())
app._command_palette()
pump(0.1)
pal = app._palette; api = pal._palette_api
if pal.title() != "Find a command": bad("palette title")
if len(api["shown"]) != len(cmds): bad("empty search shows everything")
api["var"].set("lily"); pump(0.1)
if [c["name"] for c in api["shown"]] != ["LilyPond (.ly)"]: bad("search: %r" % api["shown"])
said.clear(); api["move"](1)
if heard() != "LilyPond (.ly), in File menu, Export": bad("moving says the command")
api["run"](); pump(0.4)
if "ly" not in ran: bad("Enter must run the command: %r" % ran)
if pal.winfo_exists(): bad("the list closes when a command runs")
app._command_palette(); pump(0.1); pal = app._palette; api = pal._palette_api
api["var"].set("on kept"); pump(0.1); api["run"](); pump(0.4)
if "radio" not in ran or iv.get() != 1: bad("a radio item sets its value and runs: %r %r" % (ran, iv.get()))
app._command_palette(); pump(0.1); api = app._palette._palette_api
api["var"].set("zzzz"); pump(0.1); said.clear(); api["move"](1)
if heard() != "No matches": bad("no matches")
api["close"](); pump(0.1)

# F1 with speech on reads the keys that work here
said.clear()
if app._help_f1() != "break": bad("F1 must be taken while speech is on")
t = heard()
if not t or "F6" not in t or "Control K" not in t or "Control Tab" not in t: bad("keys text: %r" % t)
sp.s["on"] = False
class FR:
    def focus_get(self): return None
print("OK")
"""

KEYS = """
import sys
sys.path.insert(0, ROOT)
import gui
class W:
    def __init__(self, c): self.c = c
    def winfo_class(self): return self.c
class E:
    def __init__(self, c): self.widget = W(c)
k = gui._key_is_for_control
cases = [("Button", "<space>", True), ("TButton", "<space>", True), ("Checkbutton", "<space>", True), ("Listbox", "<space>", True),
         ("Entry", "<space>", True), ("Canvas", "<space>", False), ("Frame", "<space>", False), ("Tk", "<space>", False),
         ("Entry", "<Left>", True), ("Text", "<Right>", True), ("TCombobox", "<Home>", True), ("TNotebook", "<Left>", True),
         ("Listbox", "<Left>", False), ("Button", "<Left>", False), ("Button", "<Home>", False), ("Canvas", "<Right>", False)]
for c, key, want in cases:
    if k(E(c), key) is not want:
        print("bad", c, key, want); sys.exit(1)
class Broken:
    @property
    def widget(self): raise RuntimeError("x")
if k(Broken(), "<space>") is not False:
    print("a broken event must not stop the key"); sys.exit(1)
print("OK")
"""


def run(code):
    env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
    return subprocess.run([sys.executable, "-c", "ROOT = %r\n" % ROOT + code], capture_output=True, text=True, timeout=180, env=env)


class MainWindowKeys(unittest.TestCase):
    def _go(self, code):
        p = run(code)
        if p.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(p.returncode, 0, (p.stdout + p.stderr)[-1500:])
        self.assertIn("OK", p.stdout)

    def test_f6_tabs_command_list_and_keys(self):
        self._go(CODE)

    def test_space_and_arrows_belong_to_the_control(self):
        self._go(KEYS)
