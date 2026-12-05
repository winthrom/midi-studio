"""Tests for scale-run fingering over two octaves (v22ze-289, 342).  Skipped where gui cannot be imported.
v22ze-342: all twelve major scales, both hands, both directions, as the graded-exam books and teaching sites give them (one
octave pattern repeated; the finger on the very top or bottom note varies between books, so that one note is not tested).
Minor, chromatic and partial scales are not claimed."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

MAJ = [0, 2, 4, 5, 7, 9, 11]
PC = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)


def _gui():
    try:
        import gui
        return gui
    except Exception:
        raise unittest.SkipTest("gui could not be imported here")


def _scale(tonic, octs):
    out = [tonic + 12 * o + iv for o in range(octs) for iv in MAJ]
    out.append(tonic + 12 * octs)
    return out


def _fing(gui, pitches, hand):
    res = gui._fp_search([[p] for p in pitches], hand)
    return "".join(str(r[p]) for r, p in zip(res, pitches))


def _rules_off(gui, fn):
    saved = dict(gui._FP_W)
    try:
        gui._FP_W["scale_gap"] = 0.0
        gui._FP_W["scale_mono"] = 0.0
        return fn()
    finally:
        gui._FP_W.clear()
        gui._FP_W.update(saved)


TONIC = {"C": 0, "G": 7, "D": 2, "A": 9, "E": 4, "B": 11, "F": 5, "F#": 6, "Db": 1, "Ab": 8, "Eb": 3, "Bb": 10}
_RH_C = "123123412312345"
TABLE = {
    "R": {"C": _RH_C, "G": _RH_C, "D": _RH_C, "A": _RH_C, "E": _RH_C, "B": _RH_C,
          "F": "123412312341234", "F#": "234123123412312", "Db": "231234123123412",
          "Ab": "341231234123123", "Eb": "312341231234123", "Bb": "412312341231234"},
    "L": {"C": "543213214321321", "G": "543213214321321", "D": "543213214321321", "A": "543213214321321",
          "E": "543213214321321", "F": "543213214321321", "B": "432143213214321", "F#": "432132143213214",
          "Db": "321432132143213", "Ab": "321432132143213", "Eb": "321432132143213", "Bb": "321432132143213"},
}


class TestScaleRuns(unittest.TestCase):
    def test_right_hand_two_octaves(self):
        gui = _gui()
        for name in "C D E G A B".split():
            p = _scale(60 + PC[name], 2)
            with self.subTest(key=name):
                self.assertEqual(_fing(gui, p, "R"), "123123412312345")
                self.assertEqual(_fing(gui, p[::-1], "R"), "543213214321321")

    def test_left_hand_two_octaves_up(self):
        gui = _gui()
        for name in "C D E G A F".split():
            with self.subTest(key=name):
                self.assertEqual(_fing(gui, _scale(36 + PC[name], 2), "L"), "543213214321321")
                self.assertEqual(_fing(gui, _scale(36 + PC[name], 2)[::-1], "L"), "123123412312345")

    def test_all_twelve_major_scales_both_hands_both_ways(self):
        gui = _gui()
        for name, pc in TONIC.items():
            for hand, base in (("R", 60), ("L", 36)):
                want = TABLE[hand][name]
                up = _scale(base + pc, 2)
                with self.subTest(key=name, hand=hand):
                    self.assertEqual(_fing(gui, up, hand)[:-1], want[:-1], "going up")
                    self.assertEqual(_fing(gui, up[::-1], hand)[1:], want[::-1][1:], "coming down")

    def test_black_keys_never_get_the_thumb_in_the_black_key_scales(self):
        gui = _gui()
        for name in ("F#", "Db", "Ab", "Eb", "Bb"):
            for hand, base in (("R", 60), ("L", 36)):
                p = _scale(base + TONIC[name], 2)
                for seq in (p, p[::-1]):
                    f = _fing(gui, seq, hand)
                    with self.subTest(key=name, hand=hand):
                        self.assertTrue(all(c != "1" or (q % 12) not in (1, 3, 6, 8, 10) for c, q in zip(f, seq)), f)

    def test_minor_and_partial_scales_are_left_to_the_general_rules(self):
        gui = _gui()
        a_minor = [69, 71, 72, 74, 76, 77, 79, 81]              # A natural minor: no thumb table is applied
        d_to_d = [62, 64, 65, 67, 69, 71, 72, 74]               # C major notes, but not starting or ending on C
        for hand in ("R", "L"):
            for p in (a_minor, a_minor[::-1], d_to_d, d_to_d[::-1]):
                on = _fing(gui, p, hand)
                saved = gui._FP_W["scale_thumb"]
                try:
                    gui._FP_W["scale_thumb"] = 0.0
                    off = _fing(gui, p, hand)
                finally:
                    gui._FP_W["scale_thumb"] = saved
                self.assertEqual(on, off)

    def test_thumb_gaps_add_up_to_seven_in_a_long_scale(self):
        gui = _gui()
        for hand, base in (("R", 60), ("L", 36)):
            for name in "C D E G A".split():
                f = _fing(gui, _scale(base + PC[name], 3), hand)
                th = [i for i, c in enumerate(f) if c == "1"]
                gaps = [b - a for a, b in zip(th, th[1:])]
                with self.subTest(hand=hand, key=name):
                    self.assertTrue(all(g in (3, 4) for g in gaps), f)
                    self.assertTrue(all(a + b == 7 for a, b in zip(gaps, gaps[1:])), f)

    def test_chromatic_run_is_not_touched(self):
        gui = _gui()
        p = list(range(60, 73))
        for hand in ("R", "L"):
            on = _fing(gui, p, hand)
            off = _rules_off(gui, lambda: _fing(gui, p, hand))
            self.assertEqual(on, off)

    def test_chords_are_not_touched(self):
        gui = _gui()
        ev = [[48, 52, 55], [50, 53, 57], [52, 55, 59]]
        on = gui._fp_search(ev, "R")
        off = _rules_off(gui, lambda: gui._fp_search(ev, "R"))
        self.assertEqual(on, off)


if __name__ == "__main__":
    unittest.main()
