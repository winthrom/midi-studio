# Tempo marks in the Score and in LilyPond (v22ze-360).  Every check runs in a separate process (tests/test_gui.py replaces
# tkinter with a mock for the whole run); the window check is skipped when there is no display.
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

COMMON = """
import sys
sys.path.insert(0, ROOT)
import gui

BAR = 1920
def piece(tmap):
    rh = gui.Track(name="Piano (RH)", channel=0, program=0)
    lh = gui.Track(name="Piano (LH)", channel=1, program=0)
    for b in range(20):
        rh.notes.append(gui.MidiNote(b * BAR, 76, 80, 960, 0))
        lh.notes.append(gui.MidiNote(b * BAR, 40, 80, 960, 1))
    song = gui.Song()
    song.tracks = [rh, lh]
    song.tempo = 500000
    song.tempo_map = list(tmap)
    song._tempo_map_for = song.tempo
    return song

def bpm(us): return round(60000000 / us)
"""

LOGIC = COMMON + """
def fail(m): print(m); sys.exit(1)

# no tempo change: no marks
s = piece([])
if gui._tempo_marks(s, s.get_measure_map()) != {}:
    fail("a steady piece must get no marks")

# one big slowdown in bar 5 (index 4), a return to the first speed in bar 12 (index 11)
s = piece([(0, 500000), (4 * BAR, 900000), (11 * BAR, 500000)])
got = gui._tempo_marks(s, s.get_measure_map())
if got != {4: bpm(900000), 11: 120}:
    fail("one slowdown and a return: %r" % (got,))

# a change in the middle of a bar belongs to that bar
s = piece([(0, 500000), (4 * BAR + 700, 900000)])
if list(gui._tempo_marks(s, s.get_measure_map())) != [4]:
    fail("a change inside a bar goes over that bar")

# a change of less than 8 percent is playing, not a mark
s = piece([(0, 500000), (4 * BAR, 520000)])
if gui._tempo_marks(s, s.get_measure_map()) != {}:
    fail("a 4 percent change must not be marked")

# a ritardando written as many small steps: only the speed it arrives at is marked
steps = [(0, 500000)] + [(6 * BAR + k * 480, 500000 + 60000 * k) for k in range(1, 9)]
s = piece(steps)
got = gui._tempo_marks(s, s.get_measure_map())
if len(got) > 2 or max(got.values()) != 120 and min(got.values()) > 70:
    fail("a stepped ritardando: %r" % (got,))
if len(got) == 0:
    fail("a stepped ritardando still arrives at a new speed, which needs a mark")

# the user changed the tempo by hand: the file's changes are not used
s = piece([(0, 500000), (4 * BAR, 900000)])
s.tempo = 400000
if gui._tempo_marks(s, s.get_measure_map()) != {}:
    fail("after a hand-made tempo change the file's tempo changes are ignored")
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
s = piece([(0, 500000), (4 * BAR, 900000), (11 * BAR, 500000)])
t = ly(s)
if t.count("\\\\tempo 4 = 67") != 1 or "\\\\tempo 4 = 120" not in t:
    print(t[-1500:]); sys.exit(1)
if t.count("\\\\tempo 4 = 67") != 1:
    sys.exit(1)
if ly(piece([])).count("\\\\tempo") != 1:
    print("a steady piece must have exactly one tempo"); sys.exit(1)
print("OK")
"""

WINDOW = COMMON + """
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
import types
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
    app._hear_notes = lambda notes: None
    sv = gui.ScoreView(root, app)
    app._score_view = sv
    sv.pack(fill="both", expand=True)
    for _ in range(10): root.update()
    sv._draw(); root.update()
    return sv
root.geometry("1000x400+0+0")
sv = build(piece([(0, 500000), (4 * BAR, 900000), (11 * BAR, 500000)]))
texts = sorted(sv.canvas.itemcget(i, "text") for i in sv.canvas.find_withtag("tempo_mark"))
if not texts or not all(x.startswith("\\u2669 = ") for x in texts):
    print("marks: %r" % (texts,)); sys.exit(1)
sv2 = build(piece([]))
if sv2.canvas.find_withtag("tempo_mark"):
    print("a steady piece shows no mid-piece marks"); sys.exit(1)
print("OK")
"""


def run(script):
    return subprocess.run([sys.executable, "-c", "ROOT = %r\n%s" % (ROOT, script)],
                          capture_output=True, text=True, timeout=120)


class TempoMarks(unittest.TestCase):
    def test_which_bars_get_a_mark(self):
        r = run(LOGIC)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_lilypond_gets_the_tempo_where_it_changes(self):
        r = run(LY)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipIf(sys.platform.startswith("linux") and not os.environ.get("DISPLAY"), "no display")
    def test_the_score_shows_the_marks(self):
        r = run(WINDOW)
        if r.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
