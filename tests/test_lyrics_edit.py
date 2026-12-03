# Editing lyrics (v22ze-337).  Window checks run in a separate process and are skipped when there is no display.
# Named to sort after test_gui, which mocks Tk before gui is imported.
import os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import mido
import theory as th
import gui

NOTES = [(0, 480), (480, 480), (960, 480), (1440, 1440), (2880, 480), (3360, 480)]
WORDS = ["Hel", "lo ", "my ", "dear ", "old", "friend "]


def write(path, karaoke=False):
    """A singing line (Voice) with six words, and a bass.  karaoke: the words are text events in the first track."""
    mid = mido.MidiFile(type=1, ticks_per_beat=480)
    cond = mido.MidiTrack()
    cond.append(mido.MetaMessage("track_name", name="Words" if karaoke else "Conductor", time=0))
    cond.append(mido.MetaMessage("set_tempo", tempo=500000, time=0))
    if karaoke:
        cond.append(mido.MetaMessage("text", text="@KMIDI KARAOKE FILE", time=0))
        cond.append(mido.MetaMessage("text", text="@TSong", time=0))
        last = 0
        for (st, _d), w in zip(NOTES, WORDS):
            cond.append(mido.MetaMessage("text", text=("\\" if st == 0 else "") + w, time=st - last))
            last = st
    mid.tracks.append(cond)
    v = mido.MidiTrack()
    v.append(mido.MetaMessage("track_name", name="Voice", time=0))
    v.append(mido.Message("program_change", channel=1, program=54, time=0))
    ev = []
    for (st, du), w in zip(NOTES, WORDS):
        ev.append((st, 1, mido.Message("note_on", note=64, velocity=80, channel=1)))
        if not karaoke:
            ev.append((st, 0, mido.MetaMessage("lyrics", text=w)))
        ev.append((st + du, 0, mido.Message("note_off", note=64, velocity=0, channel=1)))
    ev.sort(key=lambda e: (e[0], e[1]))
    last = 0
    for tick, _o, m in ev:
        v.append(m.copy(time=tick - last))
        last = tick
    mid.tracks.append(v)
    b = mido.MidiTrack()
    b.append(mido.MetaMessage("track_name", name="Bass", time=0))
    b.append(mido.Message("program_change", channel=2, program=33, time=0))
    for i in range(4):
        b.append(mido.Message("note_on", channel=2, note=40, velocity=80, time=0))
        b.append(mido.Message("note_off", channel=2, note=40, velocity=0, time=960))
    mid.tracks.append(b)
    mid.save(path)


def voice_index(song):
    return next(i for i, t in enumerate(song.tracks) if t.name == "Voice")


def lyric_events(path):
    out = []
    for tr in mido.MidiFile(path).tracks:
        for m in tr:
            if m.type == "lyrics":
                out.append(m.text)
    return out


def words(song):
    return [(t, x, j, n) for t, x, j, n in song.lyrics.syllables]


class Text(unittest.TestCase):
    def test_parse(self):
        items = th.parse_lyric_text("Hel-lo my _ dear\nev-ery-bod-y")
        self.assertEqual([(k, t, j) for k, t, j, _n in items],
                         [("syl", "Hel", True), ("syl", "lo", False), ("syl", "my", False), ("hold", "", False),
                          ("syl", "dear", False), ("syl", "ev", True), ("syl", "ery", True), ("syl", "bod", True),
                          ("syl", "y", False)])
        self.assertEqual([n for k, _t, _j, n in items if k == "syl"], [True, False, False, False, True, False, False, False])

    def test_trailing_hyphen_escape_and_underscore(self):
        items = th.parse_lyric_text("sing- ing well\\-known to_you")
        self.assertEqual([(t, j) for k, t, j, _n in items], [("sing", True), ("ing", False), ("well-known", False),
                                                             ("to you", False)])

    def test_fit_on_the_notes(self):
        syl, extra, left = th.fit_lyrics(th.parse_lyric_text("a _ b c d"), [0, 480, 960, 1440])
        self.assertEqual([(t, x) for t, x, _j, _n in syl], [(0, "a"), (960, "b"), (1440, "c")])
        self.assertEqual((extra, left), (1, 0))
        syl, extra, left = th.fit_lyrics(th.parse_lyric_text("a b"), [0, 480, 960])
        self.assertEqual((len(syl), extra, left), (2, 0, 1))

    def test_a_chord_counts_as_one_note(self):
        self.assertEqual(th.track_onsets([0, 3, 480, 480, 960], 480), [0, 480, 960])

    def test_the_box_text_reads_back_as_the_same_words(self):
        syl = [(0, "Hel", True, True), (480, "lo", False, False), (960, "my-way", False, False),
               (1440, "ing to", False, True)]
        on = [0, 480, 720, 960, 1440]
        text, left = th.lyric_text_for_notes(syl, on, 480)
        self.assertEqual(text, "Hel-lo _ my\\-way\ning_to")
        self.assertEqual(left, 0)
        back, extra, _l = th.fit_lyrics(th.parse_lyric_text(text), on)
        self.assertEqual(extra, 0)
        self.assertEqual(back, syl)


