"""v22ze-328: lyrics, stage 1 (read, show, keep).
  - A MIDI file's lyric events (and karaoke .kar words) are read when a piece is opened: syllables with their times, line
    breaks (\\r, \\n, "/", "\\"), "_" (words sung on one note), the "`" hold marker, and the text encoding (UTF-8,
    Windows-1252, Shift-JIS) are recognised.
  - Track list: a "Lyrics" row above the instruments (not a track: Delete, Rename, Mute and the rest ignore it).
  - Score: a line of words above the staves, each syllable at its time; a hyphen joins the syllables of a word.
  - Saving keeps every lyric event exactly as it was (also when the file kept them on its tempo track, or was type 0).
  - Limits: at most 20,000 lyric events are read and each is read to 200 characters; the file itself keeps all of them.
  Nothing is edited yet (that is stage 4); print and LilyPond do not show lyrics yet (stage 3).
Run from the repo root (after 327):  python3 patch_v22ze328_lyrics_read.py
"""
import sys, os

TEST = r'''# Lyrics, stage 1: reading, showing and keeping (v22ze-328).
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
'''

THEORY = r'''

# ---- v22ze-328: lyrics (read from a MIDI file's lyric events or karaoke .kar words) ------------------------------------
MAX_LYRIC_EVENTS = 20000      # lyric events read from one file; the file itself keeps every one when it is saved
MAX_LYRIC_TEXT = 200          # characters read from one lyric event


class Lyrics:
    """The words of a piece, read only.  syllables = [(tick, text, joined, newline)]: `joined` means the next syllable
    continues the same word (no space after this one); `newline` means a new line of words starts here."""

    def __init__(self):
        self.syllables = []
        self.track = None          # which track of the file held them (0 = the first)
        self.track_name = ""
        self.kind = "lyrics"       # "lyrics" (FF 05 events) or "text" (karaoke .kar words in text events)
        self.encoding = "ascii"
        self.total = 0             # lyric events in the file
        self.limited = False
        self.clipped = 0           # events longer than MAX_LYRIC_TEXT

    def summary(self):
        s = "%d syllables" % len(self.syllables)
        if self.track_name:
            s += " (" + self.track_name + ")"
        if self.limited:
            s += ". This file has %d lyric events; only the first %d are shown. The file itself keeps all of them" % (
                self.total, MAX_LYRIC_EVENTS)
        return s


def decode_lyric_texts(texts):
    """mido reads text events as Latin-1, which keeps the original bytes.  Work out which encoding the file really used
    (UTF-8, then Shift-JIS when it reads as Japanese, then Windows-1252; otherwise Latin-1 as read) and decode every event.  Returns (texts, name)."""
    import codecs
    raws = []
    for t in texts:
        try:
            raws.append(t.encode("latin-1"))
        except UnicodeEncodeError:
            return list(texts), "as read"
    allb = b"".join(raws)
    if all(b < 128 for b in allb):
        return list(texts), "ascii"
    def _plausible(enc, txt):        # Shift-JIS bytes also decode as Windows-1252 (as "\u201a\u00a0"), so Shift-JIS must look like Japanese
        if enc != "shift_jis":
            return True
        hi = [ch for ch in txt if ord(ch) > 127]
        jp = [ch for ch in hi if 0x3000 <= ord(ch) <= 0x30FF or 0x4E00 <= ord(ch) <= 0x9FFF or 0xFF00 <= ord(ch) <= 0xFFEF]
        return bool(hi) and len(jp) * 2 >= len(hi)
    for enc in ("utf-8", "shift_jis", "cp1252"):
        try:
            if not _plausible(enc, allb.decode(enc)):
                continue
        except UnicodeDecodeError:
            continue
        dec = codecs.getincrementaldecoder(enc)(errors="replace")   # a character may be split between two events
        out = [dec.decode(r, final=False) for r in raws]
        if out:
            out[-1] += dec.decode(b"", final=True)
        return out, enc
    return list(texts), "latin-1"


def find_lyrics(streams):
    """streams: [(track index, [(tick, "lyrics" or "text", text), ...])].  Lyric events (type "lyrics") win; a karaoke file
    (a text event starting "@K") holds its words in text events.  The track with the most such events is used.  Returns
    Lyrics or None."""
    best = None
    for ti, evs in streams:
        n = sum(1 for e in evs if e[1] == "lyrics")
        if n and (best is None or n > best[0]):
            best = (n, ti, "lyrics")
    def _word_text(t):
        return not (t.startswith("@") or t.startswith("Composer:") or t.startswith("Saved by MIDI Studio"))
    if best is None and any(k == "text" and t.startswith("@K") for _ti, evs in streams for _t, k, t in evs):
        for ti, evs in streams:
            n = sum(1 for _t, k, t in evs if k == "text" and _word_text(t))
            if n and (best is None or n > best[0]):
                best = (n, ti, "text")
    if best is None:
        return None
    _n, ti, kind = best
    evs = []
    for tk, tx_kind, tx in dict(streams)[ti]:
        if tx_kind == kind and (kind == "lyrics" or _word_text(tx)):
            evs.append((tk, tx))
    evs.sort(key=lambda e: e[0])
    ly = Lyrics()
    ly.track, ly.kind, ly.total = ti, kind, len(evs)
    if len(evs) > MAX_LYRIC_EVENTS:
        ly.limited = True
        evs = evs[:MAX_LYRIC_EVENTS]
    texts, ly.encoding = decode_lyric_texts([e[1] for e in evs])
    syl, pending = [], True
    def _word_end():
        if syl:
            t, x, _j, nl = syl[-1]
            syl[-1] = (t, x, False, nl)
    for (tick, _raw), text in zip(evs, texts):
        if len(text) > MAX_LYRIC_TEXT:
            text = text[:MAX_LYRIC_TEXT]
            ly.clipped += 1
        parts = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        for i, part in enumerate(parts):
            if i > 0:
                pending = True
            if part[:1] in ("/", "\\"):          # karaoke: "/" starts a paragraph, "\" a line
                pending = True
                part = part[1:]
            if part == "":
                continue
            core = part.strip(" ")
            if part.startswith(" "):
                _word_end()
            if core in ("", "`"):                # only a space, or the hold marker: no word, but the last word ends
                _word_end()
                continue
            joined = not (part.endswith(" ") or part.endswith("_"))
            syl.append((tick, core.replace("_", " "), joined, pending))
            pending = False
    ly.syllables = syl
    return ly if syl else None
'''

