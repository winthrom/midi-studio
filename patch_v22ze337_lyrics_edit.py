"""v22ze-337: lyrics stage 4 -- typing and editing the words.
  - View > Edit lyrics... (and an "Edit words..." button in the Lyrics window) opens a box holding the words laid out
    note by note.  Paste or type, press Apply: the words are fitted onto the notes of the singing track, kept in the
    file when you save, and Edit > Undo takes them back.
  - In the box: a space separates words; a hyphen splits a word into syllables (ev-ery-bod-y); _ is a note that holds the
    syllable before it (a melisma); a new line starts a new line of words; \\- keeps a real hyphen.
  - A piece with no words can be given some the same way.
Run from the repo root (after 336):  python3 patch_v22ze337_lyrics_edit.py
"""
import sys, os

THEORY_CODE = r'''

# ---- v22ze-337: editing lyrics ----------------------------------------------------------------------------------------
def track_onsets(note_ticks, ticks_per_beat):
    """Where the notes of one line start: the sorted ticks, notes that start together (a chord) counting once."""
    tol = max(1, ticks_per_beat // 16)
    out = []
    for t in sorted(note_ticks):
        if not out or t - out[-1] > tol:
            out.append(t)
    return out


def placed_syllables(syllables, onset_ticks, ticks_per_beat):
    """Like place_syllables (same matching), but each entry is (text, joined, newline) so the words can be written out
    again.  Returns (entries, placed)."""
    on = list(onset_ticks)
    tol = max(1, ticks_per_beat // 4)
    entries = [None] * len(on)
    ptr = placed = 0
    for tick, text, joined, nl in sorted(syllables, key=lambda s: s[0]):
        j = bisect.bisect_left(on, tick, lo=ptr)
        best = None
        for k in (j - 1, j):
            if ptr <= k < len(on) and abs(on[k] - tick) <= tol:
                if best is None or abs(on[k] - tick) < abs(on[best] - tick):
                    best = k
        if best is None:
            continue
        entries[best] = (text, joined, nl)
        ptr = best + 1
        placed += 1
    return entries, placed


def lyric_text_for_notes(syllables, onset_ticks, ticks_per_beat):
    """The words laid out note by note for the editing box: a hyphen after a syllable that the next one continues, _ for a
    note with no syllable of its own, a new line where a line of words starts.  Returns (text, left_out) where left_out is
    how many syllables sit on no note and so are not shown."""
    entries, placed = placed_syllables(syllables, onset_ticks, ticks_per_beat)
    out, glue = [], False
    for e in entries:
        if e is None:
            tok, joined, nl = "_", False, False
        else:
            text, joined, nl = e
            tok = text.replace("-", "\\-").replace(" ", "_")
            if joined:
                tok += "-"
        if nl and out:
            out.append("\n")
        elif out and out[-1] != "\n" and not (glue and e is not None):
            out.append(" ")
        out.append(tok)
        glue = bool(e is not None and joined)
    return "".join(out), len(syllables) - placed


def parse_lyric_text(text):
    """The editing box -> [(kind, text, joined, newline)], kind "syl" or "hold".  A space separates words; - splits a word
    into syllables (a hyphen at the end of a word means the next word continues it); a lone _ is a note that holds the
    syllable before it; _ inside a word is a space; \\- is a real hyphen; each new line starts a new line of words."""
    items, pending = [], True
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        toks = line.split()
        if not toks:
            continue
        for tok in toks:
            if tok == "_":
                items.append(("hold", "", False, False))
                continue
            raw = tok.replace("\\-", "\x00")
            trailing = raw.endswith("-")
            parts = [p.replace("\x00", "-").replace("_", " ") for p in raw.split("-")]
            parts = [p for p in parts if p.strip() != ""]
            for i, p in enumerate(parts):
                items.append(("syl", p, (i < len(parts) - 1) or trailing, pending))
                pending = False
        pending = True
    for k in range(len(items) - 1, -1, -1):          # the last syllable ends its word
        if items[k][0] == "syl":
            items[k] = ("syl", items[k][1], False, items[k][3])
            break
    return items


def fit_lyrics(items, onset_ticks):
    """Lay parse_lyric_text items on the notes in order: a syllable takes the next note, a hold passes one.  Returns
    (syllables, extra, notes_left): syllables = [(tick, text, joined, newline)]; extra = syllables with no note left;
    notes_left = notes after the last item."""
    syl, k, extra = [], 0, 0
    for kind, text, joined, nl in items:
        if k >= len(onset_ticks):
            if kind == "syl":
                extra += 1
            continue
        if kind == "syl":
            syl.append((onset_ticks[k], text, joined, nl))
        k += 1
    return syl, extra, max(0, len(onset_ticks) - k)


def lyric_event_text(text, joined, newline):
    """The text of the lyric event that holds one syllable: a space after it when the word ends, a backslash before it
    when a line of words starts (the karaoke way, which find_lyrics reads back)."""
    return ("\\" if newline else "") + text + ("" if joined else " ")
'''

