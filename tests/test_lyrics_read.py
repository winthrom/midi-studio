# Lyrics, stage 1: reading, showing and keeping (v22ze-328).
# Text rules are tested directly (theory.py needs no window); file loading and saving run in a separate process because
# tests/test_gui.py replaces tkinter with a mock for the whole run; the window checks are skipped when there is no display.
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import theory as th


def ev(tick, text, kind="lyrics"):
    return (tick, kind, text)


def words(streams):
    return th.find_lyrics(streams)


class TextRules(unittest.TestCase):
    def test_no_lyrics(self):
        self.assertIsNone(words([]))
        self.assertIsNone(words([(1, [ev(0, "Composer: X", "text"), ev(5, "hello", "text")])]))    # plain text is not lyrics

    def test_syllables_words_and_lines(self):
        ly = words([(2, [ev(0, "No "), ev(10, "mat"), ev(20, "ter "), ev(30, "\r"), ev(40, "how ")])])
        s = ly.syllables
        self.assertEqual([x[1] for x in s], ["No", "mat", "ter", "how"])
        self.assertEqual([x[2] for x in s], [False, True, False, False])     # "mat" continues into "ter"
        self.assertEqual([x[3] for x in s], [True, False, False, True])      # a new line starts at "No" and at "how"
        self.assertEqual(ly.track, 2)

    def test_underscore_and_hold_marker(self):
        ly = words([(1, [ev(0, "ing_to_you "), ev(5, "` "), ev(9, "me ")])])
        self.assertEqual([x[1] for x in ly.syllables], ["ing to you", "me"])

    def test_karaoke_text_events(self):
        st = [(1, [ev(0, "@KMIDI KARAOKE FILE", "text"), ev(0, "@LENGL", "text"), ev(0, "@TSong", "text"),
                   ev(10, "/Hel", "text"), ev(20, "lo ", "text"), ev(30, "\\you ", "text")])]
        ly = words(st)
        self.assertEqual([x[1] for x in ly.syllables], ["Hel", "lo", "you"])
        self.assertEqual([x[3] for x in ly.syllables], [True, False, True])
        self.assertEqual(ly.kind, "text")

    def test_busiest_track_is_used(self):
        ly = words([(1, [ev(0, "a ")]), (4, [ev(0, "a "), ev(5, "b ")])])
        self.assertEqual(ly.track, 4)

    def test_event_limit_just_under_and_over(self):
        n = th.MAX_LYRIC_EVENTS
        ly = words([(1, [ev(i, "a ") for i in range(n)])])
        self.assertFalse(ly.limited)
        self.assertEqual(len(ly.syllables), n)
        ly = words([(1, [ev(i, "a ") for i in range(n + 1)])])
        self.assertTrue(ly.limited)
        self.assertEqual(len(ly.syllables), n)
        self.assertIn(str(n), ly.summary())

    def test_text_limit_just_under_and_over(self):
        n = th.MAX_LYRIC_TEXT
        ly = words([(1, [ev(0, "a" * n)])])
        self.assertEqual((len(ly.syllables[0][1]), ly.clipped), (n, 0))
        ly = words([(1, [ev(0, "a" * (n + 1))])])
        self.assertEqual((len(ly.syllables[0][1]), ly.clipped), (n, 1))

    def test_encodings(self):
        def one(raw_bytes):
            return words([(1, [ev(0, raw_bytes.decode("latin-1"))])])
        self.assertEqual(one("café ".encode("utf-8")).syllables[0][1], "café")
        self.assertEqual(one("café ".encode("utf-8")).encoding, "utf-8")
        self.assertEqual(one("café ".encode("cp1252")).syllables[0][1], "café")
        self.assertEqual(one("café ".encode("cp1252")).encoding, "cp1252")
        self.assertEqual(one("あい ".encode("shift_jis")).syllables[0][1], "あい")
        self.assertEqual(one("あい ".encode("shift_jis")).encoding, "shift_jis")
        self.assertEqual(one(b"plain ").encoding, "ascii")

    def test_utf8_character_split_between_two_events(self):
        b = "é".encode("utf-8")
        ly = words([(1, [ev(0, ("x" + chr(b[0])).replace("x", "caf")), ev(5, chr(b[1]) + " ")])])
        self.assertEqual("".join(x[1] for x in ly.syllables), "café")


