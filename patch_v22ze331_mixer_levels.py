"""v22ze-331: Mixer levels, the file's own volume changes, and "Bring out the voice".
  - Saving keeps the Mixer levels.  (A volume stored in the file used to win, so the level came back as before.)
  - A Mixer slider now works while the music plays.
  - Playback follows the file's volume changes, expression and pitch bends (with the file's bend range), also when it
    starts in the middle.  A track's slider is its loudest level; the file's volume changes rise and fall within it.
    The built-in FluidSynth now plays pitch bends too.
  - A file saved in the single-track format keeps its pitch bends (they were dropped).
  - "Bring out the voice" (Mixer, and the Lyrics window): the singing track to full volume, the others to 60% of their
    level.  Pressing again restores them; a slider you moved in between is left where you put it.
Run from the repo root (after 330):  python3 patch_v22ze331_mixer_levels.py
"""
import sys, os

TEST = r'''# Mixer levels, the file's volume / expression / bends, "Bring out the voice" (v22ze-331).  Files written here.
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

    def test_bring_out_the_voice(self):
        self.run_code("""
import types
song.tracks[0].lyric_voice = True
song.tracks[0].volume = 90
app = types.SimpleNamespace(song=song, transport=tr, _mixer_pane=None)
app.toggle = types.MethodType(gui.MidisoftStudio._toggle_voice_forward, app)
app.toggle()
assert [t.volume for t in song.tracks] == [127, 60] and gui.voice_forward_on(song)
app.toggle()
assert [t.volume for t in song.tracks] == [90, 100] and not gui.voice_forward_on(song)
app.toggle()
song.tracks[1].volume = 33                                   # moved by hand
app.toggle()
assert [t.volume for t in song.tracks] == [90, 33]
""")


if __name__ == "__main__":
    unittest.main()
'''

THEORY = '''

# ---- v22ze-331: the file's volume, expression and pitch bends ---------------------------------------------------------
def volume_reference(events):
    """The loudest channel volume (controller 7) a track's events set, or None when they set none."""
    values = [e.msg.value for e in events if e.msg.type == "control_change" and e.msg.control == 7]
    return max(values) if values else None


def scaled_volume(value, level, reference):
    """The volume to send where the file says `value`, for a track whose slider stands at `level` (its loudest level)."""
    if not reference:
        return level
    return max(0, min(127, int(round(value * level / float(reference)))))


def playback_controls(events):
    """[(tick, kind, value)] in order: "vol" (controller 7), "expr" (11), "bend" (-8192..8191) and "range" (the bend
    range in semitones: controller 6 while registered parameter 0,0 is selected)."""
    out = []
    msb = lsb = None
    for e in sorted(events, key=lambda e: e.tick):
        m = e.msg
        if m.type == "pitchwheel":
            out.append((e.tick, "bend", m.pitch))
        elif m.type == "control_change":
            if m.control == 7:
                out.append((e.tick, "vol", m.value))
            elif m.control == 11:
                out.append((e.tick, "expr", m.value))
            elif m.control == 101:
                msb = m.value
            elif m.control == 100:
                lsb = m.value
            elif m.control in (98, 99):          # a maker's own parameter is selected: controller 6 is not the range
                msb = lsb = None
            elif m.control == 6 and msb == 0 and lsb == 0:
                out.append((e.tick, "range", m.value))
    return out


def chase_controls(controls, tick):
    """{kind: value} in force just before `tick`."""
    return {kind: value for t, kind, value in controls if t < tick}


VOICE_FORWARD_OTHERS = 0.6        # "Bring out the voice": the other tracks' share of their level (maintainer's judgment)
'''

GUI_HELPERS = '''def voice_forward_on(song):   # v22ze-331
    return any(getattr(t, "volume_before_forward", None) for t in song.tracks)


class Transport:
    def __init__(self, song: Song):
'''