GUI_CODE = r'''@dataclass
class LyricsAction:   # v22ze-337: one edit of the words (undo/redo)
    description: str
    before: dict
    after: dict


def _lyrics_snapshot(song):   # v22ze-337
    return {"lyrics": getattr(song, "lyrics", None),
            "orphan": list(getattr(song, "_orphan_events", None) or []),
            "tracks": [(t, list(t.events), getattr(t, "lyric_voice", False), t.staff_mode) for t in song.tracks]}


def _lyrics_restore(song, snap):   # v22ze-337
    song.lyrics = snap["lyrics"]
    song._orphan_events = list(snap["orphan"])
    for t, ev, lv, sm in snap["tracks"]:
        t.events = list(ev)
        t.lyric_voice = lv
        t.staff_mode = sm
    song.modified = True


def _apply_lyrics(song, syllables, track_index):   # v22ze-337
    """Replace the words of the piece with `syllables` ([(tick, text, joined, newline)]), sung by song.tracks[track_index].
    The old word events leave the file's data and the new ones are saved with the conductor events.  With no syllables the
    words are removed.  Returns a LyricsAction for the undo stack."""
    before = _lyrics_snapshot(song)
    old = getattr(song, "lyrics", None)
    kind = old.kind if old else "lyrics"
    old_track = old.track_name if old else None

    def is_word(m, in_lyric_track):
        if kind == "lyrics":
            return m.type == "lyrics"
        return (in_lyric_track and m.type == "text"
                and not str(m.text).startswith(("@", "Composer:", "Saved by MIDI Studio")))
    song._orphan_events = [(t, m) for t, m in (getattr(song, "_orphan_events", None) or []) if not is_word(m, True)]
    for tr in song.tracks:
        tr.events = [e for e in tr.events if not is_word(e.msg, tr.name == old_track)]
    if syllables:
        for tick, text, joined, nl in syllables:
            raw = lyric_event_text(text, joined, nl).encode("utf-8").decode("latin-1")   # mido writes text as Latin-1
            song._orphan_events.append((tick, mido.MetaMessage("lyrics", text=raw, time=0)))
        ly = Lyrics()
        ly.syllables = list(syllables)
        ly.kind, ly.total = "lyrics", len(syllables)
        ly.track_name = song.tracks[track_index].name or ("track %d" % (track_index + 1))
        ly.encoding = "ascii" if all(ord(c) < 128 for s in syllables for c in s[1]) else "utf-8"
        song.lyrics = ly
    else:
        song.lyrics = None
    for i, tr in enumerate(song.tracks):
        tr.lyric_voice = bool(syllables) and i == track_index
        if tr.lyric_voice:
            tr.staff_mode = "single"          # one staff, never one of a piano's two hands
    song.modified = True
    return LyricsAction("Edit lyrics", before, _lyrics_snapshot(song))


@dataclass
class CalibrationAction:'''