COMMON = """
import sys, os, tempfile
sys.path.insert(0, ROOT)
import gui, mido
from mido import MetaMessage as M, Message as G, MidiFile, MidiTrack

TPB = 480
D = tempfile.mkdtemp()

def notes(tr, ch=0, n=8):
    tr.append(G("program_change", channel=ch, program=0, time=0))
    for i in range(n):
        tr.append(G("note_on", channel=ch, note=60 + i, velocity=80, time=0 if i == 0 else 0))
        tr.append(G("note_off", channel=ch, note=60 + i, velocity=0, time=TPB))

LY = [("No ", 0), ("mat", 480), ("ter ", 480), ("\\r", 480), ("how ", 0), ("hard ", 480)]

def lyric_msgs(kind="lyrics", extra_delta=0):
    out = []
    for text, dt in LY:
        out.append(M(kind, text=text, time=dt + (extra_delta if not out else 0)))
    return out

def make(name, shape):
    m = MidiFile(type=1 if shape != "type0" else 0, ticks_per_beat=TPB)
    cond = MidiTrack(); cond.append(M("set_tempo", tempo=500000, time=0)); cond.append(M("time_signature", numerator=4, denominator=4, time=0))
    if shape == "conductor":
        cond.append(M("track_name", name="Words", time=0))
        cond.extend(lyric_msgs())
    t1 = MidiTrack(); t1.append(M("track_name", name="Melody", time=0)); notes(t1)
    if shape == "inside":
        # lyric events in the note track, merged by time
        ab = 0; evs = []
        for msg in t1:
            ab += msg.time; evs.append((ab, 0, msg))
        ab = 0
        for msg in lyric_msgs():
            ab += msg.time; evs.append((ab, 1, msg))
        evs.sort(key=lambda e: (e[0], e[1]))
        t1 = MidiTrack(); p = 0
        for ab, _, msg in evs:
            t1.append(msg.copy(time=ab - p)); p = ab
    if shape == "type0":
        t0 = MidiTrack(); t0.append(M("set_tempo", tempo=500000, time=0)); t0.append(M("time_signature", numerator=4, denominator=4, time=0))
        notes(t0)
        ab = 0; evs = []
        for msg in t0:
            ab += msg.time; evs.append((ab, 0, msg))
        ab = 0
        for msg in lyric_msgs():
            ab += msg.time; evs.append((ab, 1, msg))
        evs.sort(key=lambda e: (e[0], e[1]))
        t0 = MidiTrack(); p = 0
        for ab, _, msg in evs:
            t0.append(msg.copy(time=ab - p)); p = ab
        m.tracks.append(t0)
    else:
        m.tracks.append(cond)
        m.tracks.append(t1)
        if shape == "words":
            w = MidiTrack(); w.append(M("track_name", name="Words", time=0)); w.extend(lyric_msgs()); m.tracks.append(w)
        if shape == "kar":
            w = MidiTrack(); w.append(M("track_name", name="Words", time=0))
            w.append(M("text", text="@KMIDI KARAOKE FILE", time=0)); w.append(M("text", text="@LENGL", time=0))
            w.append(M("text", text="\\\\" + "No ", time=0))
            w.append(M("text", text="mat", time=480)); w.append(M("text", text="ter ", time=480)); w.append(M("text", text="/how ", time=480))
            m.tracks.append(w)
    p = os.path.join(D, name + ".mid"); m.save(p)
    return p

def lyric_events(path):
    out = []
    for tr in MidiFile(path).tracks:
        ab = 0
        for msg in tr:
            ab += msg.time
            if msg.type in ("lyrics", "text") and not msg.text.startswith(("Composer:", "Saved by MIDI Studio")):
                out.append((ab, msg.type, msg.text))
    return sorted(out)
"""

FILES = COMMON + """
def fail(m): print(m); sys.exit(1)
for shape in ("inside", "words", "conductor", "type0", "kar"):
    p = make(shape, shape)
    before = lyric_events(p)
    if not before: fail(shape + ": test file has no lyrics")
    song = gui.Song.from_mid(p)
    ly = song.lyrics
    if ly is None: fail(shape + ": no lyrics found")
    want = ["No", "mat", "ter", "how"] if shape == "kar" else ["No", "mat", "ter", "how", "hard"]
    if [s[1] for s in ly.syllables] != want: fail("%s: syllables %r" % (shape, [s[1] for s in ly.syllables]))
    out1 = os.path.join(D, shape + "-saved.mid"); song.to_mid(out1)
    if lyric_events(out1) != before: fail("%s: the lyric events changed on save:\\n%r\\n%r" % (shape, before, lyric_events(out1)))
    song2 = gui.Song.from_mid(out1)
    out2 = os.path.join(D, shape + "-saved2.mid"); song2.to_mid(out2)
    if lyric_events(out2) != before: fail("%s: a second save changed the lyrics" % shape)
    if [s[1] for s in song2.lyrics.syllables] != want: fail(shape + ": lyrics differ after reopening")
# no lyrics: nothing changes
m = MidiFile(type=1, ticks_per_beat=TPB); c = MidiTrack(); c.append(M("set_tempo", tempo=500000, time=0)); t = MidiTrack(); notes(t)
m.tracks.append(c); m.tracks.append(t); q = os.path.join(D, "plain.mid"); m.save(q)
s = gui.Song.from_mid(q)
if s.lyrics is not None: fail("a file with no lyrics must have lyrics None")
# many events: the file keeps all of them, the program reads the first 20000
import theory
n = theory.MAX_LYRIC_EVENTS + 5
m = MidiFile(type=1, ticks_per_beat=TPB); c = MidiTrack(); c.append(M("set_tempo", tempo=500000, time=0))
w = MidiTrack(); w.append(M("track_name", name="Words", time=0))
for i in range(n): w.append(M("lyrics", text="a ", time=1))
t = MidiTrack(); notes(t); m.tracks.extend([c, t, w]); q = os.path.join(D, "many.mid"); m.save(q)
s = gui.Song.from_mid(q)
if not s.lyrics.limited or len(s.lyrics.syllables) != theory.MAX_LYRIC_EVENTS: fail("limit not applied")
o = os.path.join(D, "many-saved.mid"); s.to_mid(o)
if len(lyric_events(o)) != n: fail("saving lost lyric events beyond the limit: %d of %d" % (len(lyric_events(o)), n))
print("OK")
"""

