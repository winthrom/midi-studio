# The Caution light and the drum track (v22ze-333).  Files written here.
import os, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import mido
import gui


def song_with(parts):
    mid = mido.MidiFile(type=1, ticks_per_beat=480)
    for name, ch, prog, pitch in parts:
        t = mido.MidiTrack()
        t.append(mido.MetaMessage("track_name", name=name, time=0))
        t.append(mido.Message("program_change", channel=ch, program=prog, time=0))
        for i in range(4):
            t.append(mido.Message("note_on", channel=ch, note=pitch, velocity=80, time=0 if i == 0 else 80))
            t.append(mido.Message("note_off", channel=ch, note=pitch, velocity=0, time=400))
        mid.tracks.append(t)
    p = os.path.join(tempfile.mkdtemp(), "t.mid")
    mid.save(p)
    return gui.Song.from_mid(p)


class Caution(unittest.TestCase):
    def test_drums_with_sound_number_zero_are_not_a_keyboard(self):
        s = song_with([("Lead", 1, 80, 72), ("Drums", 9, 0, 38)])
        self.assertFalse(gui._is_one_keyboard_track(s))

    def test_a_real_piano_still_warns(self):
        s = song_with([("Piano", 0, 0, 60), ("Drums", 9, 0, 38)])
        self.assertTrue(gui._is_one_keyboard_track(s))

    def test_a_piano_next_to_drums_is_not_a_pair_of_hands(self):
        s = song_with([("Piano", 0, 0, 60), ("Drums", 9, 0, 38)])
        self.assertEqual(gui._hand_tracks(s), (None, None))

    def test_the_person_can_still_make_it_grand(self):
        s = song_with([("Lead", 1, 80, 72), ("Drums", 9, 0, 38)])
        for t in s.tracks:
            if t.channel == 9:
                t.staff_mode = "grand"
        self.assertTrue(gui._is_one_keyboard_track(s))


if __name__ == "__main__":
    unittest.main()
