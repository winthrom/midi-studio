"""v22ze-330: the singing line sits directly under the words.
  - When a file with lyrics is opened, the track that sings them is found (its notes start where the syllables do; a name
    such as Voice, Vocal, Melody or Solo helps) and moved to be the FIRST track: top of the score, the track list, the
    mixer and the print.  The notes and the sound are unchanged.  A file saved afterwards keeps this track order.
  - That track gets one staff, even with a piano sound, and is never joined to a piano part as one of the "hands".
  - If no track clearly fits the words, the order is left alone.
Run from the repo root (after 329):  python3 patch_v22ze330_voice_under_words.py
"""
import sys, os

TEST = r'''# The singing line is put first, under the words (v22ze-330).  All files here are written by the test.
import os, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import mido
import theory as th
import gui

TUNE = [i * 480 for i in range(12)]


def cand(name, onsets, program=52, channel=0):
    return (name, program, channel, list(onsets))


class Finding(unittest.TestCase):
    def test_the_track_that_matches_the_words(self):
        tracks = [cand("Bass", [i * 960 for i in range(6)]), cand("Strings", [t + 240 for t in TUNE]),
                  cand("Track 3", TUNE)]
        self.assertEqual(th.find_voice_track(TUNE, tracks, 480), 2)

    def test_a_name_helps_when_two_fit(self):
        tracks = [cand("Flute", TUNE), cand("Voice solo", TUNE)]
        self.assertEqual(th.find_voice_track(TUNE, tracks, 480), 1)

    def test_chords_and_drums_are_not_a_voice(self):
        chords = [t for t in TUNE for _ in range(3)]
        tracks = [cand("Guitar", chords), cand("Drums", TUNE, channel=9)]
        self.assertIsNone(th.find_voice_track(TUNE, tracks, 480))

    def test_nothing_fits(self):
        tracks = [cand("Voice", [t + 240 for t in TUNE]), cand("Bass", [])]
        self.assertIsNone(th.find_voice_track(TUNE, tracks, 480))
        self.assertIsNone(th.find_voice_track([], tracks, 480))

    def test_the_hands_of_a_piano_part_stay_together(self):
        pair = [cand("Piano", TUNE, 0), cand("Piano", [i * 1920 for i in range(3)], 0)]
        self.assertIsNone(th.find_voice_track(TUNE, pair, 480))
        named = [cand("Piano right", TUNE, 0), cand("Piano left", [0], 0), cand("Pad", [0], 90)]
        self.assertIsNone(th.find_voice_track(TUNE, named, 480))
        three = [cand("Track 1", TUNE, 0), cand("Track 2", [0, 960], 0), cand("Track 3", [0, 1920], 0)]
        self.assertEqual(th.find_voice_track(TUNE, three, 480), 0)   # two piano tracks are left for the hands


def write(path, specs, words=True):
    """specs: [(track name, program, channel, [onsets], pitch)]; the words go in a track without notes."""
    mid = mido.MidiFile(ticks_per_beat=480)
    if words:
        w = mido.MidiTrack()
        w.append(mido.MetaMessage("track_name", name="Words", time=0))
        prev = 0
        for i, t in enumerate(TUNE):
            w.append(mido.MetaMessage("lyrics", text="la%d " % i, time=t - prev))
            prev = t
        mid.tracks.append(w)
    for name, prog, ch, onsets, pitch in specs:
        tr = mido.MidiTrack()
        tr.append(mido.MetaMessage("track_name", name=name, time=0))
        tr.append(mido.Message("program_change", program=prog, channel=ch, time=0))
        prev = 0
        for t in onsets:
            tr.append(mido.Message("note_on", note=pitch, velocity=80, channel=ch, time=t - prev))
            tr.append(mido.Message("note_off", note=pitch, velocity=0, channel=ch, time=240))
            prev = t + 240
        mid.tracks.append(tr)
    mid.save(path)


SPECS = [("Piano", 0, 0, [i * 960 for i in range(6)], 48), ("Bass", 33, 1, [i * 1920 for i in range(3)], 36),
         ("Voice solo", 0, 2, TUNE, 67)]


class Loading(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.p = os.path.join(self.d, "a.mid")

    def names(self, song):
        return [t.name for t in song.tracks if t.notes]

    def test_voice_goes_first_and_keeps_its_notes(self):
        write(self.p, SPECS)
        song = gui.Song.from_mid(self.p)
        self.assertEqual(self.names(song), ["Voice solo", "Piano", "Bass"])
        voice = [t for t in song.tracks if t.notes][0]
        self.assertIs(song.tracks[0], voice)
        self.assertTrue(voice.lyric_voice)
        self.assertEqual(voice.staff_mode, "single")
        self.assertEqual([n.tick for n in voice.notes], TUNE)
        self.assertEqual((voice.channel, voice.program), (2, 0))
        self.assertEqual(len(song.lyrics.syllables), len(TUNE))

    def test_saved_file_keeps_words_and_order(self):
        write(self.p, SPECS)
        out = os.path.join(self.d, "b.mid")
        gui.Song.from_mid(self.p).to_mid(out)
        again = gui.Song.from_mid(out)
        self.assertEqual(self.names(again), ["Voice solo", "Piano", "Bass"])
        self.assertEqual(len(again.lyrics.syllables), len(TUNE))

    def test_not_a_hand_and_flag_survives_the_score_copy(self):
        write(self.p, [SPECS[2], SPECS[0]])
        song = gui.Song.from_mid(self.p)
        self.assertEqual(gui._hand_tracks(song), (None, None))
        baked = song.bake_to_score()
        self.assertTrue(baked.tracks[0].lyric_voice)
        self.assertEqual(baked.tracks[0].staff_mode, "single")

    def test_without_words_nothing_moves(self):
        write(self.p, SPECS, words=False)
        song = gui.Song.from_mid(self.p)
        self.assertEqual(self.names(song), ["Piano", "Bass", "Voice solo"])
        self.assertFalse(any(getattr(t, "lyric_voice", False) for t in song.tracks))


if __name__ == "__main__":
    unittest.main()
'''