WINDOW = COMMON + """
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
import types
def fail(m): print(m); sys.exit(1)
class T:
    position_ticks = 0
    def is_playing(self): return False
    def is_recording(self): return False
class A: pass

def build(song):
    app = A()
    app.song = song; app.transport = T(); app._open_windows = []; app._score_view = None
    app._undo_stack = []; app._redo_stack = []; app._score_setup_dlg = None
    app._update_status = lambda: None; app._update_title = lambda: None
    app._refresh_track_list = lambda: None; app._draw_overview = lambda: None
    app._push_undo = types.MethodType(gui.MidisoftStudio._push_undo, app)
    app._undo = types.MethodType(gui.MidisoftStudio._undo, app)
    app._redo = types.MethodType(gui.MidisoftStudio._redo, app)
    app._hear_notes = lambda notes: None
    for w in root.winfo_children():
        w.destroy()
    sv = gui.ScoreView(root, app)
    app._score_view = sv
    app._refresh_views = lambda: sv._draw()
    sv.pack(fill="both", expand=True)
    for _ in range(10): root.update()
    sv._draw(); root.update()
    return app, sv

root.geometry("1000x400+0+0")
plain = gui.Song.from_mid(make("inside", "inside")); plain.lyrics = None
app, sv = build(plain)
y_plain = sv._track_yo(0, [plain.tracks[0]])
if sv._lyric_h() != 0 or sv.canvas.find_withtag("lyrics"): fail("no lyrics: no row expected")
song = gui.Song.from_mid(make("inside2", "inside"))
app, sv = build(song)
h = sv._lyric_h()
if h <= 0: fail("lyrics: the row has no height")
if sv._track_yo(0, [song.tracks[0]]) != y_plain + h: fail("the staves must move down by the row height")
items = [i for i in sv.canvas.find_withtag("lyrics") if sv.canvas.type(i) == "text"]
texts = [sv.canvas.itemcget(i, "text") for i in items]
if "mat-" not in texts or "No" not in texts: fail("syllables not drawn / no hyphen: %r" % texts)
xs = {sv.canvas.itemcget(i, "text"): sv.canvas.coords(i)[0] for i in items}
if not (xs["No"] < xs["mat-"] < xs["ter"]): fail("syllables are not in time order across the page")
if abs((xs["mat-"] - xs["No"]) - (sv._tick_to_x(480) - sv._tick_to_x(0))) > 1: fail("a syllable is not at its time")
# track list: a Lyrics row, not a track
lb = tk.Listbox(root)
class B: pass
b = B(); b.song = song; b.track_list = lb; b._rec_armed = None; b._draw_overview = lambda: None; b._mixer_pane = None; b._score_view = None
b.transport = T()
b.visible_tracks = types.MethodType(gui.MidisoftStudio.visible_tracks, b)
gui.MidisoftStudio._refresh_track_list(b)
rows = lb.get(0, "end")
if not rows[0].lstrip("[ MSR]").startswith("Lyrics"): fail("first row should be Lyrics: %r" % (rows,))
if len(rows) != 1 + len([t for t in song.tracks if t.notes]): fail("row count %r" % (rows,))
b._selected_track_idx = types.MethodType(gui.MidisoftStudio._selected_track_idx, b)
lb.selection_set(0)
if b._selected_track_idx() is not None: fail("the Lyrics row must not stand for a track")
lb.selection_clear(0, "end"); lb.selection_set(1)
if b._selected_track_idx() != b._track_list_map[1] or b._track_list_map[1] is None: fail("the first instrument row must still map to its track")
print("OK")
"""


class Files(unittest.TestCase):
    def test_reading_and_keeping(self):
        r = subprocess.run([sys.executable, "-I", "-c", "ROOT = %r\n%s" % (ROOT, FILES)], capture_output=True, text=True, timeout=240)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-1500:])
        self.assertIn("OK", r.stdout)


class Window(unittest.TestCase):
    def test_row_and_words(self):
        r = subprocess.run([sys.executable, "-I", "-c", "ROOT = %r\n%s" % (ROOT, WINDOW)], capture_output=True, text=True, timeout=240)
        if r.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-1500:])
        self.assertIn("OK", r.stdout)


if __name__ == "__main__":
    unittest.main()