GUI_HELPER = r'''def _attach_lyrics(song, mid):   # v22ze-328
    """Read the words of the piece from the MIDI file `mid` into song.lyrics.  When the file kept them where Song.from_mid
    does not keep events (its tempo track, or a type 0 file), they are remembered in song._orphan_events so a save writes
    them back."""
    try:
        streams = []
        for ti, mt in enumerate(mid.tracks):
            a, evs = 0, []
            for m in mt:
                a += m.time
                if m.type in ("lyrics", "text"):
                    evs.append((a, m.type, str(m.text)))
            if evs:
                streams.append((ti, evs))
        ly = find_lyrics(streams)
        if ly is None:
            return
        ti = ly.track
        t0_has_notes = bool(mid.tracks) and any(m.type == "note_on" and m.velocity > 0 for m in mid.tracks[0])
        single = mid.type == 0 and len(mid.tracks) == 1
        if single or (ti == 0 and not t0_has_notes):
            ly.track_name = "in the file's first track" if not single else "in the file"
            a, keep = 0, []
            for m in mid.tracks[ti]:
                a += m.time
                if m.type == ly.kind and not (m.type == "text" and str(m.text).startswith(("Composer:", "Saved by MIDI Studio"))):
                    keep.append((a, m.copy(time=0)))
            song._orphan_events = keep
        else:
            ly.track_name = (mid.tracks[ti].name or "").strip() or ("track %d" % (ti + 1))
        song.lyrics = ly
    except Exception:
        song.lyrics = None


'''