THEORY = '''

# ---- v22ze-330: which track sings the words ---------------------------------------------------------------------------
_VOICE_NAME = re.compile(r"\\b(vocals?|voice|vox|sing\\w*|melody|solo|lead|soprano|alto|tenor|baritone)\\b", re.I)
_HAND_NAME = re.compile(r"\\b(right|left|rh|lh)\\b", re.I)
_KEYBOARD = frozenset(range(0, 8)) | frozenset(range(16, 24))


def find_voice_track(syllable_ticks, tracks, ticks_per_beat):
    """The index of the track that sings the words, or None when no track clearly does.
    tracks: [(name, program, channel, [note start ticks])].  A singing line is (mostly) one note at a time, and its notes
    start where the syllables do.  Maintainer's judgment, not a published method."""
    syl = sorted(set(syllable_ticks))
    if len(syl) < 4:
        return None
    tol = max(1, ticks_per_beat // 8)

    def _near(ticks, t):
        i = bisect.bisect_left(ticks, t - tol)
        return i < len(ticks) and ticks[i] <= t + tol

    best = None
    for i, (name, program, channel, starts) in enumerate(tracks):
        on = sorted(set(starts))
        if channel == 9 or not on or len(on) < 0.8 * len(starts):          # drums, empty, or mostly chords
            continue
        named = bool(_VOICE_NAME.search(name or "")) and "piano" not in (name or "").lower()
        if not named:
            if _HAND_NAME.search(name or ""):
                continue
            if program in _KEYBOARD:       # could be a piano's right hand: only if two other piano tracks remain
                others = sum(1 for k, t in enumerate(tracks) if k != i and t[3] and t[2] != 9 and t[1] in _KEYBOARD)
                if others == 1:
                    continue
        recall = sum(1 for t in syl if _near(on, t)) / float(len(syl))
        precision = sum(1 for t in on if _near(syl, t)) / float(len(on))
        f = 2 * recall * precision / (recall + precision) if recall + precision else 0.0
        if recall < 0.5 or f < (0.35 if named else 0.6):
            continue
        score = f + (0.15 if named else 0.0)
        if best is None or score > best[0]:
            best = (score, i)
    return None if best is None else best[1]
'''

HELPER = '''def _voice_first(song):   # v22ze-330
    """Move the track that sings the words to the top, so it is drawn (and printed) directly under them."""
    ly = getattr(song, "lyrics", None)
    if not ly or not ly.syllables or sum(1 for t in song.tracks if t.notes) < 2:
        return
    i = find_voice_track([s[0] for s in ly.syllables],
                         [(t.name, t.program, t.channel, [n.tick for n in t.notes]) for t in song.tracks],
                         song.ticks_per_beat)
    if i is None:
        return
    tr = song.tracks.pop(i)
    tr.lyric_voice = True          # one staff, and never one of a piano's two hands
    tr.staff_mode = "single"
    song.tracks.insert(0, tr)


class Song:
    def __init__(self):
'''


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


def refuse(msg):
    print("REFUSED: " + msg + "  Nothing changed."); sys.exit(1)


