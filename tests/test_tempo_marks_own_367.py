# Tempo marks of the person's own (v22ze-367): saved as MIDI marker events, printed in the Score and in LilyPond, one dialog.
# Every check runs in a separate process (tests/test_gui.py replaces tkinter with a mock for the whole run); the window check
# is skipped when there is no display.
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

COMMON = """
import sys, os, tempfile
sys.path.insert(0, ROOT)
import gui, mido

BAR = 1920
def piece(tmap=(), marks=(), auto=True):
    rh = gui.Track(name="Piano (RH)", channel=0, program=0)
    lh = gui.Track(name="Piano (LH)", channel=1, program=0)
    for b in range(20):
        rh.notes.append(gui.MidiNote(b * BAR, 76, 80, 960, 0))
        lh.notes.append(gui.MidiNote(b * BAR, 40, 80, 960, 1))
    song = gui.Song()
    song.tracks = [rh, lh]
    song.tempo = 500000
    song.tempo_map = list(tmap)
    song._tempo_map_for = song.tempo
    song.tempo_marks = [dict(m) for m in marks]
    song.show_auto_tempo = auto
    return song

def fail(m):
    print(m); sys.exit(1)
"""

LOGIC = COMMON + """
# what is stored in the file
e = gui._tm_encode(56, "poco meno mosso")
if gui._tm_decode(e) != ("mark", 56, "poco meno mosso"): fail("round trip %r" % (gui._tm_decode(e),))
if gui._tm_decode(gui._tm_encode(None, "rit.")) != ("mark", None, "rit."): fail("words only")
if gui._tm_decode(gui._tm_encode(72, "")) != ("mark", 72, ""): fail("number only")
if gui._tm_decode("Composer: Bach") is not None or gui._tm_decode("MS-TEMPO: - | ") is not None or gui._tm_decode("MS-TEMPO: 5 | x") is not None:
    fail("a marker that is not a usable mark must be ignored")
if gui._tm_decode(gui.TEMPO_AUTO_PREFIX + " off") != ("auto", False): fail("auto off")
if gui._tm_clean_words("rit.")[1] != "" or gui._tm_clean_words("\\u2669 = 60")[1] == "" or gui._tm_clean_words("x" * 80)[1] == "":
    fail("words that cannot be stored must be refused")
if gui._tm_clean_words('say "no" \\\\ more')[0] != "say 'no' more": fail("quotes and backslashes: %r" % (gui._tm_clean_words('say "no" \\\\ more')[0],))

# what the Score and LilyPond print
s = piece([(0, 500000), (4 * BAR, 900000)], marks=[{"tick": 7 * BAR, "bpm": None, "words": "rit."}, {"tick": 4 * BAR, "bpm": 50, "words": "meno"}])
mm = s.get_measure_map()
got = gui._tempo_marks_all(s, mm)
if got != {4: (50, "meno"), 7: (None, "rit.")}: fail("own marks replace the file's: %r" % (got,))
s.show_auto_tempo = False
s.tempo_marks = [{"tick": 7 * BAR, "bpm": None, "words": "rit."}]
if gui._tempo_marks_all(s, mm) != {7: (None, "rit.")}: fail("the file's marks can be hidden")
if gui._tempo_mark_text(56, "poco") != "\\u2669 = 56 poco" or gui._tempo_mark_text(None, "rit.") != "rit." or gui._tempo_mark_text(72, "") != "\\u2669 = 72":
    fail("mark text")
if gui._tempo_ly(56, "poco") != '  \\\\tempo "poco" 4 = 56' or gui._tempo_ly(None, "rit.") != '  \\\\tempo "rit."' or gui._tempo_ly(72, "") != "  \\\\tempo 4 = 72":
    fail("lilypond text %r" % (gui._tempo_ly(56, "poco"),))

# saved and read back
d = tempfile.mkdtemp()
p = os.path.join(d, "a.mid")
s = piece(marks=[{"tick": 4 * BAR, "bpm": 56, "words": "poco meno mosso"}, {"tick": 9 * BAR, "bpm": None, "words": "a tempo"}], auto=False)
s.to_mid(p)
m = mido.MidiFile(p)
for tr in m.tracks:
    if not tr or tr[-1].type != "end_of_track": fail("a track does not end properly")
    for x in tr:
        if x.time < 0: fail("negative time")
t0 = m.tracks[0]
a, found = 0, []
for x in t0:
    a += x.time
    if x.type == "marker": found.append((a, x.text))
if (4 * BAR, "MS-TEMPO: 56 | poco meno mosso") not in found or (9 * BAR, "MS-TEMPO: - | a tempo") not in found or (0, "MS-TEMPO-AUTO: off") not in found:
    fail("markers in the first track: %r" % (found,))
if any(x.type in ("sysex",) for tr in m.tracks for x in tr): fail("no system-exclusive events")
back = gui.Song.from_mid(p)
if back.tempo_marks != [{"tick": 4 * BAR, "bpm": 56, "words": "poco meno mosso"}, {"tick": 9 * BAR, "bpm": None, "words": "a tempo"}]:
    fail("read back: %r" % (back.tempo_marks,))
if back.show_auto_tempo is not False: fail("the hidden file marks must stay hidden")
if getattr(back, "lyrics", None) is not None: fail("a tempo marker must not become a lyric")
# a file without our markers
p2 = os.path.join(d, "b.mid")
piece().to_mid(p2)
b2 = gui.Song.from_mid(p2)
if b2.tempo_marks != [] or b2.show_auto_tempo is not True: fail("a file without marks has none")
print("OK")
"""