EDITOR_CODE = r'''# ---- v22ze-337: Edit lyrics window ----------------------------------------------------------------------------------------
class LyricsEditor(tk.Toplevel):
    HELP = ("Paste or type the words.  A space separates words.  A hyphen splits a word into syllables: ev-ery-bod-y.  "
            "_ is a note that holds the syllable before it.  A new line starts a new line of words.  "
            "Write \\- for a real hyphen.  The words go onto the notes of the track you choose, one syllable per note.")

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        song = app.song
        self.title("Edit lyrics")
        self.geometry("820x560")
        self._tracks = [(i, t) for i, t in enumerate(song.tracks) if t.notes]
        ly = getattr(song, "lyrics", None)
        pick = next((k for k, (_i, t) in enumerate(self._tracks) if getattr(t, "lyric_voice", False)), None)
        if pick is None and ly and ly.syllables:
            try:
                j = find_voice_track([s[0] for s in ly.syllables],
                                     [(t.name, t.program, t.channel, [n.tick for n in t.notes]) for _i, t in self._tracks],
                                     song.ticks_per_beat)
                pick = j
            except Exception:
                pick = None
        self._pristine = True
        self._left_out = 0
        self._job = None
        tk.Label(self, text=self.HELP, wraplength=780, justify=tk.LEFT, anchor="w").pack(fill=tk.X, padx=10, pady=(8, 4))
        row = tk.Frame(self)
        row.pack(fill=tk.X, padx=10)
        tk.Label(row, text="Put the words on:").pack(side=tk.LEFT)
        self._track_var = tk.StringVar(self)
        names = ["%s  (%d notes)" % (t.name or "Track %d" % (i + 1),
                                     len(track_onsets([n.tick for n in t.notes], song.ticks_per_beat)))
                 for i, t in self._tracks]
        self._combo = ttk.Combobox(row, textvariable=self._track_var, values=names, state="readonly", width=44)
        self._combo.pack(side=tk.LEFT, padx=6)
        self._combo.current(pick if pick is not None else 0)
        self._combo.bind("<<ComboboxSelected>>", lambda e: self._track_changed())
        bar = tk.Frame(self)                      # the buttons and the count stay in view however big the text is
        bar.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=8)
        tk.Button(bar, text="Apply", width=10, command=self._apply).pack(side=tk.RIGHT, padx=(6, 0))
        tk.Button(bar, text="Cancel", width=10, command=self.destroy).pack(side=tk.RIGHT)
        self._status = tk.Label(self, text="", anchor="w", justify=tk.LEFT, wraplength=780, fg="#333")
        self._status.pack(side=tk.BOTTOM, fill=tk.X, padx=10)
        body = tk.Frame(self)
        body.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)
        self._text = tk.Text(body, wrap=tk.WORD, undo=True, height=8, font=("TkDefaultFont", 13))
        sb = ttk.Scrollbar(body, orient=tk.VERTICAL, command=self._text.yview)
        self._text.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self._text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._fill()
        self._text.bind("<<Modified>>", self._modified)
        self._text.focus_set()

    def _onsets(self):
        i, t = self._tracks[self._combo.current()]
        return i, track_onsets([n.tick for n in t.notes], self.app.song.ticks_per_beat)

    def _fill(self):
        ly = getattr(self.app.song, "lyrics", None)
        _i, on = self._onsets()
        text, self._left_out = lyric_text_for_notes(ly.syllables if ly else [], on, self.app.song.ticks_per_beat)
        self._text.delete("1.0", tk.END)
        self._text.insert("1.0", text)
        self._text.edit_reset()
        self._text.edit_modified(False)
        self._pristine = True
        self._update()

    def _track_changed(self):
        if self._pristine:
            self._fill()
        else:
            self._update()

    def _modified(self, _e=None):
        if self._text.edit_modified():
            self._pristine = False
            self._text.edit_modified(False)
            if self._job is not None:
                self.after_cancel(self._job)
            self._job = self.after(200, self._update)

    def _counts(self):
        _i, on = self._onsets()
        items = parse_lyric_text(self._text.get("1.0", tk.END))
        syl, extra, left = fit_lyrics(items, on)
        return items, on, syl, extra, left

    def _update(self):
        self._job = None
        items, on, syl, extra, left = self._counts()
        s = "%d syllables on %d notes" % (len(syl), len(on))
        holds = sum(1 for it in items if it[0] == "hold")
        if holds:
            s += " (%d held)" % holds
        if extra:
            s += ".  %d syllables have no note left and will be left out" % extra
        elif syl and left:
            s += ".  The last %d notes have no words" % left
        if self._pristine and self._left_out:
            s += ".  %d of the old words did not sit on a note of this track and are not shown" % self._left_out
        self._status.configure(text=s + ".")

    def _apply(self):
        items, on, syl, extra, left = self._counts()
        song = self.app.song
        if not syl:
            if not (getattr(song, "lyrics", None) and song.lyrics.syllables):
                messagebox.showinfo("Edit lyrics", "There are no words to apply.", parent=self)
                return
            if not messagebox.askyesno("Edit lyrics", "The box is empty.  Remove all the words from this piece?", parent=self):
                return
        elif extra and not messagebox.askyesno(
                "Edit lyrics", "%d syllables have no note left and will be left out.\n\nApply anyway?" % extra, parent=self):
            return
        i, _on = self._onsets()
        self.app._apply_lyrics_edit(syl, i)
        self.destroy()


class MidiListView(tk.Toplevel):'''