PENDING = {}                                    # path -> (crlf, new text); written only when every edit has succeeded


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
    files = ("gui.py", "sys_platform.py", "theory.py", "docs/USER_GUIDE.md", "docs/MAINTAINING.md")
    for f in files:
        if not os.path.exists(f):
            refuse("run this from the repo root (missing %s)" % f)
    if "class LyricsView(tk.Toplevel):" not in rd("gui.py")[1]:
        refuse("build 329 (karaoke window) must be applied first.")
    before = {f: rd(f)[1] for f in files}
    edit("sys_platform.py", [
        ('APP_VERSION = "22ze-329"', 'APP_VERSION = "22ze-330"', 'APP_VERSION = "22ze-330"'),
    ])
    edit("theory.py", [
        ("\nimport bisect\n", "\nimport bisect\nimport re\n", "\nimport re\n"),
    ]) if "\nimport re\n" not in get("theory.py")[1] else None
    crlf, t = get("theory.py")
    if "def find_voice_track(" not in t:
        PENDING["theory.py"] = (crlf, t.rstrip("\n") + "\n" + THEORY)
    edit("gui.py", [
        ("    find_lyrics,\n", "    find_lyrics,\n    find_voice_track,\n", "    find_voice_track,\n"),
        ("class Song:\n    def __init__(self):\n", HELPER, "def _voice_first(song):"),
        ("        _attach_lyrics(song, mid)   # v22ze-328\n",
         "        _attach_lyrics(song, mid)   # v22ze-328\n        _voice_first(song)          # v22ze-330\n",
         "_voice_first(song)          # v22ze-330"),
        # the score copy used for printing keeps the mark
        ("            out_tr.solo = tr.solo\n",
         "            out_tr.solo = tr.solo\n"
         "            if getattr(tr, \"lyric_voice\", False):   # v22ze-330\n"
         "                out_tr.lyric_voice, out_tr.staff_mode = True, tr.staff_mode\n",
         "out_tr.lyric_voice, out_tr.staff_mode"),
        # print: a voice with a piano sound is not a piano
        ("            return getattr(tr, 'channel', 0) != 9 and 0 <= tr.program <= 7\n",
         "            return (getattr(tr, 'channel', 0) != 9 and 0 <= tr.program <= 7\n"
         "                    and not getattr(tr, 'lyric_voice', False))   # v22ze-330\n",
         "and not getattr(tr, 'lyric_voice', False))   # v22ze-330"),
        # screen: never joined with a neighbouring piano track
        ("            return (\n                ta.program in self._GRAND_STAFF_PROGRAMS\n",
         "            if getattr(ta, \"lyric_voice\", False) or getattr(tb, \"lyric_voice\", False):   # v22ze-330\n"
         "                return False\n"
         "            return (\n                ta.program in self._GRAND_STAFF_PROGRAMS\n",
         "                return False\n            return (\n                ta.program in self._GRAND_STAFF_PROGRAMS\n"),
        # hand tools
        ("        a, b = tr[i], tr[i + 1]\n        if not a.notes or not b.notes:\n",
         "        a, b = tr[i], tr[i + 1]\n"
         "        if getattr(a, \"lyric_voice\", False) or getattr(b, \"lyric_voice\", False):   # v22ze-330\n"
         "            continue\n"
         "        if not a.notes or not b.notes:\n",
         "getattr(a, \"lyric_voice\", False) or getattr(b,"),
    ])
    edit("docs/USER_GUIDE.md", [
        ("The window shows words; it does not sing them.\n",
         "The window shows words; it does not sing them.\n"
         "- **The singing line**: when you open a file with lyrics, the track whose notes go with the words is moved to the "
         "top, directly under the words in the score, and gets one staff. Saving the file keeps that order. If no track "
         "clearly fits the words, the order is not changed.\n",
         "- **The singing line**:"),
    ])
    edit("docs/MAINTAINING.md", [
        ("Singing voice (decided 2026-11-30):",
         "The singing line (v22ze-330): `theory.find_voice_track` picks the track whose note starts match the syllables\n"
         "(name hints help; maintainer's judgment); `_voice_first` moves it to `song.tracks[0]` on load, sets\n"
         "`lyric_voice` and one staff. The reorder is real (saved with the file) because render order must equal track\n"
         "order for clicking and editing.\n"
         "Singing voice (decided 2026-11-30):",
         "The singing line (v22ze-330)"),
    ])
    changed = {f: v for f, v in PENDING.items() if v[1] != before[f]}
    for f, (crlf, t) in changed.items():
        wr(f, t, crlf)
    test = os.path.join("tests", "test_lyrics_voice.py")
    if not os.path.exists(test) or rd(test)[1] != TEST:
        wr(test, TEST, False)
        changed[test] = None
    import py_compile
    for f in ("gui.py", "theory.py", "sys_platform.py", test):
        py_compile.compile(f, doraise=True)
    print("Done." if changed else "Already applied. Nothing changed.")


main()