LY = COMMON + """
d = tempfile.mkdtemp()
def ly(song):
    p = os.path.join(d, "a.ly")
    song.to_ly(p)
    with open(p, encoding="utf-8") as f:
        return f.read()
s = piece([(0, 500000), (4 * BAR, 900000)], marks=[{"tick": 6 * BAR, "bpm": None, "words": "rit."}, {"tick": 4 * BAR, "bpm": 50, "words": "meno"}])
t = ly(s)
if t.count('\\\\tempo "meno" 4 = 50') != 1 or t.count('\\\\tempo "rit."') != 1:
    print(t[-1500:]); sys.exit(1)
if "\\\\tempo 4 = 67" in t: fail("the file's own mark in a bar with your mark must not be printed too")
print("OK")
"""

WINDOW = COMMON + """
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
import types
class F:
    pass
f = F()
f.root = root
f.song = piece([(0, 500000), (4 * BAR, 900000)])
f._undo_stack, f._redo_stack = [], []
f._update_status = lambda: None
f._update_title = lambda: None
f._score_view = None
f._dialog_help_button = lambda dlg, frm, anchor: None
f._push_undo = types.MethodType(gui.MidisoftStudio._push_undo, f)
dlg = gui.MidisoftStudio._tempo_marks_dialog(f)
root.update()
api = dlg.test_api
rows = [r[:3] for r in api["rows"]()]
if rows != [("auto", 4, 67)]: fail("the file's own mark is listed: %r" % (rows,))
for bad in (("1", "60", ""), ("x", "60", ""), ("99", "60", ""), ("5", "abc", ""), ("5", "500", ""), ("5", "", ""), ("5", "", "\\u2669 60")):
    if api["add"](*bad) == "": fail("must be refused: %r" % (bad,))
if f.song.tempo_marks or f._undo_stack: fail("a refused mark must change nothing")
if api["add"]("6", "", "rit.") != "": fail("words only")
if api["add"]("5", "50", "meno mosso") != "": fail("both")
if api["add"]("5", "52", "meno mosso") != "": fail("replace")
if [(m["bpm"], m["words"]) for m in f.song.tempo_marks] != [(52, "meno mosso"), (None, "rit.")]: fail("marks %r" % (f.song.tempo_marks,))
if len(f._undo_stack) != 3: fail("one undo step for each change: %d" % len(f._undo_stack))
act = f._undo_stack[-1]
gui._tm_restore(f.song, act.before)
if [(m["bpm"], m["words"]) for m in f.song.tempo_marks] != [(50, "meno mosso"), (None, "rit.")]: fail("undo")
gui._tm_restore(f.song, act.after)
if api["remove"](6) != "": fail("remove")
if api["remove"](6) == "": fail("removing twice must say so")
api["auto"](False)
if f.song.show_auto_tempo is not False: fail("hide the file's marks")
dlg.destroy()
print("OK")
"""


def run(script):
    return subprocess.run([sys.executable, "-c", "ROOT = %r\n%s" % (ROOT, script)], capture_output=True, text=True, timeout=120)


class OwnTempoMarks(unittest.TestCase):
    def test_saved_and_read_back_as_marker_events(self):
        r = run(LOGIC)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_lilypond_prints_them(self):
        r = run(LY)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipIf(sys.platform.startswith("linux") and not os.environ.get("DISPLAY"), "no display")
    def test_the_dialog_adds_replaces_removes(self):
        r = run(WINDOW)
        if r.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
