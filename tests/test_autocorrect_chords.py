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

    def test_done_means_done(self):
        gui = _gui()
        s = _song(gui, [(0, p, 80) for p in SIX], [(0, 36, 80), (0, 48, 80)])
        gui._fix_chords_auto(s, 0, 1, 5, 12)
        self.assertEqual(gui._thin_plan(s, 0, 1, 5, 12), [])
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


class TestPassedBack(unittest.TestCase):
    def test_the_count_is_what_the_window_would_list(self):
        gui = _gui()
        s = _song(gui, [(0, p, 80) for p in SIX], [(0, 36, 80), (0, 48, 80)])
        rep = gui._fix_chords_auto(s, 0, 1, 5, 12, leave_out=False)
        self.assertEqual(rep["still"], len(gui._thin_plan(s, 0, 1, 5, 12, avoid_rolls=True)))

    def test_a_line_the_person_locked_is_left_alone(self):
        gui = _gui()
        s = _song(gui, [(0, p, 80) for p in SIX], [(0, 36, 80), (0, 48, 80)])
        s._fc_finals = {(0, 0)}
        gui._fix_chords_auto(s, 0, 1, 5, 12)
        self.assertEqual(len(_pitches(s, 0)), 6)

    def test_auto_correct_writes_no_locks_of_its_own(self):
        gui = _gui()
        s = _song(gui, [(0, p, 80) for p in SIX], [(0, 36, 80), (0, 48, 80)])
        gui._fix_chords_auto(s, 0, 1, 5, 12)
        self.assertEqual(getattr(s, "_fc_finals", set()), set())


# 38 notes (hand is_left, tick, pitch, velocity, duration) from two bars of a piano prelude, hands as Auto-Correct had them, span 15 and 5 notes:
# at one moment the two hands together hold more notes than two hands can play.  Moving a note to the other hand only passed it back.
PASSED = [
    (False, 316, 62, 92, 164),
    (False, 925, 66, 88, 165),
    (False, 956, 78, 69, 103),
    (False, 966, 74, 56, 108),
    (False, 1197, 66, 78, 153),
    (False, 1202, 74, 69, 191),
    (False, 1500, 74, 88, 214),
    (False, 1509, 66, 105, 191),
    (False, 1524, 78, 82, 170),
    (False, 1545, 62, 99, 153),
    (False, 1562, 67, 43, 107),
    (False, 2856, 50, 99, 153),
    (False, 3736, 75, 88, 354),
    (False, 3751, 66, 82, 405),
    (False, 3757, 69, 82, 395),
    (True, 326, 50, 105, 134),
    (True, 331, 38, 92, 134),
    (True, 363, 40, 88, 71),
    (True, 947, 54, 82, 158),
    (True, 951, 62, 92, 150),
    (True, 1270, 62, 88, 142),
    (True, 1274, 54, 88, 143),
    (True, 1535, 54, 88, 215),
    (True, 2130, 48, 99, 154),
    (True, 2134, 60, 105, 196),
    (True, 2865, 38, 105, 149),
    (True, 2883, 26, 78, 54),
    (True, 3727, 63, 92, 373),
    (True, 3743, 60, 88, 285),
    (True, 3772, 57, 82, 293),
    (True, 3774, 48, 56, 388),
    (True, 3782, 54, 53, 324),
    (True, 3802, 53, 88, 325),
    (True, 3809, 51, 59, 113),
    (True, 3828, 50, 39, 115),
    (True, 4059, 51, 5, 87),
    (True, 4991, 59, 99, 365),
    (True, 5011, 47, 105, 205),
]


def _passed_song(gui):
    s = gui.Song()
    s.ticks_per_beat = 960
    rh = gui.Track(name="Piano right", channel=0)
    lh = gui.Track(name="Piano left", channel=0)
    for isl, t, p, v, d in PASSED:
        (lh if isl else rh).notes.append(gui.MidiNote(tick=t, pitch=p, duration=d, velocity=v))
    s.tracks = [rh, lh]
    return s


class TestPassedBackReal(unittest.TestCase):
    def test_nothing_is_left_over_and_one_note_is_left_out(self):
        gui = _gui()
        s = _passed_song(gui)
        before = len(s.tracks[0].notes) + len(s.tracks[1].notes)
        rep = gui._fix_chords_auto(s, 0, 1, 5, 15)
        self.assertEqual(rep["still"], 0)
        self.assertEqual(gui._thin_plan(s, 0, 1, 5, 15, avoid_rolls=True), [])
        self.assertEqual(before - len(s.tracks[0].notes) - len(s.tracks[1].notes), 1)

    def test_without_the_leave_out_box_nothing_is_lost_and_it_is_counted(self):
        gui = _gui()
        s = _passed_song(gui)
        before = len(s.tracks[0].notes) + len(s.tracks[1].notes)
        rep = gui._fix_chords_auto(s, 0, 1, 5, 15, leave_out=False)
        self.assertEqual(len(s.tracks[0].notes) + len(s.tracks[1].notes), before)
        self.assertEqual(rep["still"], len(gui._thin_plan(s, 0, 1, 5, 15, avoid_rolls=True)))
        self.assertGreaterEqual(rep["still"], 1)


class TestSpreadChords(unittest.TestCase):   # v22ze-350
    """Notes of a wide left-hand chord struck 20-60 ticks apart are one chord to the hand: the top note goes to the right hand."""
    LH = [(3494, 58, 70), (3525, 46, 70), (3537, 34, 70)]   # bar 17 of the Rachmaninoff prelude, spread over 43 ticks

    def test_three_note_spread_chord_is_found(self):
        gui = _gui()
        s = _song(gui, [(3500, 74, 80)], self.LH)
        plan = gui._thin_plan(s, 0, 1, 5, 15, avoid_rolls=True)
        self.assertEqual(len(plan), 1)
        self.assertEqual(plan[0]["hand"], "L")
        self.assertEqual(plan[0]["ps"], [34, 46, 58])

    def test_the_top_note_goes_to_the_right_hand_not_a_roll(self):
        gui = _gui()
        s = _song(gui, [(3500, 70, 80)], self.LH)
        rep = gui._fix_chords_auto(s, 0, 1, 5, 15)
        self.assertEqual(sorted(n.pitch for n in s.tracks[1].notes), [34, 46])
        self.assertIn(58, [n.pitch for n in s.tracks[0].notes])
        self.assertEqual(rep["rolls"], 0)
        self.assertEqual(rep["still"], 0)

    def test_when_the_right_hand_cannot_take_it_the_roll_remains(self):
        gui = _gui()
        s = _song(gui, [(3500, 80, 80)], self.LH)   # 80 and 58 are 22 apart: too wide for one hand
        rep = gui._fix_chords_auto(s, 0, 1, 5, 15)
        self.assertEqual(sorted(n.pitch for n in s.tracks[1].notes), [34, 46, 58])
        self.assertEqual(rep["rolls"], 1)

    def test_a_spread_chord_within_the_span_is_left_alone(self):
        gui = _gui()
        s = _song(gui, [], [(0, 40, 70), (35, 47, 70), (50, 52, 70)])
        self.assertEqual(gui._thin_plan(s, 0, 1, 5, 15, avoid_rolls=True), [])

    def test_notes_far_apart_are_not_one_chord(self):
        gui = _gui()
        s = _song(gui, [], [(0, 34, 70), (200, 46, 70), (400, 58, 70)])
        self.assertEqual(gui._thin_plan(s, 0, 1, 5, 15, avoid_rolls=True), [])


if __name__ == "__main__":
    unittest.main()
