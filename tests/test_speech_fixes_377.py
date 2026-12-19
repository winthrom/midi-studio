# Speech fixes (v22ze-377): window text is short, Esc / Ctrl stop the voice, activation is quiet, and a log can say what spoke.
import os, subprocess, sys, tempfile, time, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import speech


class FakeProc:
    def communicate(self, input=None, timeout=None):
        return (b"", b"")
    def terminate(self): pass
    def kill(self): pass


class Log(unittest.TestCase):
    def test_speech_log_names_the_caller(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "speech.txt")
            os.environ["MIDI_STUDIO_SPEECH_LOG"] = path
            try:
                sp = speech.Speaker({"on": True}, runner=lambda a, s: FakeProc())
                sp._engines = [("espeak-ng", "/fake")]

                def some_announcer():
                    sp.speak("File menu")
                some_announcer()
                time.sleep(0.2)
                text = open(path, encoding="utf-8").read()
            finally:
                del os.environ["MIDI_STUDIO_SPEECH_LOG"]
            self.assertIn("File menu", text)
            self.assertIn("some_announcer", text)

    def test_no_log_unless_asked(self):
        os.environ.pop("MIDI_STUDIO_SPEECH_LOG", None)
        sp = speech.Speaker({"on": True}, runner=lambda a, s: FakeProc())
        sp._engines = [("espeak-ng", "/fake")]
        sp.speak("hello")
        time.sleep(0.1)
        self.assertEqual(sp.last_error, "")


CODE = r"""
import sys, time
sys.path.insert(0, ROOT)
import gui, speech
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
root.geometry("+40+40")
def bad(msg):
    print(msg); sys.exit(1)
said = []
stops = []
class P:
    def communicate(self, input=None, timeout=None): return (b"", b"")
    def terminate(self): pass
    def kill(self): pass
sp = speech.Speaker({"on": True}, runner=lambda argv, stdin_text: (said.append(stdin_text), P())[1])
sp._engines = [("espeak-ng", "/fake")]
_real_stop = sp.stop
sp.stop = lambda: (stops.append(1), _real_stop())[1]
gui._SPEAKER = sp
def heard(n):
    end = time.time() + 3
    while time.time() < end and len(said) < n: time.sleep(0.01)
    return list(said)

win = tk.Toplevel(root); win.title("Where Test")
tk.Label(win, text="First sentence that is long enough to be read out loud here.").pack()
tk.Label(win, text="Second sentence that is also long enough to be read out loud.").pack()
tk.Label(win, text="Third sentence that is again long enough to be read out loud ok.").pack()
tk.Label(win, text="Fourth sentence that is again long enough to be read out loud ok.").pack()
ent = tk.Entry(win); ent.pack()
hits = []
b = tk.Button(win, text="Cancel", command=lambda: hits.append(1)); b.pack()
root.update()

short = speech.window_text(win)
full = speech.window_text(win, limit=3000)
if len(short) > 225 or not short.startswith("First sentence"): bad("opening text must be short: %r" % short)
if "Fourth sentence" not in full: bad("the whole text must be available: %r" % full)
if short.endswith("lou"): bad("cut in the middle of a word: %r" % short)

# Esc: the voice stops, then the button is pressed
gui._esc_press(b)
if not stops or hits != [1]: bad("Esc must stop the voice and press Cancel: %r %r" % (stops, hits))

# Alt+Down reads the whole text, Alt+Up says where you are
E = type("E", (), {})
ev = E(); ev.widget = win
said.clear(); gui._speech_read_window(ev)
t = heard(1)[-1]
if not t.startswith("Where Test. First sentence") or "Fourth sentence" not in t: bad("Alt+Down: %r" % t)
said.clear(); ent.focus_force(); root.update()
gui._speech_where(ev)
t = heard(1)[-1]
if not t.startswith("Where Test"): bad("Alt+Up: %r" % t)

# activation is quiet; a later focus move is not
said.clear()
gui._SPEECH_STATE["skip"] = None; gui._SPEECH_STATE["last"] = (None, 0.0); gui._SPEECH_STATE["quiet"] = 0.0
ev1 = E(); ev1.widget = win
gui._on_focus_in(ev1)
ev2 = E(); ev2.widget = ent
gui._on_focus_in(ev2); time.sleep(0.2)
if said: bad("a control right after a window is activated must be silent: %r" % said)
gui._SPEECH_STATE["quiet"] = 0.0
gui._on_focus_in(ev2)
if not heard(1) or "text box" not in said[-1]: bad("a later focus move must be said: %r" % said)
print("OK")
"""


class Windows(unittest.TestCase):
    def test_window_speech_fixes(self):
        env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
        p = subprocess.run([sys.executable, "-c", "ROOT = %r\n" % ROOT + CODE], capture_output=True, text=True, timeout=120, env=env)
        if p.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(p.returncode, 0, (p.stdout + p.stderr)[-1500:])
        self.assertIn("OK", p.stdout)


if __name__ == "__main__":
    unittest.main()
