"""Tests for the reach choice in Separate Hands (v22ze-345).  Skipped where gui cannot be imported."""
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


def _song(g, rh, lh):
    s = g.Song()
    s.ticks_per_beat = 480
    r = g.Track(name="Piano right", channel=0)
    l = g.Track(name="Piano left", channel=0)
    for t, p in rh:
        r.notes.append(g.MidiNote(tick=t, pitch=p, duration=240, velocity=80))
    for t, p in lh:
        l.notes.append(g.MidiNote(tick=t, pitch=p, duration=240, velocity=70))
    s.tracks = [r, l]
    return s


def _hands(s):
    return {(n.tick, n.pitch): i for i, tr in enumerate(s.tracks[:2]) for n in tr.notes}


class TestReach(unittest.TestCase):
    def test_default_is_still_follow(self):
        self.assertEqual(_gui()._FC_OPTS["hands"], 1)

    def test_a_note_beyond_reach_goes_to_the_other_hand_when_it_is_busy(self):
        g = _gui()
        s = _song(g, rh=[(0, 64), (120, 67)], lh=[(0, 36), (60, 48), (120, 60)])   # left hand C2..C4 within half a beat
        moved = g._hand_reach_apply(s, 0, 1, span=12)
        h = _hands(s)
        self.assertEqual(moved, 1)
        self.assertEqual(h[(120, 60)], 0)    # C4 went to the right hand
        self.assertEqual(h[(0, 36)], 1)

    def test_nothing_moves_when_the_other_hand_is_idle(self):
        g = _gui()
        s = _song(g, rh=[], lh=[(0, 36), (60, 48), (120, 60)])
        self.assertEqual(g._hand_reach_apply(s, 0, 1, span=12), 0)

    def test_nothing_moves_within_reach(self):
        g = _gui()
        s = _song(g, rh=[(0, 72), (120, 76)], lh=[(0, 48), (60, 55), (120, 57)])
        self.assertEqual(g._hand_reach_apply(s, 0, 1, span=12), 0)

    def test_a_wider_stretch_leaves_it_alone(self):
        g = _gui()
        s = _song(g, rh=[(0, 64)], lh=[(0, 48), (120, 60)])   # span 12
        self.assertEqual(g._hand_reach_apply(s, 0, 1, span=12), 0)

    def test_only_the_staff_changes(self):
        g = _gui()
        s = _song(g, rh=[(0, 64), (120, 67)], lh=[(0, 36), (60, 48), (120, 60)])
        before = sorted((n.tick, n.pitch, n.duration, n.velocity) for t in s.tracks[:2] for n in t.notes)
        g._hand_reach_apply(s, 0, 1, span=12)
        after = sorted((n.tick, n.pitch, n.duration, n.velocity) for t in s.tracks[:2] for n in t.notes)
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