APP_METHODS = r'''    def _edit_lyrics(self):   # v22ze-337
        self.root.focus_set()   # dismiss any open menu
        if not self.song or not any(t.notes for t in self.song.tracks):
            messagebox.showinfo("Edit lyrics", "There are no notes to put words on.", parent=self.root)
            return
        for w in self._open_windows:
            try:
                if isinstance(w, LyricsEditor) and w.winfo_exists():
                    w.lift(); w.focus_force(); return
            except Exception: pass
        self._open_windows.append(LyricsEditor(self.root, self))

    def _apply_lyrics_edit(self, syllables, track_index):   # v22ze-337
        action = _apply_lyrics(self.song, syllables, track_index)
        self._push_undo(action)
        self._refresh_views()
        self._update_title()

    def _open_list_view(self):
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


TEST = r'''# Editing lyrics (v22ze-337).  Window checks run in a separate process and are skipped when there is no display.
# Named to sort after test_gui, which mocks Tk before gui is imported.
import os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import mido
import theory as th
import gui

NOTES = [(0, 480), (480, 480), (960, 480), (1440, 1440), (2880, 480), (3360, 480)]
WORDS = ["Hel", "lo ", "my ", "dear ", "old", "friend "]


def write(path, karaoke=False):
    """A singing line (Voice) with six words, and a bass.  karaoke: the words are text events in the first track."""
    mid = mido.MidiFile(type=1, ticks_per_beat=480)
    cond = mido.MidiTrack()
    cond.append(mido.MetaMessage("track_name", name="Words" if karaoke else "Conductor", time=0))
    cond.append(mido.MetaMessage("set_tempo", tempo=500000, time=0))
    if karaoke:
        cond.append(mido.MetaMessage("text", text="@KMIDI KARAOKE FILE", time=0))
        cond.append(mido.MetaMessage("text", text="@TSong", time=0))
        last = 0
        for (st, _d), w in zip(NOTES, WORDS):
            cond.append(mido.MetaMessage("text", text=("\\" if st == 0 else "") + w, time=st - last))
            last = st
    mid.tracks.append(cond)
    v = mido.MidiTrack()
    v.append(mido.MetaMessage("track_name", name="Voice", time=0))
    v.append(mido.Message("program_change", channel=1, program=54, time=0))
    ev = []
    for (st, du), w in zip(NOTES, WORDS):
        ev.append((st, 1, mido.Message("note_on", note=64, velocity=80, channel=1)))
        if not karaoke:
            ev.append((st, 0, mido.MetaMessage("lyrics", text=w)))
        ev.append((st + du, 0, mido.Message("note_off", note=64, velocity=0, channel=1)))
    ev.sort(key=lambda e: (e[0], e[1]))
    last = 0
    for tick, _o, m in ev:
        v.append(m.copy(time=tick - last))
        last = tick
    mid.tracks.append(v)
    b = mido.MidiTrack()
    b.append(mido.MetaMessage("track_name", name="Bass", time=0))
    b.append(mido.Message("program_change", channel=2, program=33, time=0))
    for i in range(4):
        b.append(mido.Message("note_on", channel=2, note=40, velocity=80, time=0))
        b.append(mido.Message("note_off", channel=2, note=40, velocity=0, time=960))
    mid.tracks.append(b)
    mid.save(path)


