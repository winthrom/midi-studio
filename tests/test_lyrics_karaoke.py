# Lyrics, stage 2: the karaoke window, and the voice stubs (v22ze-329).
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
for _ in range(100):   # v22ze-362: the window looks again on its own timer; a slow Windows runner needs more than 0.2 s
    if words(w, "current") == [] and w.canvas.find_withtag("message"):
        break
    settle()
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
