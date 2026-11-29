# Octave marks (8va / 8vb / 15ma / 15mb / none) set by hand, and boxing a clef or bracket (v22ze-326).
# Window checks run in a separate process (tests/test_gui.py replaces tkinter with a mock for the whole run) and are skipped
# when there is no display; the LilyPond text check needs no window.
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

COMMON = """
import sys
sys.path.insert(0, ROOT)
import gui

BAR = 1920
def piano(high=False):
    rh = gui.Track(name="Piano (RH)", channel=0, program=0)
    lh = gui.Track(name="Piano (LH)", channel=1, program=0)
    for b in range(5):
        hi = (96, 98) if (high and b in (1, 2)) else (76, 79)
        rh.notes.append(gui.MidiNote(b * BAR, hi[0], 80, 960, 0))
        rh.notes.append(gui.MidiNote(b * BAR + 960, hi[1], 80, 960, 0))
        lh.notes.append(gui.MidiNote(b * BAR, 33, 80, 960, 1))
        lh.notes.append(gui.MidiNote(b * BAR + 960, 35, 80, 960, 1))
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
    def is_playing(self): return False
    def is_recording(self): return False
class A: pass

def build(song):
    app = A()
    app.song = song; app.transport = T(); app._open_windows = []; app._score_view = None
    app._undo_stack = []; app._redo_stack = []; app._score_setup_dlg = None
    app._update_status = lambda: None; app._update_title = lambda: None
    app._refresh_track_list = lambda: None; app._draw_overview = lambda: None
    app._push_undo = types.MethodType(gui.MidisoftStudio._push_undo, app)
    app._undo = types.MethodType(gui.MidisoftStudio._undo, app)
    app._redo = types.MethodType(gui.MidisoftStudio._redo, app)
    app._hear_notes = lambda notes: None
    for w in root.winfo_children():   # one Score at a time, so it gets the whole window
        w.destroy()
    sv = gui.ScoreView(root, app)
    app._score_view = sv
    app._refresh_views = lambda: sv._draw()
    sv.pack(fill="both", expand=True)
    for _ in range(10): root.update()
    sv._draw(); root.update()
    return app, sv

def labels(sv):
    return sorted(sv.canvas.itemcget(i, "text") for i in sv.canvas.find_withtag("ottava") if sv.canvas.type(i) == "text")

root.geometry("1000x400+0+0")
song = piano()
app, sv = build(song)
rh, lh = song.tracks
if labels(sv):
    fail("an ordinary piece should show no 8va: %r" % labels(sv))
before_pitches = [n.pitch for n in rh.notes + lh.notes]

# --- 8va by hand on the right hand, bars 2-3
sel = [n for n in rh.notes if BAR <= n.tick < 3 * BAR]
sv._selection.clear(); sv._selection.update(sel)
sv._oct_var.set("8va")
if not sv._apply_octave():
    fail("apply did nothing")
if not rh.ottava_marks["upper"] or rh.ottava_marks["upper"][0][2] != 12:
    fail("8va not stored: %r" % rh.ottava_marks)
if "8va" not in labels(sv):
    fail("the 8va bracket is not drawn: %r" % labels(sv))
if [n.pitch for n in rh.notes + lh.notes] != before_pitches:
    fail("the sound (the notes' pitch) must never change")
# --- undo / redo
app._undo()
if rh.ottava_marks["upper"] or labels(sv):
    fail("Undo should take the 8va away")
app._redo()
if "8va" not in labels(sv):
    fail("Redo should bring the 8va back")

# --- 8vb by hand on the left hand
sel = [n for n in lh.notes if n.tick < 2 * BAR]
sv._selection.clear(); sv._selection.update(sel)
sv._oct_var.set("8vb")
sv._apply_octave()
if "8vb" not in labels(sv):
    fail("the 8vb bracket is not drawn: %r" % labels(sv))
if not lh.ottava_marks["lower"] and not rh.ottava_marks["lower"]:
    fail("8vb not stored")

# --- 15ma replaces the 8va in the middle of it (the old mark is cut back, not left underneath)
sel = [n for n in rh.notes if 2 * BAR <= n.tick < 3 * BAR]
sv._selection.clear(); sv._selection.update(sel)
sv._oct_var.set("15ma")
sv._apply_octave()
shifts = sorted(x[2] for x in rh.ottava_marks["upper"])
if shifts != [12, 24]:
    fail("15ma should cut the 8va back and sit in its place: %r" % rh.ottava_marks["upper"])
# --- None takes it away again
sv._selection.clear(); sv._selection.update([n for n in rh.notes if BAR <= n.tick < 3 * BAR])
sv._oct_var.set("none")
sv._apply_octave()
if "8va" in labels(sv) or "15ma" in labels(sv):
    fail("None should remove the marks: %r" % labels(sv))

# --- a click on a bracket selects the notes under it
song2 = piano(high=True)
app2, sv2 = build(song2)
if "8va" not in labels(sv2):
    fail("test set-up: very high notes should get the automatic 8va: %r" % labels(sv2))
hit_box, hit = sv2._ott_hits[0]
cx, cy = (hit_box[0] + hit_box[2]) / 2, (hit_box[1] + hit_box[3]) / 2
sv2._edit_on = True; sv2._active_tool = "select"
if not sv2._click_octave(cx, cy):
    fail("a click on the bracket was not taken")
got = sorted(n.tick for n in sv2._selection if not isinstance(n, tuple))
if got != [BAR, BAR + 960, 2 * BAR, 2 * BAR + 960]:
    fail("the notes under the bracket should be selected: %r" % got)
# --- None on those notes stops the program adding the automatic 8va there
sv2._oct_var.set("none")
sv2._apply_octave()
if "8va" in labels(sv2):
    fail("None should switch the automatic 8va off here: %r" % labels(sv2))
app2._undo()
if "8va" not in labels(sv2):
    fail("Undo should bring the automatic 8va back")

# --- a box dragged around a clef mark (no notes inside) picks it
song3 = piano()
app3, sv3 = build(song3)
box, key = next((b, k) for b, k in sv3._clef_hits if k[1] == "upper" and k[2] == 0)
sv3._edit_on = True; sv3._active_tool = "select"
px = int(box[2] + 6 - sv3.canvas.canvasx(0)); py = int(box[1] - 5 - sv3.canvas.canvasy(0))
rx = int((box[0] + box[2]) / 2 - sv3.canvas.canvasx(0)); ry = int((box[1] + box[3]) / 2 - sv3.canvas.canvasy(0))
sv3.canvas.event_generate("<Button-1>", x=px, y=py); root.update()
sv3.canvas.event_generate("<ButtonRelease-1>", x=rx, y=ry); root.update()
if sv3._clef_sel != key:
    fail("a box dragged around the clef did not pick it: %r" % (sv3._clef_sel,))
print("OK")
"""

