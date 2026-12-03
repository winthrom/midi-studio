"""v22ze-336: instrument changes inside a piece are kept, played and saved.
Before: the program kept only the LAST instrument change of each track, played it from the first note, and wrote only
that one on Save.  (Belive.mid: a vocal track that goes Voice, Ocarina, Voice..., a percussion track that changes sound
three times, and a drum track that switches kit 66 times.)  Now:
  - a track's instrument is its opening one; every change is kept with its time;
  - playback follows the changes, and starting in the middle begins with the instrument in force there;
  - Save writes them back;
  - choosing an instrument by hand in the Mixer replaces all the changes in that track (it asks first).
Run from the repo root (after 335):  python3 patch_v22ze336_instrument_changes.py
"""
import sys, os

THEORY_CODE = '''

# ---- v22ze-336: instrument changes inside a piece -----------------------------------------------------------------------
def program_changes(events):
    """[(tick, program)] of the instrument changes among a track's events, in time order (two at one tick keep their
    order in the file, so the last one wins)."""
    out = [(e.tick, e.msg.program) for e in events if getattr(e.msg, "type", "") == "program_change"]
    out.sort(key=lambda x: x[0])
    return out


def program_at(events, first, tick):
    """The instrument in force at `tick`: the last change at or before it, else `first` (the opening instrument)."""
    prog = first
    for t, p in program_changes(events):
        if t > tick:
            break
        prog = p
    return prog
'''

