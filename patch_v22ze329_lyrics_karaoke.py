"""v22ze-329: lyrics, stage 2 (the karaoke window).
  - View > Lyrics (karaoke): the words in large text, the line being sung and the next one.  The syllable being sung is
    orange and underlined, sung ones are light blue, the rest white (no red against green).  It follows playing, and
    also Rewind, the arrow keys and other moves of the position.
  - Text size: Small, Large (the start) or Huge, remembered.  A line too wide for the window is drawn smaller to fit.
  - Space plays or stops, Home rewinds, Left and Right move one measure, with the window in front.
  - A file with very long lines of words (or no line breaks) is cut into shorter lines between words.
  - Voice: NOTHING is heard or added to the menus.  theory.VOICE is a stub that does nothing; playback calls its start()
    and stop() so that a singing voice can be plugged in later, after the lyrics stages are proven.
Run from the repo root (after 328):  python3 patch_v22ze329_lyrics_karaoke.py
"""
import sys, os

TEST = r'''# Lyrics, stage 2: the karaoke window, and the voice stubs (v22ze-329).
# The line rules are tested directly (theory.py needs no window).  The window and the playback hooks run in a separate
# process because tests/test_gui.py replaces tkinter with a mock for the whole run; skipped when there is no display.
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import theory as th


def make(texts, step=480):
    return th.find_lyrics([(1, [(i * step, "lyrics", t) for i, t in enumerate(texts)])])


class Lines(unittest.TestCase):
    def test_lines_follow_the_file(self):
        ly = make(["No ", "mat", "ter ", "\r", "how ", "hard "])
        lines = th.karaoke_lines(ly)
        self.assertEqual(lines, [(0, 3), (3, 5)])
        self.assertEqual(th.karaoke_pieces(ly, lines[0]), ["No ", "mat", "ter"])

    def test_long_line_is_cut_between_words(self):
        ly = make(["abcd ", "efg", "hij ", "klmn "])
        self.assertEqual(th.karaoke_lines(ly, 12), [(0, 3), (3, 4)])   # "abcd efghij" is 11 characters
        self.assertEqual(th.karaoke_lines(ly, 11), [(0, 3), (3, 4)])   # exactly at the limit
        self.assertEqual(th.karaoke_lines(ly, 10), [(0, 1), (1, 3), (3, 4)])

    def test_one_endless_word_is_cut_between_syllables(self):
        ly = make(["abcd"] * 7)                                        # no spaces at all
        lines = th.karaoke_lines(ly, 8)
        self.assertEqual(lines, [(0, 2), (2, 4), (4, 6), (6, 7)])

    def test_every_syllable_once(self):
        ly = make(["la "] * th.MAX_LYRIC_EVENTS, step=1)
        lines = th.karaoke_lines(ly)
        self.assertEqual(lines[0][0], 0)
        self.assertEqual(lines[-1][1], len(ly.syllables))
        self.assertTrue(all(a[1] == b[0] for a, b in zip(lines, lines[1:])))
        self.assertEqual(th.karaoke_lines(None), [])

    def test_current_syllable(self):
        ly = make(["a ", "b ", "c "])
        ticks = [s[0] for s in ly.syllables]
        got = [th.karaoke_current(ticks, t) for t in (-1, 0, 479, 480, 961, 10**9)]
        self.assertEqual(got, [-1, 0, 0, 1, 2, 2])

    def test_voice_is_a_stub(self):
        self.assertFalse(th.VOICE.available)
        self.assertIsNone(th.VOICE.start(None, 0))
        self.assertIsNone(th.VOICE.stop())
        with self.assertRaises(NotImplementedError):
            th.VOICE.export_for_singing(None, "x")


COMMON = """
import sys, os, tempfile, time
sys.path.insert(0, ROOT)
os.environ["HOME"] = tempfile.mkdtemp()
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
root.withdraw()
import gui, theory, midi_io

def song(texts):
    s = gui.Song()
    t = gui.Track("Piano", 0)
    for i in range(8):
        t.notes.append(gui.MidiNote(i * 480, 60 + i, 80, 480, 0))
    s.tracks = [t]
    s.lyrics = theory.find_lyrics([(1, [(i * 480, "lyrics", x) for i, x in enumerate(texts)])]) if texts else None
    return s

class App:
    pass
app = App()
app.song = song(["No ", "mat", "ter ", "\\r", "how ", "hard ", "\\r", "it ", "is "])
app.transport = gui.Transport(app.song)
app._shortcut_binds = []

def settle():
    for _ in range(4):
        root.update(); time.sleep(0.05)

def words(w, tag):
    return [w.canvas.itemcget(i, "text") for i in w.canvas.find_withtag(tag)]
"""


class Window(unittest.TestCase):
    def run_code(self, body):
        code = ("ROOT = %r\n" % ROOT) + COMMON + body
        r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=60)
        if r.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_follows_the_position(self):
        self.run_code("""
w = gui.LyricsView(root, app)
settle()
assert words(w, "current") == ["No"] and words(w, "sung") == [], words(w, "current")   # the first word is at the start
app.song.lyrics.syllables = [(t + 240, x, j, n) for t, x, j, n in app.song.lyrics.syllables]
w._draw(); settle()                                         # words that start later: nothing is lit before them
assert words(w, "current") == [], words(w, "current")
app.song.lyrics.syllables = [(t - 240, x, j, n) for t, x, j, n in app.song.lyrics.syllables]
w._draw()
app.transport.position_ticks = 500; settle()
assert words(w, "current") == ["mat"] and words(w, "sung") == ["No"], (words(w, "current"), words(w, "sung"))
assert words(w, "next") == ["how", "hard"], words(w, "next")
app.transport.position_ticks = 4 * 480; settle()            # the second line starts
assert words(w, "current") == ["how"] and words(w, "next") == ["it", "is"]
app.transport.position_ticks = 10**7; settle()              # past the end: last line, nothing next
assert words(w, "current") == ["is"] and words(w, "next") == []
app.transport.position_ticks = 0; settle()                  # rewound
assert words(w, "current") == ["No"]
w.destroy(); settle()
""")

    def test_text_size_is_remembered_and_wide_lines_fit(self):
        self.run_code("""
w = gui.LyricsView(root, app)
settle()
assert w._size.get() == "large"
def height():
    b = w.canvas.bbox("line"); return b[3] - b[1]
large = height()
w._size.set("huge"); w._size_changed(); settle()
assert height() > large
assert midi_io._load_settings().get("lyrics_text_size") == "huge"
w.destroy()
w = gui.LyricsView(root, app)
settle()
assert w._size.get() == "huge"
w.geometry("420x260"); settle()
b = w.canvas.bbox("line")
assert b[0] >= 0 and b[2] <= w.canvas.winfo_width(), (b, w.canvas.winfo_width())
midi_io._save_settings({"lyrics_text_size": ["bad"]})
w.destroy()
w = gui.LyricsView(root, app)
assert w._size.get() == "large"
""")

    def test_lyrics_removed_while_open(self):
        self.run_code("""
w = gui.LyricsView(root, app)
settle()
app.song = song([]); app.transport.song = app.song; settle()
assert words(w, "current") == [] and w.canvas.find_withtag("message")
""")

    def test_playback_calls_the_voice_hooks(self):
        self.run_code("""
calls = []
class V:
    def start(self, s, tick): calls.append(("start", tick))
    def stop(self): calls.append(("stop",))
gui.VOICE = V()
midi_io_send = gui._send_raw
gui._send_raw = lambda *a: None
t = app.transport
t.play(); time.sleep(0.2); t.stop(); time.sleep(0.1)
assert calls == [("start", 0), ("stop",)], calls
class Broken:
    def start(self, s, tick): raise RuntimeError("voice")
    def stop(self): raise RuntimeError("voice")
gui.VOICE = Broken()
t.position_ticks = 0
t.play(); time.sleep(0.2)
assert t.is_playing(), "a broken voice must not stop the music"
t.stop()
""")


if __name__ == "__main__":
    unittest.main()
'''

