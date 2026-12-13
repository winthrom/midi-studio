"""Split pitch moved into Separate Hands (v22ze-354).  Skipped where gui cannot be imported."""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _gui():
    try:
        import gui
        return gui
    except Exception:
        raise unittest.SkipTest("gui could not be imported here")


def _src():
    with open(os.path.join(ROOT, "gui.py"), encoding="utf-8") as f:
        return f.read()


def _song(g, rh, lh, tie=()):
    s = g.Song()
    s.ticks_per_beat = 480
    r = g.Track(name="Piano right", channel=0)
    l = g.Track(name="Piano left", channel=1)
    for t, p in rh:
        r.notes.append(g.MidiNote(tick=t, pitch=p, duration=240, velocity=80))
    for t, p in lh:
        l.notes.append(g.MidiNote(tick=t, pitch=p, duration=240, velocity=70))
    s.tracks = [r, l]
    return s


def _hands(s):
    return {(n.tick, n.pitch): i for i, tr in enumerate(s.tracks[:2]) for n in tr.notes}


class SplitApply(unittest.TestCase):
    def test_notes_go_to_the_hand_by_the_split_pitch(self):
        g = _gui()
        s = _song(g, rh=[(0, 64), (480, 52)], lh=[(0, 36), (480, 62)])
        moved = g._hand_split_apply(s, 0, 1, 60)
        h = _hands(s)
        self.assertEqual(moved, 2)
        self.assertEqual(h[(0, 64)], 0)
        self.assertEqual(h[(480, 52)], 1)     # was right hand, below the split
        self.assertEqual(h[(480, 62)], 0)     # was left hand, above the split
        self.assertEqual(h[(0, 36)], 1)

    def test_a_note_at_the_split_pitch_goes_to_the_right_hand(self):
        g = _gui()
        s = _song(g, rh=[], lh=[(0, 60)])
        g._hand_split_apply(s, 0, 1, 60)
        self.assertEqual(_hands(s)[(0, 60)], 0)

    def test_time_length_and_loudness_are_kept_and_nothing_is_lost(self):
        g = _gui()
        s = _song(g, rh=[(0, 50)], lh=[(0, 70)])
        g._hand_split_apply(s, 0, 1, 60)
        got = sorted((n.tick, n.pitch, n.duration, n.velocity) for tr in s.tracks for n in tr.notes)
        self.assertEqual(got, [(0, 50, 240, 80), (0, 70, 240, 70)])

    def test_nothing_moves_when_the_hands_already_fit_the_split(self):
        g = _gui()
        s = _song(g, rh=[(0, 72)], lh=[(0, 40)])
        self.assertEqual(g._hand_split_apply(s, 0, 1, 60), 0)


class Counting(unittest.TestCase):
    def test_the_counting_the_person_described(self):
        g = _gui()
        for text, midi in (("+1", 62), ("+1/2", 61), ("-1", 59), ("-1-1/2", 58), ("-1 1/2", 58), ("0", 60), ("+2", 64), ("+3", 65),
                           ("1\u00bd", 63), ("-3", 55), ("-7", 48), ("+7", 72)):
            self.assertEqual(g._split_text_to_midi(text), (midi, ""), text)

    def test_note_names_work(self):
        g = _gui()
        for text, midi in (("C4", 60), ("D4", 62), ("Bb3", 58), ("C#4", 61), ("c4", 60), ("A#3", 58)):
            self.assertEqual(g._split_text_to_midi(text), (midi, ""), text)

    def test_auto_is_the_word_or_nothing_and_is_not_middle_c(self):
        g = _gui()
        self.assertEqual(g._split_text_to_midi("auto"), (0, ""))
        self.assertEqual(g._split_text_to_midi(""), (0, ""))
        self.assertEqual(g._split_text_to_midi("0")[0], 60)
        self.assertEqual(g._split_midi_to_text(0), "auto")

    def test_a_black_key_that_does_not_exist_is_refused_with_a_reason(self):
        g = _gui()
        for text in ("+2\u00bd", "-\u00bd", "-4-1/2", "abc", "3/2", "+99"):
            p, why = g._split_text_to_midi(text)
            self.assertIsNone(p, text)
            self.assertTrue(why, text)

    def test_every_pitch_survives_the_round_trip(self):
        g = _gui()
        for m in range(40, 90):
            self.assertEqual(g._split_text_to_midi(g._split_midi_to_text(m)), (m, ""), m)

    def test_names(self):
        g = _gui()
        self.assertEqual(g._split_note_name(60), "C4")
        self.assertEqual(g._split_note_name(61), "C#4 / Db4")
        self.assertEqual(g._split_midi_to_text(58), "-1\u00bd")


class Window(unittest.TestCase):
    def test_default_is_no_split(self):
        self.assertEqual(_gui()._FC_OPTS["split"], 0)

    def test_the_score_toolbar_no_longer_has_the_box_but_keeps_the_variable(self):
        src = _src()
        self.assertNotIn('text="Split pitch:"', src)
        self.assertIn("self._split_var = tk.IntVar(value=0)", src)
        self.assertNotIn("tk.Spinbox(\n            tb,", src)

    def test_the_separate_hands_window_has_a_button_for_the_split_pitch_beside_the_pitch_and_reach_choice(self):
        src = _src()
        i = src.index("def _ask_separate_hands_options(")
        body = src[i:src.index("    def _let_browser_in_front(", i)]
        self.assertIn("_split_pitch_dialog(dlg", body)
        self.assertIn("if _v == 0:", body)                    # on the same line as the "By pitch and reach only" choice
        self.assertIn('_FC_OPTS["split"]', body)
        self.assertIn("_sync_split", body)                    # usable only with that choice
        self.assertNotIn("tk.Canvas(", body)                  # the keyboard lives in its own small window: this one keeps its size

    def test_separate_hands_applies_it_only_for_that_choice(self):
        src = _src()
        i = src.index("def _separate_hands(self):")
        body = src[i:i + 9000]
        self.assertIn('_mode == 0 and int(_FC_OPTS.get("split", 0)) > 0', body)
        self.assertIn("_hand_split_apply(result, _ri, _li", body)


if __name__ == "__main__":
    unittest.main()