TEST = r'''# Instrument changes inside a piece (v22ze-336).  Files are written to a temporary folder.
import os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import mido
import theory as th
import gui


def write(path, type0=False):
    """One part: program 40 from the start, 60 at the second bar, 70 at the third; a note every bar."""
    mid = mido.MidiFile(type=0 if type0 else 1, ticks_per_beat=480)
    ev = [(0, mido.Message("program_change", channel=0, program=40)),
          (1920, mido.Message("program_change", channel=0, program=60)),
          (3840, mido.Message("program_change", channel=0, program=70))]
    for i in range(3):
        ev.append((i * 1920, mido.Message("note_on", channel=0, note=60 + i, velocity=80)))
        ev.append((i * 1920 + 480, mido.Message("note_off", channel=0, note=60 + i, velocity=0)))
    ev.sort(key=lambda e: (e[0], 0 if e[1].type == "program_change" else 1))
    t = mido.MidiTrack()
    t.append(mido.MetaMessage("track_name", name="Pad", time=0))
    last = 0
    for tick, m in ev:
        t.append(m.copy(time=tick - last))
        last = tick
    mid.tracks.append(t)
    mid.save(path)


def changes_in(path):
    out = []
    for tr in mido.MidiFile(path).tracks:
        a = 0
        for m in tr:
            a += m.time
            if m.type == "program_change":
                out.append((a, m.channel, m.program))
    return out


class Rules(unittest.TestCase):
    def test_program_at(self):
        from types import SimpleNamespace as NS
        ev = [NS(tick=1920, msg=mido.Message("program_change", program=60)),
              NS(tick=0, msg=mido.Message("program_change", program=40)),
              NS(tick=5, msg=mido.Message("control_change", control=7, value=1))]
        self.assertEqual(th.program_changes(ev), [(0, 40), (1920, 60)])
        self.assertEqual(th.program_at(ev, 40, 0), 40)
        self.assertEqual(th.program_at(ev, 40, 1919), 40)
        self.assertEqual(th.program_at(ev, 40, 1920), 60)
        self.assertEqual(th.program_at([], 9, 5000), 9)


class Files(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        self.a, self.b = os.path.join(d, "a.mid"), os.path.join(d, "b.mid")

    def check(self, type0):
        write(self.a, type0)
        s = gui.Song.from_mid(self.a)
        self.assertEqual(s.tracks[0].program, 40)                       # the opening instrument, not the last
        self.assertEqual(th.program_changes(s.tracks[0].events), [(0, 40), (1920, 60), (3840, 70)])
        s.to_mid(self.b)
        self.assertEqual(changes_in(self.b), [(0, 0, 40), (1920, 0, 60), (3840, 0, 70)])   # kept; none doubled
        again = gui.Song.from_mid(self.b)
        self.assertEqual(th.program_changes(again.tracks[0].events), [(0, 40), (1920, 60), (3840, 70)])

    def test_changes_survive_a_save(self):
        self.check(False)

    def test_single_track_file_too(self):
        self.check(True)

    def test_a_track_with_no_change_gets_one_at_the_start(self):
        s = gui.Song()
        tr = gui.Track(name="X", channel=2, program=33)
        tr.notes.append(gui.MidiNote(0, 60, 80, 480, 2))
        s.tracks = [tr]
        s.to_mid(self.b)
        self.assertEqual(changes_in(self.b), [(0, 2, 33)])

    def test_choosing_an_instrument_replaces_the_changes(self):
        write(self.a)
        s = gui.Song.from_mid(self.a)
        gui._set_track_program(s.tracks[0], 19)
        s.to_mid(self.b)
        self.assertEqual(changes_in(self.b), [(0, 0, 19)])


COMMON = """
import sys, os, tempfile
sys.path.insert(0, ROOT); sys.path.insert(0, ROOT + "/tests")
os.environ["HOME"] = tempfile.mkdtemp()
import mido, gui
import test_program_changes as T
d = tempfile.mkdtemp(); T.write(d + "/a.mid")
song = gui.Song.from_mid(d + "/a.mid")
sent = []
gui._send_raw = lambda s, a, b=0: sent.append((s, a, b))
tr = gui.Transport(song)
tr.speed = 8.0
def run(start=0):
    del sent[:]
    tr.position_ticks = start
    tr.play()
    tr._thread.join(10)
    return [(s, a) for s, a, b in sent if s in (0xC0, 0x90)]
"""


class Playback(unittest.TestCase):
    def run_code(self, body):
        r = subprocess.run([sys.executable, "-I", "-c", ("ROOT = %r\n" % ROOT) + COMMON + body],
                           capture_output=True, text=True, timeout=90)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-800:])

    def test_the_instrument_changes_in_time(self):
        self.run_code("""
got = run(0)
want = [(0xC0, 40), (0x90, 60), (0xC0, 60), (0x90, 61), (0xC0, 70), (0x90, 62), (0xC0, 40)]   # the last one puts it back
assert got == want, got
""")

    def test_starting_in_the_middle_begins_with_the_instrument_in_force(self):
        self.run_code("""
got = run(2000)
assert got == [(0xC0, 60), (0xC0, 70), (0x90, 62), (0xC0, 40)], got
""")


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
    files = ("gui.py", "theory.py", "sys_platform.py", "docs/USER_GUIDE.md", "docs/MAINTAINING.md")
    for f in files:
        if not os.path.exists(f):
            refuse("run this from the repo root (missing %s)" % f)
    if "piece._tie_next = True" not in rd("gui.py")[1]:
        refuse("build 335 must be applied first.")
    before = {f: rd(f)[1] for f in files}
    edit("sys_platform.py", [('APP_VERSION = "22ze-335"', 'APP_VERSION = "22ze-336"', 'APP_VERSION = "22ze-336"')])

    crlf, t = get("theory.py")
    if "def program_changes(" not in t:
        PENDING["theory.py"] = (crlf, t.rstrip("\n") + "\n" + THEORY_CODE)

    edit("gui.py", [
        ("    collect_onsets,\n", "    collect_onsets,\n    program_changes,\n    program_at,\n", "    program_at,\n"),
        # reading: single-track file -- the opening instrument, and keep the changes
        ("                elif msg.type == \"program_change\":\n                    ch_prog[msg.channel] = msg.program\n",
         "                elif msg.type == \"program_change\":\n"
         "                    ch_prog.setdefault(msg.channel, msg.program)   # v22ze-336: the opening instrument\n",
         "the opening instrument\n"),
        ("                elif msg.type == \"pitchwheel\":   # v22ze-331: was dropped from single-track files\n"
         "                    ch_tracks[ch].events.append(MidiEvent(abs_t, msg))\n",
         "                elif msg.type == \"pitchwheel\":   # v22ze-331: was dropped from single-track files\n"
         "                    ch_tracks[ch].events.append(MidiEvent(abs_t, msg))\n"
         "                elif msg.type == \"program_change\":   # v22ze-336: every instrument change is kept\n"
         "                    ch_tracks[ch].events.append(MidiEvent(abs_t, msg))\n",
         "every instrument change is kept"),
        # reading: one part per track -- the opening instrument
        ("                    tr.notes.append(MidiNote(s, pitch, v, dur, ch))\n"
         "                if tr.notes or (tr.events and i > 0):\n",
         "                    tr.notes.append(MidiNote(s, pitch, v, dur, ch))\n"
         "                _pcs336 = program_changes(tr.events)   # v22ze-336: the opening instrument, not the last\n"
         "                if _pcs336:\n"
         "                    tr.program = _pcs336[0][1]\n"
         "                if tr.notes or (tr.events and i > 0):\n",
         "_pcs336 = program_changes(tr.events)"),
        # saving
        ("            evs = [\n"
         "                (\n"
         "                    0,\n"
         "                    mido.Message(\"program_change\", channel=tr.channel, program=tr.program, time=0),\n"
         "                ),\n"
         "                (\n",
         "            _pc336 = program_changes(tr.events)   # v22ze-336: the instrument changes inside the piece\n"
         "            evs = [] if (_pc336 and _pc336[0][0] == 0) else [\n"
         "                (\n"
         "                    0,\n"
         "                    mido.Message(\"program_change\", channel=tr.channel, program=tr.program, time=0),\n"
         "                ),\n"
         "            ]\n"
         "            _cc7_336 = len(evs)    # where the volume entry just below sits\n"
         "            evs += [\n"
         "                (\n",
         "_cc7_336 = len(evs)"),
        ("                if e.msg.type not in (\"set_tempo\", \"time_signature\", \"program_change\"):\n",
         "                if e.msg.type not in (\"set_tempo\", \"time_signature\"):   # v22ze-336: instrument changes stay\n",
         "instrument changes stay"),
        ("                    if m.type in (\"control_change\", \"pitchwheel\", \"aftertouch\", \"polytouch\"):\n",
         "                    if m.type in (\"control_change\", \"pitchwheel\", \"aftertouch\", \"polytouch\", \"program_change\"):\n",
         '"polytouch", "program_change"):'),
        ("                del evs[1]      # the file sets the volume at the start itself (scaled above)\n",
         "                del evs[_cc7_336]      # the file sets the volume at the start itself (scaled above)\n",
         "del evs[_cc7_336]"),
        ("            evs.sort(key=lambda x: x[0])\n            prev = 0\n",
         "            evs.sort(key=lambda x: (x[0], 0 if x[1].type == \"program_change\" else 1))   # v22ze-336: before a note\n"
         "            prev = 0\n",
         "before a note\n"),
        # a track's instrument set by hand
        ("def background_percent(song):   # v22ze-332\n",
         "def _set_track_program(tr, program):   # v22ze-336\n"
         "    \"\"\"Choose one instrument for a track: it replaces every instrument change inside the piece.\"\"\"\n"
         "    tr.program = program\n"
         "    tr.events = [e for e in tr.events if getattr(e.msg, \"type\", \"\") != \"program_change\"]\n"
         "\n\n"
         "def background_percent(song):   # v22ze-332\n",
         "def _set_track_program("),
        ("                    _tr = self.app.song.tracks[idx]\n"
         "                    _tr.program = GM_INSTRUMENTS.index(val)\n",
         "                    _tr = self.app.song.tracks[idx]\n"
         "                    _later = [p for t, p in program_changes(_tr.events) if t > 0]   # v22ze-336\n"
         "                    if _later and not messagebox.askyesno(\n"
         "                            \"Instrument\",\n"
         "                            \"This track changes instrument %d time%s during the piece.\\n\\n\"\n"
         "                            \"Choosing one instrument here replaces all of them.  Continue?\"\n"
         "                            % (len(_later), \"\" if len(_later) == 1 else \"s\")):\n"
         "                        v.set(GM_INSTRUMENTS[_tr.program])\n"
         "                        return\n"
         "                    _set_track_program(_tr, GM_INSTRUMENTS.index(val))\n",
         "_set_track_program(_tr, GM_INSTRUMENTS.index(val))"),
        # playback
        ("            timeline.append((0.0, lambda c=ch, pg=tr.program: _send_raw(0xC0 | c, pg)))\n",
         "            _pcs = program_changes(tr.events)   # v22ze-336: the instrument in force here, then each change\n"
         "            timeline.append((0.0, lambda c=ch, pg=program_at(tr.events, tr.program, start_t): _send_raw(0xC0 | c, pg)))\n"
         "            for _ptick, _pg in _pcs:\n"
         "                if _ptick > start_t:\n"
         "                    timeline.append((t2s(_ptick), lambda c=ch, pg=_pg: _send_raw(0xC0 | c, pg)))\n",
         "program_at(tr.events, tr.program, start_t)"),
        ("    def _all_sounds_off(self):\n",
         "    def _reset_programs(self):   # v22ze-336\n"
         "        \"\"\"After playback: each channel goes back to its track's opening instrument (for live playing).\"\"\"\n"
         "        for tr in self.song.tracks:\n"
         "            if any(t > 0 for t, _p in program_changes(tr.events)):\n"
         "                _send_raw(0xC0 | tr.channel, tr.program)\n"
         "\n"
         "    def _all_sounds_off(self):\n",
         "def _reset_programs(self):"),
        ("            except Exception as e:\n"
         "                print(\"[Transport] could not reset the controls:\", e)\n",
         "            except Exception as e:\n"
         "                print(\"[Transport] could not reset the controls:\", e)\n"
         "            try:   # v22ze-336\n"
         "                self._reset_programs()\n"
         "            except Exception as e:\n"
         "                print(\"[Transport] could not reset the instruments:\", e)\n",
         "self._reset_programs()"),
    ])

    edit("docs/USER_GUIDE.md", [
        ("- **Background** (a slider",
         "- **Instrument changes inside a piece**: when a file changes a track's instrument partway (a voice that turns into "
         "an ocarina and back, a drum track that switches kit), the program now keeps every change, plays them at the right "
         "moment (also when you start playing in the middle) and writes them back on Save. The Mixer shows the opening "
         "instrument. Choosing an instrument there replaces all the changes in that track, after asking.\n"
         "- **Background** (a slider",
         "**Instrument changes inside a piece**"),
    ])
    edit("docs/MAINTAINING.md", [
        ("The singing line (v22ze-330):",
         "Instrument changes (v22ze-336): `Track.program` is the OPENING instrument (was: the last); every program_change stays\n"
         "in `Track.events`.  `theory.program_changes/program_at`.  `to_mid` writes the tick-0 program only when the events have\n"
         "none at tick 0, and sorts a program change before a note at the same tick.  `Transport._run_body` sends the instrument\n"
         "in force at the start and each later change; `_reset_programs` restores the opening one after playback.\n"
         "`_set_track_program` (Mixer) drops all changes.  Tools that build new tracks from one (hand split, merge) still keep\n"
         "only the opening instrument -- known.\n"
         "The singing line (v22ze-330):",
         "Instrument changes (v22ze-336)"),
    ])
    changed = {f: v for f, v in PENDING.items() if v[1] != before[f]}
    for f, (cr, t) in changed.items():
        wr(f, t, cr)
    test = os.path.join("tests", "test_program_changes.py")
    if not os.path.exists(test) or rd(test)[1] != TEST:
        wr(test, TEST, False)
        changed[test] = None
    import py_compile
    for f in ("gui.py", "theory.py", "sys_platform.py", test):
        py_compile.compile(f, doraise=True)
    print("Done." if changed else "Already applied. Nothing changed.")


main()
