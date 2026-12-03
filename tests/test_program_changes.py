# Instrument changes inside a piece (v22ze-336).  Files are written to a temporary folder.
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
