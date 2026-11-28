"""v22ze-325: clefs you set by hand inside a piece (Score, Print, PDF, LilyPond, MusicXML).
  Score > Clef tab: click a clef mark, pick Treble or Bass, press Apply.  The new clef holds from that bar to the next place
  the clef changed; a mark that then repeats the clef before it disappears.  "Back to automatic" gives the bars back to the
  rules.  One Undo step.  Kept only while the program is open (not written to the MIDI file).
Run from the repo root (after 324):  python3 patch_v22ze325_clef_marks.py
"""
import sys, os

TEST = r'''# Clefs set by hand inside a piece (v22ze-325).  Window checks run in a separate process (tests/test_gui.py replaces tkinter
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
    return subprocess.run([sys.executable, "-I", "-c", "ROOT = %r\n%s" % (ROOT, script)],
                          capture_output=True, text=True, timeout=120)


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
        ('APP_VERSION = "22ze-324"', 'APP_VERSION = "22ze-325"', 'APP_VERSION = "22ze-325"'),
    ])
    G = "\\U0001D122"   # the bass clef as written in gui.py
    T = "\\U0001D11E"
    ch |= edit("gui.py", [
        # ---- Track: the person's clef marks (kept in memory only)
        ('        self.clef_mode = "auto"   # v22ze-324: "auto" | "treble" | "bass" -- single-staff tracks; NOT written to the file\n',
         '        self.clef_mode = "auto"   # v22ze-324: "auto" | "treble" | "bass" -- single-staff tracks; NOT written to the file\n'
         '        # v22ze-325: clefs the person set inside the piece: {"upper": {bar: "treble"|"bass"}, "lower": {...}}.\n'
         '        # One entry per bar, so a chosen clef holds until the next bar the person (or the rules) changed.  Memory only.\n'
         '        self.clef_marks = {"upper": {}, "lower": {}}\n',
         'self.clef_marks = {"upper": {}, "lower": {}}'),
        # ---- the render-only copies carry the marks (the same dict, so edits show at once)
        ('        qtr.clef_mode = getattr(tr, "clef_mode", "auto")   # v22ze-324\n        for n in tr.notes:\n',
         '        qtr.clef_mode = getattr(tr, "clef_mode", "auto")   # v22ze-324\n        qtr.clef_marks = getattr(tr, "clef_marks", None)   # v22ze-325\n        for n in tr.notes:\n',
         'qtr.clef_marks = getattr(tr, "clef_marks", None)   # v22ze-325\n        for n in tr.notes:'),
        ('        qtr.clef_mode = getattr(tr, "clef_mode", "auto")   # v22ze-324\n\n        for n in tr.notes:\n',
         '        qtr.clef_mode = getattr(tr, "clef_mode", "auto")   # v22ze-324\n        qtr.clef_marks = getattr(tr, "clef_marks", None)   # v22ze-325\n\n        for n in tr.notes:\n',
         'qtr.clef_marks = getattr(tr, "clef_marks", None)   # v22ze-325\n\n        for n in tr.notes:'),
        # ---- each draw starts with an empty list of clickable clefs
        ('        for ti, tr in enumerate(tracks):\n            self._draw_system(c, ti, tr, song, nm, mmap, total_w, tracks)\n',
         '        self._clef_hits, self._clef_eff = [], {}   # v22ze-325: clickable clef marks, and the clef each bar ends up in\n'
         '        for ti, tr in enumerate(tracks):\n            self._draw_system(c, ti, tr, song, nm, mmap, total_w, tracks)\n',
         "self._clef_hits, self._clef_eff = [], {}"),
        # ---- the opening clefs follow the person's choice for bar 1
        ('        if self._single_bass:   # v22ze-324: a single staff in bass clef\n            top_clef = "' + G + '"\n        clef_x = self.LM + 4\n'
         '        self._clef_mark(c, clef_x, tt + self.SH * 0.55, tt, top_clef, int(self.SLG * 2.8), "#111")\n'
         '        if grand and bt is not None:\n'
         '            self._clef_mark(c, clef_x, bt + self.SLG * 1.8, bt, bot_clef, int(self.SLG * 2.8), "#111")\n',
         '        if self._single_bass:   # v22ze-324: a single staff in bass clef\n            top_clef = "' + G + '"\n'
         '        _mk0 = getattr(tr, "clef_marks", None) or {}   # v22ze-325: the person\'s clef for bar 1 wins\n'
         '        if bt is not None or not self._single_bass:\n'
         '            _u0 = (_mk0.get("upper") or {}).get(0)\n'
         '            if _u0:\n'
         '                top_clef = "' + G + '" if _u0 == "bass" else "' + T + '"\n'
         '            _l0 = (_mk0.get("lower") or {}).get(0)\n'
         '            if _l0 and grand and bt is not None:\n'
         '                bot_clef = "' + G + '" if _l0 == "bass" else "' + T + '"\n'
         '        clef_x = self.LM + 4\n'
         '        self._clef_mark(c, clef_x, tt + self.SH * 0.55, tt, top_clef, int(self.SLG * 2.8), "#111")\n'
         '        if bt is not None or not self._single_bass:\n'
         '            self._reg_clef_hit(tr, "upper", 0, clef_x, tt)\n'
         '        if grand and bt is not None:\n'
         '            self._clef_mark(c, clef_x, bt + self.SLG * 1.8, bt, bot_clef, int(self.SLG * 2.8), "#111")\n'
         '            self._reg_clef_hit(tr, "lower", 0, clef_x, bt)\n',
         "_mk0 = getattr(tr, \"clef_marks\", None) or {}"),
        # ---- the person's marks go into the same bar lists the rules fill
        ('        runs = _find_runs(bass_treble_measures | set(_bp0))\n',
         '        # v22ze-325: clefs the person set.  A bar they set is theirs: the rules no longer decide it.\n'
         '        _mk = getattr(tr, "clef_marks", None) or {}\n'
         '        if bt is not None or not getattr(self, "_single_bass", False):\n'
         '            for _m, _cl in (_mk.get("upper") or {}).items():\n'
         '                (treble_bass_measures.add if _cl == "bass" else treble_bass_measures.discard)(_m)\n'
         '                _bp0.pop(_m, None)\n'
         '            if bt is not None:\n'
         '                for _m, _cl in (_mk.get("lower") or {}).items():\n'
         '                    (bass_treble_measures.add if _cl == "treble" else bass_treble_measures.discard)(_m)\n'
         '                    _bp0.pop(_m, None)\n'
         '            if getattr(tr, "clef_marks", None) is not None:\n'
         '                self._clef_eff[id(tr.clef_marks)] = {\n'
         '                    "upper": ["bass" if _b in treble_bass_measures else "treble" for _b in range(nm)],\n'
         '                    "lower": ["treble" if (_b in bass_treble_measures or _b in _bp0) else "bass" for _b in range(nm)],\n'
         '                }\n'
         '        runs = _find_runs(bass_treble_measures | set(_bp0))\n',
         "self._clef_eff[id(tr.clef_marks)] = {"),
        # ---- clickable clef marks in the run drawing
        ('                self._clef_mark(c, x0, clef_y, (bt if bt is not None else tt), "' + T[:0] + '\U0001D11E", clef_sz, "black", "clef_change")\n',
         '                self._clef_mark(c, x0, clef_y, (bt if bt is not None else tt), "\U0001D11E", clef_sz, "black", "clef_change")\n'
         '                if bt is not None:\n'
         '                    self._reg_clef_hit(tr, "lower", rs, x0, bt)   # v22ze-325\n',
         'self._reg_clef_hit(tr, "lower", rs, x0, bt)'),
        ('                self._clef_mark(c, rx, clef_y, (bt if bt is not None else tt), "\U0001D122", clef_sz, "black", "clef_change")\n',
         '                self._clef_mark(c, rx, clef_y, (bt if bt is not None else tt), "\U0001D122", clef_sz, "black", "clef_change")\n'
         '                if bt is not None:\n'
         '                    self._reg_clef_hit(tr, "lower", (re if _fp else re + 1), rx, bt)   # v22ze-325\n',
         'self._reg_clef_hit(tr, "lower", (re if _fp else re + 1), rx, bt)'),
        ('                self._clef_mark(c, x0, clef_y_tr, tt, "\U0001D122", clef_sz, "black", "clef_change")\n',
         '                self._clef_mark(c, x0, clef_y_tr, tt, "\U0001D122", clef_sz, "black", "clef_change")\n'
         '                self._reg_clef_hit(tr, "upper", rs, x0, tt)   # v22ze-325\n',
         'self._reg_clef_hit(tr, "upper", rs, x0, tt)'),
        ('                self._clef_mark(c, rx, clef_y_tr, tt, "\U0001D11E", clef_sz, "black", "clef_change")\n',
         '                self._clef_mark(c, rx, clef_y_tr, tt, "\U0001D11E", clef_sz, "black", "clef_change")\n'
         '                self._reg_clef_hit(tr, "upper", re + 1, rx, tt)   # v22ze-325\n',
         'self._reg_clef_hit(tr, "upper", re + 1, rx, tt)'),
        # ---- the Clef tab
        ('                "time",\n                "select",\n            ][idx]',
         '                "time",\n                "clef",\n                "select",\n            ][idx]',
         '"clef",\n                "select",'),
        ('        # -- Tab 6: Select ---------------------------------------------------\n',
         '        # -- Tab: Clef (v22ze-325) --------------------------------------------\n'
         '        t5c = tk.Frame(nb, bg=tabbg)\n'
         '        nb.add(t5c, text="Clef")\n'
         '        self._clef_pick_var = tk.StringVar(value="bass")\n'
         '        self._clef_sel = None\n'
         '        self._clef_sel_var = tk.StringVar(value="No clef selected")\n'
         '        tk.Label(t5c, text="  1. Click a clef mark.", bg=tabbg).pack(side=tk.LEFT, padx=(8, 2), pady=6)\n'
         '        tk.Label(t5c, textvariable=self._clef_sel_var, bg=tabbg, fg="#064", width=22, anchor="w").pack(side=tk.LEFT)\n'
         '        tk.Label(t5c, text="2. Change it to", bg=tabbg).pack(side=tk.LEFT, padx=(8, 2))\n'
         '        for _txt, _val in (("Treble", "treble"), ("Bass", "bass")):\n'
         '            tk.Radiobutton(t5c, text=_txt, value=_val, variable=self._clef_pick_var, bg=tabbg,\n'
         '                           indicatoron=0, padx=8).pack(side=tk.LEFT, padx=1)\n'
         '        tk.Button(t5c, text="3. Apply", command=self._apply_clef_change, relief=tk.FLAT, padx=8).pack(\n'
         '            side=tk.LEFT, padx=(8, 2))\n'
         '        tk.Button(t5c, text="Back to automatic", command=lambda: self._apply_clef_change(auto=True),\n'
         '                  relief=tk.FLAT, padx=6).pack(side=tk.LEFT, padx=2)\n'
         '        tk.Label(t5c, textvariable=self._apply_msg, bg=tabbg, fg="#064", font=("TkDefaultFont", 8)).pack(\n'
         '            side=tk.LEFT, padx=8)\n'
         '\n'
         '        # -- Tab 6: Select ---------------------------------------------------\n',
         'nb.add(t5c, text="Clef")'),
        ('        self._edit_tabs = [t1, t2, t3, t4, t5, t5b]\n',
         '        self._edit_tabs = [t1, t2, t3, t4, t5, t5b, t5c]\n',
         "self._edit_tabs = [t1, t2, t3, t4, t5, t5b, t5c]"),
        # ---- a click on a clef mark (Clef tab)
        ('        if self._edit_on and self._active_tool == "note_rest" and self._add_var.get():\n            self._click_note_rest(cx, cy)\n        else:\n',
         '        if self._edit_on and self._active_tool == "clef" and self._click_clef(cx, cy):   # v22ze-325\n            return\n'
         '        if self._edit_on and self._active_tool == "note_rest" and self._add_var.get():\n            self._click_note_rest(cx, cy)\n        else:\n',
         'self._active_tool == "clef" and self._click_clef(cx, cy)'),
        # ---- the methods
        ('    def _shift_pitch(self, semis):   # v22ze-324\n',
         '    def _reg_clef_hit(self, tr, staff, measure, x, top):   # v22ze-325\n'
         '        """Remember where a clef mark sits so a click can pick it; outline it when it is the picked one."""\n'
         '        marks = getattr(tr, "clef_marks", None)\n'
         '        if marks is None:\n'
         '            return\n'
         '        u = self.SLG\n'
         '        box = (x - 0.2 * u, top - u, x + 2.8 * u, top + self.SH + u)\n'
         '        key = (id(marks), staff, measure)\n'
         '        self._clef_hits.append((box, key))\n'
         '        if getattr(self, "_clef_sel", None) == key:\n'
         '            self.canvas.create_rectangle(*box, outline="#1a73e8", width=2, dash=(3, 2), tags="clefsel")\n'
         '\n'
         '    def _click_clef(self, cx, cy):   # v22ze-325\n'
         '        for (x0, y0, x1, y1), key in reversed(getattr(self, "_clef_hits", [])):\n'
         '            if x0 <= cx <= x1 and y0 <= cy <= y1:\n'
         '                self._clef_sel = key\n'
         '                self._clef_sel_var.set("%s staff, bar %d" % (key[1].capitalize(), key[2] + 1))\n'
         '                self._apply_msg.set("")\n'
         '                self._draw()\n'
         '                return True\n'
         '        return False\n'
         '\n'
         '    def _apply_clef_change(self, auto=False):   # v22ze-325\n'
         '        """Change the picked clef mark.  The new clef holds from that bar up to the next place the clef changed,\n'
         '        so a mark that then repeats its neighbour simply disappears.  auto=True hands those bars back to the rules."""\n'
         '        sel = getattr(self, "_clef_sel", None)\n'
         '        if not sel:\n'
         '            self._apply_msg.set("Click a clef mark first.")\n'
         '            return False\n'
         '        mid, staff, m = sel\n'
         '        song = self.app.song\n'
         '        idx = next((i for i, t in enumerate(song.tracks) if id(getattr(t, "clef_marks", None)) == mid), None)\n'
         '        eff = (getattr(self, "_clef_eff", {}).get(mid) or {}).get(staff)\n'
         '        if idx is None or not eff or m >= len(eff):\n'
         '            self._apply_msg.set("That clef mark is no longer there.")\n'
         '            return False\n'
         '        new = self._clef_pick_var.get()\n'
         '        end = m\n'
         '        while end + 1 < len(eff) and eff[end + 1] == eff[m]:\n'
         '            end += 1\n'
         '        marks = song.tracks[idx].clef_marks\n'
         '        before = {k: dict(v) for k, v in marks.items()}\n'
         '        after = {k: dict(v) for k, v in marks.items()}\n'
         '        for b in range(m, end + 1):\n'
         '            if auto:\n'
         '                after[staff].pop(b, None)\n'
         '            else:\n'
         '                after[staff][b] = new\n'
         '        if after == before:\n'
         '            self._apply_msg.set("Nothing to change.")\n'
         '            return False\n'
         '        _set_clef_marks(song, idx, after)\n'
         '        self.app._push_undo(ClefMarksAction(description="Change clef", track_index=idx, before=before, after=after))\n'
         '        self._clef_sel = None\n'
         '        self._clef_sel_var.set("No clef selected")\n'
         '        self._apply_msg.set("Clef set to automatic." if auto else "Clef changed to %s." % new)\n'
         '        self.app._refresh_views()\n'
         '        return True\n'
         '\n'
         '    def _shift_pitch(self, semis):   # v22ze-324\n',
         "def _apply_clef_change(self, auto=False):   # v22ze-325"),
        # ---- Undo / Redo of a clef change
        ('@dataclass\nclass PitchShiftAction:\n',
         '@dataclass\nclass ClefMarksAction:\n'
         '    """v22ze-325: the clefs the person set inside one track, before and after (found again by track number)."""\n'
         '    description: str\n    track_index: int\n    before: dict\n    after: dict\n\n\n'
         'def _set_clef_marks(song, index, data):   # v22ze-325\n'
         '    """Put `data` into the track\'s marks IN PLACE: the Score keeps pointing at the same dict."""\n'
         '    marks = song.tracks[index].clef_marks\n'
         '    for k in ("upper", "lower"):\n'
         '        marks[k].clear()\n'
         '        marks[k].update(data.get(k, {}))\n\n\n'
         '@dataclass\nclass PitchShiftAction:\n',
         "class ClefMarksAction:"),
        ('            for n in action.notes:\n                n.pitch -= action.delta\n            self._redo_stack.append(action)\n',
         '            for n in action.notes:\n                n.pitch -= action.delta\n            self._redo_stack.append(action)\n'
         '        elif isinstance(action, ClefMarksAction):   # v22ze-325\n'
         '            _set_clef_marks(self.song, action.track_index, action.before)\n'
         '            self._redo_stack.append(action)\n',
         "_set_clef_marks(self.song, action.track_index, action.before)"),
        ('            for n in action.notes:\n                n.pitch += action.delta\n            self._undo_stack.append(action)\n',
         '            for n in action.notes:\n                n.pitch += action.delta\n            self._undo_stack.append(action)\n'
         '        elif isinstance(action, ClefMarksAction):   # v22ze-325\n'
         '            _set_clef_marks(self.song, action.track_index, action.after)\n'
         '            self._undo_stack.append(action)\n',
         "_set_clef_marks(self.song, action.track_index, action.after)"),
        # ---- print follows the marks
        ('        def write_voice(f, vn, notes, clef_name, mmap, density_map=None, emit_spacing=False, fixed_clef=False):\n',
         '        def write_voice(f, vn, notes, clef_name, mmap, density_map=None, emit_spacing=False, fixed_clef=False,\n'
         '                        marks=None):\n',
         "fixed_clef=False,\n                        marks=None):"),
        ('            if fixed_clef:   # v22ze-324: the person chose this clef, so no temporary clef changes\n                clef_enter_at, clef_revert_at = set(), set()\n',
         '            if fixed_clef:   # v22ze-324: the person chose this clef, so no temporary clef changes\n                clef_enter_at, clef_revert_at = set(), set()\n'
         '            if marks:   # v22ze-325: the clefs the person set in the Score win; rebuild the changes from the bar-by-bar result\n'
         '                _cur, _eff = clef_name, {}\n'
         '                for _mi, *_rest in mmap:\n'
         '                    if _mi in clef_enter_at:\n'
         '                        _cur = opposite_clef\n'
         '                    elif _mi in clef_revert_at:\n'
         '                        _cur = clef_name\n'
         '                    _eff[_mi] = marks.get(_mi, _cur)\n'
         '                clef_enter_at, clef_revert_at, _prev = set(), set(), clef_name\n'
         '                for _mi, *_rest in mmap:\n'
         '                    if _eff[_mi] != _prev:\n'
         '                        (clef_enter_at if _eff[_mi] == opposite_clef else clef_revert_at).add(_mi)\n'
         '                        _prev = _eff[_mi]\n',
         "if marks:   # v22ze-325"),
        ('                        notes_rh,\n                        "treble",\n                        mmap,\n                        _density_map,\n                        emit_spacing=True,\n                    )\n'
         '                    write_voice(f, v_bass, notes_lh, "bass", mmap)\n',
         '                        notes_rh,\n                        "treble",\n                        mmap,\n                        _density_map,\n                        emit_spacing=True,\n'
         '                        marks=_marks_of(tr_rh, "upper"),   # v22ze-325\n                    )\n'
         '                    write_voice(f, v_bass, notes_lh, "bass", mmap, marks=_marks_of(tr_rh, "lower"))\n',
         'marks=_marks_of(tr_rh, "upper")'),
        ('                        t_notes,\n                        "treble",\n                        mmap,\n                        _density_map,\n                        emit_spacing=True,\n                    )\n'
         '                    write_voice(f, v_bass, b_notes, "bass", mmap)\n',
         '                        t_notes,\n                        "treble",\n                        mmap,\n                        _density_map,\n                        emit_spacing=True,\n'
         '                        marks=_marks_of(tr, "upper"),   # v22ze-325\n                    )\n'
         '                    write_voice(f, v_bass, b_notes, "bass", mmap, marks=_marks_of(tr, "lower"))\n',
         'marks=_marks_of(tr, "upper")'),
        ('                                fixed_clef=getattr(tr, "clef_mode", "auto") in ("treble", "bass"))\n',
         '                                fixed_clef=getattr(tr, "clef_mode", "auto") in ("treble", "bass"),\n'
         '                                marks=_marks_of(tr, "upper") if clef == "treble" else None)   # v22ze-325\n',
         'marks=_marks_of(tr, "upper") if clef == "treble" else None'),
        ('def _track_is_grand(tr):   # v22ze-324\n',
         'def _marks_of(tr, staff):   # v22ze-325\n'
         '    """The clefs the person set on one staff of a track ({bar: clef}), or None."""\n'
         '    return (getattr(tr, "clef_marks", None) or {}).get(staff) or None\n'
         '\n\n'
         'def _track_is_grand(tr):   # v22ze-324\n',
         "def _marks_of(tr, staff):   # v22ze-325"),
    ])
    ch |= edit("docs/USER_GUIDE.md", [
        ("- **Arrow keys**: select notes,",
         "- **Clef**: change a clef inside the piece. **1.** Click a clef mark on the staff (the one at the start of the line or one in the middle; it gets a blue outline). **2.** Choose **Treble** or **Bass**. **3.** Press **Apply**. The new clef holds from that bar to the next place the clef changed, and the notes in those bars are redrawn in it; their pitch and sound do not change. A clef mark that then repeats the clef before it disappears, so choosing the clef that was already in force removes a pointless mark. **Back to automatic** gives those bars back to the program's own rules. Your clefs are used in the Score, Print, PDF, LilyPond and MusicXML. One **Undo** step each. They are kept only while the program is open; they are not written into the MIDI file.\n"
         "- **Arrow keys**: select notes,",
         "- **Clef**: change a clef inside the piece."),
    ])
    p = os.path.join("tests", "test_clef_marks.py")
    if not os.path.exists(p) or open(p, encoding="utf-8").read() != TEST:
        open(p, "w", encoding="utf-8", newline="\n").write(TEST); ch = True
    import py_compile
    for f in ("gui.py", "sys_platform.py"):
        py_compile.compile(f, doraise=True)
    print("Done." if ch else "Already applied. Nothing changed.")


main()
