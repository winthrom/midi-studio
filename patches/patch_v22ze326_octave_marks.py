"""v22ze-326: octave marks (8va, 8vb, 15ma, 15mb, none) set by hand, and a box dragged around a clef mark or an 8va bracket picks it.
  Score > Octave tab: select notes (or click a bracket), choose a mark, press Apply.  The mark covers every note of that staff
  from the first to the last selected note; the sound never changes.  Print, PDF, LilyPond and MusicXML follow it (whole bars).
  None removes a bracket and stops the program adding one there.  One Undo step; kept only while the program is open.
Run from the repo root (after 325a):  python3 patch_v22ze326_octave_marks.py
"""
import sys, os

TEST = r'''# Octave marks (8va / 8vb / 15ma / 15mb / none) set by hand, and boxing a clef or bracket (v22ze-326).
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
'''


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


def refuse(msg):
    print("REFUSED: " + msg + "  Nothing changed."); sys.exit(1)


def edit(path, pairs):
    crlf, t = rd(path)
    t0 = t
    for old, new, marker in pairs:
        if marker in t:
            continue
        if t.count(old) != 1:
            refuse("anchor not found exactly once in %s: %r" % (path, old[:70]))
        t = t.replace(old, new)
    if t != t0:
        wr(path, t, crlf)
        return True
    return False


