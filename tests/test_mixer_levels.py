# Mixer levels, the file's volume / expression / bends, "Bring out the voice" (v22ze-331).  Files written here.
import os, subprocess, sys, tempfile, unittest
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import mido
import theory as th
import audio_backend as ab
import gui


def cc(t, c, v, ch=0):
    return NS(tick=t, msg=mido.Message("control_change", channel=ch, control=c, value=v))


def bend(t, p, ch=0):
    return NS(tick=t, msg=mido.Message("pitchwheel", channel=ch, pitch=p))


class Rules(unittest.TestCase):
    def test_reference_and_scaling(self):
        ev = [cc(0, 7, 127), cc(960, 7, 77), cc(0, 11, 101)]
        self.assertEqual(th.volume_reference(ev), 127)
        self.assertIsNone(th.volume_reference([cc(0, 11, 5)]))
        self.assertEqual(th.scaled_volume(77, 127, 127), 77)
        self.assertEqual(th.scaled_volume(127, 40, 127), 40)
        self.assertEqual(th.scaled_volume(64, 64, 128), 32)
        self.assertEqual(th.scaled_volume(50, 90, None), 90)
        self.assertEqual(th.scaled_volume(0, 90, 0), 90)
        self.assertEqual(th.scaled_volume(100, 127, 50), 127)    # never past full

    def test_controls_and_bend_range(self):
        ev = [cc(5, 101, 0), cc(5, 100, 0), cc(6, 6, 12), cc(7, 99, 1), cc(7, 98, 8), cc(8, 6, 99),
              cc(9, 11, 80), bend(10, -500), cc(11, 10, 3)]
        self.assertEqual(th.playback_controls(ev),
                         [(6, "range", 12), (9, "expr", 80), (10, "bend", -500)])   # a vendor's own setting is not a range

    def test_chase(self):
        c = [(0, "vol", 90), (10, "bend", 100), (20, "vol", 50), (30, "vol", 70)]
        self.assertEqual(th.chase_controls(c, 30), {"vol": 50, "bend": 100})
        self.assertEqual(th.chase_controls(c, 0), {})

    def test_fluidsynth_gets_bends(self):
        got = []
        s = NS(pitch_bend=lambda ch, v: got.append((ch, v)))
        ab.FluidSynthBackend(s, 1).send(mido.Message("pitchwheel", channel=3, pitch=-8192))
        self.assertEqual(got, [(3, -8192)])


def write(path, type0=False):
    mid = mido.MidiFile(type=0 if type0 else 1, ticks_per_beat=480)

    def track(name, ch, msgs, pitch):
        t = mido.MidiTrack()
        if name:
            t.append(mido.MetaMessage("track_name", name=name, time=0))
        prev = 0
        notes = [(i * 480, mido.Message("note_on", channel=ch, note=pitch, velocity=80)) for i in range(8)]
        notes += [(i * 480 + 400, mido.Message("note_off", channel=ch, note=pitch)) for i in range(8)]
        for tick, m in sorted(msgs + notes, key=lambda x: x[0]):
            t.append(m.copy(time=tick - prev))
            prev = tick
        mid.tracks.append(t)

    def C(t, ch, c, v):
        return (t, mido.Message("control_change", channel=ch, control=c, value=v))
    if type0:
        track(None, 0, [C(0, 0, 7, 90), (100, mido.Message("pitchwheel", channel=0, pitch=700))], 60)
    else:
        track("Voice", 0, [C(0, 0, 7, 127), C(1920, 0, 7, 64), C(0, 0, 11, 101),
                           (960, mido.Message("pitchwheel", channel=0, pitch=2000))], 72)
        track("Backing", 1, [C(0, 1, 7, 100), C(2400, 1, 7, 80)], 48)
    mid.save(path)