TRANSPORT_METHODS = '''    # ── v22ze-331: volume, expression and pitch bends ────────────────────
    def _send_bend(self, ch, pitch):
        v = max(0, min(16383, int(pitch) + 8192))
        _send_raw(0xE0 | ch, v & 0x7F, v >> 7)

    def _send_bend_range(self, ch, semitones):
        for control, value in ((101, 0), (100, 0), (6, semitones), (101, 127), (100, 127)):
            _send_raw(0xB0 | ch, control, value)

    def _send_level(self, tr, value=None):
        """Send the track's volume; `value` is the file's own volume at this moment (None keeps the last one)."""
        ref = volume_reference(tr.events)
        if value is None:
            value = self._file_vol.get(id(tr), ref)
        else:
            self._file_vol[id(tr)] = value
        _send_raw(0xB0 | tr.channel, 7, tr.volume if value is None else scaled_volume(value, tr.volume, ref))

    def set_level(self, tr):
        """A Mixer slider moved: heard at once while playing."""
        if self._playing and id(tr) in self._file_vol:
            self._send_level(tr)

    def _control_timeline(self, tracks, start_t, t2s):
        """The (seconds, action) list that sets up each channel as it stands at `start_t` and follows the file after."""
        self._file_vol = {}
        self._bent = {}                       # channel -> True when its bend range was set (to be put back)
        out = []
        end = self.song.total_ticks()
        setup = {}
        for tr in tracks:
            controls = playback_controls(tr.events)
            ref = volume_reference(tr.events)
            now = chase_controls(controls, start_t)
            self._file_vol[id(tr)] = now.get("vol", ref)
            out.append((0.0, lambda t=tr: self._send_level(t)))
            ch = tr.channel
            state = setup.setdefault(ch, {})
            state.update((k, v) for k, v in now.items() if k != "vol")
            if any(k == "range" for _t, k, _v in controls):
                self._bent[ch] = True
            else:
                self._bent.setdefault(ch, False)
            for tick, kind, value in controls:
                if tick < start_t or tick > end:
                    continue
                if kind == "vol":
                    act = lambda t=tr, v=value: self._send_level(t, v)
                elif kind == "expr":
                    act = lambda c=ch, v=value: _send_raw(0xB0 | c, 11, v)
                elif kind == "bend":
                    act = lambda c=ch, v=value: self._send_bend(c, v)
                else:
                    act = lambda c=ch, v=value: self._send_bend_range(c, v)
                out.append((t2s(tick), act))
        first = []
        for ch, state in setup.items():
            first.append((0.0, lambda c=ch, v=state.get("expr", 127): _send_raw(0xB0 | c, 11, v)))
            if self._bent.get(ch):
                first.append((0.0, lambda c=ch, v=state.get("range", 2): self._send_bend_range(c, v)))
            first.append((0.0, lambda c=ch, v=state.get("bend", 0): self._send_bend(c, v)))
        return first + out

    def _reset_controls(self):
        """After playback: nothing stays bent or turned down for the next piece or for playing live."""
        bent, self._bent = getattr(self, "_bent", {}), {}
        for ch, ranged in bent.items():
            _send_raw(0xB0 | ch, 11, 127)
            self._send_bend(ch, 0)
            if ranged:
                self._send_bend_range(ch, 2)

    def _all_sounds_off(self):
'''

APP_METHODS = '''    def _toggle_voice_forward(self):   # v22ze-331
        """The singing track to full volume and the others down; pressing again restores what was not moved by hand."""
        song = self.song
        playing = [t for t in song.tracks if t.notes]
        if voice_forward_on(song):
            for t in song.tracks:
                saved = getattr(t, "volume_before_forward", None)
                if saved:
                    if t.volume == saved[1]:
                        t.volume = saved[0]
                    del t.volume_before_forward
        else:
            if not any(getattr(t, "lyric_voice", False) for t in playing):
                messagebox.showinfo("Bring out the voice", "No singing track was found in this piece. It is found "
                                    "when you open a file with lyrics.", parent=self.root)
                return
            for t in playing:
                new = 127 if getattr(t, "lyric_voice", False) else int(round(t.volume * VOICE_FORWARD_OTHERS))
                t.volume_before_forward = (t.volume, new)
                t.volume = new
        song.modified = True
        for t in playing:
            self.transport.set_level(t)
        try:
            if self._mixer_pane is not None:
                self._mixer_pane.refresh()
        except Exception as e:
            print("[Mixer] could not refresh:", e)

    def _open_lyrics_view(self):   # v22ze-329
'''


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


