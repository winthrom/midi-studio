# Hover help on the menu names across the top (v22ze-371).
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

COVERAGE = """
import re, sys
sys.path.insert(0, ROOT)
import gui
src = open(ROOT + "/gui.py", encoding="utf-8").read()
names = re.findall(r'\\bmb\\.add_cascade\\(label="([^"]+)"', src)
if len(names) < 9: print("expected the 9 menu names, found %r" % names); sys.exit(1)
missing = [n for n in names if not gui._MENU_BAR_HELP.get(n)]
if missing: print("menu names without a help line: %r" % missing); sys.exit(1)
extra = [n for n in gui._MENU_BAR_HELP if n not in names]
if extra: print("help lines for menus that do not exist: %r" % extra); sys.exit(1)
print("OK")
"""

WINDOW = """
import sys
sys.path.insert(0, ROOT)
import gui
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
bar = gui.TkMenuBar(root)
bar.pack(fill="x")
for name in ("File", "Fix File", "Nothing"):
    bar.add_cascade(label=name, menu=gui.TkPopupMenu(root, tearoff=0))
root.update()
labels = [w for w in bar.winfo_children()]
if len(labels) != 3: print("labels: %d" % len(labels)); sys.exit(1)
if labels[0]._tip.text != gui._MENU_BAR_HELP["File"]: print("File line"); sys.exit(1)
if labels[1]._tip.text != gui._MENU_BAR_HELP["Fix File"]: print("Fix File line"); sys.exit(1)
if hasattr(labels[2], "_tip"): print("a menu without a line gets no tip"); sys.exit(1)
labels[0]._tip._show(); root.update()
if labels[0]._tip.tip_window is None: print("tip window"); sys.exit(1)
labels[0]._tip._hide(); root.update()
if labels[0]._tip.tip_window is not None: print("hide"); sys.exit(1)
root.destroy()
print("OK")
"""


def run(script):
    return subprocess.run([sys.executable, "-c", "ROOT = %r\n%s" % (ROOT, script)], capture_output=True, text=True, timeout=120,
                          env=dict(os.environ, MIDI_STUDIO_NO_SOUND="1"))


class MenuTips(unittest.TestCase):
    def test_every_menu_name_has_a_help_line(self):
        r = run(COVERAGE)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_tip_shows_and_hides(self):
        r = run(WINDOW)
        if r.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