GUI_SCORE_METHODS = r'''    def _lyric_font_size(self):   # v22ze-328
        return max(7, int(10 * self._zoom))

    def _lyric_h(self):   # v22ze-328: height of the line of words above the staves (0 when the piece has no lyrics)
        ly = getattr(getattr(self.app, "song", None), "lyrics", None)
        if not ly or not ly.syllables:
            return 0
        return 2 * self._lyric_font_size() + 12

    def _draw_lyric_row(self, c, song):   # v22ze-328
        """The words, each syllable at its time, on one band above the staves.  A hyphen joins the syllables of a word.  A
        syllable that would run into the one before it goes on a second line of the band."""
        ly = getattr(song, "lyrics", None)
        h = self._lyric_h()
        if not ly or not ly.syllables or h <= 0:
            return
        fs = self._lyric_font_size()
        font = ("TkDefaultFont", fs)
        c.create_text(4, 4 + fs, text="Lyrics", anchor="w", fill="#7a869a", font=("TkDefaultFont", max(7, fs - 2), "bold"), tags="lyrics")
        end = [-1e9, -1e9]
        syl = ly.syllables
        for i, (tick, text, joined, _nl) in enumerate(syl):
            if joined and i + 1 < len(syl) and not syl[i + 1][3]:
                text = text + "-"
            x = self._tick_to_x(tick)
            line = 0 if x >= end[0] else (1 if x >= end[1] else 0)
            c.create_text(x, 4 + fs + line * (fs + 3), text=text, anchor="w", fill="#1f3d7a", font=font, tags="lyrics")
            end[line] = x + len(text) * fs * 0.62 + 3

'''


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


def refuse(msg):
    print("REFUSED: " + msg + "  Nothing changed."); sys.exit(1)


def edit(path, pairs):
    crlf, t = rd(path)
    t0 = t
    for old, new, marker in pairs:
        if marker in t:
            continue
        if t.count(old) != 1:
            refuse("anchor not found exactly once in %s: %r" % (path, old[:70]))
        t = t.replace(old, new)
    if t != t0:
        wr(path, t, crlf)
        return True
    return False