def voice_index(song):
    return next(i for i, t in enumerate(song.tracks) if t.name == "Voice")


def lyric_events(path):
    out = []
    for tr in mido.MidiFile(path).tracks:
        for m in tr:
            if m.type == "lyrics":
                out.append(m.text)
    return out


def words(song):
    return [(t, x, j, n) for t, x, j, n in song.lyrics.syllables]


class Text(unittest.TestCase):
    def test_parse(self):
        items = th.parse_lyric_text("Hel-lo my _ dear\nev-ery-bod-y")
        self.assertEqual([(k, t, j) for k, t, j, _n in items],
                         [("syl", "Hel", True), ("syl", "lo", False), ("syl", "my", False), ("hold", "", False),
                          ("syl", "dear", False), ("syl", "ev", True), ("syl", "ery", True), ("syl", "bod", True),
                          ("syl", "y", False)])
        self.assertEqual([n for k, _t, _j, n in items if k == "syl"], [True, False, False, False, True, False, False, False])

    def test_trailing_hyphen_escape_and_underscore(self):
        items = th.parse_lyric_text("sing- ing well\\-known to_you")
        self.assertEqual([(t, j) for k, t, j, _n in items], [("sing", True), ("ing", False), ("well-known", False),
                                                             ("to you", False)])

    def test_fit_on_the_notes(self):
        syl, extra, left = th.fit_lyrics(th.parse_lyric_text("a _ b c d"), [0, 480, 960, 1440])
        self.assertEqual([(t, x) for t, x, _j, _n in syl], [(0, "a"), (960, "b"), (1440, "c")])
        self.assertEqual((extra, left), (1, 0))
        syl, extra, left = th.fit_lyrics(th.parse_lyric_text("a b"), [0, 480, 960])
        self.assertEqual((len(syl), extra, left), (2, 0, 1))

    def test_a_chord_counts_as_one_note(self):
        self.assertEqual(th.track_onsets([0, 3, 480, 480, 960], 480), [0, 480, 960])

    def test_the_box_text_reads_back_as_the_same_words(self):
        syl = [(0, "Hel", True, True), (480, "lo", False, False), (960, "my-way", False, False),
               (1440, "ing to", False, True)]
        on = [0, 480, 720, 960, 1440]
        text, left = th.lyric_text_for_notes(syl, on, 480)
        self.assertEqual(text, "Hel-lo _ my\\-way\ning_to")
        self.assertEqual(left, 0)
        back, extra, _l = th.fit_lyrics(th.parse_lyric_text(text), on)
        self.assertEqual(extra, 0)
        self.assertEqual(back, syl)