def refuse(msg):
    print("REFUSED: " + msg + "  Nothing changed."); sys.exit(1)


PENDING = {}                                    # path -> (crlf, new text); written only when every edit has succeeded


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
    files = ("gui.py", "sys_platform.py", "theory.py", "midi_io.py", "audio_backend.py", "docs/USER_GUIDE.md",
             "docs/MAINTAINING.md")
    for f in files:
        if not os.path.exists(f):
            refuse("run this from the repo root (missing %s)" % f)
    if "def find_voice_track(" not in rd("theory.py")[1]:
        refuse("build 330 (voice under the words) must be applied first.")
    before = {f: rd(f)[1] for f in files}
    edit("sys_platform.py", [
        ('APP_VERSION = "22ze-330"', 'APP_VERSION = "22ze-331"', 'APP_VERSION = "22ze-331"'),
    ])
    crlf, t = get("theory.py")
    if "def volume_reference(" not in t:
        PENDING["theory.py"] = (crlf, t.rstrip("\n") + "\n" + THEORY)
    edit("audio_backend.py", [
        ("    def program(self, ch: int, prog: int, bank: int = 0) -> None:\n        raise NotImplementedError\n",
         "    def program(self, ch: int, prog: int, bank: int = 0) -> None:\n        raise NotImplementedError\n\n"
         "    def pitch_bend(self, ch: int, pitch: int) -> None:   # v22ze-331: -8192..8191\n"
         "        raise NotImplementedError\n",
         "def pitch_bend(self, ch: int, pitch: int)"),
        ('        elif t == "program_change":\n            self.program(msg.channel, msg.program)\n'
         "        # other message types (pitchwheel, sysex ...) are ignored, exactly\n"
         "        # as midi_io._send() does today.\n",
         '        elif t == "program_change":\n            self.program(msg.channel, msg.program)\n'
         '        elif t == "pitchwheel":          # v22ze-331\n            self.pitch_bend(msg.channel, msg.pitch)\n'
         "        # other message types (aftertouch, sysex ...) are ignored\n",
         "self.pitch_bend(msg.channel, msg.pitch)"),
        ('        self._out("program_change", channel=ch, program=prog)\n',
         '        self._out("program_change", channel=ch, program=prog)\n\n'
         "    def pitch_bend(self, ch, pitch):\n"
         '        self._out("pitchwheel", channel=ch, pitch=pitch)\n',
         'self._out("pitchwheel", channel=ch, pitch=pitch)'),
        ("    def set_master_volume(self, level: float) -> bool:\n        \"\"\"0.0-1.0 maps",
         "    def pitch_bend(self, ch, pitch):\n        self._synth.pitch_bend(ch, pitch)\n\n"
         "    def set_master_volume(self, level: float) -> bool:\n        \"\"\"0.0-1.0 maps",
         "self._synth.pitch_bend(ch, pitch)"),
    ])
    edit("midi_io.py", [
        ('        elif t == 0xC0:\n            _send(mido.Message("program_change", channel=c, program=d1))\n',
         '        elif t == 0xC0:\n            _send(mido.Message("program_change", channel=c, program=d1))\n'
         '        elif t == 0xE0:   # v22ze-331: d1, d2 = low and high 7 bits\n'
         '            _send(mido.Message("pitchwheel", channel=c, pitch=((d2 << 7) | d1) - 8192))\n',
         "elif t == 0xE0:   # v22ze-331"),
    ])
    edit("gui.py", [
        ("    VOICE,\n", "    VOICE,\n    VOICE_FORWARD_OTHERS,\n    chase_controls,\n    playback_controls,\n"
         "    scaled_volume,\n    volume_reference,\n", "    volume_reference,\n"),
        # loading
        ("        _attach_lyrics(song, mid)   # v22ze-328\n",
         "        for _t331 in song.tracks:   # v22ze-331: the slider is the track's loudest level\n"
         "            _ref = volume_reference(_t331.events)\n"
         "            if _ref is not None:\n"
         "                _t331.volume = _ref\n"
         "        _attach_lyrics(song, mid)   # v22ze-328\n",
         "for _t331 in song.tracks:"),
        ('                    if msg.control == 7:\n                        ch_tracks[ch].volume = msg.value\n'
         '                    ch_tracks[ch].events.append(MidiEvent(abs_t, msg))\n',
         '                    if msg.control == 7:\n                        ch_tracks[ch].volume = msg.value\n'
         '                    ch_tracks[ch].events.append(MidiEvent(abs_t, msg))\n'
         '                elif msg.type == "pitchwheel":   # v22ze-331: was dropped from single-track files\n'
         '                    ch_tracks[ch].events.append(MidiEvent(abs_t, msg))\n',
         "was dropped from single-track files"),
        # saving
        ('                    evs.append((e.tick, e.msg))\n            evs.sort(key=lambda x: x[0])\n',
         '                    m = e.msg   # v22ze-331: the file\'s volume changes follow the slider and the channel\n'
         '                    if m.type == "control_change" and m.control == 7:\n'
         '                        m = m.copy(value=scaled_volume(m.value, tr.volume, ref331))\n'
         '                    if m.type in ("control_change", "pitchwheel", "aftertouch", "polytouch"):\n'
         '                        m = m.copy(channel=tr.channel)\n'
         '                    evs.append((e.tick, m))\n'
         '            if any(e.tick == 0 and e.msg.type == "control_change" and e.msg.control == 7 for e in tr.events):\n'
         '                del evs[1]      # the file sets the volume at the start itself (scaled above)\n'
         '            evs.sort(key=lambda x: x[0])\n',
         "the file sets the volume at the start itself"),
        ("            merged = _sound_list(tr.notes, match_score)\n",
         "            merged = _sound_list(tr.notes, match_score)\n            ref331 = volume_reference(tr.events)\n",
         "ref331 = volume_reference(tr.events)"),
        # the score copy keeps what "Bring out the voice" needs
        ("            out_tr.solo = tr.solo\n",
         "            out_tr.solo = tr.solo\n"
         "            if getattr(tr, \"volume_before_forward\", None):   # v22ze-331\n"
         "                out_tr.volume_before_forward = tr.volume_before_forward\n",
         "out_tr.volume_before_forward"),
        # playback
        ("class Transport:\n    def __init__(self, song: Song):\n", GUI_HELPERS, "def voice_forward_on(song):"),
        ("    def _all_sounds_off(self):\n", TRANSPORT_METHODS, "def _control_timeline(self"),
        ("            timeline.append((0.0, lambda c=ch, v=tr.volume: _send_raw(0xB0 | c, 7, v)))\n", "",
         "timeline = self._control_timeline("),
        ("        timeline = []\n        has_solo = any(t.solo for t in song.tracks)\n"
         "        for tr in song.tracks:\n            if tr.mute:\n                continue\n"
         "            if has_solo and not tr.solo:\n                continue\n            ch = tr.channel\n",
         "        has_solo = any(t.solo for t in song.tracks)\n"
         "        timeline = self._control_timeline(   # v22ze-331: first, so a setting comes before a note at its time\n"
         "            [t for t in song.tracks if not t.mute and (t.solo or not has_solo)], start_t, t2s)\n"
         "        for tr in song.tracks:\n            if tr.mute:\n                continue\n"
         "            if has_solo and not tr.solo:\n                continue\n            ch = tr.channel\n",
         "timeline = self._control_timeline("),
        ("            self._clock = None  # v22ze-166\n",
         "            try:   # v22ze-331\n"
         "                self._reset_controls()\n"
         "            except Exception as e:\n"
         "                print(\"[Transport] could not reset the controls:\", e)\n"
         "            self._clock = None  # v22ze-166\n",
         "self._reset_controls()\n            except"),
        # Mixer
        ("                    self.app.song.tracks[idx].volume = v.get()\n"
         "                    self.app.song.modified = True\n",
         "                    self.app.song.tracks[idx].volume = v.get()\n"
         "                    self.app.song.modified = True\n"
         "                    self.app.transport.set_level(self.app.song.tracks[idx])   # v22ze-331\n",
         "self.app.transport.set_level(self.app.song.tracks[idx])"),
        ("        for i, tr, display_name in _visible:\n"
         "            col = tk.Frame(fr, bg=\"#16213e\", relief=tk.RAISED, bd=1, padx=4, pady=4)\n",
         "        if any(getattr(t, \"lyric_voice\", False) for _i, t, _n in _visible):   # v22ze-331\n"
         "            _on = voice_forward_on(self.app.song)\n"
         "            tk.Button(fr, text=\"Normal\\nbalance\" if _on else \"Bring out\\nthe voice\",\n"
         "                      font=(\"TkDefaultFont\", fnt_b, \"bold\"),\n"
         "                      command=lambda: self.after_idle(self.app._toggle_voice_forward)\n"
         "                      ).pack(side=tk.LEFT, padx=(4, 6), pady=4, anchor=\"n\")\n"
         "        for i, tr, display_name in _visible:\n"
         "            col = tk.Frame(fr, bg=\"#16213e\", relief=tk.RAISED, bd=1, padx=4, pady=4)\n",
         "command=lambda: self.after_idle(self.app._toggle_voice_forward)"),
        # Lyrics window
        ('        tk.Label(tb, text="   Space plays or stops.  Left and Right move one measure.",\n',
         '        self._voice_btn = tk.Button(tb, text="Bring out the voice", takefocus=0,   # v22ze-331\n'
         '                                    command=lambda: self.app._toggle_voice_forward())\n'
         '        self._voice_btn.pack(side=tk.LEFT, padx=(14, 2), pady=2)\n'
         '        tk.Label(tb, text="   Space plays or stops.  Left and Right move one measure.",\n',
         "self._voice_btn = tk.Button("),
        ("        cur = karaoke_current(self._ticks, self._position())\n",
         "        label = \"Normal balance\" if voice_forward_on(self.app.song) else \"Bring out the voice\"\n"
         "        if self._voice_btn.cget(\"text\") != label:   # v22ze-331\n"
         "            self._voice_btn.configure(text=label)\n"
         "        cur = karaoke_current(self._ticks, self._position())\n",
         "self._voice_btn.configure(text=label)"),
        ("    def _open_lyrics_view(self):   # v22ze-329\n", APP_METHODS, "def _toggle_voice_forward(self):"),
    ])
    edit("docs/USER_GUIDE.md", [
        ("- **The singing line**:",
         "- **Bring out the voice** (a button in the Mixer and in the Lyrics window, for a file with a singing track): sets "
         "the singing track to full volume and the other tracks to 60% of their level. Press it again (**Normal balance**) "
         "to go back; a slider you moved in between stays where you put it. Saving keeps the levels you hear.\n"
         "- **Volume**: a Mixer slider works while the music plays and is saved with the file. It sets the track's loudest "
         "level. Playback also follows the volume changes, expression and pitch bends stored in the file, within that "
         "level.\n"
         "- **The singing line**:",
         "- **Bring out the voice**"),
    ])
    edit("docs/MAINTAINING.md", [
        ("The singing line (v22ze-330):",
         "Levels (v22ze-331): `Track.volume` = the loudest level; `theory.volume_reference` is read from the unchanged\n"
         "events, so playback and `to_mid` scale each controller 7 by volume/reference. `Transport._control_timeline`\n"
         "chases and sends 7, 11, pitch bend and bend range (RPN 0,0); `_reset_controls` puts 11, bend and range back.\n"
         "Not played: pan, reverb, chorus, modulation, mid-song instrument changes (also lost on save, open).\n"
         "The singing line (v22ze-330):",
         "Levels (v22ze-331):"),
    ])
    changed = {f: v for f, v in PENDING.items() if v[1] != before[f]}
    for f, (crlf, t) in changed.items():
        wr(f, t, crlf)
    test = os.path.join("tests", "test_mixer_levels.py")
    if not os.path.exists(test) or rd(test)[1] != TEST:
        wr(test, TEST, False)
        changed[test] = None
    import py_compile
    for f in ("gui.py", "theory.py", "sys_platform.py", "midi_io.py", "audio_backend.py", test):
        py_compile.compile(f, doraise=True)
    print("Done." if changed else "Already applied. Nothing changed.")


main()
