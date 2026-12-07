"""Auto-Correct Score does Fix Chords at the chosen hand size (v22ze-348).  Skipped where gui cannot be imported."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _gui():
    try:
        import gui
    except Exception:
        raise unittest.SkipTest("gui could not be imported here")
    return gui


def _song(gui, rh_notes, lh_notes):
    """rh_notes / lh_notes: lists of (tick, pitch, velocity)"""
    s = gui.Song()
    rh = gui.Track(name="Piano right", channel=0)
    lh = gui.Track(name="Piano left", channel=0)
    q = s.ticks_per_beat
    for t, p, v in rh_notes:
        rh.notes.append(gui.MidiNote(tick=t, pitch=p, duration=q, velocity=v))
    for t, p, v in lh_notes:
        lh.notes.append(gui.MidiNote(tick=t, pitch=p, duration=q, velocity=v))
    s.tracks = [rh, lh]
    return s


def _pitches(song, ti, tick=0):
    return sorted(n.pitch for n in song.tracks[ti].notes if n.tick == tick)


SIX = [60, 61, 64, 65, 67, 69]   # no thumb pair (C and C# differ in colour), so six notes are too many for one hand


class TestSoftest(unittest.TestCase):
    def test_leaves_out_the_softest_note_not_the_middle_one(self):
        gui = _gui()
        vel = {60: 80, 61: 30, 64: 80, 65: 80, 67: 80, 69: 100}
        s = _song(gui, [(0, p, vel[p]) for p in SIX], [(0, 36, 80), (0, 48, 80)])
        rep = gui._fix_chords_auto(s, 0, 1, 5, 12)
        self.assertEqual(_pitches(s, 0), [60, 64, 65, 67, 69])   # 61 (the softest) went, not 65 (the middle)
        self.assertEqual(rep["left_out"], 1)
        self.assertEqual(rep["still"], 0)

    def test_equal_loudness_keeps_the_usual_rule(self):
        gui = _gui()
        s = _song(gui, [(0, p, 80) for p in SIX], [(0, 36, 80), (0, 48, 80)])
        gui._fix_chords_auto(s, 0, 1, 5, 12)
        self.assertEqual(_pitches(s, 0), [60, 61, 64, 67, 69])   # the middle note of the inner ones (65) went

    def test_never_the_top_note_of_the_right_hand(self):
        gui = _gui()
        vel = {60: 80, 61: 80, 64: 80, 65: 80, 67: 80, 69: 10}   # the top note is the softest
        s = _song(gui, [(0, p, vel[p]) for p in SIX], [(0, 36, 80), (0, 48, 80)])
        gui._fix_chords_auto(s, 0, 1, 5, 12)
        self.assertIn(69, _pitches(s, 0))

    def test_a_note_that_fits_the_other_hand_is_moved_not_lost(self):
        gui = _gui()
        s = _song(gui, [(0, p, 80) for p in SIX], [])
        rep = gui._fix_chords_auto(s, 0, 1, 5, 12)
        self.assertEqual(rep["left_out"], 0)
        self.assertEqual(rep["moved"], 1)
        self.assertEqual(len(_pitches(s, 0)) + len(_pitches(s, 1)), 6)


class TestRun(unittest.TestCase):
    def test_leave_out_off_leaves_the_chord_and_counts_it(self):
        gui = _gui()
        s = _song(gui, [(0, p, 80) for p in SIX], [(0, 36, 80), (0, 48, 80)])
        rep = gui._fix_chords_auto(s, 0, 1, 5, 12, leave_out=False)
        self.assertEqual(len(_pitches(s, 0)), 6)
        self.assertEqual(rep["still"], 1)
        self.assertEqual(rep["skipped"], 1)

    def test_done_means_done_and_the_lines_are_locked(self):
        gui = _gui()
        s = _song(gui, [(0, p, 80) for p in SIX], [(0, 36, 80), (0, 48, 80)])
        gui._fix_chords_auto(s, 0, 1, 5, 12)
        self.assertEqual(gui._thin_plan(s, 0, 1, 5, 12), [])
        self.assertIn((0, 0), s._fc_finals)
        again = gui._fix_chords_auto(s, 0, 1, 5, 12)
        self.assertEqual((again["lines"], again["moved"], again["left_out"]), (0, 0, 0))

    def test_a_wider_hand_leaves_more_alone(self):
        gui = _gui()
        s1 = _song(gui, [(0, 53, 80), (0, 72, 80), (0, 76, 80)], [(0, 36, 80)])
        s2 = _song(gui, [(0, 53, 80), (0, 72, 80), (0, 76, 80)], [(0, 36, 80)])
        gui._fix_chords_auto(s1, 0, 1, 5, 12)
        gui._fix_chords_auto(s2, 0, 1, 5, 24)
        self.assertEqual(_pitches(s2, 0), [53, 72, 76])
        self.assertNotEqual(_pitches(s1, 0), [53, 72, 76])

    def test_auto_correct_run_reports_and_swaps_the_song(self):
        gui = _gui()
        cls = [c for c in vars(gui).values() if isinstance(c, type) and "_auto_correct_run" in vars(c)][0]

        class Stub:
            pass
        st = Stub()
        got = {}

        class Root:
            def config(self, **k):
                pass

            def update_idletasks(self):
                pass
        st.root = Root()
        st.song = _song(gui, [(0, p, 80) for p in SIX], [(0, 36, 80), (0, 48, 80)])
        st._grand_staff_guard = lambda *a: True
        st._push_undo = lambda a: got.setdefault("undo", a)
        st._swap_whole_song = lambda w, deep=True: got.setdefault("song", w)
        st._show_compare = lambda title, text, offer_undo=False: got.setdefault("text", text)
        cls._auto_correct_run(st, False, False, False, chords=True, span=12, notes=5, leave_out=True)
        self.assertIn("Fixed 1 chord line", got["text"])
        self.assertIn("Every chord can now be played", got["text"])
        self.assertEqual(len(_pitches(got["song"], 0)), 5)
        self.assertEqual(len(_pitches(st.song, 0)), 6)   # the original is untouched until the swap


if __name__ == "__main__":
    unittest.main()
