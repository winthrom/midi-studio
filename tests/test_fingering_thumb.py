"""Tests for the thumb on two neighbouring keys of one colour (v22ze-343).  Skipped where gui cannot be imported.
Sources: the Keyboard introduction at timbreandorchestration.org; Melanie Spanswick, Piano Professional 49 (Dec 2018)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _gui():
    try:
        import gui
        return gui
    except Exception:
        raise unittest.SkipTest("gui could not be imported here")


def _one(gui, chord, hand):
    r = gui._fp_search([chord], hand)[0]
    return [r[p] for p in sorted(chord)]


def _strike_map(gui, chord, hand):
    """the numbers _fingering gives one chord struck once, as {pitch: finger} (empty when it gives none)"""
    song = gui.Song()
    rh = gui.Track(name="Piano right", channel=0)
    lh = gui.Track(name="Piano left", channel=0)
    tr = rh if hand == "R" else lh
    for p in chord:
        tr.notes.append(gui.MidiNote(tick=0, pitch=p, duration=song.ticks_per_beat, velocity=80))
    song.tracks = [rh, lh]
    fm = gui._fingering(song, 0, 1)
    return {n.pitch: fm[id(n)][0] for n in tr.notes if id(n) in fm}


class TestThumbPair(unittest.TestCase):
    def test_rule(self):
        f = _gui()._fp_thumb_pair
        self.assertTrue(f([60, 62, 67], "R"))          # C D G: two white keys, a whole tone
        self.assertTrue(f([64, 65, 71], "R"))          # E F: two white keys, a semitone
        self.assertTrue(f([61, 63, 69], "R"))          # C sharp, D sharp: two black keys
        self.assertFalse(f([60, 61, 67], "R"))         # C, C sharp: white and black
        self.assertFalse(f([61, 62, 67], "R"))         # C sharp, D: black and white
        self.assertFalse(f([60, 64, 67], "R"))         # a third apart
        self.assertFalse(f([60, 62], "R"))             # two notes: not for this rule
        self.assertFalse(f([63, 66, 70], "R"))         # D sharp, F sharp: black keys but a minor third
        self.assertTrue(f([48, 53, 55, 57], "L"))      # left hand: the two highest, A and G
        self.assertFalse(f([55, 57, 60, 61], "L"))     # left hand: C and C sharp at the top, mixed

    def test_six_note_chords_both_hands(self):
        g = _gui()
        self.assertEqual(_one(g, [60, 62, 65, 69, 72, 76], "R"), [1, 1, 2, 3, 4, 5])
        self.assertEqual(_one(g, [48, 52, 55, 59, 62, 64], "L"), [5, 4, 3, 2, 1, 1])

    def test_ordinary_chords_keep_one_finger_per_note(self):
        g = _gui()
        for chord, hand, want in (([60, 64, 67], "R", [1, 3, 5]), ([60, 64, 67, 72], "R", [1, 2, 3, 5]),
                                  ([60, 62, 64], "R", [1, 2, 3]), ([48, 52, 55], "L", [5, 3, 1])):
            with self.subTest(chord=chord, hand=hand):
                self.assertEqual(_one(g, chord, hand), want)

    def test_a_wide_chord_may_double_the_thumb(self):
        g = _gui()
        self.assertEqual(_one(g, [60, 62, 69, 76], "R")[:2], [1, 1])

    def test_never_across_a_white_and_a_black_key(self):
        g = _gui()
        for chord in ([60, 61, 67, 72], [61, 62, 68, 73], [58, 59, 66, 71], [60, 61, 69, 76]):
            with self.subTest(chord=chord):
                got = _one(g, chord, "R")
                self.assertEqual(len(set(got)), len(got))

    def test_scale_unchanged(self):
        g = _gui()
        pitches = (60, 62, 64, 65, 67, 69, 71, 72)
        res = g._fp_search([[p] for p in pitches], "R")
        self.assertEqual([r[p] for r, p in zip(res, pitches)], [1, 2, 3, 1, 2, 3, 4, 5])


class TestThumbPairInTheScore(unittest.TestCase):
    def test_six_notes_with_the_pair_are_numbered(self):
        g = _gui()
        got = _strike_map(g, [60, 62, 65, 69, 72, 76], "R")
        self.assertEqual([got[p] for p in sorted(got)], [1, 1, 2, 3, 4, 5])

    def test_six_notes_without_the_pair_are_not(self):
        g = _gui()
        self.assertEqual(_strike_map(g, [60, 64, 67, 71, 74, 77], "R"), {})
        self.assertEqual(_strike_map(g, [60, 61, 65, 69, 72, 76], "R"), {})   # C and C sharp: a white and a black key

    def test_seven_notes_are_not_numbered(self):
        g = _gui()
        self.assertEqual(_strike_map(g, [60, 62, 64, 65, 67, 69, 71], "R"), {})


if __name__ == "__main__":
    unittest.main()
