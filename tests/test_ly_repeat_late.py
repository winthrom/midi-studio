"""LilyPond export (v22ze-351): a pitch struck again inside one slot is still written.
Skipped where gui cannot be imported."""
import os
import re
import sys
import tempfile
import unittest
import io
import contextlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _gui():
    try:
        import gui
    except Exception:
        raise unittest.SkipTest("gui could not be imported here")
    return gui


def _track(gui, name, notes):
    t = gui.Track(name=name, channel=0)
    for tick, pitch in notes:
        t.notes.append(gui.MidiNote(tick=tick, pitch=pitch, duration=30, velocity=80))
    return t


def _ly(song):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "a.ly")
        with contextlib.redirect_stdout(io.StringIO()):
            song.to_ly(p)
        with open(p, encoding="utf-8") as fh:
            return fh.read()


def _voice(text, name):
    i = text.index(name + " = ")
    return text[i:text.index("\n}\n", i)]


class TestRepeatedPitch(unittest.TestCase):
    def test_a_pitch_struck_again_inside_the_slot_is_still_written(self):
        gui = _gui()
        s = gui.Song()
        s.ticks_per_beat = 384
        # eight strikes of a real passage: c' (60), a (57 and 69) and c'' (72) are struck twice within one slot
        notes = [(300, 52), (324, 57), (300, 60), (328, 60), (300, 64), (300, 69), (324, 69), (300, 72)]
        s.tracks = [_track(gui, "Piano right", notes), _track(gui, "Piano left", [(0, 40)])]
        v = _voice(_ly(s), "trkaR")
        heads = [h for c in re.findall(r"<([^>]*)>", v) for h in c.split()]
        self.assertEqual(len(heads), 8)                       # every strike is written
        for c in re.findall(r"<([^>]*)>", v):
            self.assertEqual(len(c.split()), len(set(c.split())))   # and no chord holds one pitch twice

    def test_a_chord_with_two_different_pitches_is_still_one_chord(self):
        gui = _gui()
        s = gui.Song()
        s.tracks = [_track(gui, "Piano right", [(0, 60), (5, 64)]), _track(gui, "Piano left", [(0, 40)])]
        v = _voice(_ly(s), "trkaR")
        self.assertIn("<c' e'>", v)


class TestPartsAreHands(unittest.TestCase):
    def test_a_real_hand_split_is_left_alone(self):
        gui = _gui()
        s = gui.Song()
        s.tracks = [_track(gui, "r", [(i * 10, 70 + i % 12) for i in range(40)]), _track(gui, "l", [(i * 10, 40 + i % 12) for i in range(40)])]
        self.assertTrue(gui._parts_are_hands(s, 0, 1))

    def test_two_parts_that_both_reach_across_are_not_hands(self):
        gui = _gui()
        s = gui.Song()
        mix = [(i * 10, 40 + (i * 7) % 48) for i in range(60)]
        s.tracks = [_track(gui, "a", mix), _track(gui, "b", [(t + 5, p) for t, p in mix])]
        self.assertFalse(gui._parts_are_hands(s, 0, 1))

    def test_an_empty_part_does_not_fail(self):
        gui = _gui()
        s = gui.Song()
        s.tracks = [_track(gui, "a", [(0, 60)]), _track(gui, "b", [])]
        self.assertTrue(gui._parts_are_hands(s, 0, 1))


if __name__ == "__main__":
    unittest.main()