class Apply(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        self.a, self.b = os.path.join(d, "a.mid"), os.path.join(d, "b.mid")

    def new_words(self, s):
        on = th.track_onsets([n.tick for n in s.tracks[voice_index(s)].notes], s.ticks_per_beat)
        syl, _e, _l = th.fit_lyrics(th.parse_lyric_text("Good-bye my dear\nold friend"), on)
        return syl

    def test_new_words_are_saved_and_read_back(self):
        write(self.a)
        s = gui.Song.from_mid(self.a)
        syl = self.new_words(s)
        gui._apply_lyrics(s, syl, voice_index(s))
        self.assertEqual(words(s), syl)
        s.to_mid(self.b)
        self.assertEqual(lyric_events(self.b), ["\\Good", "bye ", "my ", "dear ", "\\old ", "friend "])   # the old ones are gone
        r = gui.Song.from_mid(self.b)
        self.assertEqual(words(r), syl)

    def test_undo_and_redo(self):
        write(self.a)
        s = gui.Song.from_mid(self.a)
        old = words(s)
        act = gui._apply_lyrics(s, self.new_words(s), voice_index(s))
        gui._lyrics_restore(s, act.before)
        s.to_mid(self.b)
        self.assertEqual(words(gui.Song.from_mid(self.b)), old)
        gui._lyrics_restore(s, act.after)
        s.to_mid(self.b)
        self.assertEqual(words(gui.Song.from_mid(self.b)), self.new_words(s))

    def test_accents_and_other_scripts(self):
        write(self.a)
        s = gui.Song.from_mid(self.a)
        on = th.track_onsets([n.tick for n in s.tracks[voice_index(s)].notes], s.ticks_per_beat)
        syl, _e, _l = th.fit_lyrics(th.parse_lyric_text("Se-ñor Ñandú 日本 你好 café à"), on)
        gui._apply_lyrics(s, syl, voice_index(s))
        s.to_mid(self.b)
        self.assertEqual(words(gui.Song.from_mid(self.b)), syl)

    def test_removing_the_words(self):
        write(self.a)
        s = gui.Song.from_mid(self.a)
        gui._apply_lyrics(s, [], voice_index(s))
        self.assertIsNone(s.lyrics)
        s.to_mid(self.b)
        self.assertEqual(lyric_events(self.b), [])
        self.assertFalse(any(getattr(t, "lyric_voice", False) for t in s.tracks))

    def test_a_karaoke_file_keeps_its_header_and_loses_its_old_words(self):
        write(self.a, karaoke=True)
        s = gui.Song.from_mid(self.a)
        self.assertEqual(s.lyrics.kind, "text")
        syl = self.new_words(s)
        gui._apply_lyrics(s, syl, voice_index(s))
        s.to_mid(self.b)
        texts = [m.text for tr in mido.MidiFile(self.b).tracks for m in tr if m.type == "text"]
        self.assertIn("@KMIDI KARAOKE FILE", texts)
        self.assertFalse([x for x in texts if x in ("lo ", "my ", "dear ", "friend ", "\\Hel")])
        r = gui.Song.from_mid(self.b)
        self.assertEqual(words(r), syl)

    def test_words_on_a_piece_that_had_none(self):
        write(self.a)
        s = gui.Song.from_mid(self.a)
        gui._apply_lyrics(s, [], voice_index(s))
        s.to_mid(self.a)
        s2 = gui.Song.from_mid(self.a)
        self.assertIsNone(s2.lyrics)
        syl = self.new_words(s2)
        gui._apply_lyrics(s2, syl, voice_index(s2))
        self.assertEqual(words(s2), syl)
        self.assertTrue(s2.tracks[voice_index(s2)].lyric_voice)


CODE = """
import sys, os, tempfile
sys.path.insert(0, ROOT); sys.path.insert(0, ROOT + "/tests")
os.environ["HOME"] = tempfile.mkdtemp()
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
import gui, midi_io
import test_lyrics_edit as T
gui._maybe_show_no_synth_dialog = midi_io._maybe_show_no_synth_dialog = lambda *a, **k: None
app = gui.MidisoftStudio(root)
d = tempfile.mkdtemp(); T.write(d + "/a.mid")
s = gui.Song.from_mid(d + "/a.mid")
app.song = s; app.transport.song = s
old = T.words(s)
app._edit_lyrics(); root.update()
ed = [w for w in app._open_windows if isinstance(w, gui.LyricsEditor)][0]
assert ed._text.get("1.0", "end").strip() == "Hel-lo my dear old-friend", repr(ed._text.get("1.0", "end"))
assert ed._tracks[ed._combo.current()][1].name == "Voice"
ed._text.delete("1.0", "end"); ed._text.insert("1.0", "Good-bye my dear\\nold friend"); root.update()
ed._update()
assert "6 syllables on 6 notes" in ed._status.cget("text"), ed._status.cget("text")
ed._apply(); root.update()
new = T.words(s)
assert [x[1] for x in new] == ["Good", "bye", "my", "dear", "old", "friend"], new
assert len(app._undo_stack) == 1
app._undo(); assert T.words(s) == old
app._redo(); assert T.words(s) == new
"""


class Window(unittest.TestCase):
    def test_the_edit_window(self):
        r = subprocess.run([sys.executable, "-I", "-c", ("ROOT = %r\n" % ROOT) + CODE], capture_output=True, text=True,
                           timeout=180)
        if r.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr[-1200:])


if __name__ == "__main__":
    unittest.main()