class Files(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.a, self.b = os.path.join(self.d, "a.mid"), os.path.join(self.d, "b.mid")

    def sevens(self, song, i):
        return [(e.tick, e.msg.value) for e in song.tracks[i].events if getattr(e.msg, "control", None) == 7]

    def test_the_slider_starts_at_the_loudest_level(self):
        write(self.a)
        self.assertEqual([t.volume for t in gui.Song.from_mid(self.a).tracks], [127, 100])

    def test_saving_keeps_the_levels_and_the_changes(self):
        write(self.a)
        s = gui.Song.from_mid(self.a)
        s.tracks[0].volume, s.tracks[1].volume = 100, 40
        s.to_mid(self.b)
        r = gui.Song.from_mid(self.b)
        self.assertEqual([t.volume for t in r.tracks], [100, 40])
        self.assertEqual(self.sevens(r, 0), [(0, 100), (1920, 50)])
        self.assertEqual(self.sevens(r, 1), [(0, 40), (2400, 32)])
        for _ in range(3):                                       # saving again and again changes nothing
            r.to_mid(self.b)
            r = gui.Song.from_mid(self.b)
        self.assertEqual(self.sevens(r, 0), [(0, 100), (1920, 50)])

    def test_a_changed_channel_takes_its_settings_along(self):
        write(self.a)
        s = gui.Song.from_mid(self.a)
        s.tracks[0].channel = 5
        s.to_mid(self.b)
        r = gui.Song.from_mid(self.b)
        self.assertEqual({e.msg.channel for e in r.tracks[0].events if hasattr(e.msg, "channel")}, {5})

    def test_single_track_file_keeps_bends(self):
        write(self.a, type0=True)
        s = gui.Song.from_mid(self.a)
        s.to_mid(self.b)
        r = gui.Song.from_mid(self.b)
        self.assertIn(700, [e.msg.pitch for e in r.tracks[0].events if e.msg.type == "pitchwheel"])


COMMON = """
import sys, os, tempfile, time
sys.path.insert(0, ROOT); sys.path.insert(0, ROOT + "/tests")
os.environ["HOME"] = tempfile.mkdtemp()
import mido, gui
import test_mixer_levels as T
d = tempfile.mkdtemp(); T.write(d + "/a.mid")
song = gui.Song.from_mid(d + "/a.mid")
sent = []
gui._send_raw = lambda s, a, b=0: sent.append((s, a, b))
def values(ch, control):
    return [b for s, a, b in sent if s == 0xB0 | ch and a == control]
def bends(ch):
    return [((b << 7) | a) - 8192 for s, a, b in sent if s == 0xE0 | ch]
tr = gui.Transport(song)
tr.speed = 8.0
def run(start=0):
    del sent[:]
    tr.position_ticks = start
    tr.play()
    tr._thread.join(10)
"""


class Playback(unittest.TestCase):
    def run_code(self, body):
        code = ("ROOT = %r\n" % ROOT) + COMMON + body
        r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=60)
        if r.returncode == 77:
            self.skipTest("not available")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_follows_the_file_within_the_slider(self):
        self.run_code("""
song.tracks[0].volume = 64
run()
assert values(0, 7)[0] == 64 and values(0, 7)[-1] == 32, values(0, 7)
assert 101 in values(0, 11) and values(0, 11)[-1] == 127, values(0, 11)     # put back at the end
assert 2000 in bends(0) and bends(0)[-1] == 0, bends(0)
assert values(1, 7)[-1] == 80, values(1, 7)
""")

    def test_starting_in_the_middle(self):
        self.run_code("""
run(2400)
assert set(values(0, 7)) == {64}, values(0, 7)               # the change at 1920 is already in force
assert values(0, 11)[0] == 101 and bends(0)[0] == 2000, (values(0, 11), bends(0))
assert values(1, 7)[0] == 100 and values(1, 7)[-1] == 80, values(1, 7)
""")

    def test_slider_while_playing(self):
        self.run_code("""
tr.speed = 1.0
tr.play(); time.sleep(0.3)
song.tracks[1].volume = 20; tr.set_level(song.tracks[1])
assert values(1, 7)[-1] == 20, values(1, 7)
tr.stop(); time.sleep(0.2)
n = len(sent); tr.set_level(song.tracks[1]); assert len(sent) == n      # nothing is sent when stopped
""")

    def test_background_slider(self):
        self.run_code("""
import types
song.tracks[0].lyric_voice = True
song.tracks[0].volume = 90
app = types.SimpleNamespace(song=song, transport=tr, _mixer_pane=None)
app.setbg = types.MethodType(gui.MidisoftStudio._set_background, app)
assert gui.background_percent(song) == 100
app.setbg(100)
assert [t.volume for t in song.tracks] == [90, 100]          # nothing to undo
app.setbg(60)
assert [t.volume for t in song.tracks] == [127, 60] and gui.voice_forward_on(song)
assert gui.background_percent(song) == 60
app.setbg(30)
assert [t.volume for t in song.tracks] == [127, 30]          # 30% of its own level, not of 60%
song.tracks[1].volume = 50                                   # moved by hand
app.setbg(40)
assert [t.volume for t in song.tracks] == [127, 20]
app.setbg(0)
assert [t.volume for t in song.tracks] == [127, 0]
app.setbg(100)
assert [t.volume for t in song.tracks] == [90, 50] and not gui.voice_forward_on(song)
assert gui.background_percent(song) == 100
""")


if __name__ == "__main__":
    unittest.main()
