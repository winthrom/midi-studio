# Hover help on the items inside the drop-down menus (v22ze-372).
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

COVERAGE = """
import re, sys
sys.path.insert(0, ROOT)
import gui
lines = open(ROOT + "/gui.py", encoding="utf-8").read().split("\\n")
a = next(i for i, l in enumerate(lines) if "def _build_menu(self):" in l)
b = next(i for i in range(a + 6, len(lines)) if lines[i].startswith("    def "))
labels = set()
for l in lines[a:b]:
    if "tooltip=" in l or re.search(r'\\bmb\\.add_cascade', l):
        continue
    for m in re.finditer(r'(add_command|add_cascade)\\(\\s*label="([^"]*)"', l):
        labels.add(m.group(2).split("\\\\t")[0].strip())
labels.discard("MusicXML (.musicxml)…")   # its tooltip= is on the next line of the call (four more items give tooltip= on their own line)
if len(labels) < 40: print("expected the menu items, found %d" % len(labels)); sys.exit(1)
missing = sorted(l for l in labels if not gui._MENU_ITEM_HELP.get(l))
if missing: print("menu items without a help line: %r" % missing); sys.exit(1)
extra = sorted(k for k in gui._MENU_ITEM_HELP if k not in labels)
if extra: print("help lines for items that do not exist: %r" % extra); sys.exit(1)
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
m = gui.TkPopupMenu(root, tearoff=0)
m.add_command(label="Undo\\tCtrl+Z", command=lambda: None)
m.add_command(label="Nothing here", command=lambda: None)
m.add_command(label="Own tip", command=lambda: None, tooltip="a line given with the item")
m._build_rows()
root.update()
tips = m._tips
if len(tips) != 2 * 2 + 2 * 1 + 0 and len(tips) < 5: print("tips: %d" % len(tips)); sys.exit(1)
texts = {t.text for t in tips}
if texts != {gui._MENU_ITEM_HELP["Undo"], "a line given with the item"}: print("texts: %r" % texts); sys.exit(1)
if any(t.side != "right" for t in tips): print("tips go beside the menu"); sys.exit(1)
t0 = tips[0]
t0._show(); root.update()
if t0.tip_window is None: print("tip window"); sys.exit(1)
m.unpost(); root.update()
if t0.tip_window is not None: print("closing the menu must close the tip"); sys.exit(1)
root.destroy()
print("OK")
"""


def run(script):
    return subprocess.run([sys.executable, "-c", "ROOT = %r\n%s" % (ROOT, script)], capture_output=True, text=True, timeout=120,
                          env=dict(os.environ, MIDI_STUDIO_NO_SOUND="1"))


class MenuItemTips(unittest.TestCase):
    def test_every_menu_item_has_a_help_line(self):
        r = run(COVERAGE)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_tip_shows_beside_the_menu_and_closes_with_it(self):
        r = run(WINDOW)
        if r.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
