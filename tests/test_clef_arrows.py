# Clef per track and arrow-key pitch editing (v22ze-324).
# The window checks run in a separate Python process (tests/test_gui.py replaces tkinter with a mock for the whole run) and
# are skipped when there is no display.  The LilyPond text checks need no window.
import os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SCRIPT = """
import sys
sys.path.insert(0, ROOT)
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
import gui, time

def fail(msg):
    print(msg); sys.exit(1)

def mk(name, pitches, program=40, ch=0):
    t = gui.Track(name=name, channel=ch, program=program)
    for i, p in enumerate(pitches):
        t.notes.append(gui.MidiNote(i * 480, p, 80, 480, ch))
    return t

class T:
    position_ticks = 0
    playing = False
    def is_playing(self): return self.playing
    def is_recording(self): return False

class A:
    pass
import types
song = gui.Song()
song.tracks = [mk("Cello", [45, 47, 48, 50])]
app = A()
app.song = song; app.transport = T(); app._open_windows = []; app._score_view = None
app._undo_stack = []; app._redo_stack = []; app._score_setup_dlg = None
app._update_status = lambda: None; app._update_title = lambda: None
app._refresh_track_list = lambda: None; app._draw_overview = lambda: None
app._push_undo = types.MethodType(gui.MidisoftStudio._push_undo, app)
app._undo = types.MethodType(gui.MidisoftStudio._undo, app)
app._redo = types.MethodType(gui.MidisoftStudio._redo, app)
heard = []
app._hear_notes = lambda notes: heard.append([n.pitch for n in notes])
root.geometry("300x200+0+0")
sv = gui.ScoreView(root, app)
app._score_view = sv
app._refresh_views = types.MethodType(gui.MidisoftStudio._refresh_views, app)
sv.pack(fill="both", expand=True)
root.update()
sv._draw()

tr = song.tracks[0]
# --- the clef rule
if gui._track_clef(tr) != "bass":
    fail("auto: a low part should get the bass clef")
tr.clef_mode = "treble"
if gui._track_clef(tr) != "treble":
    fail("a chosen treble clef was ignored")
tr.clef_mode = "bass"
if gui._track_clef(song.tracks[0]) != "bass":
    fail("a chosen bass clef was ignored")
hi = mk("Flute", [84, 86], program=73)
if gui._track_clef(hi) != "treble":
    fail("auto: a high part should get the treble clef")
hi.clef_mode = "bass"
if gui._track_clef(hi) != "bass":
    fail("a high part forced to bass was not bass")
if not gui._track_is_grand(mk("Piano", [60], program=0)) or gui._track_is_grand(mk("Cello", [45])):
    fail("grand-staff test wrong")

# --- the Score draws in the chosen clef: same notes, different heights
tr.clef_mode = "bass"
sv._draw()
if getattr(sv, "_single_bass", None) is not True:
    fail("the Score did not switch to the bass clef")
tr.clef_mode = "treble"
sv._draw()
if getattr(sv, "_single_bass", None) is not False:
    fail("the Score did not switch back to treble")
tr.clef_mode = "auto"
sv._draw()
if sv._single_bass is not True:
    fail("auto should draw this low part in bass")

# --- arrow keys
before = [n.pitch for n in tr.notes]
sv._selection.clear()
if sv._shift_pitch(1) is not False:
    fail("with nothing selected nothing may move")
sv._selection.update([tr.notes[0], tr.notes[1]])
heard.clear()
sv.canvas.focus_force(); root.update()
sv.canvas.event_generate("<Up>"); root.update()   # the key binding itself
if [n.pitch for n in tr.notes] != [before[0] + 1, before[1] + 1, before[2], before[3]]:
    fail("Up did not raise exactly the selected notes by one half step: %r" % [n.pitch for n in tr.notes])
if not heard:
    fail("the changed notes were not sounded")
sv._shift_pitch(-12)
if [n.pitch for n in tr.notes][:2] != [before[0] - 11, before[1] - 11]:
    fail("Ctrl+Down did not go down an octave")
app._undo()
if [n.pitch for n in tr.notes][:2] != [before[0] + 1, before[1] + 1]:
    fail("Undo did not take back the octave step")
app._undo()
if [n.pitch for n in tr.notes] != before:
    fail("Undo did not take back the half step")
app._redo()
if tr.notes[0].pitch != before[0] + 1:
    fail("Redo did not repeat the half step")
# limits
tr.notes[0].pitch = 127
sv._selection.clear(); sv._selection.update([tr.notes[0], tr.notes[1]])
p1 = tr.notes[1].pitch
if sv._shift_pitch(1) is not False or tr.notes[0].pitch != 127 or tr.notes[1].pitch != p1:
    fail("a step past 127 must change nothing")
tr.notes[0].pitch = 0
if sv._shift_pitch(-1) is not False or tr.notes[0].pitch != 0:
    fail("a step below 0 must change nothing")
print("OK")
"""

LY_SCRIPT = """
import sys
sys.path.insert(0, ROOT)
import gui
song = gui.Song()
def mk(name, pitches, program):
    t = gui.Track(name=name, channel=0, program=program)
    for i, p in enumerate(pitches):
        t.notes.append(gui.MidiNote(i * 480, p, 80, 480, 0))
    return t
song.tracks = [mk("Cello", [45, 47, 48, 50], 42), mk("Flute", [84, 86, 88, 89], 73)]
import os, tempfile
d = tempfile.mkdtemp()
def ly(modes):
    song.tracks[0].clef_mode, song.tracks[1].clef_mode = modes
    p = os.path.join(d, "a.ly")
    song.to_ly(p)
    with open(p, encoding="utf-8") as f:
        t = f.read()
    return t
a = ly(("auto", "auto"))
if "\\\\clef bass" not in a or "\\\\clef treble" not in a:
    print("auto: expected a bass staff and a treble staff"); sys.exit(1)
b = ly(("treble", "bass"))
# the first voice (cello) must be treble now, the second (flute) bass
i_clef = [l.strip() for l in b.splitlines() if l.strip().startswith("\\\\clef")]
if i_clef[:2] != ["\\\\clef treble", "\\\\clef bass"]:
    print("forced clefs not written in order: %r" % i_clef[:4]); sys.exit(1)
print("OK")
"""


def run(script, skip_ok=True):
    env = dict(os.environ)
    r = subprocess.run([sys.executable, "-I", "-c", "ROOT = %r\n%s" % (ROOT, script)],
                       capture_output=True, text=True, timeout=120, env=env)
    return r


class ClefAndArrows(unittest.TestCase):
    @unittest.skipIf(sys.platform.startswith("linux") and not os.environ.get("DISPLAY"), "no display")
    def test_window(self):
        r = run(SCRIPT)
        if r.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_lilypond_text(self):
        r = run(LY_SCRIPT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