def main():
    ch = edit("sys_platform.py", [
        ('APP_VERSION = "22ze-325a"', 'APP_VERSION = "22ze-326"', 'APP_VERSION = "22ze-326"'),
    ])
    ch |= edit("gui.py", [
        # ---- Track: octave marks the person set (memory only)
        ('        self.clef_marks = {"upper": {}, "lower": {}}\n',
         '        self.clef_marks = {"upper": {}, "lower": {}}\n'
         '        # v22ze-326: octave marks the person set: {"upper": [[tick_from, tick_to, shift]], "lower": [...]}.\n'
         '        # shift 12 = 8va, 24 = 15ma (written lower), -12 = 8vb, -24 = 15mb (written higher), 0 = none (no automatic 8va here).\n'
         '        self.ottava_marks = {"upper": [], "lower": []}\n',
         'self.ottava_marks = {"upper": [], "lower": []}'),
        ('        qtr.clef_marks = getattr(tr, "clef_marks", None)   # v22ze-325\n        for n in tr.notes:\n',
         '        qtr.clef_marks = getattr(tr, "clef_marks", None)   # v22ze-325\n        qtr.ottava_marks = getattr(tr, "ottava_marks", None)   # v22ze-326\n        for n in tr.notes:\n',
         'qtr.ottava_marks = getattr(tr, "ottava_marks", None)   # v22ze-326\n        for n in tr.notes:'),
        ('        qtr.clef_marks = getattr(tr, "clef_marks", None)   # v22ze-325\n\n        for n in tr.notes:\n',
         '        qtr.clef_marks = getattr(tr, "clef_marks", None)   # v22ze-325\n        qtr.ottava_marks = getattr(tr, "ottava_marks", None)   # v22ze-326\n\n        for n in tr.notes:\n',
         'qtr.ottava_marks = getattr(tr, "ottava_marks", None)   # v22ze-326\n\n        for n in tr.notes:'),
        # ---- per-draw lists
        ('        self._clef_hits, self._clef_eff = [], {}',
         '        self._ott_hits, self._note_info = [], {}   # v22ze-326: clickable 8va brackets; each note\'s track and staff\n'
         '        self._clef_hits, self._clef_eff = [], {}',
         "self._ott_hits, self._note_info = [], {}"),
        # ---- which track a drawn note belongs to
        ('        _mk = getattr(tr, "clef_marks", None) or {}\n        if bt is not None or not getattr(self, "_single_bass", False):\n',
         '        _mk = getattr(tr, "clef_marks", None) or {}\n'
         '        self._cur_owner = id(tr.clef_marks) if getattr(tr, "clef_marks", None) is not None else None   # v22ze-326\n'
         '        if bt is not None or not getattr(self, "_single_bass", False):\n',
         "self._cur_owner = id(tr.clef_marks)"),
        ('            self._note_hit_items[_nh_id] = getattr(n, "_orig", n)\n',
         '            self._note_hit_items[_nh_id] = getattr(n, "_orig", n)\n'
         '            _o326 = getattr(n, "_orig", n)   # v22ze-326: which track and staff this note is drawn on\n'
         '            self._note_info[id(_o326)] = (_o326, getattr(self, "_cur_owner", None),\n'
         '                                          "lower" if (bt is not None and top_y == bt) else "upper")\n',
         "self._note_info[id(_o326)] = ("),
        # ---- manual 8va in the drawing
        ('    def _apply_ottava(self, entries, mmap, bass_treble_measures, treble_bass_measures, use_flats, tt, bt):\n',
         '    def _apply_ottava(self, entries, mmap, bass_treble_measures, treble_bass_measures, use_flats, tt, bt, marks=None):\n',
         "use_flats, tt, bt, marks=None):"),
        ('            def eligible(t0):\n                m = meas(t0)\n',
         '            _rng = list((marks or {}).get("upper" if hand else "lower") or [])   # v22ze-326: the person\'s octave marks\n\n'
         '            def eligible(t0):\n                m = meas(t0)\n'
         '                if any(a <= t0 < b for a, b, _s in _rng):   # v22ze-326: the person decided this stretch\n'
         '                    return False\n',
         "the person decided this stretch"),
        ('                result.append((run[0][0], t_end, shift, y_br))\n        return result\n',
         '                result.append((run[0][0], t_end, shift, y_br, "upper" if hand else "lower"))\n'
         '            # v22ze-326: octave marks the person set on this staff (shift 0 = "no 8va here": the rules skip it above)\n'
         '            _top = tt if hand else bt\n'
         '            for a, b, sh in _rng:\n'
         '                inside = [cc for cc in chords if a <= cc[0] < b]\n'
         '                if sh == 0 or not inside or _top is None:\n'
         '                    continue\n'
         '                for cc in inside:\n'
         '                    for n in cc[1]:\n'
         '                        n.pitch = max(0, min(127, n.pitch - sh))\n'
         '                _m0 = meas(inside[0][0])\n'
         '                if hand:\n'
         '                    _bass = treble_bass_measures is not None and _m0 in treble_bass_measures\n'
         '                else:\n'
         '                    _bass = _m0 not in bass_treble_measures\n'
         '                _fn = self._sp_to_y_bass if _bass else self._sp_to_y_treble\n'
         '                _pos = [note_staff_pos(n, use_flats)[0] for cc in inside for n in cc[1]]\n'
         '                if sh > 0:\n'
         '                    y_br = max(28, min(_fn(max(_pos), _top), _top) - 1.9 * self.SLG)\n'
         '                else:\n'
         '                    y_br = max(_fn(min(_pos), _top), _top + self.SH) + 1.9 * self.SLG\n'
         '                last = inside[-1]\n'
         '                t_end = last[0] + min(max(int(n.duration) for n in last[1]), self.app.song.ticks_per_beat)\n'
         '                result.append((inside[0][0], t_end, sh, y_br, "upper" if hand else "lower"))\n'
         '        return result\n',
         'result.append((inside[0][0], t_end, sh, y_br, "upper" if hand else "lower"))'),
        ('        _ottava_runs = self._apply_ottava(\n            entries, mmap, bass_treble_measures, treble_bass_measures, _use_flats, tt, bt\n        )\n',
         '        _ottava_runs = self._apply_ottava(\n            entries, mmap, bass_treble_measures, treble_bass_measures, _use_flats, tt, bt,\n'
         '            getattr(tr, "ottava_marks", None)   # v22ze-326\n        )\n',
         'tt, bt,\n            getattr(tr, "ottava_marks", None)   # v22ze-326'),
        ('        for t0, t1, shift, y in runs or []:\n            label = "15ma" if shift == 24 else "8va"\n',
         '        for _run in runs or []:   # v22ze-326: shift < 0 is 8vb / 15mb, drawn below the staff\n'
         '            t0, t1, shift, y = _run[:4]\n'
         '            _staff = _run[4] if len(_run) > 4 else "upper"\n'
         '            _below = shift < 0\n'
         '            label = ("15mb" if _below else "15ma") if abs(shift) == 24 else ("8vb" if _below else "8va")\n',
         "_staff = _run[4] if len(_run) > 4"),
        ('            lw = int(self.SLG * (3.4 if shift == 24 else 2.6))\n',
         '            lw = int(self.SLG * (3.4 if abs(shift) == 24 else 2.6))\n',
         "lw = int(self.SLG * (3.4 if abs(shift) == 24 else 2.6))"),
        ('            c.create_line(x1, y, x1, y + int(self.SLG * 0.9), fill="#222", width=1, tags="ottava")\n',
         '            c.create_line(x1, y, x1, y + (-1 if _below else 1) * int(self.SLG * 0.9), fill="#222", width=1, tags="ottava")\n'
         '            self._ott_hits.append(((x0, y - self.SLG, x1, y + self.SLG),   # a click picks the notes under the bracket\n'
         '                                   (getattr(self, "_cur_owner", None), _staff, t0, t1)))\n',
         "self._ott_hits.append(((x0, y - self.SLG"),
        # ---- the Octave tab
        ('                "clef",\n                "select",\n            ][idx]',
         '                "clef",\n                "octave",\n                "select",\n            ][idx]',
         '"octave",\n                "select",'),
        ('        # -- Tab 6: Select ---------------------------------------------------\n',
         '        # -- Tab: Octave (v22ze-326) -------------------------------------------\n'
         '        t5d = tk.Frame(nb, bg=tabbg)\n'
         '        nb.add(t5d, text="Octave")\n'
         '        self._oct_tab = t5d\n'
         '        self._oct_var = tk.StringVar(value="8va")\n'
         '        tk.Label(t5d, text="  1. Select notes (or click a bracket).", bg=tabbg).pack(side=tk.LEFT, padx=(8, 2), pady=6)\n'
         '        tk.Label(t5d, text="2. Choose", bg=tabbg).pack(side=tk.LEFT, padx=(8, 2))\n'
         '        for _txt, _val in (("8va", "8va"), ("8vb", "8vb"), ("15ma", "15ma"), ("15mb", "15mb"), ("None", "none")):\n'
         '            tk.Radiobutton(t5d, text=_txt, value=_val, variable=self._oct_var, bg=tabbg,\n'
         '                           indicatoron=0, padx=8).pack(side=tk.LEFT, padx=1)\n'
         '        tk.Button(t5d, text="3. Apply", command=self._apply_octave, relief=tk.FLAT, padx=8).pack(\n'
         '            side=tk.LEFT, padx=(8, 2))\n'
         '        tk.Label(t5d, textvariable=self._apply_msg, bg=tabbg, fg="#064", font=("TkDefaultFont", 8)).pack(\n'
         '            side=tk.LEFT, padx=8)\n'
         '\n'
         '        # -- Tab 6: Select ---------------------------------------------------\n',
         "nb.add(t5d, text=\"Octave\")"),
        ('        self._edit_tabs = [t1, t2, t3, t4, t5, t5b, t5c]\n',
         '        self._edit_tabs = [t1, t2, t3, t4, t5, t5b, t5c, t5d]\n',
         "self._edit_tabs = [t1, t2, t3, t4, t5, t5b, t5c, t5d]"),
        # ---- a click on a bracket
        ('        if not _adding and self._click_clef(cx, cy):   # v22ze-325a: a click on a clef mark picks it, on any tab\n            return\n',
         '        if not _adding and self._click_clef(cx, cy):   # v22ze-325a: a click on a clef mark picks it, on any tab\n            return\n'
         '        if not _adding and self._click_octave(cx, cy):   # v22ze-326: a click on an 8va bracket picks the notes under it\n            return\n',
         "self._click_octave(cx, cy)"),
        # ---- a box dragged around a clef mark or a bracket (with no notes in it)
        ('        self._refresh_selection_label()\n        self._draw()\n        self.app._hear_notes(_heard)   # v22ze-252\n',
         '        if dragged and not _heard and self._box_pick_marks(x1, y1, x2, y2):   # v22ze-326\n            return\n'
         '        self._refresh_selection_label()\n        self._draw()\n        self.app._hear_notes(_heard)   # v22ze-252\n',
         "self._box_pick_marks(x1, y1, x2, y2)"),
        # ---- methods
        ('    def _reg_clef_hit(self, tr, staff, measure, x, top):   # v22ze-325\n',
         '    def _pick_clef(self, key):   # v22ze-326\n'
         '        """Pick a clef mark (from a click or a box)."""\n'
         '        self._clef_sel = key\n'
         '        if not self._edit_on:\n'
         '            self._set_edit(True)\n'
         '        try:\n'
         '            self._nb.select(self._clef_tab)\n'
         '        except Exception:\n'
         '            pass\n'
         '        self._clef_sel_var.set("%s staff, bar %d" % (key[1].capitalize(), key[2] + 1))\n'
         '        self._apply_msg.set("")\n'
         '        self._draw()\n'
         '        return True\n'
         '\n'
         '    def _pick_bracket(self, hit):   # v22ze-326\n'
         '        """Select every note under an 8va bracket: then the Octave tab can change or remove it."""\n'
         '        owner, staff, t0, t1 = hit\n'
         '        notes = [i[0] for i in self._note_info.values() if i[1] == owner and i[2] == staff and t0 <= i[0].tick < t1]\n'
         '        self._selection.clear()\n'
         '        self._selection.update(notes)\n'
         '        if not self._edit_on:\n'
         '            self._set_edit(True)\n'
         '        try:\n'
         '            self._nb.select(self._oct_tab)\n'
         '        except Exception:\n'
         '            pass\n'
         '        self._refresh_selection_label()\n'
         '        self._apply_msg.set("%d note(s) under the bracket selected: choose an octave mark, then Apply." % len(notes))\n'
         '        self._draw()\n'
         '        return True\n'
         '\n'
         '    def _click_octave(self, cx, cy):   # v22ze-326\n'
         '        for (x0, y0, x1, y1), hit in reversed(getattr(self, "_ott_hits", [])):\n'
         '            if x0 <= cx <= x1 and y0 <= cy <= y1:\n'
         '                return self._pick_bracket(hit)\n'
         '        return False\n'
         '\n'
         '    def _box_pick_marks(self, bx1, by1, bx2, by2):   # v22ze-326\n'
         '        """A box dragged around a clef mark or an 8va bracket (and no notes) picks it."""\n'
         '        for (x0, y0, x1, y1), key in getattr(self, "_clef_hits", []):\n'
         '            if x0 <= bx2 and x1 >= bx1 and y0 <= by2 and y1 >= by1:\n'
         '                return self._pick_clef(key)\n'
         '        for (x0, y0, x1, y1), hit in getattr(self, "_ott_hits", []):\n'
         '            if x0 <= bx2 and x1 >= bx1 and y0 <= by2 and y1 >= by1:\n'
         '                return self._pick_bracket(hit)\n'
         '        return False\n'
         '\n'
         '    def _apply_octave(self):   # v22ze-326\n'
         '        """8va / 8vb / 15ma / 15mb / None for the selected notes: every note of that staff from the first to the last\n'
         '        selected note is shown (and printed) an octave or two away; the sound never changes.  None = no mark there."""\n'
         '        sel = self._live_selection()\n'
         '        if not sel:\n'
         '            self._apply_msg.set("Select notes first (or click a bracket).")\n'
         '            return False\n'
         '        shift = _OCT_SHIFT[self._oct_var.get()]\n'
         '        groups = {}\n'
         '        for n in sel:\n'
         '            info = self._note_info.get(id(n))\n'
         '            if info and info[1] is not None:\n'
         '                groups.setdefault((info[1], info[2]), []).append(n)\n'
         '        if not groups:\n'
         '            self._apply_msg.set("Those notes are not drawn on the screen.")\n'
         '            return False\n'
         '        song = self.app.song\n'
         '        done = 0\n'
         '        for (owner, staff), ns in groups.items():\n'
         '            idx = next((i for i, t in enumerate(song.tracks) if id(getattr(t, "clef_marks", None)) == owner), None)\n'
         '            if idx is None:\n'
         '                continue\n'
         '            om = song.tracks[idx].ottava_marks\n'
         '            before = {k: [list(x) for x in v] for k, v in om.items()}\n'
         '            after = {k: [list(x) for x in v] for k, v in om.items()}\n'
         '            after[staff] = _merge_ottava(om[staff], min(n.tick for n in ns), max(n.tick for n in ns) + 1, shift)\n'
         '            if after == before:\n'
         '                continue\n'
         '            _set_octave_marks(song, idx, after)\n'
         '            self.app._push_undo(OttavaMarksAction(description="Octave mark", track_index=idx, before=before, after=after))\n'
         '            done += 1\n'
         '        if not done:\n'
         '            self._apply_msg.set("Nothing to change.")\n'
         '            return False\n'
         '        self._apply_msg.set("Octave mark removed." if shift == 0 else "%s set." % self._oct_var.get())\n'
         '        self.app._refresh_views()\n'
         '        return True\n'
         '\n'
         '    def _reg_clef_hit(self, tr, staff, measure, x, top):   # v22ze-325\n',
         "def _apply_octave(self):   # v22ze-326"),
        # ---- Undo / Redo
        ('@dataclass\nclass ClefMarksAction:\n',
         '@dataclass\nclass OttavaMarksAction:\n'
         '    """v22ze-326: the octave marks the person set inside one track, before and after."""\n'
         '    description: str\n    track_index: int\n    before: dict\n    after: dict\n\n\n'
         '_OCT_SHIFT = {"8va": 12, "8vb": -12, "15ma": 24, "15mb": -24, "none": 0}   # v22ze-326\n\n\n'
         'def _set_octave_marks(song, index, data):   # v22ze-326\n'
         '    """Put `data` into the track\'s octave marks IN PLACE (the Score keeps pointing at the same lists)."""\n'
         '    marks = song.tracks[index].ottava_marks\n'
         '    for k in ("upper", "lower"):\n'
         '        marks[k][:] = [list(x) for x in data.get(k, [])]\n\n\n'
         'def _merge_ottava(old, a, b, shift):   # v22ze-326\n'
         '    """Octave marks of one staff after a new one covers ticks a..b: older marks are cut back, not left underneath."""\n'
         '    out = []\n'
         '    for x0, x1, s in old:\n'
         '        if x1 <= a or x0 >= b:\n'
         '            out.append([x0, x1, s])\n'
         '            continue\n'
         '        if x0 < a:\n'
         '            out.append([x0, a, s])\n'
         '        if x1 > b:\n'
         '            out.append([b, x1, s])\n'
         '    out.append([a, b, shift])\n'
         '    return sorted(out)\n\n\n'
         '@dataclass\nclass ClefMarksAction:\n',
         "class OttavaMarksAction:"),
        ('        elif isinstance(action, ClefMarksAction):   # v22ze-325\n            _set_clef_marks(self.song, action.track_index, action.before)\n            self._redo_stack.append(action)\n',
         '        elif isinstance(action, ClefMarksAction):   # v22ze-325\n            _set_clef_marks(self.song, action.track_index, action.before)\n            self._redo_stack.append(action)\n'
         '        elif isinstance(action, OttavaMarksAction):   # v22ze-326\n'
         '            _set_octave_marks(self.song, action.track_index, action.before)\n'
         '            self._redo_stack.append(action)\n',
         "_set_octave_marks(self.song, action.track_index, action.before)"),
        ('        elif isinstance(action, ClefMarksAction):   # v22ze-325\n            _set_clef_marks(self.song, action.track_index, action.after)\n            self._undo_stack.append(action)\n',
         '        elif isinstance(action, ClefMarksAction):   # v22ze-325\n            _set_clef_marks(self.song, action.track_index, action.after)\n            self._undo_stack.append(action)\n'
         '        elif isinstance(action, OttavaMarksAction):   # v22ze-326\n'
         '            _set_octave_marks(self.song, action.track_index, action.after)\n'
         '            self._undo_stack.append(action)\n',
         "_set_octave_marks(self.song, action.track_index, action.after)"),
        # ---- print
        ('def _marks_of(tr, staff):   # v22ze-325\n',
         'def _octave_of(tr, staff):   # v22ze-326\n'
         '    """The octave marks the person set on one staff of a track ([[from, to, shift]]), or None."""\n'
         '    return (getattr(tr, "ottava_marks", None) or {}).get(staff) or None\n'
         '\n\n'
         'def _marks_of(tr, staff):   # v22ze-325\n',
         "def _octave_of(tr, staff):   # v22ze-326"),
        ('                        marks=None):\n',
         '                        marks=None, omarks=None):\n',
         "marks=None, omarks=None):"),
        ('            _ott_levels = _ly_ottava_levels(notes, mmap, clef_name, clef_enter_at, clef_revert_at)\n',
         '            _ott_levels = _ly_ottava_levels(notes, mmap, clef_name, clef_enter_at, clef_revert_at)\n'
         '            if omarks:   # v22ze-326: octave marks the person set win over the rules (whole bars in print)\n'
         '                for _mi, _ms, _me, *_r in mmap:\n'
         '                    _hit = [s for (a, b, s) in omarks if a < _me and b > _ms]\n'
         '                    if _hit:\n'
         '                        if _hit[-1] == 0:\n'
         '                            _ott_levels.pop(_mi, None)\n'
         '                        else:\n'
         '                            _ott_levels[_mi] = _hit[-1] // 12\n',
         "_ott_levels[_mi] = _hit[-1] // 12"),
        ('                        marks=_marks_of(tr_rh, "upper"),   # v22ze-325\n',
         '                        marks=_marks_of(tr_rh, "upper"),   # v22ze-325\n                        omarks=_octave_of(tr_rh, "upper"),   # v22ze-326\n',
         'omarks=_octave_of(tr_rh, "upper")'),
        ('marks=_marks_of(tr_rh, "lower"))\n',
         'marks=_marks_of(tr_rh, "lower"),\n                                omarks=_octave_of(tr_rh, "lower"))\n',
         'omarks=_octave_of(tr_rh, "lower")'),
        ('                        marks=_marks_of(tr, "upper"),   # v22ze-325\n',
         '                        marks=_marks_of(tr, "upper"),   # v22ze-325\n                        omarks=_octave_of(tr, "upper"),   # v22ze-326\n',
         'omarks=_octave_of(tr, "upper"),   # v22ze-326'),
        ('marks=_marks_of(tr, "lower"))\n',
         'marks=_marks_of(tr, "lower"),\n                                omarks=_octave_of(tr, "lower"))\n',
         'omarks=_octave_of(tr, "lower")'),
        ('                                marks=_marks_of(tr, "upper") if clef == "treble" else None)   # v22ze-325\n',
         '                                marks=_marks_of(tr, "upper") if clef == "treble" else None,   # v22ze-325\n'
         '                                omarks=_octave_of(tr, "upper"))   # v22ze-326\n',
         'omarks=_octave_of(tr, "upper"))   # v22ze-326'),
    ])
    ch |= edit("docs/USER_GUIDE.md", [
        ("- **Arrow keys**: select notes,",
         "- **Octave**: show high or low notes with an 8va, 8vb, 15ma or 15mb mark instead of many ledger lines. **1.** Select the notes (drag a box, or click an 8va bracket the program drew, which selects the notes under it). **2.** Choose **8va** (notes are written an octave lower than they sound, bracket above), **8vb** (written an octave higher, bracket below), **15ma**, **15mb**, or **None** (no mark: it removes a bracket and stops the program adding one there). **3.** Press **Apply**. The mark covers every note of that staff from the first to the last note you selected. The sound never changes. In print and in the LilyPond and MusicXML files a mark covers whole bars. One **Undo** step each, and the marks are kept only while the program is open.\n"
         "- **Boxing a clef or bracket**: a box dragged around a clef mark or an 8va bracket, with no notes inside it, picks that mark.\n"
         "- **Arrow keys**: select notes,",
         "- **Octave**: show high or low notes with an 8va"),
    ])
    p = os.path.join("tests", "test_octave_marks.py")
    if not os.path.exists(p) or open(p, encoding="utf-8").read() != TEST:
        open(p, "w", encoding="utf-8", newline="\n").write(TEST); ch = True
    import py_compile
    for f in ("gui.py", "sys_platform.py"):
        py_compile.compile(f, doraise=True)
    print("Done." if ch else "Already applied. Nothing changed.")


main()