def main():
    for f in ("gui.py", "sys_platform.py", "theory.py", "docs/USER_GUIDE.md", "docs/MAINTAINING.md"):
        if not os.path.exists(f):
            refuse("run this from the repo root (missing %s)" % f)
    ch = edit("sys_platform.py", [
        ('APP_VERSION = "22ze-327"', 'APP_VERSION = "22ze-328"', 'APP_VERSION = "22ze-328"'),
    ])
    ch |= edit("theory.py", [
        ("\n\n# ---- v22ze-328: lyrics", None, None)] if False else [])
    crlf, t = rd("theory.py")
    if "def find_lyrics(" not in t:
        wr("theory.py", t.rstrip("\n") + "\n" + THEORY, crlf); ch = True
    ch |= edit("gui.py", [
        ("    GM_INSTRUMENTS,\n    NOTE_NAMES,\n    key_sig_accidentals,\n    key_sig_to_ly,\n)",
         "    GM_INSTRUMENTS,\n    NOTE_NAMES,\n    find_lyrics,\n    key_sig_accidentals,\n    key_sig_to_ly,\n)",
         "    find_lyrics,\n    key_sig_accidentals,"),
        ("class Song:\n    def __init__(self):\n        self.ticks_per_beat = 480\n",
         GUI_HELPER + "class Song:\n    def __init__(self):\n        self.ticks_per_beat = 480\n",
         "def _attach_lyrics(song, mid):"),
        ("        self.tempo_map: list = []\n        self._tempo_map_for = None\n\n    @property\n    def bpm(self):",
         "        self.tempo_map: list = []\n        self._tempo_map_for = None\n"
         "        self.lyrics = None            # v22ze-328: the words (theory.Lyrics), read only\n"
         "        self._orphan_events = []      # v22ze-328: lyric events the file kept where tracks are not kept; saved back as they were\n"
         "\n    @property\n    def bpm(self):",
         "self._orphan_events = []      # v22ze-328"),
        ("        song._tempo_map_for = song.tempo\n        return song\n",
         "        song._tempo_map_for = song.tempo\n        _attach_lyrics(song, mid)   # v22ze-328\n        return song\n",
         "_attach_lyrics(song, mid)   # v22ze-328"),
        ("        mid.tracks.append(tt)\n        for tr in self.tracks:\n            # v22ze-191: join ties",
         "        _orph = getattr(self, \"_orphan_events\", None)   # v22ze-328: lyric events kept as they were\n"
         "        if _orph:\n"
         "            _abs, _a = [], 0\n"
         "            for _m in tt:\n"
         "                _a += _m.time\n"
         "                _abs.append((_a, _m))\n"
         "            _abs.extend((_t, _m) for _t, _m in _orph)\n"
         "            _abs.sort(key=lambda x: x[0])\n"
         "            tt = mido.MidiTrack()\n"
         "            _p = 0\n"
         "            for _t, _m in _abs:\n"
         "                tt.append(_m.copy(time=_t - _p))\n"
         "                _p = _t\n"
         "        mid.tracks.append(tt)\n        for tr in self.tracks:\n            # v22ze-191: join ties",
         "_orph = getattr(self, \"_orphan_events\", None)   # v22ze-328"),
        ('        new_song.key_sig = getattr(self, "key_sig", "C")\n',
         '        new_song.key_sig = getattr(self, "key_sig", "C")\n'
         '        new_song.lyrics = getattr(self, "lyrics", None)   # v22ze-328\n'
         '        new_song._orphan_events = list(getattr(self, "_orphan_events", None) or [])\n',
         'new_song.lyrics = getattr(self, "lyrics", None)   # v22ze-328'),
        ('        out.key_sig = getattr(self, "key_sig", "C")   # v22ze-254: keep the key the user set\n',
         '        out.key_sig = getattr(self, "key_sig", "C")   # v22ze-254: keep the key the user set\n'
         '        out.lyrics = getattr(self, "lyrics", None)   # v22ze-328\n'
         '        out._orphan_events = list(getattr(self, "_orphan_events", None) or [])\n',
         'out.lyrics = getattr(self, "lyrics", None)   # v22ze-328'),
        ('            except Exception:\n                self._mark_hint = ""\n            try:   # v22ze-262: the file as loaded',
         '            except Exception:\n                self._mark_hint = ""\n'
         '            try:   # v22ze-328: the words, if the file has any\n'
         '                _ly328 = getattr(self.song, "lyrics", None)\n'
         '                if _ly328:\n'
         '                    self._mark_hint += "  |  Lyrics: " + _ly328.summary()\n'
         '            except Exception:\n'
         '                pass\n'
         '            try:   # v22ze-262: the file as loaded',
         "self._mark_hint += \"  |  Lyrics: \""),
        ("        self.track_list.delete(0,tk.END)\n        visible = self.visible_tracks()\n        self._track_list_map = [orig_idx for orig_idx, tr, name in visible]\n        for orig_idx, tr, display_name in visible:\n",
         "        self.track_list.delete(0,tk.END)\n        visible = self.visible_tracks()\n        self._track_list_map = [orig_idx for orig_idx, tr, name in visible]\n"
         "        _ly328 = getattr(self.song, \"lyrics\", None)   # v22ze-328: the Lyrics row is not a track (its map entry is None)\n"
         "        self._lyrics_rows = 1 if (_ly328 and _ly328.syllables) else 0\n"
         "        if self._lyrics_rows:\n"
         "            self._track_list_map.insert(0, None)\n"
         "            self.track_list.insert(tk.END, \"[  ] \" + \"Lyrics\".ljust(14) + \" \" + str(len(_ly328.syllables)) + \" syllables\")\n"
         "        for orig_idx, tr, display_name in visible:\n",
         "self._lyrics_rows = 1 if (_ly328 and _ly328.syllables) else 0"),
        ("        self.track_list.selection_clear(0,tk.END); self.track_list.selection_set(idx)\n",
         "        self.track_list.selection_clear(0,tk.END); self.track_list.selection_set(idx + getattr(self, \"_lyrics_rows\", 0))   # v22ze-328\n",
         "self.track_list.selection_set(idx + getattr(self, \"_lyrics_rows\", 0))   # v22ze-328"),
        ("        self.track_list.selection_set(len(self.song.tracks)-1)\n",
         "        self.track_list.selection_set(len(self.song.tracks)-1 + getattr(self, \"_lyrics_rows\", 0))   # v22ze-328\n",
         "self.track_list.selection_set(len(self.song.tracks)-1 + getattr(self, \"_lyrics_rows\", 0))"),
        ("    def _track_yo(self, ti, tracks=None):\n        _top = 4 + getattr(self, \"STRIP_RESERVE\", 40)  # v22v: strip headroom\n",
         GUI_SCORE_METHODS +
         "    def _track_yo(self, ti, tracks=None):\n        _top = 4 + self._lyric_h() + getattr(self, \"STRIP_RESERVE\", 40)  # v22v: strip headroom; v22ze-328: the words\n",
         "    def _lyric_h(self):   # v22ze-328"),
        ("        # Draw per-measure status strip above the first stave\n        self._draw_measure_strip(c, mmap, song, tracks)\n",
         "        self._draw_lyric_row(c, song)   # v22ze-328\n        # Draw per-measure status strip above the first stave\n        self._draw_measure_strip(c, mmap, song, tracks)\n",
         "self._draw_lyric_row(c, song)   # v22ze-328"),
    ])
    ch |= edit("docs/USER_GUIDE.md", [
        ("# 11. Telling me about a problem\n",
         "**Lyrics.** If a MIDI file holds words (lyric events, or a karaoke `.kar` file), the program reads them when you open it. The track list shows a **Lyrics** row above the instruments. It is not a track: Delete, Rename, Mute and Solo do nothing to it. The Score shows the words on a line above the staves, each syllable at its time, with a hyphen joining the syllables of a word; if two syllables would overlap, one goes on a second line. Saving keeps every lyric event exactly as it was. Limits: the program reads the first 20,000 lyric events and 200 characters of each; the file itself keeps all of them, and a message in the status line says when something was left out. The text encoding (UTF-8, Windows-1252 or Shift-JIS) is recognised from the bytes, so a rare file may show odd letters; the notes are never affected. You cannot edit the words yet, and they do not appear in the print or the exported files yet; both are planned for this same release.\n\n"
         "# 11. Telling me about a problem\n",
         "**Lyrics.** If a MIDI file holds words"),
    ])
    ch |= edit("docs/MAINTAINING.md", [
        ("### 0.4.2 (planned): security and the fixes it needs\n",
         "### Lyrics (agreed 2026-11-29; all four stages go into 0.4.2)\n\n"
         "Stage 1 DONE (v22ze-328): read, show and keep. `theory.find_lyrics` reads lyric events (FF 05) or karaoke `.kar` text\n"
         "events (a text event starting \"@K\"), from the track with the most; `\\r`, `\\n`, a leading `/` or `\\` start a line,\n"
         "`_` is a space inside one syllable, a lone \"`\" is a hold marker (not shown); the encoding is UTF-8, then Windows-1252,\n"
         "then Shift-JIS when it reads as Japanese, then Windows-1252 (a later menu may let the person choose). Limits: 20,000 events, 200 characters each (just-under and\n"
         "just-over tests in tests/test_lyrics_read.py); the events themselves are never trimmed. Lyrics live in `Song.lyrics`\n"
         "(a read-only view); the file's own events stay in the tracks' event lists and are saved back as they were. Events\n"
         "on a tempo track (track 0 without notes) or in a type 0 file are kept in `Song._orphan_events` and written to the\n"
         "tempo track on save. Test files for this stage are the program's own small files; third-party karaoke files were\n"
         "used by the maintainer privately and are not in the repository.\n"
         "Stage 2 (karaoke window with syllable highlight, large text), stage 3 (lyrics in print, LilyPond and MusicXML: word\n"
         "to note matching, hyphens, melismas) and stage 4 (typing and editing lyrics, Undo, follow-the-notes) are still to do.\n"
         "Lyrics move with the notes only in stage 4: until then a tool that changes note times does not move the words.\n\n"
         "### 0.4.2 (planned): security and the fixes it needs\n",
         "### Lyrics (agreed 2026-11-29; all four stages go into 0.4.2)"),
    ])
    p = os.path.join("tests", "test_lyrics_read.py")
    if not os.path.exists(p) or open(p, encoding="utf-8").read() != TEST:
        open(p, "w", encoding="utf-8", newline="\n").write(TEST); ch = True
    import py_compile
    for f in ("gui.py", "sys_platform.py", "theory.py"):
        py_compile.compile(f, doraise=True)
    print("Done." if ch else "Already applied. Nothing changed.")


main()
