# Speech (v22ze-375).  No test makes a sound: the engine is replaced by a fake that records what it was given.
import os, stat, subprocess, sys, tempfile, threading, time, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import speech


class FakeProc:
    def __init__(self, hold=None):
        self.terminated = False
        self._hold = hold
    def communicate(self, input=None, timeout=None):
        if self._hold is not None:
            self._hold.wait(5)
        return (b"", b"")
    def terminate(self):
        self.terminated = True
        if self._hold is not None:
            self._hold.set()
    def kill(self):
        self.terminate()


def make_speaker(**s):
    calls = []
    holds = []
    def runner(argv, stdin_text):
        hold = holds.pop(0) if holds else None
        p = FakeProc(hold)
        calls.append((argv, stdin_text, p))
        return p
    sp = speech.Speaker(dict({"on": True}, **s), runner=runner)
    sp._engines = [("espeak-ng", "/fake/espeak-ng")]
    return sp, calls, holds


def wait_for(cond, secs=3.0):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.01)
    return cond()


class Pure(unittest.TestCase):
    def test_settings_are_kept_inside_their_limits(self):
        d = speech.clean_settings({"speed": 9999, "gap": -5, "pitch": "x", "volume": 150, "voice": "bad voice;rm", "engine": "nope", "on": 1})
        self.assertEqual(d["speed"], speech.LIMITS["speed"][1])
        self.assertEqual(d["gap"], 0)
        self.assertEqual(d["pitch"], speech.DEFAULTS["pitch"])
        self.assertEqual(d["volume"], 150)
        self.assertEqual(d["voice"], speech.DEFAULTS["voice"])
        self.assertEqual(d["engine"], "auto")
        self.assertIs(d["on"], True)
        self.assertEqual(speech.clean_settings(None), speech.DEFAULTS)
        self.assertEqual(speech.DEFAULTS["speed"], 140)
        self.assertEqual(speech.DEFAULTS["gap"], 4)
        self.assertIs(speech.DEFAULTS["on"], False)

    def test_text_is_cleaned(self):
        self.assertEqual(speech.clean_text("-- hello\n\t world\u2026"), "hello world")
        self.assertEqual(speech.clean_text(None), "")
        long = ("word " * 400)
        self.assertLessEqual(len(speech.clean_text(long)), 600)
        self.assertFalse(speech.clean_text("\x00\x07 -x").startswith("-"))

    def test_what_is_said_for_items_and_keys(self):
        self.assertEqual(speech.item_text("command", "Open\u2026\tCtrl+O", "Ctrl+O"), "Open, Control O")
        self.assertEqual(speech.item_text("command", "Save As\u2026"), "Save As")
        self.assertEqual(speech.item_text("cascade", "Export"), "Export, submenu")
        self.assertEqual(speech.item_text("radio", "\u2713 On", "", True), "On, selected")
        self.assertEqual(speech.item_text("radio", "Off", "", False), "Off")
        self.assertEqual(speech.speakable_key("Ctrl+Shift+Z"), "Control Shift Z")
        self.assertEqual(speech.key_name("Bb"), "B flat major")
        self.assertEqual(speech.key_name("F#m"), "F sharp minor")
        self.assertEqual(speech.key_name("C"), "C major")

    def test_command_lines(self):
        s = speech.clean_settings({})
        for name in ("espeak-ng", "espeak"):
            argv, stdin = speech.build_command(name, "/x/" + name, "-Hello", s)
            self.assertEqual(stdin, "-Hello")           # the text is not on the command line
            self.assertIn("--stdin", argv)
            self.assertEqual(argv[argv.index("-v") + 1], "en-gb")
            self.assertEqual(argv[argv.index("-s") + 1], "140")
            self.assertEqual(argv[argv.index("-g") + 1], "4")
        argv, stdin = speech.build_command("say", "/usr/bin/say", "hi", s)
        self.assertEqual((argv[-2:], stdin), (["-f", "-"], "hi"))
        argv, stdin = speech.build_command("sapi", "powershell", "hi", s)
        self.assertEqual(stdin, "hi")
        self.assertNotIn("hi", " ".join(argv))
        argv, stdin = speech.build_command("spd-say", "/usr/bin/spd-say", "hi", s)
        self.assertEqual(argv[-2:], ["--", "hi"])
        self.assertIn("-w", argv)
        argv, stdin = speech.build_command("flite", "/usr/bin/flite", "hi", s)
        self.assertEqual(argv[-2:], ["-t", "hi"])
        self.assertRaises(ValueError, speech.build_command, "nope", "x", "hi", s)

    @unittest.skipIf(sys.platform == "win32", "uses executable files on a search path")
    def test_engines_are_found_in_order(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ("flite", "espeak", "espeak-ng"):
                p = os.path.join(d, n)
                open(p, "w").write("#!/bin/sh\n")
                os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
            names = [n for n, _ in speech.find_engines(path=d)]
            self.assertEqual(names[:2], ["espeak-ng", "espeak"])
            self.assertIn("flite", names)
            sp = speech.Speaker({"engine": "flite"}, path=d)
            self.assertEqual(sp.engine()[0], "flite")
            sp = speech.Speaker({"engine": "auto"}, path=d)
            self.assertEqual(sp.engine()[0], "espeak-ng")
            self.assertEqual(speech.Speaker(path=os.path.join(d, "nothing")).engine(), None)


class SpeakerTests(unittest.TestCase):
    def test_off_says_nothing(self):
        sp, calls, _ = make_speaker(on=False)
        self.assertFalse(sp.speak("hello"))
        time.sleep(0.1)
        self.assertEqual(calls, [])

    def test_no_engine_says_nothing_and_does_not_fail(self):
        sp = speech.Speaker({"on": True}, path=os.path.join(tempfile.gettempdir(), "no-such-dir-375"))
        sp._engines = []
        self.assertFalse(sp.speak("hello"))

    def test_text_reaches_the_engine(self):
        sp, calls, _ = make_speaker()
        self.assertTrue(sp.speak("Fix Chords"))
        self.assertTrue(wait_for(lambda: len(calls) == 1))
        self.assertEqual(calls[0][1], "Fix Chords")

    def test_a_newer_announcement_cuts_off_the_older(self):
        sp, calls, holds = make_speaker()
        holds.append(threading.Event())            # the first one "talks" until it is stopped
        sp.speak("first")
        self.assertTrue(wait_for(lambda: len(calls) == 1))
        sp.speak("second")
        self.assertTrue(wait_for(lambda: calls[0][2].terminated))
        self.assertTrue(wait_for(lambda: len(calls) == 2))
        self.assertEqual(calls[1][1], "second")

    def test_queued_text_waits_its_turn(self):
        sp, calls, holds = make_speaker()
        ev = threading.Event(); holds.append(ev)
        sp.speak("one")
        self.assertTrue(wait_for(lambda: len(calls) == 1))
        sp.speak("two", interrupt=False)
        time.sleep(0.2)
        self.assertEqual(len(calls), 1)
        ev.set()
        self.assertTrue(wait_for(lambda: len(calls) == 2))
        self.assertEqual([c[1] for c in calls], ["one", "two"])

    def test_stop_drops_everything(self):
        sp, calls, holds = make_speaker()
        ev = threading.Event(); holds.append(ev)
        sp.speak("one")
        self.assertTrue(wait_for(lambda: len(calls) == 1))
        sp.speak("two", interrupt=False)
        sp.stop()
        time.sleep(0.2)
        self.assertTrue(calls[0][2].terminated)
        self.assertEqual(len(calls), 1)

    def test_a_failing_engine_does_not_raise(self):
        def bad(argv, stdin_text):
            raise OSError("no such engine")
        sp = speech.Speaker({"on": True}, runner=bad)
        sp._engines = [("espeak-ng", "/fake")]
        self.assertTrue(sp.speak("hello"))
        self.assertTrue(wait_for(lambda: sp.last_error != ""))


GUI_CODE = r"""
import sys, time
sys.path.insert(0, ROOT)
import gui, speech
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
root.geometry("+50+50")
def bad(msg):
    print(msg); sys.exit(1)
said = []
class P:
    def communicate(self, input=None, timeout=None): return (b"", b"")
    def terminate(self): pass
    def kill(self): pass
sp = speech.Speaker({"on": True}, runner=lambda argv, stdin_text: (said.append(stdin_text), P())[1])
sp._engines = [("espeak-ng", "/fake")]
gui._SPEAKER = sp
def heard(n):
    end = time.time() + 3
    while time.time() < end and len(said) < n: time.sleep(0.01)
    return list(said)
if gui._say("") is not False: bad("empty text is not said")
bar = gui.TkMenuBar(root); bar.pack(side="top", fill="x")
m = gui.TkPopupMenu(bar, tearoff=0)
sub = gui.TkPopupMenu(m, tearoff=0)
m.add_command(label="Alpha\tCtrl+A", command=lambda: None)
m.add_cascade(label="More", menu=sub)
sub.add_command(label="Inner", command=lambda: None)
bar.add_cascade(label="File", menu=m)
root.update()
bar.enter_bar(0)
if heard(1)[-1] != "File menu": bad("F10 should say the menu name: %r" % said)
bar._open_at(0)
if heard(2)[-1] != "File menu. Alpha, Control A": bad("opening: %r" % said)
m.key_move(1)
if heard(3)[-1] != "More, submenu": bad("cascade: %r" % said)
m.key_read_help()
if heard(4)[-1] != "No help for this item.": bad("help: %r" % said)
m.key_right()
if heard(5)[-1] != "Inner": bad("submenu item: %r" % said)
sub.key_left()
if heard(6)[-1] != "More, submenu": bad("closing a submenu says where you are: %r" % said)
m.key_escape(); bar.key_menu_closed()
if heard(7)[-1] != "File menu": bad("escape: %r" % said)
bar.leave_bar()
sp.s["on"] = False
n = len(said); m.popup(100, 100); m.key_move(1); time.sleep(0.2); m.unpost()
if len(said) != n: bad("speech off must be silent")
from tkinter import messagebox
if not getattr(messagebox.showerror, "_speaks", False): bad("message boxes are not wrapped")
for nm in ("showinfo", "showwarning", "showerror", "askyesno", "askokcancel", "askyesnocancel", "askretrycancel", "askquestion"):
    if not getattr(getattr(messagebox, nm), "_speaks", False): bad(nm + " is not wrapped")
sp.s["on"] = True
f = gui._speaking_box("showinfo", lambda t, m, **k: "shown")   # v22ze-384: the box factory; the words now end with the choices
if f("Title", "A message\nwith lines") != "shown": bad("the box must still be shown")
if heard(8)[-1] != "Title. A message with lines. Press Enter for OK.": bad("message box text: %r" % said)
print("OK")
"""


class GuiSpeech(unittest.TestCase):
    def test_menus_and_message_boxes_speak(self):
        env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
        p = subprocess.run([sys.executable, "-c", "ROOT = %r\n" % ROOT + GUI_CODE], capture_output=True, text=True, timeout=120, env=env)
        if p.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(p.returncode, 0, (p.stdout + p.stderr)[-1500:])
        self.assertIn("OK", p.stdout)


if __name__ == "__main__":
    unittest.main()
