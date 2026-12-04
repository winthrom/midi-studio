"""v22ze-335: no tie is drawn between two separate notes of the same pitch across a barline.
A note that simply ends at the barline, with the same pitch starting in the next bar (a repeated note), was drawn tied,
because the tie drawing only looked at where the notes start and stop.  Now a tie is drawn only where the note is really
one note split by the barline: the Score's own split of a note that runs over the barline, or notes the file or a fix
marked as tied.  The printed score (LilyPond) already worked this way.
Run from the repo root (after 334):  python3 patch_v22ze335_false_ties.py
"""
import sys, os

TEST = r'''# False ties on the screen (v22ze-335).  Window checks run in a separate process (tests/test_gui.py replaces tkinter
# with a mock for the whole run) and are skipped when there is no display.
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CODE = """
import sys
sys.path.insert(0, ROOT)
import gui
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)

class T:
    position_ticks = 0
    playing = False
    def is_playing(self): return False
    def is_recording(self): return False
class A: pass

def ties(notes):
    tr = gui.Track(name="Flute", channel=0, program=73)
    for t, p, d, art in notes:
        n = gui.MidiNote(t, p, 80, d, 0)
        if art:
            n.articulation = art
        tr.notes.append(n)
    song = gui.Song()
    song.tracks = [tr]
    app = A()
    app.song = song; app.transport = T(); app._open_windows = []; app._score_view = None
    app._undo_stack = []; app._redo_stack = []; app._score_setup_dlg = None
    app._update_status = lambda: None; app._update_title = lambda: None
    app._refresh_track_list = lambda: None; app._draw_overview = lambda: None
    app._hear_notes = lambda notes: None
    root.geometry("900x400+0+0")
    sv = gui.ScoreView(root, app)
    app._score_view = sv
    app._refresh_views = lambda: sv._draw()
    sv.pack(fill="both", expand=True)
    root.update(); sv._draw(); root.update()
    c = sv.canvas
    n = [i for i in c.find_all() if c.type(i) == "line" and c.itemcget(i, "fill") == "#222"
         and abs(float(c.itemcget(i, "width")) - 1.8) < 1e-6]
    sv.destroy()
    return len(n)

B = 1920
got = {
    "repeat": ties([(B - 480, 72, 480, ""), (B, 72, 480, ""), (2 * B, 60, 480, "")]),
    "repeat after a gap": ties([(B - 480, 72, 480, ""), (B + 960, 72, 480, ""), (2 * B, 60, 480, "")]),
    "note over the barline": ties([(B - 480, 72, 960, ""), (2 * B, 60, 480, "")]),
    "marked tie": ties([(B - 480, 72, 480, "tie_predecessor"), (B, 72, 480, "tie_continuation"), (2 * B, 60, 480, "")]),
}
want = {"repeat": 0, "repeat after a gap": 0, "note over the barline": 1, "marked tie": 1}
if got != want:
    print("got %r, wanted %r" % (got, want))
    sys.exit(1)
"""


class FalseTies(unittest.TestCase):
    def test_ties_only_where_one_note_is_split_by_the_barline(self):
        r = subprocess.run([sys.executable, "-I", "-c", ("ROOT = %r\n" % ROOT) + CODE], capture_output=True, text=True,
                           timeout=120)
        if r.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-800:])


if __name__ == "__main__":
    unittest.main()
'''


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


def refuse(msg):
    print("REFUSED: " + msg + "  Nothing changed."); sys.exit(1)


PENDING = {}


def get(path):
    if path not in PENDING:
        PENDING[path] = rd(path)
    return PENDING[path]


def edit(path, pairs):
    crlf, t = get(path)
    for old, new, marker in pairs:
        if marker in t:
            continue
        if t.count(old) != 1:
            refuse("anchor not found exactly once in %s: %r" % (path, old[:70]))
        t = t.replace(old, new)
    PENDING[path] = (crlf, t)


def main():
    files = ("gui.py", "sys_platform.py", "docs/MAINTAINING.md")
    for f in files:
        if not os.path.exists(f):
            refuse("run this from the repo root (missing %s)" % f)
    if "def _add_musicxml_lyrics(" not in rd("gui.py")[1]:
        refuse("build 334 must be applied first.")
    before = {f: rd(f)[1] for f in files}
    edit("sys_platform.py", [('APP_VERSION = "22ze-334"', 'APP_VERSION = "22ze-335"', 'APP_VERSION = "22ze-335"')])
    edit("gui.py", [
        ('                piece.duration = max_dur\n'
         '                piece._orig = getattr(cur, "_orig", cur)   # v22ze-202\n',
         '                piece.duration = max_dur\n'
         '                piece._orig = getattr(cur, "_orig", cur)   # v22ze-202\n'
         '                piece._tie_next = True   # v22ze-335: one note split by the barline, so the tie is real\n',
         "piece._tie_next = True"),
        ('                nxt.duration = cur.duration - max_dur\n'
         '                nxt._orig = getattr(cur, "_orig", cur)   # v22ze-202\n',
         '                nxt.duration = cur.duration - max_dur\n'
         '                nxt._orig = getattr(cur, "_orig", cur)   # v22ze-202\n'
         '                nxt._tie_in = True   # v22ze-335\n',
         "nxt._tie_in = True"),
        ('            if cont_note is None:\n'
         '                continue\n'
         '\n'
         '            pos, _ = note_staff_pos(note, _song_uses_flats(self.app.song))\n',
         '            if cont_note is None:\n'
         '                continue\n'
         '            # v22ze-335: a note that ends AT the barline and a same-pitch note after it are two notes unless\n'
         '            # the first was split from the second (the Score\'s own split of a note running over the barline)\n'
         '            # or the file / a fix marked them tied.  Repeated notes get no tie.\n'
         '            if end_tick <= next_ms and not (\n'
         '                    getattr(note, "_tie_next", False) or getattr(cont_note, "_tie_in", False)\n'
         '                    or getattr(note, "articulation", "") == "tie_predecessor"\n'
         '                    or getattr(cont_note, "articulation", "") == "tie_continuation"):\n'
         '                continue\n'
         '\n'
         '            pos, _ = note_staff_pos(note, _song_uses_flats(self.app.song))\n',
         "v22ze-335: a note that ends AT the barline"),
    ])
    edit("docs/MAINTAINING.md", [
        ("The singing line (v22ze-330):",
         "Screen ties (v22ze-335): `ScoreView._draw_ties` is geometric, so a note ending exactly at the barline with the same\n"
         "pitch starting the next bar used to be tied.  The render-only split of a note running over the barline now marks its\n"
         "pieces (`_tie_next`, `_tie_in`); a tie is drawn only for those or for notes marked tie_predecessor/tie_continuation.\n"
         "The singing line (v22ze-330):",
         "Screen ties (v22ze-335):"),
    ])
    changed = {f: v for f, v in PENDING.items() if v[1] != before[f]}
    for f, (cr, t) in changed.items():
        wr(f, t, cr)
    test = os.path.join("tests", "test_false_ties.py")
    if not os.path.exists(test) or rd(test)[1] != TEST:
        wr(test, TEST, False)
        changed[test] = None
    import py_compile
    for f in ("gui.py", "sys_platform.py", test):
        py_compile.compile(f, doraise=True)
    print("Done." if changed else "Already applied. Nothing changed.")


main()
