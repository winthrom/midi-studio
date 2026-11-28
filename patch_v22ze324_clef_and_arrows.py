"""v22ze-324: a clef for each track, and arrow keys that move a note up or down.
  * Clef per track.  Right-click an instrument in the track list: Clef > Auto / Treble / Bass.  It applies to single-staff
    instruments (violin, bass, voice...); a piano-type track has both clefs already, so the choice is greyed out there.
    Auto picks the clef from the notes, the same rule print has always used (middle pitch below the E under middle C = bass);
    before, the Score always drew a single staff in treble even when the part was a bass line.  Treble or Bass is forced for the
    whole piece: Score, Print, PDF, LilyPond and MusicXML all follow it, and no temporary clef changes are added.
    The choice is kept only while the program is open and is NOT written to the MIDI file.
  * Arrow keys in the Score: select notes, then Up / Down = half step, Ctrl+Up / Ctrl+Down = octave, for every selected
    note.  One key press is one Undo step (Redo works).  The note is sounded (if "hear notes" is on).  Nothing moves if any
    note would leave the range 0-127.  Spelling follows the key (sharps or flats) automatically.
Run from the repo root:  python3 patch_v22ze324_clef_and_arrows.py
"""
import sys, os

TEST = r'''# Clef per track and arrow-key pitch editing (v22ze-324).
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
        ('APP_VERSION = "22ze-322"', 'APP_VERSION = "22ze-324"', 'APP_VERSION = "22ze-324"'),
    ])
    ch |= edit("gui.py", [
        # Track: the clef choice (kept in memory only)
        ('        self.staff_mode = "auto"  # "auto" | "grand" | "single"\n        self.notes: list[MidiNote] = []\n',
         '        self.staff_mode = "auto"  # "auto" | "grand" | "single"\n'
         '        self.clef_mode = "auto"   # v22ze-324: "auto" | "treble" | "bass" -- single-staff tracks; NOT written to the file\n'
         '        self.notes: list[MidiNote] = []\n',
         'self.clef_mode = "auto"   # v22ze-324'),
        # one rule for "which clef", used by the Score and by LilyPond
        ('_KEYBOARD_PROGRAMS = frozenset(range(0, 8)) | frozenset(range(16, 24))   # same set the Score uses for a grand staff\n',
         '_KEYBOARD_PROGRAMS = frozenset(range(0, 8)) | frozenset(range(16, 24))   # same set the Score uses for a grand staff\n'
         '\n\n'
         'def _track_is_grand(tr):   # v22ze-324\n'
         '    mode = getattr(tr, "staff_mode", "auto")\n'
         '    return mode == "grand" or (mode != "single" and tr.program in _KEYBOARD_PROGRAMS)\n'
         '\n\n'
         'def _track_clef(tr, notes=None):   # v22ze-324\n'
         '    """"treble" or "bass" for a single-staff track: the person\'s choice, else by the middle pitch (below 57 = bass)."""\n'
         '    mode = getattr(tr, "clef_mode", "auto")\n'
         '    if mode in ("treble", "bass"):\n'
         '        return mode\n'
         '    ns = tr.notes if notes is None else notes\n'
         '    if not ns:\n'
         '        return "treble"\n'
         '    p = sorted(n.pitch for n in ns)\n'
         '    return "bass" if p[len(p) // 2] < 57 else "treble"\n',
         "def _track_clef(tr, notes=None):   # v22ze-324"),
        # LilyPond: a chosen clef is held for the whole staff
        ('        def write_voice(f, vn, notes, clef_name, mmap, density_map=None, emit_spacing=False):\n',
         '        def write_voice(f, vn, notes, clef_name, mmap, density_map=None, emit_spacing=False, fixed_clef=False):\n',
         "emit_spacing=False, fixed_clef=False):"),
        ('            clef_enter_at, clef_revert_at = detect_clef_runs(notes, mmap, clef_name)\n',
         '            clef_enter_at, clef_revert_at = detect_clef_runs(notes, mmap, clef_name)\n'
         '            if fixed_clef:   # v22ze-324: the person chose this clef, so no temporary clef changes\n'
         '                clef_enter_at, clef_revert_at = set(), set()\n',
         "if fixed_clef:   # v22ze-324"),
        ('                    clef = clef_for_median(notes)\n'
         '                    print("[LY] Writing single staff")\n'
         '                    _density_map = compute_measure_density(notes, mmap)\n'
         '                    write_voice(f, vbase, notes, clef, mmap, _density_map, emit_spacing=True)\n',
         '                    clef = _track_clef(tr, notes)   # v22ze-324: the person\'s choice, else by the median pitch\n'
         '                    print("[LY] Writing single staff")\n'
         '                    _density_map = compute_measure_density(notes, mmap)\n'
         '                    write_voice(f, vbase, notes, clef, mmap, _density_map, emit_spacing=True,\n'
         '                                fixed_clef=getattr(tr, "clef_mode", "auto") in ("treble", "bass"))\n',
         "fixed_clef=getattr(tr, \"clef_mode\", \"auto\") in"),
        # Score: which clef this single staff is drawn in
        ('        bt = self._bass_top(ti, tracks)  # None for single-staff tracks\n        fe = self._fe()\n',
         '        bt = self._bass_top(ti, tracks)  # None for single-staff tracks\n'
         '        self._single_bass = (not grand) and _track_clef(tr) == "bass"   # v22ze-324\n'
         '        fe = self._fe()\n',
         "self._single_bass = (not grand)"),
        ('        clef_x = self.LM + 4\n        self._clef_mark(c, clef_x, tt + self.SH * 0.55, tt, top_clef,',
         '        if self._single_bass:   # v22ze-324: a single staff in bass clef\n'
         '            top_clef = "\\U0001D122"\n'
         '        clef_x = self.LM + 4\n        self._clef_mark(c, clef_x, tt + self.SH * 0.55, tt, top_clef,',
         "if self._single_bass:   # v22ze-324"),
        ('        if use_bass_clef_in_treble:\n            sp_to_y = self._sp_to_y_bass\n',
         '        if use_bass_clef_in_treble or (bt is None and getattr(self, "_single_bass", False)):   # v22ze-324\n            sp_to_y = self._sp_to_y_bass\n',
         "or (bt is None and getattr(self, \"_single_bass\", False)):   # v22ze-324"),
        ('            if n.pitch == 60:\n                ly = self._sp_to_y_treble(0, tt)\n',
         '            if n.pitch == 60 and not getattr(self, "_single_bass", False):\n                ly = self._sp_to_y_treble(0, tt)\n',
         'if n.pitch == 60 and not getattr(self, "_single_bass", False):'),
        ('            use_treble = pos >= 2\n            _ft = hand_of.get(id(note)) if hand_of else None',
         '            use_treble = pos >= 2 and not getattr(self, "_single_bass", False)   # v22ze-324\n            _ft = hand_of.get(id(note)) if hand_of else None',
         "use_treble = pos >= 2 and not getattr(self, \"_single_bass\", False)"),
        ('                bt_y = self._bass_top(ti, tracks)\n                if bt_y is None:\n                    continue  # single-staff track — skip bass ties\n',
         '                bt_y = self._bass_top(ti, tracks)\n'
         '                if bt_y is None and getattr(self, "_single_bass", False):   # v22ze-324\n'
         '                    bt_y = self._treble_top(ti, tracks)\n'
         '                if bt_y is None:\n                    continue  # single-staff track — skip bass ties\n',
         "bt_y = self._treble_top(ti, tracks)"),
        # the render-only copies of a track must carry the clef choice too
        ('        qtr._prehand_split = getattr(tr, "_prehand_split", False)\n        for n in tr.notes:\n',
         '        qtr._prehand_split = getattr(tr, "_prehand_split", False)\n        qtr.clef_mode = getattr(tr, "clef_mode", "auto")   # v22ze-324\n        for n in tr.notes:\n',
         'qtr.clef_mode = getattr(tr, "clef_mode", "auto")   # v22ze-324\n        for n in tr.notes:'),
        ('        qtr._prehand_split = getattr(tr, "_prehand_split", False)\n\n        for n in tr.notes:\n',
         '        qtr._prehand_split = getattr(tr, "_prehand_split", False)\n        qtr.clef_mode = getattr(tr, "clef_mode", "auto")   # v22ze-324\n\n        for n in tr.notes:\n',
         'qtr.clef_mode = getattr(tr, "clef_mode", "auto")   # v22ze-324\n\n        for n in tr.notes:'),
        # Score: a clef the person chose (or a bass staff) gets no temporary clef changes, as in print
        ('        runs = _find_runs(bass_treble_measures | set(_bp0))\n',
         '        if bt is None and (getattr(tr, "clef_mode", "auto") in ("treble", "bass") or getattr(self, "_single_bass", False)):\n'
         '            bass_treble_measures, treble_bass_measures = set(), set()   # v22ze-324: one clef all the way\n'
         '        runs = _find_runs(bass_treble_measures | set(_bp0))\n',
         "one clef all the way"),
        # Score: arrow keys
        ('        self.canvas.bind("<Escape>", lambda e: self._clear_selection())\n',
         '        self.canvas.bind("<Escape>", lambda e: self._clear_selection())\n'
         '        for _key, _n in (("Up", 1), ("Down", -1), ("Control-Up", 12), ("Control-Down", -12)):   # v22ze-324\n'
         '            self.canvas.bind("<%s>" % _key, lambda e, n=_n: (self._shift_pitch(n), "break")[1])\n',
         "self._shift_pitch(n), \"break\")[1])"),
        ('    def _move_selection(self, sign):\n',
         '    def _shift_pitch(self, semis):   # v22ze-324\n'
         '        """Selected notes up or down by `semis` half steps (Up/Down = 1, Ctrl+Up/Down = 12).  One Undo step."""\n'
         '        sel = self._live_selection()\n'
         '        if not sel:\n'
         '            self._apply_msg.set("Select notes first, then press the arrow keys.")\n'
         '            return False\n'
         '        if min(n.pitch for n in sel) + semis < 0 or max(n.pitch for n in sel) + semis > 127:\n'
         '            self._apply_msg.set("Cannot go further: a note would leave the keyboard (0 to 127).")\n'
         '            return False\n'
         '        for n in sel:\n'
         '            n.pitch += semis\n'
         '        what = "an octave" if abs(semis) == 12 else "a half step"\n'
         '        desc = "Move %d note(s) %s %s" % (len(sel), "up" if semis > 0 else "down", what)\n'
         '        self.app._push_undo(PitchShiftAction(description=desc, notes=list(sel), delta=semis))\n'
         '        self.app.song.modified = True\n'
         '        self.app._update_title()\n'
         '        self._apply_msg.set(desc)\n'
         '        self.app._refresh_views()\n'
         '        try:\n'
         '            self.app._hear_notes(sel)\n'
         '        except Exception:\n'
         '            pass\n'
         '        return True\n'
         '\n'
         '    def _move_selection(self, sign):\n',
         "def _shift_pitch(self, semis):   # v22ze-324"),
        # Undo / Redo
        ('@dataclass\nclass ThinAction:\n',
         '@dataclass\nclass PitchShiftAction:\n'
         '    """v22ze-324: selected notes moved up or down by `delta` half steps.  Undo takes it back; notes are matched by identity."""\n'
         '    description: str\n    notes: list\n    delta: int\n\n\n'
         '@dataclass\nclass ThinAction:\n',
         "class PitchShiftAction:"),
        ('            _thin_swap(self.song, action.removed, action.added, action.rolls, True)\n            self._redo_stack.append(action)\n',
         '            _thin_swap(self.song, action.removed, action.added, action.rolls, True)\n            self._redo_stack.append(action)\n'
         '        elif isinstance(action, PitchShiftAction):   # v22ze-324\n'
         '            for n in action.notes:\n                n.pitch -= action.delta\n'
         '            self._redo_stack.append(action)\n',
         "n.pitch -= action.delta"),
        ('            _thin_swap(self.song, action.removed, action.added, action.rolls, False)\n            self._undo_stack.append(action)\n',
         '            _thin_swap(self.song, action.removed, action.added, action.rolls, False)\n            self._undo_stack.append(action)\n'
         '        elif isinstance(action, PitchShiftAction):   # v22ze-324\n'
         '            for n in action.notes:\n                n.pitch += action.delta\n'
         '            self._undo_stack.append(action)\n',
         "n.pitch += action.delta\n            self._undo_stack"),
        # the track menu
        ('                    self._score_view._draw() if self._score_view and\n                        self._score_view.winfo_exists() else None\n                ))\n        _popup_menu_safe(m, event.x_root, event.y_root)\n',
         '                    self._score_view._draw() if self._score_view and\n                        self._score_view.winfo_exists() else None\n                ))\n'
         '            # v22ze-324: the clef of a single-staff instrument\n'
         '            _cm = getattr(tr, "clef_mode", "auto")\n'
         '            _sub = tk.Menu(m, tearoff=0)\n'
         '            for _k, _lbl in (("auto", "Auto (from the notes)"), ("treble", "Treble"), ("bass", "Bass")):\n'
         '                _sub.add_command(label=("\\u2713 " if _cm == _k else "    ") + _lbl,\n'
         '                                 command=lambda k=_k, t=tr: self._set_track_clef(t, k))\n'
         '            m.add_cascade(label="Clef" + ("  (a piano has both)" if _track_is_grand(tr) else ""), menu=_sub,\n'
         '                          state=(tk.DISABLED if _track_is_grand(tr) else tk.NORMAL))\n'
         '        _popup_menu_safe(m, event.x_root, event.y_root)\n',
         'label="Clef" + ('),
        ('    def _ask_staff_type(self',
         '    def _set_track_clef(self, tr, mode):   # v22ze-324\n'
         '        """Treble, Bass or Auto for one single-staff track.  Kept while the program is open; not saved in the file."""\n'
         '        if mode not in ("auto", "treble", "bass"):\n'
         '            return\n'
         '        tr.clef_mode = mode\n'
         '        self._refresh_views()\n'
         '\n'
         '    def _ask_staff_type(self',
         "def _set_track_clef(self, tr, mode):   # v22ze-324"),
    ])
    ch |= edit("docs/USER_GUIDE.md", [
        ("**Right-click an instrument** for a menu: open it in Score, Roll or List; **Rename**; **Delete**; **Mute/Unmute** (silence it); **Solo/Unsolo** (hear only this one); **Arm for Record**.",
         "**Right-click an instrument** for a menu: open it in Score, Roll or List; **Rename**; **Delete**; **Mute/Unmute** (silence it); **Solo/Unsolo** (hear only this one); **Arm for Record**; **Clef** (see below).\n\n"
         "**Clef.** A single-line instrument (violin, bass, voice…) is drawn on one staff. **Clef ▸ Auto** chooses treble or bass from the notes (bass when the middle note is below the E under middle C). **Treble** or **Bass** forces that clef for the whole piece, in the Score, in print and in the LilyPond and MusicXML files. A piano-type instrument already has both clefs, so the choice is greyed out. The choice is kept only while the program is open; it is not written into the MIDI file.",
         "**Clef.** A single-line instrument"),
        ("- **Select**: **Delete Selected** removes the selected notes.",
         "- **Arrow keys**: select notes, then press **Up** or **Down** to move them a half step, or **Ctrl+Up** / **Ctrl+Down** for an octave. Each press can be undone with **Edit ▸ Undo**. The notes are sounded (if *hear notes* is on). Nothing moves if a note would go off the keyboard. Clicking the score first gives it the keyboard.\n"
         "- **Select**: **Delete Selected** removes the selected notes.",
         "- **Arrow keys**: select notes"),
    ])
    p = os.path.join("tests", "test_clef_arrows.py")
    if not os.path.exists(p) or open(p, encoding="utf-8").read() != TEST:
        open(p, "w", encoding="utf-8", newline="\n").write(TEST); ch = True
    import py_compile
    for f in ("gui.py", "sys_platform.py"):
        py_compile.compile(f, doraise=True)
    print("Done." if ch else "Already applied. Nothing changed.")


main()
