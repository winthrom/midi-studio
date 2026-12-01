# The singing line is put first, under the words (v22ze-330).  All files here are written by the test.
import os, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import mido
import theory as th
import gui

TUNE = [i * 480 for i in range(12)]


def cand(name, onsets, program=52, channel=0):
    return (name, program, channel, list(onsets))


class Finding(unittest.TestCase):
    def test_the_track_that_matches_the_words(self):
        tracks = [cand("Bass", [i * 960 for i in range(6)]), cand("Strings", [t + 240 for t in TUNE]),
                  cand("Track 3", TUNE)]
        self.assertEqual(th.find_voice_track(TUNE, tracks, 480), 2)

    def test_a_name_helps_when_two_fit(self):
        tracks = [cand("Flute", TUNE), cand("Voice solo", TUNE)]
        self.assertEqual(th.find_voice_track(TUNE, tracks, 480), 1)

    def test_chords_and_drums_are_not_a_voice(self):
        chords = [t for t in TUNE for _ in range(3)]
        tracks = [cand("Guitar", chords), cand("Drums", TUNE, channel=9)]
        self.assertIsNone(th.find_voice_track(TUNE, tracks, 480))

    def test_nothing_fits(self):
        tracks = [cand("Voice", [t + 240 for t in TUNE]), cand("Bass", [])]
        self.assertIsNone(th.find_voice_track(TUNE, tracks, 480))
        self.assertIsNone(th.find_voice_track([], tracks, 480))

    def test_the_hands_of_a_piano_part_stay_together(self):
        pair = [cand("Piano", TUNE, 0), cand("Piano", [i * 1920 for i in range(3)], 0)]
        self.assertIsNone(th.find_voice_track(TUNE, pair, 480))
        named = [cand("Piano right", TUNE, 0), cand("Piano left", [0], 0), cand("Pad", [0], 90)]
        self.assertIsNone(th.find_voice_track(TUNE, named, 480))
        three = [cand("Track 1", TUNE, 0), cand("Track 2", [0, 960], 0), cand("Track 3", [0, 1920], 0)]
        self.assertEqual(th.find_voice_track(TUNE, three, 480), 0)   # two piano tracks are left for the hands


def write(path, specs, words=True):
    """specs: [(track name, program, channel, [onsets], pitch)]; the words go in a track without notes."""
    mid = mido.MidiFile(ticks_per_beat=480)
    if words:
        w = mido.MidiTrack()
        w.append(mido.MetaMessage("track_name", name="Words", time=0))
        prev = 0
        for i, t in enumerate(TUNE):
            w.append(mido.MetaMessage("lyrics", text="la%d " % i, time=t - prev))
            prev = t
        mid.tracks.append(w)
    for name, prog, ch, onsets, pitch in specs:
        tr = mido.MidiTrack()
        tr.append(mido.MetaMessage("track_name", name=name, time=0))
        tr.append(mido.Message("program_change", program=prog, channel=ch, time=0))
        prev = 0
        for t in onsets:
            tr.append(mido.Message("note_on", note=pitch, velocity=80, channel=ch, time=t - prev))
            tr.append(mido.Message("note_off", note=pitch, velocity=0, channel=ch, time=240))
            prev = t + 240
        mid.tracks.append(tr)
    mid.save(path)


SPECS = [("Piano", 0, 0, [i * 960 for i in range(6)], 48), ("Bass", 33, 1, [i * 1920 for i in range(3)], 36),
         ("Voice solo", 0, 2, TUNE, 67)]


class Loading(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.p = os.path.join(self.d, "a.mid")

    def names(self, song):
        return [t.name for t in song.tracks if t.notes]

    def test_voice_goes_first_and_keeps_its_notes(self):
        write(self.p, SPECS)
        song = gui.Song.from_mid(self.p)
        self.assertEqual(self.names(song), ["Voice solo", "Piano", "Bass"])
        voice = [t for t in song.tracks if t.notes][0]
        self.assertIs(song.tracks[0], voice)
        self.assertTrue(voice.lyric_voice)
        self.assertEqual(voice.staff_mode, "single")
        self.assertEqual([n.tick for n in voice.notes], TUNE)
        self.assertEqual((voice.channel, voice.program), (2, 0))
        self.assertEqual(len(song.lyrics.syllables), len(TUNE))

    def test_saved_file_keeps_words_and_order(self):
        write(self.p, SPECS)
        out = os.path.join(self.d, "b.mid")
        gui.Song.from_mid(self.p).to_mid(out)
        again = gui.Song.from_mid(out)
        self.assertEqual(self.names(again), ["Voice solo", "Piano", "Bass"])
        self.assertEqual(len(again.lyrics.syllables), len(TUNE))

    def test_not_a_hand_and_flag_survives_the_score_copy(self):
        write(self.p, [SPECS[2], SPECS[0]])
        song = gui.Song.from_mid(self.p)
        self.assertEqual(gui._hand_tracks(song), (None, None))
        baked = song.bake_to_score()
        self.assertTrue(baked.tracks[0].lyric_voice)
        self.assertEqual(baked.tracks[0].staff_mode, "single")

    def test_without_words_nothing_moves(self):
        write(self.p, SPECS, words=False)
        song = gui.Song.from_mid(self.p)
        self.assertEqual(self.names(song), ["Piano", "Bass", "Voice solo"])
        self.assertFalse(any(getattr(t, "lyric_voice", False) for t in song.tracks))


if __name__ == "__main__":
    unittest.main()