THEORY = '''

# ---- v22ze-329: karaoke lines -----------------------------------------------------------------------------------------
KARAOKE_LINE_CHARS = 36


def karaoke_lines(lyrics, max_chars=KARAOKE_LINE_CHARS):
    """The lines to show: [(first syllable, one past the last)].  The file's own line breaks are kept; a line longer than
    max_chars is cut between words, and a word longer than that (a file without spaces) between syllables."""
    syl = lyrics.syllables if lyrics else []
    out = []
    start, length, i = 0, 0, 0
    while i < len(syl):
        j = i + 1                                        # the word starting here is syl[i:j]
        while j < len(syl) and syl[j - 1][2] and not syl[j][3]:
            j += 1
        word = sum(len(s[1]) for s in syl[i:j])
        if i > start and (syl[i][3] or length + 1 + word > max_chars):
            out.append((start, i))
            start, length = i, 0
        if word > max_chars:
            for k in range(i, j):
                n = len(syl[k][1])
                if k > start and length + n > max_chars:
                    out.append((start, k))
                    start, length = k, 0
                length += n
        else:
            length += word + (1 if length else 0)
        i = j
    if syl:
        out.append((start, len(syl)))
    return out


def karaoke_pieces(lyrics, line):
    """The text of each syllable of a line (from karaoke_lines), with a space after it where a word ends."""
    first, end = line
    syl = lyrics.syllables
    return [syl[k][1] + ("" if syl[k][2] or k == end - 1 else " ") for k in range(first, end)]


def karaoke_current(ticks, tick):
    """The syllable being sung at `tick` (`ticks` = the syllables' start times, in order), or -1 before the first."""
    return bisect.bisect_right(ticks, tick) - 1


# ---- v22ze-329: singing voice, NOT BUILT YET --------------------------------------------------------------------------
class VoiceStub:
    """Where a singing voice will plug in, once the lyrics stages are proven.  Nothing is sung and nothing is shown.
    start() and stop() are called by playback (gui.Transport); stop() may be called from the playback thread, so a real
    voice must not touch the window from it."""
    available = False

    def start(self, song, tick):
        """Playback begins at `tick`; song.lyrics holds the words (or None)."""

    def stop(self):
        """Playback has ended or was stopped."""

    def export_for_singing(self, song, path):
        """Write the melody and words for an outside singing program."""
        raise NotImplementedError("singing is not built yet")


VOICE = VoiceStub()
'''

