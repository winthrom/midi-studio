"""Octave pairs on request (v22ze-346).  Skipped where gui cannot be imported."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _song(gui, hand_lo):
    song = gui.Song()
    rh = gui.Track(name="Piano right", channel=0)
    lh = gui.Track(name="Piano left", channel=0)
    song.tracks = [rh, lh]
    q = song.ticks_per_beat // 4
    pairs = []
    tr = rh if not hand_lo else lh
    for i, p in enumerate((60, 62, 64, 65) if not hand_lo else (40, 41, 43, 45)):
        lo = gui.MidiNote(tick=i * q, pitch=p, duration=q, velocity=80)
        hi = gui.MidiNote(tick=i * q, pitch=p + 12, duration=q, velocity=80)
        tr.notes.extend([lo, hi])
        pairs.append((lo, hi))
    other = lh if not hand_lo else rh
    other.notes.append(gui.MidiNote(tick=0, pitch=48 if not hand_lo else 72, duration=song.ticks_per_beat, velocity=80))
    return song, pairs


class TestOctaveNumbers(unittest.TestCase):
    def _gui(self):
        try:
            import gui
        except Exception:
            raise unittest.SkipTest("gui could not be imported here")
        return gui

    def test_default_unchanged(self):
        gui = self._gui()
        song, pairs = _song(gui, False)
        out = gui._fingering(song, 0, 1)
        self.assertTrue(all(id(n) not in out for pr in pairs for n in pr))

    def test_right_hand_thumb_low_little_high(self):
        gui = self._gui()
        song, pairs = _song(gui, False)
        out = gui._fingering(song, 0, 1, octaves=True)
        for lo, hi in pairs:
            self.assertEqual(out[id(lo)][0], 1)
            self.assertEqual(out[id(hi)][0], 5)
            self.assertEqual(out[id(lo)][2], "R")

    def test_left_hand_little_low_thumb_high(self):
        gui = self._gui()
        song, pairs = _song(gui, True)
        out = gui._fingering(song, 0, 1, octaves=True)
        for lo, hi in pairs:
            self.assertEqual(out[id(lo)][0], 5)
            self.assertEqual(out[id(hi)][0], 1)
            self.assertEqual(out[id(lo)][2], "L")


if __name__ == "__main__":
    unittest.main()
