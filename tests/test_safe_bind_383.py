"""v22ze-383: a key name the system does not know must not stop the program starting (Windows and macOS refuse ISO_Left_Tab)."""
import os, re, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CODE = """
import sys
sys.path.insert(0, ROOT)
import gui
import tkinter as tk
calls = []
def good(seq, fn): calls.append(seq)
def bad(seq, fn): raise tk.TclError('bad event type or keysym "ISO_Left_Tab"')
if gui._safe_bind(good, "<Control-Tab>", None) is not True or calls != ["<Control-Tab>"]: print("good bind"); sys.exit(1)
if gui._safe_bind(bad, "<Control-ISO_Left_Tab>", None) is not False: print("bad bind must be skipped"); sys.exit(1)
try:
    root = tk.Tk()
except Exception:
    print("OK"); sys.exit(0)
# a real Tk: the names we use are accepted here, and a made-up one is skipped
if not gui._safe_bind(root.bind_all, "<Control-Tab>", lambda e: None): print("Control-Tab"); sys.exit(1)
if not gui._safe_bind(root.bind_all, "<Control-Shift-Tab>", lambda e: None): print("Control-Shift-Tab"); sys.exit(1)
if gui._safe_bind(root.bind_all, "<Control-NoSuchKeyName>", lambda e: None): print("made-up name accepted?"); sys.exit(1)
print("OK")
"""


class SafeBind(unittest.TestCase):
    def test_helper(self):
        env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
        p = subprocess.run([sys.executable, "-c", "ROOT = %r\n" % ROOT + CODE], capture_output=True, text=True, timeout=120, env=env)
        self.assertEqual(p.returncode, 0, (p.stdout + p.stderr)[-1200:])
        self.assertIn("OK", p.stdout)

    def test_no_x11_only_name_is_bound_outside_the_helper(self):
        src = open(os.path.join(ROOT, "gui.py"), encoding="utf-8").read()
        for m in re.finditer(r"\.bind(?:_all)?\(\s*[\"'](<[^\"']*ISO_[^\"']*>)[\"']", src):
            self.fail("an X11-only key name is bound directly: " + m.group(1))
