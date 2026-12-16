# Hover help on the tabs (v22ze-370): every tab has a help line, and the tip appears for the tab under the pointer.
import os, re, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

COVERAGE = """
import re, sys
sys.path.insert(0, ROOT)
import gui
src = open(ROOT + "/gui.py", encoding="utf-8").read()
tabs = re.findall(r'\\bnb\\.add\\([A-Za-z0-9_]+,\\s*text="([^"]+)"', src)
if len(tabs) < 11: print("expected the 2 + 9 tabs, found %d" % len(tabs)); sys.exit(1)
missing = [t for t in tabs if not gui.help_topic_for(t)]
if missing: print("tabs without a help line: %r" % missing); sys.exit(1)
if src.count("NotebookTabTips(nb)") != 2: print("both notebooks need the tips"); sys.exit(1)
print("OK")
"""

WINDOW = """
import sys
sys.path.insert(0, ROOT)
import gui
try:
    import tkinter as tk
    from tkinter import ttk
    root = tk.Tk()
except Exception:
    sys.exit(77)
nb = ttk.Notebook(root, width=420, height=60)
nb.pack()
for name in ("Note/Rest", "Accidental", "Raw Events", "No such tab"):
    nb.add(tk.Frame(nb), text=name)
tips = gui.NotebookTabTips(nb, delay=10)
root.update()
tab0 = None   # the tabs are centred on a Mac and start at the left on Linux and Windows: look for a point that is on tab 0
for yy in range(0, 40, 3):
    for xx in range(0, nb.winfo_width(), 3):
        if tips._index_at(xx, yy) == 0:
            tab0 = (xx, yy)
            break
    if tab0:
        break
if tab0 is None: print("no point on tab 0 found"); sys.exit(1)
if tips._index_at(5, nb.winfo_height() - 3) is not None: print("the empty area must not be a tab"); sys.exit(1)
if "length" not in tips.text_for(0).lower(): print("Note/Rest line: %r" % tips.text_for(0)); sys.exit(1)
if "event" not in tips.text_for(2).lower(): print("Raw Events line: %r" % tips.text_for(2)); sys.exit(1)
if tips.text_for(3) != "": print("a tab without a line shows nothing"); sys.exit(1)
tips._show(0); root.update()
if tips.tip_window is None: print("tip window"); sys.exit(1)
tips._show(1)    # already showing: no second window
tips._hide(); root.update()
if tips.tip_window is not None: print("hide"); sys.exit(1)
tips._show(3)
if tips.tip_window is not None: print("no window for a tab without a line"); sys.exit(1)
root.destroy()
print("OK")
"""


def run(script):
    return subprocess.run([sys.executable, "-c", "ROOT = %r\n%s" % (ROOT, script)], capture_output=True, text=True, timeout=120,
                          env=dict(os.environ, MIDI_STUDIO_NO_SOUND="1"))


class TabTips(unittest.TestCase):
    def test_every_tab_has_a_help_line(self):
        r = run(COVERAGE)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_tip_shows_and_hides(self):
        r = run(WINDOW)
        if r.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
