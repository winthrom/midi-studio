"""Hand size for the fingering, and the optional low left-hand octave rule (v22ze-347).  Skipped where gui cannot be imported."""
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


def _lh_octaves(gui, low_pitches, velocity=80):
    song = gui.Song()
    rh = gui.Track(name="Piano right", channel=0)
    lh = gui.Track(name="Piano left", channel=0)
    song.tracks = [rh, lh]
    q = song.ticks_per_beat // 4
    pairs = []
    for i, p in enumerate(low_pitches):
        lo = gui.MidiNote(tick=i * q, pitch=p, duration=q, velocity=velocity)
        hi = gui.MidiNote(tick=i * q, pitch=p + 12, duration=q, velocity=velocity)
        lh.notes.extend([lo, hi])
        pairs.append((lo, hi))
    rh.notes.append(gui.MidiNote(tick=0, pitch=72, duration=song.ticks_per_beat, velocity=80))
    return song, pairs


class TestHandSize(unittest.TestCase):
    def tearDown(self):
        try:
            import gui
        except Exception:
            return
        gui._fp_set_hand(1.0)
        gui._FP_OPTS["oct14"] = False
        gui._FP_OPTS["oct14_loud"] = False

    def test_average_hand_is_the_published_table(self):
        gui = _gui()
        gui._fp_set_hand(0.9)
        self.assertNotEqual(gui._FP_SPAN_NOW, gui._FP_SPAN)
        gui._fp_set_hand(1.0)
        self.assertEqual(gui._FP_SPAN_NOW, gui._FP_SPAN)

    def test_smaller_hand_changes_a_wide_stretch(self):
        gui = _gui()
        seq = [[67], [72], [76]]
        gui._fp_set_hand(1.0)
        avg = gui._fp_search(seq, "R")
        gui._fp_set_hand(0.9)
        small = gui._fp_search(seq, "R")
        self.assertEqual([list(d.values())[0] for d in avg], [1, 2, 4])
        self.assertEqual([list(d.values())[0] for d in small], [1, 3, 5])

    def test_larger_hand_changes_a_stretch(self):
        gui = _gui()
        seq = [[51], [53], [58]]
        gui._fp_set_hand(1.0)
        avg = gui._fp_search(seq, "R")
        gui._fp_set_hand(1.1)
        large = gui._fp_search(seq, "R")
        self.assertEqual([list(d.values())[0] for d in avg], [1, 2, 5])
        self.assertEqual([list(d.values())[0] for d in large], [2, 3, 5])

    def test_scale_is_applied_to_all_six_values(self):
        gui = _gui()
        gui._fp_set_hand(0.9)
        for k, v in gui._FP_SPAN.items():
            self.assertEqual(gui._FP_SPAN_NOW[k], tuple(x * 0.9 for x in v))


