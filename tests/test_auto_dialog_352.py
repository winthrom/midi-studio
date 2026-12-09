"""Auto-Correct dialog and run (v22ze-352): Remove short rests is off by default; Separate hands can always be ticked and is ticked
for a file whose two parts are not a right and a left hand; a deliberate tick on a file with two parts is not asked about again."""
import inspect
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


def _cls(gui):
    return [c for c in vars(gui).values() if isinstance(c, type) and "_auto_correct_run" in vars(c)][0]


def _track(gui, name, notes):
    t = gui.Track(name=name, channel=0)
    for tick, pitch in notes:
        t.notes.append(gui.MidiNote(tick=tick, pitch=pitch, duration=60, velocity=80))
    return t


class TestDialogDefaults(unittest.TestCase):
    def setUp(self):
        self.src = inspect.getsource(_cls(_gui())._auto_correct_score)

    def test_remove_short_rests_is_off_by_default(self):
        self.assertIn("v_rsr = tk.BooleanVar(value=False)", self.src)

    def test_separate_hands_is_never_disabled(self):
        self.assertNotIn('c1.config(state="disabled")', self.src)
        self.assertIn("sep, fix, rsr = bool(v_sep.get()),", self.src)   # no "and not two"

    def test_the_tick_is_set_from_the_look_of_the_parts(self):
        self.assertIn("_parts_are_hands(self.song, ri, li)", self.src)
        self.assertIn("v_sep = tk.BooleanVar(value=(not two) or (not _hands_ok))", self.src)


class TestRunGuard(unittest.TestCase):
    def _run(self, confirmed):
        gui = _gui()
        cls = _cls(gui)
        asked = []

        class Root:
            def config(self, **k):
                pass

            def update_idletasks(self):
                pass

        class Stub:
            pass
        st = Stub()
        st.root = Root()
        mix = [(i * 120, 40 + (i * 7) % 48) for i in range(60)]
        st.song = gui.Song()
        st.song.tracks = [_track(gui, "a", mix), _track(gui, "b", [(t + 30, p) for t, p in mix])]
        st._grand_staff_guard = lambda *a: asked.append(1) or True
        st._push_undo = lambda a: None
        st._swap_whole_song = lambda w, deep=True: None
        st._show_compare = lambda title, text, offer_undo=False: None
        cls._auto_correct_run(st, True, False, False, chords=False, span=12, notes=5, leave_out=True, confirmed=confirmed)
        return asked

    def test_a_deliberate_tick_on_a_file_with_two_parts_is_not_asked_again(self):
        self.assertEqual(self._run(True), [])

    def test_a_file_without_two_parts_still_gets_the_question(self):
        self.assertEqual(self._run(False), [1])


if __name__ == "__main__":
    unittest.main()
