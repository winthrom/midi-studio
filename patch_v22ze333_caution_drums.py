"""v22ze-333: the drum track (or the singing line) is no longer taken for a keyboard.
A drum track is on channel 9 and often has sound number 0, which is "piano".  The Caution light came on for a file with
no piano (Belive.mid) while Separate Hands, which skips drums, rightly said there was no such instrument.  The same
mistake could pair a piano track and a neighbouring drum track as a right and left hand; that is fixed too.
Run from the repo root (after 332):  python3 patch_v22ze333_caution_drums.py
"""
import sys, os

TEST = r'''# The Caution light and the drum track (v22ze-333).  Files written here.
import os, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import mido
import gui


def song_with(parts):
    mid = mido.MidiFile(type=1, ticks_per_beat=480)
    for name, ch, prog, pitch in parts:
        t = mido.MidiTrack()
        t.append(mido.MetaMessage("track_name", name=name, time=0))
        t.append(mido.Message("program_change", channel=ch, program=prog, time=0))
        for i in range(4):
            t.append(mido.Message("note_on", channel=ch, note=pitch, velocity=80, time=0 if i == 0 else 80))
            t.append(mido.Message("note_off", channel=ch, note=pitch, velocity=0, time=400))
        mid.tracks.append(t)
    p = os.path.join(tempfile.mkdtemp(), "t.mid")
    mid.save(p)
    return gui.Song.from_mid(p)


class Caution(unittest.TestCase):
    def test_drums_with_sound_number_zero_are_not_a_keyboard(self):
        s = song_with([("Lead", 1, 80, 72), ("Drums", 9, 0, 38)])
        self.assertFalse(gui._is_one_keyboard_track(s))

    def test_a_real_piano_still_warns(self):
        s = song_with([("Piano", 0, 0, 60), ("Drums", 9, 0, 38)])
        self.assertTrue(gui._is_one_keyboard_track(s))

    def test_a_piano_next_to_drums_is_not_a_pair_of_hands(self):
        s = song_with([("Piano", 0, 0, 60), ("Drums", 9, 0, 38)])
        self.assertEqual(gui._hand_tracks(s), (None, None))

    def test_the_person_can_still_make_it_grand(self):
        s = song_with([("Lead", 1, 80, 72), ("Drums", 9, 0, 38)])
        for t in s.tracks:
            if t.channel == 9:
                t.staff_mode = "grand"
        self.assertTrue(gui._is_one_keyboard_track(s))


if __name__ == "__main__":
    unittest.main()
'''


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


def refuse(msg):
    print("REFUSED: " + msg + "  Nothing changed."); sys.exit(1)


PENDING = {}


def get(path):
    if path not in PENDING:
        PENDING[path] = rd(path)
    return PENDING[path]


def edit(path, pairs):
    crlf, t = get(path)
    for old, new, marker in pairs:
        if marker in t:
            continue
        if t.count(old) != 1:
            refuse("anchor not found exactly once in %s: %r" % (path, old[:70]))
        t = t.replace(old, new)
    PENDING[path] = (crlf, t)


def main():
    files = ("gui.py", "sys_platform.py", "docs/MAINTAINING.md")
    for f in files:
        if not os.path.exists(f):
            refuse("run this from the repo root (missing %s)" % f)
    if "def background_percent(" not in rd("gui.py")[1]:
        refuse("build 332 (Background slider) must be applied first.")
    before = {f: rd(f)[1] for f in files}
    edit("sys_platform.py", [('APP_VERSION = "22ze-332"', 'APP_VERSION = "22ze-333"', 'APP_VERSION = "22ze-333"')])
    edit("gui.py", [
        ('    mode = getattr(tr, "staff_mode", "auto")\n'
         '    return mode == "grand" or (mode != "single" and tr.program in _KEYBOARD_PROGRAMS)\n',
         '    mode = getattr(tr, "staff_mode", "auto")\n'
         '    if mode == "grand":\n'
         '        return True\n'
         '    # v22ze-333: the drum channel and the singing line are never taken for a keyboard (drums often carry sound 0)\n'
         '    return (mode != "single" and tr.program in _KEYBOARD_PROGRAMS and getattr(tr, "channel", 0) != 9\n'
         '            and not getattr(tr, "lyric_voice", False))\n',
         "never taken for a keyboard"),
        ('        mode = getattr(t, "staff_mode", "auto")\n'
         '        if t.notes and (mode == "grand" or (mode != "single" and t.program in _KEYBOARD_PROGRAMS)):\n'
         '            return _hand_tracks(song) == (None, None)\n',
         '        if t.notes and _track_is_grand(t):   # v22ze-333\n'
         '            return _hand_tracks(song) == (None, None)\n',
         "if t.notes and _track_is_grand(t):"),
    ])
    edit("gui.py", [
        ("                (a.program in piano and b.program in piano):\n            return i, i + 1\n",
         "                (a.program in piano and b.program in piano\n"
         "                 and getattr(a, \"channel\", 0) != 9 and getattr(b, \"channel\", 0) != 9):   # v22ze-333\n"
         "            return i, i + 1\n",
         "and getattr(b, \"channel\", 0) != 9):   # v22ze-333"),
    ])
    edit("docs/MAINTAINING.md", [
        ("The singing line (v22ze-330):",
         "Caution light (v22ze-333): `_track_is_grand` (also used by `_is_one_keyboard_track`) skips channel 9 and the\n"
         "singing line; a track the person set to Grand is still grand.  Same rule as `keyboard_choices`.\n"
         "The singing line (v22ze-330):",
         "Caution light (v22ze-333):"),
    ])
    changed = {f: v for f, v in PENDING.items() if v[1] != before[f]}
    for f, (cr, t) in changed.items():
        wr(f, t, cr)
    test = os.path.join("tests", "test_keyboard_drums.py")
    if not os.path.exists(test) or rd(test)[1] != TEST:
        wr(test, TEST, False)
        changed[test] = None
    import py_compile
    for f in ("gui.py", "sys_platform.py", test):
        py_compile.compile(f, doraise=True)
    print("Done." if changed else "Already applied. Nothing changed.")


main()
