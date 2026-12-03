# A click on a clef mark picks it from ANY tab, turns editing on if needed, and shows the Clef tab (v22ze-325a).
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SCRIPT = """
import sys
sys.path.insert(0, ROOT)
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
import gui

def fail(msg):
    print(msg); sys.exit(1)

BAR = 1920
rh = gui.Track(name="Piano (RH)", channel=0, program=0)
lh = gui.Track(name="Piano (LH)", channel=1, program=0)
for b in range(5):
    rh.notes += [gui.MidiNote(b * BAR, 76, 80, 960, 0), gui.MidiNote(b * BAR + 960, 79, 80, 960, 0)]
    lo = (67, 69) if b in (1, 2) else (45, 47)
    lh.notes += [gui.MidiNote(b * BAR, lo[0], 80, 960, 1), gui.MidiNote(b * BAR + 960, lo[1], 80, 960, 1)]
song = gui.Song()
song.tracks = [rh, lh]
root.geometry("1000x330+0+0")
class T:
    position_ticks = 0
    def is_playing(self): return False
    def is_recording(self): return False
class A: pass
app = A()
app.song = song; app.transport = T(); app._open_windows = []; app._score_view = None
app._undo_stack = []; app._redo_stack = []
sv = gui.ScoreView(root, app)
sv.pack(fill="both", expand=True)
app._score_view = sv
app._refresh_views = lambda: sv._draw()
for _ in range(10): root.update()
sv._draw(); root.update()
key = id(rh.clef_marks)
box = next(b for b, k in sv._clef_hits if k == (key, "lower", 1))
sx = (box[0] + box[2]) / 2 - sv.canvas.canvasx(0)
sy = (box[1] + box[3]) / 2 - sv.canvas.canvasy(0)

def click():
    sv.canvas.event_generate("<Button-1>", x=int(sx), y=int(sy)); root.update()
    sv.canvas.event_generate("<ButtonRelease-1>", x=int(sx), y=int(sy)); root.update()

# the Select tab is showing (the way most people start), editing on
sv._nb.select(sv._select_tab); root.update()
sv._draw(); root.update()
if sv._active_tool != "select":
    fail("test set-up: the Select tab should be showing")
click()
if sv._clef_sel != (key, "lower", 1) or sv._active_tool != "clef":
    fail("a click on a clef mark from the Select tab did not pick it")
# the same with editing OFF
sv._clef_sel = None
sv._nb.select(sv._select_tab); root.update()
sv._edit_on = False; sv._active_tool = "select"
click()
if sv._clef_sel != (key, "lower", 1):
    fail("a click on a clef mark with editing off did not pick it: %r" % (sv._clef_sel,))
if not sv._edit_on or sv._active_tool != "clef":
    fail("picking a clef should turn editing on and show the Clef tab (tool=%r)" % sv._active_tool)
# from another tab
sv._clef_sel = None
sv._nb.select(0); root.update()
sv._draw(); root.update()
click()
if sv._clef_sel != (key, "lower", 1) or sv._active_tool != "clef":
    fail("a click from the Note/Rest tab did not pick the clef")
# the note-adding mode keeps its own clicks
sv._clef_sel = None
sv._nb.select(0); root.update()
sv._add_var.set(True)
click()
if sv._clef_sel is not None:
    fail("while adding notes by clicking, a click must not pick a clef")
print("OK")
"""


class ClefClick(unittest.TestCase):
    @unittest.skipIf(sys.platform.startswith("linux") and not os.environ.get("DISPLAY"), "no display")
    @unittest.skipIf(sys.platform == "darwin", "hung for 120 s on the macOS build machine (v22ze-339a); look at it on a real Mac")
    def test_click_from_any_tab(self):
        r = subprocess.run([sys.executable, "-I", "-c", "ROOT = %r\n%s" % (ROOT, SCRIPT)],
                           capture_output=True, text=True, timeout=120)
        if r.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
