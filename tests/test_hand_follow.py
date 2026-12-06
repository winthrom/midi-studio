"""Tests for the Separate Hands default (v22ze-344).  Skipped where gui cannot be imported."""
import collections
import contextlib
import io
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PARAMS = dict(quantize_strength=0, detect_tempo=False, detect_timesig=False, preserve_hands=False,
              correct_pedal_durations=False, max_span=12, max_notes_per_hand=5, auto_move=False)


def _gui():
    try:
        import gui
        return gui
    except Exception:
        raise unittest.SkipTest("gui could not be imported here")


def _piece(lh_pat, rh_pat, bars=16):
    """one left-hand note and one right-hand note per beat; (tick, pitch, true hand) with 0 = right, 1 = left"""
    notes, t, q = [], 0, 480
    for b in range(bars):
        for i in range(4):
            notes.append((t, lh_pat[i % len(lh_pat)], 1))
            notes.append((t + q // 2, rh_pat[(b * 4 + i) % len(rh_pat)], 0))
            t += q
    return notes


def _share_right(gui, notes, follow):
    song = gui.Song()
    song.ticks_per_beat = 480
    tr = gui.Track(name="Piano", channel=0, program=0)
    for (t, p, _h) in sorted(notes):
        tr.notes.append(gui.MidiNote(tick=t, pitch=p, duration=200, velocity=80))
    song.tracks = [tr]
    with contextlib.redirect_stdout(io.StringIO()):
        res = song.rationalize_keep_audio(params=dict(PARAMS))
        if follow:
            ri, li = gui._hand_tracks(res)
            gui._hand_follow_apply(res, ri, li, near=None)
    got = collections.defaultdict(list)
    for hi, rt in enumerate(res.tracks[:2]):
        for n in rt.notes:
            got[(n.tick, n.pitch)].append(hi)
    return sum(1 for (t, p, h) in notes if h in got.get((t, p), [])) / len(notes)


class TestHandFollowDefault(unittest.TestCase):
    def test_default_is_follow_the_hands(self):
        self.assertEqual(_gui()._FC_OPTS["hands"], 1)

    def test_follow_beats_pitch_and_reach_where_the_left_hand_climbs(self):
        g = _gui()
        notes = _piece([45, 52, 60, 52], [64, 67, 71, 69, 66, 65, 64, 62])
        plain, follow = _share_right(g, notes, False), _share_right(g, notes, True)
        self.assertGreater(follow, plain)
        self.assertGreaterEqual(follow, 0.8)

    def test_an_easy_piece_stays_perfect(self):
        g = _gui()
        notes = _piece([40, 47, 52, 47], [72, 76, 79, 76])
        self.assertEqual(_share_right(g, notes, True), 1.0)

    def test_the_follow_step_changes_only_the_staff(self):
        g = _gui()
        notes = _piece([45, 52, 60, 52], [64, 67, 71, 69, 66, 65, 64, 62], bars=4)
        song = g.Song()
        song.ticks_per_beat = 480
        tr = g.Track(name="Piano", channel=0, program=0)
        for (t, p, _h) in sorted(notes):
            tr.notes.append(g.MidiNote(tick=t, pitch=p, duration=200, velocity=80))
        song.tracks = [tr]
        with contextlib.redirect_stdout(io.StringIO()):
            res = song.rationalize_keep_audio(params=dict(PARAMS))
            ri, li = g._hand_tracks(res)
            before = sorted((n.tick, n.pitch, n.duration, n.velocity) for t_ in res.tracks[:2] for n in t_.notes)
            g._hand_follow_apply(res, ri, li, near=None)
            after = sorted((n.tick, n.pitch, n.duration, n.velocity) for t_ in res.tracks[:2] for n in t_.notes)
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