class Apply(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        self.a, self.b = os.path.join(d, "a.mid"), os.path.join(d, "b.mid")

    def new_words(self, s):
        on = th.track_onsets([n.tick for n in s.tracks[voice_index(s)].notes], s.ticks_per_beat)
        syl, _e, _l = th.fit_lyrics(th.parse_lyric_text("Good-bye my dear\nold friend"), on)
        return syl

    def test_new_words_are_saved_and_read_back(self):
        write(self.a)
        s = gui.Song.from_mid(self.a)
        syl = self.new_words(s)
        gui._apply_lyrics(s, syl, voice_index(s))
        self.assertEqual(words(s), syl)
        s.to_mid(self.b)
        self.assertEqual(lyric_events(self.b), ["\\Good", "bye ", "my ", "dear ", "\\old ", "friend "])   # the old ones are gone
        r = gui.Song.from_mid(self.b)
        self.assertEqual(words(r), syl)

    def test_undo_and_redo(self):
        write(self.a)
        s = gui.Song.from_mid(self.a)
        old = words(s)
        act = gui._apply_lyrics(s, self.new_words(s), voice_index(s))
        gui._lyrics_restore(s, act.before)
        s.to_mid(self.b)
        self.assertEqual(words(gui.Song.from_mid(self.b)), old)
        gui._lyrics_restore(s, act.after)
        s.to_mid(self.b)
        self.assertEqual(words(gui.Song.from_mid(self.b)), self.new_words(s))

    def test_accents_and_other_scripts(self):
        write(self.a)
        s = gui.Song.from_mid(self.a)
        on = th.track_onsets([n.tick for n in s.tracks[voice_index(s)].notes], s.ticks_per_beat)
        syl, _e, _l = th.fit_lyrics(th.parse_lyric_text("Se-ñor Ñandú 日本 你好 café à"), on)
        gui._apply_lyrics(s, syl, voice_index(s))
        s.to_mid(self.b)
        self.assertEqual(words(gui.Song.from_mid(self.b)), syl)

    def test_removing_the_words(self):
        write(self.a)
        s = gui.Song.from_mid(self.a)
        gui._apply_lyrics(s, [], voice_index(s))
        self.assertIsNone(s.lyrics)
        s.to_mid(self.b)
        self.assertEqual(lyric_events(self.b), [])
        self.assertFalse(any(getattr(t, "lyric_voice", False) for t in s.tracks))

    def test_a_karaoke_file_keeps_its_header_and_loses_its_old_words(self):
        write(self.a, karaoke=True)
        s = gui.Song.from_mid(self.a)
        self.assertEqual(s.lyrics.kind, "text")
        syl = self.new_words(s)
        gui._apply_lyrics(s, syl, voice_index(s))
        s.to_mid(self.b)
        texts = [m.text for tr in mido.MidiFile(self.b).tracks for m in tr if m.type == "text"]
        self.assertIn("@KMIDI KARAOKE FILE", texts)
        self.assertFalse([x for x in texts if x in ("lo ", "my ", "dear ", "friend ", "\\Hel")])
        r = gui.Song.from_mid(self.b)
        self.assertEqual(words(r), syl)

    def test_words_on_a_piece_that_had_none(self):
        write(self.a)
        s = gui.Song.from_mid(self.a)
        gui._apply_lyrics(s, [], voice_index(s))
        s.to_mid(self.a)
        s2 = gui.Song.from_mid(self.a)
        self.assertIsNone(s2.lyrics)
        syl = self.new_words(s2)
        gui._apply_lyrics(s2, syl, voice_index(s2))
        self.assertEqual(words(s2), syl)
        self.assertTrue(s2.tracks[voice_index(s2)].lyric_voice)


CODE = """
import sys, os, tempfile
sys.path.insert(0, ROOT); sys.path.insert(0, ROOT + "/tests")
os.environ["HOME"] = tempfile.mkdtemp()
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
import gui, midi_io
import test_lyrics_edit as T
gui._maybe_show_no_synth_dialog = midi_io._maybe_show_no_synth_dialog = lambda *a, **k: None
app = gui.MidisoftStudio(root)
d = tempfile.mkdtemp(); T.write(d + "/a.mid")
s = gui.Song.from_mid(d + "/a.mid")
app.song = s; app.transport.song = s
old = T.words(s)
app._edit_lyrics(); root.update()
ed = [w for w in app._open_windows if isinstance(w, gui.LyricsEditor)][0]
assert ed._text.get("1.0", "end").strip() == "Hel-lo my dear old-friend", repr(ed._text.get("1.0", "end"))
assert ed._tracks[ed._combo.current()][1].name == "Voice"
ed._text.delete("1.0", "end"); ed._text.insert("1.0", "Good-bye my dear\\nold friend"); root.update()
ed._update()
assert "6 syllables on 6 notes" in ed._status.cget("text"), ed._status.cget("text")
ed._apply(); root.update()
new = T.words(s)
assert [x[1] for x in new] == ["Good", "bye", "my", "dear", "old", "friend"], new
assert len(app._undo_stack) == 1
app._undo(); assert T.words(s) == old
app._redo(); assert T.words(s) == new
"""


class Window(unittest.TestCase):
    def test_the_edit_window(self):
        r = subprocess.run([sys.executable, "-I", "-c", ("ROOT = %r\n" % ROOT) + CODE], capture_output=True, text=True,
                           timeout=180)
        if r.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr[-1200:])