GUI_VIEW = '''# ---- v22ze-329: Lyrics (karaoke) window ---------------------------------------------------------------------------------
# View only.  The colours are Okabe-Ito (as in the piano roll); the syllable being sung is also underlined, so colour is
# not the only sign.
_KARAOKE_SIZES = {"small": 28, "large": 46, "huge": 72}      # text height in pixels


class LyricsView(tk.Toplevel):
    BG = "#101820"
    NOW, SUNG, TO_COME, NEXT = "#E69F00", "#56B4E9", "#FFFFFF", "#8a94a0"

    def __init__(self, parent, app):
        super().__init__(parent)
        from tkinter import font as tkfont
        self._tkfont = tkfont
        self.app = app
        self._job = None
        self._last = None
        self._src = None
        self._lines, self._ticks, self._starts = [], [], []
        try:
            size = midi_io._load_settings().get("lyrics_text_size", "large")
            if size not in _KARAOKE_SIZES:
                size = "large"
        except Exception:
            size = "large"
        self._size = tk.StringVar(self, value=size)
        nm = app.song.title or os.path.basename(app.song.filename or "") or "untitled"
        self.title("Lyrics — " + nm)
        self.geometry("1000x420")
        tb = tk.Frame(self, bd=1, relief=tk.RAISED)
        tb.pack(fill=tk.X)
        tk.Label(tb, text="Text size:").pack(side=tk.LEFT, padx=(6, 2))
        for key in ("small", "large", "huge"):
            tk.Radiobutton(tb, text=key.title(), value=key, variable=self._size, takefocus=0,
                           command=self._size_changed).pack(side=tk.LEFT, padx=2, pady=2)
        tk.Label(tb, text="   Space plays or stops.  Left and Right move one measure.",
                 fg="#555", anchor="w").pack(side=tk.LEFT)
        self.canvas = tk.Canvas(self, bg=self.BG, highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        for key, fn in getattr(app, "_shortcut_binds", []):
            if key in ("<space>", "<Home>", "<Left>", "<Right>"):
                self.bind(key, lambda e, f=fn: f())
        self.canvas.focus_set()
        self._follow()

    def destroy(self):
        try:
            if self._job is not None:
                self.after_cancel(self._job)
        except Exception:
            pass
        self._job = None
        super().destroy()

    def _size_changed(self):
        try:
            st = midi_io._load_settings()
            st["lyrics_text_size"] = self._size.get()
            midi_io._save_settings(st)
        except Exception:
            pass
        self._draw()

    def _position(self):
        tr = self.app.transport
        t = tr.clock_tick()
        return tr.position_ticks if t is None else t

    def _follow(self):
        # the window watches the position itself; it redraws only when something to show has changed
        try:
            self._show()
        except Exception as e:
            print("[Lyrics] could not draw:", e)
        self._job = self.after(30, self._follow)

    def _draw(self):                      # also called by the program after the music changes
        self._src = None
        self._last = None
        self._show()

    def _show(self):
        ly = getattr(self.app.song, "lyrics", None)
        if ly is not self._src:
            self._src = ly
            self._last = None
            self._lines = karaoke_lines(ly)
            self._ticks = [s[0] for s in ly.syllables] if ly else []
            self._starts = [a for a, _b in self._lines]
        cur = karaoke_current(self._ticks, self._position())
        line = max(0, karaoke_current(self._starts, max(cur, 0))) if self._lines else -1
        c = self.canvas
        w, h = c.winfo_width(), c.winfo_height()
        if w < 20 or h < 20:
            w, h = 1000, 380
        key = (id(ly), line, cur, w, h, self._size.get())
        if key == self._last:
            return
        self._last = key
        c.delete("all")
        if line < 0:
            c.create_text(w / 2, h / 2, text="This piece has no lyrics.", fill=self.NEXT,
                          font=("TkDefaultFont", 14), tags="message")
            return
        self._draw_line(line, w, h * 0.36, cur, "line")
        if line + 1 < len(self._lines):
            self._draw_line(line + 1, w, h * 0.72, None, "nextline")

    def _draw_line(self, n, width, y, cur, tag):
        first = self._lines[n][0]
        pieces = karaoke_pieces(self._src, self._lines[n])
        px = _KARAOKE_SIZES.get(self._size.get(), 46)
        if cur is None:
            px = max(12, int(px * 0.7))
        family = self._tkfont.nametofont("TkDefaultFont").actual("family")
        font = self._tkfont.Font(root=self, family=family, size=-px, weight="bold")
        while px > 8:                                    # a line wider than the window is drawn smaller
            total = font.measure("".join(pieces))
            if total <= width - 40:
                break
            px = max(8, min(px - 1, int(px * (width - 40) / float(total))))
            font.configure(size=-px)
        x = (width - font.measure("".join(pieces))) / 2.0
        c = self.canvas
        for k, piece in enumerate(pieces, first):
            shown = piece.rstrip(" ")
            if cur is None:
                col, state = self.NEXT, "next"
            elif k == cur:
                col, state = self.NOW, "current"
            elif k < cur:
                col, state = self.SUNG, "sung"
            else:
                col, state = self.TO_COME, "tocome"
            c.create_text(x, y, text=shown, anchor="w", fill=col, font=font, tags=(tag, state))
            if state == "current":
                uy = y + font.metrics("linespace") / 2.0 + 2
                c.create_line(x, uy, x + font.measure(shown), uy, fill=col, width=max(2, px // 12), tags="underline")
            x += font.measure(piece)
        if not hasattr(self, "_fonts"):
            self._fonts = {}
        self._fonts[tag] = font                          # Tk drops a font that nothing in Python refers to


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
    if "def find_lyrics(" not in rd("theory.py")[1]:
        refuse("build 328 (lyrics, stage 1) must be applied first.")
    before = {f: rd(f)[1] for f in files}
    edit("sys_platform.py", [
        ('APP_VERSION = "22ze-328"', 'APP_VERSION = "22ze-329"', 'APP_VERSION = "22ze-329"'),
    ])
    edit("theory.py", [
        ('"""Musical theory data and constants."""\n',
         '"""Musical theory data and constants."""\n\nimport bisect\n', "\nimport bisect\n"),
    ])
    crlf, t = get("theory.py")
    if "def karaoke_lines(" not in t:
        PENDING["theory.py"] = (crlf, t.rstrip("\n") + "\n" + THEORY)
    edit("gui.py", [
        ("    NOTE_NAMES,\n    find_lyrics,\n",
         "    NOTE_NAMES,\n    VOICE,\n    find_lyrics,\n    karaoke_current,\n    karaoke_lines,\n    karaoke_pieces,\n",
         "    karaoke_pieces,\n"),
        # voice stubs: playback start and end
        ("        self._playing = True\n        self._thread = threading.Thread(target=self._run, daemon=True)\n"
         "        self._thread.start()\n\n    def record(self, track_idx, on_tick=None):\n",
         "        self._playing = True\n"
         "        try:   # v22ze-329: voice stub; a voice must never stop the music\n"
         "            VOICE.start(self.song, self.position_ticks)\n"
         "        except Exception as e:\n"
         "            print(\"[voice] start failed:\", e)\n"
         "        self._thread = threading.Thread(target=self._run, daemon=True)\n"
         "        self._thread.start()\n\n    def record(self, track_idx, on_tick=None):\n",
         "VOICE.start(self.song, self.position_ticks)"),
        ("            self._clock = None  # v22ze-166\n            self._playing = False\n            self._recording = False\n",
         "            self._clock = None  # v22ze-166\n            self._playing = False\n            self._recording = False\n"
         "            try:   # v22ze-329: voice stub (stopped, or the music ended)\n"
         "                VOICE.stop()\n"
         "            except Exception as e:\n"
         "                print(\"[voice] stop failed:\", e)\n",
         "VOICE.stop()"),
        ("class MidiListView(tk.Toplevel):\n", GUI_VIEW + "class MidiListView(tk.Toplevel):\n",
         "class LyricsView(tk.Toplevel):"),
        ('        vm.add_command(label="MIDI List\\tCtrl+3",command=self._open_list_view,accelerator="Ctrl+3")\n',
         '        vm.add_command(label="MIDI List\\tCtrl+3",command=self._open_list_view,accelerator="Ctrl+3")\n'
         '        vm.add_command(label="Lyrics (karaoke)",command=self._open_lyrics_view)   # v22ze-329\n',
         "command=self._open_lyrics_view)"),
        ("    def _open_list_view(self):\n",
         "    def _open_lyrics_view(self):   # v22ze-329\n"
         "        self.root.focus_set()   # dismiss any open menu\n"
         "        ly = getattr(self.song, \"lyrics\", None) if self.song else None\n"
         "        if not ly or not ly.syllables:\n"
         "            messagebox.showinfo(\"Lyrics (karaoke)\", \"This piece has no lyrics. Open a MIDI or .kar file that holds \"\n"
         "                                \"words.\", parent=self.root)\n"
         "            return\n"
         "        for w in self._open_windows:\n"
         "            try:\n"
         "                if isinstance(w, LyricsView) and w.winfo_exists():\n"
         "                    w.lift(); w.focus_force(); return\n"
         "            except Exception: pass\n"
         "        self._open_windows.append(LyricsView(self.root, self))\n\n"
         "    def _open_list_view(self):\n",
         "    def _open_lyrics_view(self):"),
        ('            ("View ▸ Listening speed", ',
         '            ("View ▸ Lyrics (karaoke)", "lyrics karaoke words sing syllable large text", "the-menus"),\n'
         '            ("View ▸ Listening speed", ',
         '("View ▸ Lyrics (karaoke)"'),
    ])
    edit("docs/USER_GUIDE.md", [
        ("**MIDI List** (Ctrl+3) and **Mixer**.\n",
         "**MIDI List** (Ctrl+3) and **Mixer**.\n"
         "- **Lyrics (karaoke)**: the words of a file that has them, in large text, with the line being sung and the next one. "
         "The syllable being sung is orange and underlined; the ones already sung are light blue. Choose **Small**, **Large** "
         "or **Huge** text; the choice is remembered, and a line too wide for the window is drawn smaller. Space plays or "
         "stops, Home rewinds, and Left and Right move one measure. A very long line of words is shown as two or more lines. "
         "A syllable stays lit until the next one starts, also through a break with no singing. The window shows words; it "
         "does not sing them.\n",
         "- **Lyrics (karaoke)**:"),
    ])
    edit("docs/MAINTAINING.md", [
        ("Stage 2 (karaoke window with syllable highlight, large text), stage 3",
         "Stage 2 DONE (v22ze-329): `LyricsView` (View > Lyrics (karaoke)), text size Small/Large/Huge in the setting\n"
         "`lyrics_text_size`; line rules in `theory.karaoke_lines` (36 characters, cut between words). The window polls\n"
         "the position every 30 ms and redraws only when the line, syllable, size or window changes.\n"
         "Singing voice (decided 2026-11-30): deferred until the lyrics stages are proven. `theory.VOICE` (`VoiceStub`)\n"
         "does nothing; `Transport.play` calls `start(song, tick)`, the end of `Transport._run` calls `stop()` (playback\n"
         "thread), and `export_for_singing` raises NotImplementedError. No menu item until a voice exists. Idea to test\n"
         "first: whether OpenUTAU takes our words and melody; do not build a voice recorder (RecStar and OREMO exist).\n"
         "Stage 3",
         "Stage 2 DONE (v22ze-329)"),
    ])
    changed = {f: v for f, v in PENDING.items() if v[1] != before[f]}
    for f, (crlf, t) in changed.items():
        wr(f, t, crlf)
    test = os.path.join("tests", "test_lyrics_karaoke.py")
    if not os.path.exists(test) or rd(test)[1] != TEST:
        wr(test, TEST, False)
        changed[test] = None
    import py_compile
    for f in ("gui.py", "theory.py", "sys_platform.py", test):
        py_compile.compile(f, doraise=True)
    print("Done." if changed else "Already applied. Nothing changed.")


main()
