# Hiding one tempo mark that comes from the file (v22ze-368). Every check runs in its own process.
import os, subprocess, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_tempo_marks_own_367 import COMMON, ROOT, run

LOGIC = COMMON + """
s = piece([(0, 500000), (4 * BAR, 900000), (9 * BAR, 500000)])
mm = s.get_measure_map()
if sorted(gui._tempo_marks_all(s, mm)) != [4, 9]: fail("both marks from the file: %r" % (gui._tempo_marks_all(s, mm),))
s.tempo_hidden = [mm[9][1]]
if sorted(gui._tempo_marks_all(s, mm)) != [4]: fail("a hidden mark must not be drawn")
if gui._tm_decode(gui.TEMPO_HIDE_PREFIX + " ") is None: fail("hide marker is read")
d = tempfile.mkdtemp()
p = os.path.join(d, "a.mid")
s.to_mid(p)
m = mido.MidiFile(p)
a, found = 0, []
for x in m.tracks[0]:
    a += x.time
    if x.type == "marker": found.append((a, x.text))
if not any(t == mm[9][1] and x.startswith(gui.TEMPO_HIDE_PREFIX) for t, x in found): fail("hide marker saved: %r" % (found,))
back = gui.Song.from_mid(p)
if back.tempo_hidden != [mm[9][1]]: fail("read back: %r" % (back.tempo_hidden,))
if back.tempo_marks != [] or getattr(back, "lyrics", None) is not None: fail("a hide marker is not a mark or a lyric")
if sorted(gui._tempo_marks_all(back, back.get_measure_map())) != [4]: fail("still hidden after reload")
snap = gui._tm_snapshot(s)
s.tempo_hidden = []
gui._tm_restore(s, snap)
if s.tempo_hidden != [mm[9][1]]: fail("undo keeps hidden")
print("OK")
"""

WINDOW = COMMON + """
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
import types
class F:
    pass
f = F()
f.root = root
f.song = piece([(0, 500000), (4 * BAR, 900000), (9 * BAR, 500000)])
f._undo_stack, f._redo_stack = [], []
f._update_status = lambda: None
f._update_title = lambda: None
f._score_view = None
f._dialog_help_button = lambda dlg, frm, anchor: None
f._push_undo = types.MethodType(gui.MidisoftStudio._push_undo, f)
dlg = gui.MidisoftStudio._tempo_marks_dialog(f)
root.update()
api = dlg.test_api
kinds = lambda: [(r[0], r[1]) for r in api["rows"]()]
if kinds() != [("auto", 4), ("auto", 9)]: fail("rows %r" % (kinds(),))
if api["hide"](3) == "": fail("no mark in bar 3")
if api["hide"](10) != "": fail("hide")
if kinds() != [("auto", 4), ("hidden", 9)]: fail("hidden row %r" % (kinds(),))
if f.song.tempo_hidden != [f.song.get_measure_map()[9][1]]: fail("stored")
if api["show"](10) != "": fail("show")
if api["show"](10) == "": fail("showing twice must say so")
if kinds() != [("auto", 4), ("auto", 9)]: fail("shown again %r" % (kinds(),))
api["hide"](10)
if len(f._undo_stack) != 3: fail("one undo step each: %d" % len(f._undo_stack))
dlg.destroy()
print("OK")
"""


class HideFileMark(unittest.TestCase):
    def test_hidden_marks_are_saved_and_read_back(self):
        r = run(LOGIC)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipIf(sys.platform.startswith("linux") and not os.environ.get("DISPLAY"), "no display")
    def test_the_dialog_hides_and_shows(self):
        r = run(WINDOW)
        if r.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