if __name__ == "__main__":
    unittest.main()
'''


def main():
    files = ("gui.py", "theory.py", "sys_platform.py", "docs/USER_GUIDE.md", "docs/MAINTAINING.md")
    for f in files:
        if not os.path.exists(f):
            refuse("run this from the repo root (missing %s)" % f)
    if "def program_at(" not in rd("theory.py")[1]:
        refuse("build 336 must be applied first.")
    before = {f: rd(f)[1] for f in files}
    edit("sys_platform.py", [('APP_VERSION = "22ze-336"', 'APP_VERSION = "22ze-337"', 'APP_VERSION = "22ze-337"')])

    crlf, t = get("theory.py")
    if "def parse_lyric_text(" not in t:
        PENDING["theory.py"] = (crlf, t.rstrip("\n") + "\n" + THEORY_CODE)

    edit("gui.py", [
        ("    program_at,\n",
         "    program_at,\n    Lyrics,\n    track_onsets,\n    placed_syllables,\n    lyric_text_for_notes,\n    parse_lyric_text,\n"
         "    fit_lyrics,\n    lyric_event_text,\n",
         "    parse_lyric_text,\n"),
        ("@dataclass\nclass CalibrationAction:", GUI_CODE, "class LyricsAction:"),
        ("class MidiListView(tk.Toplevel):", EDITOR_CODE, "class LyricsEditor(tk.Toplevel):"),
        # undo and redo
        ("        if isinstance(action, TimeScaleAction):   # v22ze-207\n"
         "            _ts_restore(self.song, action.before)\n"
         "            self._redo_stack.append(action)\n",
         "        if isinstance(action, LyricsAction):   # v22ze-337\n"
         "            _lyrics_restore(self.song, action.before)\n"
         "            self._redo_stack.append(action)\n"
         "        elif isinstance(action, TimeScaleAction):   # v22ze-207\n"
         "            _ts_restore(self.song, action.before)\n"
         "            self._redo_stack.append(action)\n",
         "_lyrics_restore(self.song, action.before)"),
        ("        if isinstance(action, TimeScaleAction):   # v22ze-207\n"
         "            _ts_restore(self.song, action.after)\n"
         "            self._undo_stack.append(action)\n",
         "        if isinstance(action, LyricsAction):   # v22ze-337\n"
         "            _lyrics_restore(self.song, action.after)\n"
         "            self._undo_stack.append(action)\n"
         "        elif isinstance(action, TimeScaleAction):   # v22ze-207\n"
         "            _ts_restore(self.song, action.after)\n"
         "            self._undo_stack.append(action)\n",
         "_lyrics_restore(self.song, action.after)"),
        # the Lyrics window and the menu
        ('        tk.Label(tb, text="   Space plays or stops.  Left and Right move one measure.",\n',
         '        tk.Button(tb, text="Edit words...", takefocus=0,   # v22ze-337\n'
         '                  command=lambda: self.app._edit_lyrics()).pack(side=tk.LEFT, padx=(14, 2), pady=2)\n'
         '        tk.Label(tb, text="   Space plays or stops.  Left and Right move one measure.",\n',
         'text="Edit words...", takefocus=0,'),
        ('        vm.add_command(label="Lyrics (karaoke)",command=self._open_lyrics_view)   # v22ze-329\n',
         '        vm.add_command(label="Lyrics (karaoke)",command=self._open_lyrics_view)   # v22ze-329\n'
         '        vm.add_command(label="Edit lyrics...",command=self._edit_lyrics)   # v22ze-337\n',
         'label="Edit lyrics..."'),
        ('            messagebox.showinfo("Lyrics (karaoke)", "This piece has no lyrics. Open a MIDI or .kar file that holds "\n'
         '                                "words.", parent=self.root)\n'
         '            return\n',
         '            if messagebox.askyesno("Lyrics (karaoke)", "This piece has no lyrics.  Add some now?",   # v22ze-337\n'
         '                                   parent=self.root):\n'
         '                self._edit_lyrics()\n'
         '            return\n',
         "This piece has no lyrics.  Add some now?"),
        ("    def _open_list_view(self):\n", APP_METHODS, "def _apply_lyrics_edit(self"),
        ('            ("View ▸ Lyrics (karaoke)", "lyrics karaoke words sing syllable large text", "the-menus"),\n',
         '            ("View ▸ Lyrics (karaoke)", "lyrics karaoke words sing syllable large text", "the-menus"),\n'
         '            ("View ▸ Edit lyrics...", "lyrics words type paste edit syllable hyphen add change fix", "the-menus"),\n',
         '"View ▸ Edit lyrics..."'),
    ])

    edit("docs/USER_GUIDE.md", [
        ("- **Words in print and MusicXML**",
         "- **Edit lyrics** (**View ▸ Edit lyrics...**, or **Edit words...** in the Lyrics window): a box holding the words "
         "laid out note by note, for the track you choose (the singing track is chosen for you). Paste or type new words and "
         "press **Apply**: they are fitted onto the notes, one syllable per note, and saved with the file. A space separates "
         "words; a hyphen splits a word into syllables (*ev-ery-bod-y*); a lone **_** is a note that holds the syllable "
         "before it; a new line starts a new line of words; write **\\\\-** for a real hyphen. The line under the box says "
         "how many syllables sit on how many notes, and warns when some have no note. **Edit ▸ Undo** takes the change back. "
         "A piece with no words can be given some the same way.\n"
         "- **Words in print and MusicXML**",
         "**Edit lyrics** (**View"),
    ])
    edit("docs/MAINTAINING.md", [
        ("The singing line (v22ze-330):",
         "Editing lyrics (v22ze-337): `LyricsEditor` (window) -> `theory.parse_lyric_text` / `fit_lyrics` (text -> syllables on the\n"
         "chosen track's `track_onsets`) -> `gui._apply_lyrics` (drops the old word events from every track and the conductor\n"
         "events, writes new `lyrics` events as `_orphan_events` in UTF-8 carried as Latin-1 text, sets `lyric_voice` on the\n"
         "chosen track) -> `LyricsAction` on the undo stack (`_lyrics_snapshot` / `_lyrics_restore`).  A karaoke file's words\n"
         "(text events) are only removed from the track the words were read from; the new words are `lyrics` events, which win\n"
         "on reading.  `lyric_text_for_notes` is the inverse of parse + fit (holds show as `_`).\n"
         "The singing line (v22ze-330):",
         "Editing lyrics (v22ze-337)"),
    ])
    changed = {f: v for f, v in PENDING.items() if v[1] != before[f]}
    for f, (cr, t) in changed.items():
        wr(f, t, cr)
    test = os.path.join("tests", "test_lyrics_edit.py")
    if TEST is not None and (not os.path.exists(test) or rd(test)[1] != TEST):
        wr(test, TEST, False)
        changed[test] = None
    import py_compile
    for f in ("gui.py", "theory.py", "sys_platform.py"):
        py_compile.compile(f, doraise=True)
    print("Done." if changed else "Already applied. Nothing changed.")


main()