class TestOctave14(unittest.TestCase):
    def tearDown(self):
        try:
            import gui
        except Exception:
            return
        gui._FP_OPTS["oct14"] = False
        gui._FP_OPTS["oct14_loud"] = False

    def test_off_by_default_no_numbers(self):
        gui = _gui()
        song, pairs = _lh_octaves(gui, (36, 38, 40))
        out = gui._fingering(song, 0, 1)
        self.assertTrue(all(id(n) not in out for pr in pairs for n in pr))

    def test_on_low_left_octave_takes_thumb_and_fourth(self):
        gui = _gui()
        song, pairs = _lh_octaves(gui, (36, 38, 40))
        gui._FP_OPTS["oct14"] = True
        out = gui._fingering(song, 0, 1)
        for lo, hi in pairs:
            self.assertEqual(out[id(lo)][0], 4)
            self.assertEqual(out[id(hi)][0], 1)
            self.assertTrue(out[id(lo)][1])
            self.assertEqual(out[id(lo)][2], "L")

    def test_octave_above_the_limit_is_not_taken(self):
        gui = _gui()
        song, pairs = _lh_octaves(gui, (43, 45, 47))
        gui._FP_OPTS["oct14"] = True
        out = gui._fingering(song, 0, 1)
        self.assertTrue(all(id(n) not in out for pr in pairs for n in pr))

    def test_loud_condition(self):
        gui = _gui()
        gui._FP_OPTS["oct14"] = True
        gui._FP_OPTS["oct14_loud"] = True
        soft, pairs_s = _lh_octaves(gui, (36, 38, 40), velocity=60)
        out = gui._fingering(soft, 0, 1)
        self.assertTrue(all(id(n) not in out for pr in pairs_s for n in pr))
        loud, pairs_l = _lh_octaves(gui, (36, 38, 40), velocity=100)
        out = gui._fingering(loud, 0, 1)
        self.assertEqual(out[id(pairs_l[0][0])][0], 4)

    def test_measuring_flag_still_gives_one_and_five(self):
        gui = _gui()
        song, pairs = _lh_octaves(gui, (36, 38, 40))
        out = gui._fingering(song, 0, 1, octaves=True)
        for lo, hi in pairs:
            self.assertEqual((out[id(lo)][0], out[id(hi)][0]), (5, 1))

    def test_cache_notices_a_change_of_setting(self):
        gui = _gui()
        song, pairs = _lh_octaves(gui, (36, 38, 40))
        first = gui._fingering_cached(song)
        self.assertTrue(all(id(n) not in first for pr in pairs for n in pr))
        gui._FP_OPTS["oct14"] = True
        second = gui._fingering_cached(song)
        self.assertEqual(second[id(pairs[0][0])][0], 4)


SMOKE = """
import sys, os, tempfile
sys.path.insert(0, ROOT)
os.environ["HOME"] = tempfile.mkdtemp()
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
root.withdraw()
import gui
cls = [c for c in vars(gui).values() if isinstance(c, type) and "_fingering_dialog" in vars(c)][0]
class Stub:
    pass
st = Stub()
st.root = root
s = gui.Song()
rh = gui.Track(name="Piano right", channel=0)
lh = gui.Track(name="Piano left", channel=0)
for i in range(4):
    lh.notes += [gui.MidiNote(tick=i * 240, pitch=36 + i, duration=200, velocity=100), gui.MidiNote(tick=i * 240, pitch=48 + i, duration=200, velocity=100)]
rh.notes.append(gui.MidiNote(tick=0, pitch=72, duration=480, velocity=80))
s.tracks = [rh, lh]
st.song = s
calls = []
st._soft_redraw = lambda: calls.append(1)
st._dialog_help_button = lambda *a, **k: None
cls._fingering_dialog(st)
def walk(w):
    yield w
    for c in w.winfo_children():
        yield from walk(c)
cbs = [w for w in walk(st._finger_dlg) if w.winfo_class() == "Checkbutton"]
rbs = [w for w in walk(st._finger_dlg) if w.winfo_class() == "Radiobutton"]
assert len(cbs) == 2 and len(rbs) == 6, (len(cbs), len(rbs))
rbs[-1].invoke()
assert gui._FP_OPTS["hand"] == 1.1 and calls
rbs[-2].invoke()
assert gui._FP_OPTS["hand"] == 1.0
cbs[0].invoke()
assert gui._FP_OPTS["oct14"] is True
assert [v[0] for v in gui._fingering_cached(s).values() if v[2] == "L"] == [4, 1, 4, 1, 4, 1, 4, 1]
cbs[0].invoke()
assert gui._FP_OPTS["oct14"] is False
st._finger_dlg.destroy()
"""


class TestDialog(unittest.TestCase):
    def test_trial_settings_in_the_dialog(self):
        import subprocess
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        r = subprocess.run([sys.executable, "-I", "-c", ("ROOT = %r\n" % root) + SMOKE], capture_output=True, text=True, timeout=90)
        if r.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