LY = COMMON + """
import os, tempfile
d = tempfile.mkdtemp()
def ly(song):
    p = os.path.join(d, "a.ly")
    song.to_ly(p)
    with open(p, encoding="utf-8") as f:
        return f.read()
def voice(text, name):
    i = text.index(name + " = ")
    return text[i:text.index("\\n}", i)]
song = piano()
t = ly(song)
if "\\\\ottava" in t:
    print("an ordinary piece must have no 8va"); sys.exit(1)
song.tracks[0].ottava_marks["upper"].append([BAR, 3 * BAR, 12])
song.tracks[0].ottava_marks["lower"].append([0, 2 * BAR, -12])
t = ly(song)
up, lo = voice(t, "trkaR"), voice(t, "trkaL")
if "\\\\ottava #1" not in up or "\\\\ottava #-1" not in lo:
    print("marks not written:\\n" + up + "\\n" + lo); sys.exit(1)
# no mark -> the program's own 8va for very high bars, and None switches it off
song = piano(high=True)
if "\\\\ottava #1" not in voice(ly(song), "trkaR"):
    print("test set-up: the very high bars should get an automatic 8va"); sys.exit(1)
song.tracks[0].ottava_marks["upper"].append([0, 5 * BAR, 0])
if "\\\\ottava" in voice(ly(song), "trkaR"):
    print("None should switch the automatic 8va off in print too"); sys.exit(1)
print("OK")
"""


def run(script):
    return subprocess.run([sys.executable, "-I", "-c", "ROOT = %r\n%s" % (ROOT, script)],
                          capture_output=True, text=True, timeout=120)


class OctaveMarks(unittest.TestCase):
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
