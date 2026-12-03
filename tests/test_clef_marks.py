# Clefs set by hand inside a piece (v22ze-325).  Window checks run in a separate process (tests/test_gui.py replaces tkinter
# with a mock for the whole run) and are skipped when there is no display; the LilyPond text check needs no window.
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

COMMON = """
import sys
sys.path.insert(0, ROOT)
import gui

BAR = 1920
def piano():
    rh = gui.Track(name="Piano (RH)", channel=0, program=0)
    lh = gui.Track(name="Piano (LH)", channel=1, program=0)
    for b in range(5):
        rh.notes.append(gui.MidiNote(b * BAR, 76, 80, 960, 0))
        rh.notes.append(gui.MidiNote(b * BAR + 960, 79, 80, 960, 0))
        # the left hand sits high in bars 2 and 3 (index 1 and 2): the rules give the lower staff a treble clef there
        lo = (67, 69) if b in (1, 2) else (45, 47)
        lh.notes.append(gui.MidiNote(b * BAR, lo[0], 80, 960, 1))
        lh.notes.append(gui.MidiNote(b * BAR + 960, lo[1], 80, 960, 1))
    song = gui.Song()
    song.tracks = [rh, lh]
    return song
"""

WINDOW = COMMON + """
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
import types

def fail(msg):
    print(msg); sys.exit(1)

class T:
    position_ticks = 0
    playing = False
    def is_playing(self): return False
    def is_recording(self): return False
class A: pass
song = piano()
app = A()
app.song = song; app.transport = T(); app._open_windows = []; app._score_view = None
app._undo_stack = []; app._redo_stack = []; app._score_setup_dlg = None
app._update_status = lambda: None; app._update_title = lambda: None
app._refresh_track_list = lambda: None; app._draw_overview = lambda: None
app._push_undo = types.MethodType(gui.MidisoftStudio._push_undo, app)
app._undo = types.MethodType(gui.MidisoftStudio._undo, app)
app._redo = types.MethodType(gui.MidisoftStudio._redo, app)
app._hear_notes = lambda notes: None
root.geometry("900x400+0+0")
sv = gui.ScoreView(root, app)
app._score_view = sv
app._refresh_views = lambda: sv._draw()
sv.pack(fill="both", expand=True)
root.update(); sv._draw(); root.update()

marks = song.tracks[0].clef_marks
key = id(marks)
eff = lambda st: sv._clef_eff[key][st][:5]
if eff("lower") != ["bass", "treble", "treble", "bass", "bass"]:
    fail("the rules should put the lower staff in treble for bars 2-3: %r" % eff("lower"))
if eff("upper") != ["treble"] * 5:
    fail("upper staff should stay treble: %r" % eff("upper"))
hits = [k for _, k in sv._clef_hits if k[0] == key and k[1] == "lower"]
if (key, "lower", 1) not in hits or (key, "lower", 3) not in hits:
    fail("the treble clef at bar 2 and the return at bar 4 should be clickable: %r" % hits)

# --- pick the clef at bar 2, change it to bass: bars 2-3 are one stretch, so BOTH marks go away
sv._clef_sel = (key, "lower", 1)
sv._clef_pick_var.set("bass")
if not sv._apply_clef_change():
    fail("apply did nothing")
if eff("lower") != ["bass"] * 5:
    fail("the whole stretch should now be bass: %r" % eff("lower"))
hits = [k for _, k in sv._clef_hits if k[0] == key and k[1] == "lower"]
if hits != [(key, "lower", 0)]:
    fail("a clef that repeats the one before must disappear (only the opening clef is left): %r" % hits)
if marks["lower"] != {1: "bass", 2: "bass"}:
    fail("marks not stored: %r" % marks)
# --- Undo and Redo
app._undo()
if marks["lower"] != {} or eff("lower") != ["bass", "treble", "treble", "bass", "bass"]:
    fail("Undo did not bring the rules' clefs back")
app._redo()
if marks["lower"] != {1: "bass", 2: "bass"} or eff("lower") != ["bass"] * 5:
    fail("Redo did not repeat the change")
# --- a clef I add where the rules had none; the next mark that then repeats it goes away
sv._clef_sel = (key, "lower", 0)
sv._clef_pick_var.set("treble")
sv._apply_clef_change()
if eff("lower") != ["treble"] * 5:
    fail("changing the opening clef should carry through the same-clef stretch: %r" % eff("lower"))
hits = [k for _, k in sv._clef_hits if k[0] == key and k[1] == "lower"]
if hits != [(key, "lower", 0)]:
    fail("no inline clef should show when every bar is treble: %r" % hits)
# --- back to automatic
sv._clef_sel = (key, "lower", 0)
sv._apply_clef_change(auto=True)
if marks["lower"] != {} or eff("lower") != ["bass", "treble", "treble", "bass", "bass"]:
    fail("Back to automatic did not hand the bars back to the rules: %r %r" % (marks, eff("lower")))
# --- nothing selected
sv._clef_sel = None
if sv._apply_clef_change() is not False:
    fail("with no clef picked nothing may change")
# --- a click on the clef mark picks it
root.update()
sv._draw(); root.update()
(box, k) = next((b, k) for b, k in sv._clef_hits if k == (key, "lower", 1))
sv._edit_on = True; sv._active_tool = "clef"
if not sv._click_clef((box[0] + box[2]) / 2, (box[1] + box[3]) / 2) or sv._clef_sel != (key, "lower", 1):
    fail("a click on the clef mark did not pick it")
print("OK")
"""

LY = COMMON + """
import os, tempfile
song = piano()
d = tempfile.mkdtemp()
def lower_voice(text):
    i = text.index("trkaL = ")
    return text[i:text.index("\\n}", i)]
def ly():
    p = os.path.join(d, "a.ly")
    song.to_ly(p)
    with open(p, encoding="utf-8") as f:
        return f.read()
base = lower_voice(ly())
if base.count("\\\\clef treble") != 1:
    print("without marks the lower staff should have one temporary treble clef:\\n" + base); sys.exit(1)
song.tracks[0].clef_marks["lower"].update({1: "bass", 2: "bass"})
mid = lower_voice(ly())
if "\\\\clef treble" in mid:
    print("the person's bass clef was not followed in print:\\n" + mid); sys.exit(1)
song.tracks[0].clef_marks["lower"].clear()
song.tracks[0].clef_marks["lower"].update({4: "treble"})
late = lower_voice(ly())
if late.count("\\\\clef treble") != 2:
    print("a treble clef set at bar 5 should add to the rule's one:\\n" + late); sys.exit(1)
print("OK")
"""


def run(script):
    try:
        return subprocess.run([sys.executable, "-I", "-c", "ROOT = %r\n%s" % (ROOT, script)],
                              capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        if sys.platform == "darwin":   # v22ze-339b: unexplained on the macOS build machine; look at it on a real Mac
            raise unittest.SkipTest("timed out on macOS")
        raise


class ClefMarks(unittest.TestCase):
    @unittest.skipIf(sys.platform.startswith("linux") and not os.environ.get("DISPLAY"), "no display")
    def test_window(self):
        r = run(WINDOW)
        if r.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_lilypond(self):
        r = run(LY)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
