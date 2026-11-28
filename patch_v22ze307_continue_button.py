"""v22ze-307: Separate Hands > "which instrument?" dialog (a file with two or more keyboard instruments) had NO Continue button:
the button was created before the frame that holds the button row, so the frame was stacked on top and hid it.  The
button is now created inside that frame.  Also: Enter presses Continue.  Test checks that the button is the topmost widget
at its own position.   Run from the repo root:  python3 patch_v22ze307_continue_button.py
"""
import re, sys


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


E = [
    ('        cont = tk.Button(bot, text="Continue", relief=tk.FLAT, padx=14, pady=5, bg="#21262d", fg=FG,\n',
     '        bfrm = tk.Frame(bot, bg=BG)   # v22ze-307: the button row is made FIRST and Continue lives in it (it was hidden before)\n'
     '        cont = tk.Button(bfrm, text="Continue", relief=tk.FLAT, padx=14, pady=5, bg="#21262d", fg=FG,\n'),
    ('        cont.configure(command=_ok)\n        bfrm = tk.Frame(bot, bg=BG)\n        bfrm.pack(pady=(10, 12))\n'
     '        cont.pack(in_=bfrm, side=tk.LEFT, padx=6)\n',
     '        cont.configure(command=_ok)\n        bfrm.pack(pady=(10, 12))\n'
     '        cont.pack(side=tk.LEFT, padx=6)\n        dlg.bind("<Return>", lambda _e: _ok())\n'),
]
TEST = r'''# The check runs in a separate Python process: tests/test_gui.py replaces tkinter with a mock for the whole test run,
# so a window cannot be built in this process.  Skipped when there is no display.
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SCRIPT = """
import os, sys
sys.path.insert(0, ROOT)
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
import gui

class S:
    def keyboard_choices(self):
        return ([{"program": 0, "name": "Acoustic Grand Piano", "tracks": [2], "notes": 1500, "lo": 36, "hi": 88},
                 {"program": 1, "name": "Bright Acoustic Piano", "tracks": [3], "notes": 900, "lo": 40, "hi": 90},
                 {"program": 4, "name": "Electric Piano 1", "tracks": [4, 5], "notes": 400, "lo": 48, "hi": 84}], 0)

class F:
    song = S()
    def _dialog_help_button(self, dlg, frm, anchor):
        pass
F.root = root

def find(w, text):
    if isinstance(w, tk.Button) and w.cget("text") == text:
        return w
    for c in w.winfo_children():
        r = find(c, text)
        if r:
            return r

res = {}
def fake_wait(self, w=None):
    w.update()
    b = find(w, "Continue")
    res["found"] = b is not None
    if b is not None:
        x = b.winfo_rootx() + b.winfo_width() // 2
        y = b.winfo_rooty() + b.winfo_height() // 2
        res["top"] = root.winfo_containing(x, y) is b
    w.destroy()
tk.Misc.wait_window = fake_wait
gui.MidisoftStudio._ask_which_instrument(F())
if not res.get("found"):
    print("no Continue button in the dialog"); sys.exit(1)
if not res.get("top"):
    print("Continue is hidden under another widget"); sys.exit(1)
sys.exit(0)
"""


class ContinueButton(unittest.TestCase):
    def test_continue_is_on_top(self):
        if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
            self.skipTest("no display")
        r = subprocess.run([sys.executable, "-c", "ROOT = %r\n" % ROOT + SCRIPT], capture_output=True, text=True, timeout=120)
        if r.returncode == 77:
            self.skipTest("no tkinter or no display")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-500:])


if __name__ == "__main__":
    unittest.main()
'''


def main():
    gc, g = rd("gui.py")
    sc, s = rd("sys_platform.py")
    if "v22ze-307: the button row is made FIRST" in g:
        print("Already applied. Nothing changed.")
        return 0
    for i, (o, n) in enumerate(E, 1):
        if g.count(o) != 1:
            print("REFUSED: gui.py edit %d: expected text not found exactly once. Nothing changed." % i)
            return 1
    for o, n in E:
        g = g.replace(o, n, 1)
    s = re.sub(r'APP_VERSION = "[^"]*"', 'APP_VERSION = "22ze-307"', s, count=1)
    s = re.sub(r'APP_TIMESTAMP = "[^"]*"', 'APP_TIMESTAMP = "2026-11-20"', s, count=1)
    import py_compile, tempfile, os
    t = tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8"); t.write(g); t.close()
    try:
        py_compile.compile(t.name, doraise=True)
    except Exception as e:
        print("REFUSED: result does not compile (%s). Nothing changed." % e)
        return 1
    finally:
        os.unlink(t.name)
    wr("gui.py", g, gc); wr("sys_platform.py", s, sc)
    open("tests/test_continue_button.py", "w", encoding="utf-8", newline="\n").write(TEST)
    print("Applied v22ze-307: the Separate Hands instrument dialog now shows its Continue button (Enter also works).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
