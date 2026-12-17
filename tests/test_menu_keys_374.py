# Using the menus from the keyboard (v22ze-374).  The key logic is called directly; one Linux-only check sends a real F10.
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PRELUDE = """
import sys, time
sys.path.insert(0, ROOT)
import gui
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
root.geometry("+50+50")
def bad(msg):
    print(msg); sys.exit(1)
def lit(m):
    return [i for i, inf in enumerate(m._rowinfo) if inf["widgets"][1].cget("bg") == m._HOVER]
"""

POPUP = PRELUDE + """
ran = []
m = gui.TkPopupMenu(root, tearoff=0)
sub = gui.TkPopupMenu(m, tearoff=0)
m.add_command(label="Alpha", command=lambda: ran.append("a"))
m.add_separator()
m.add_command(label="Beta", command=lambda: ran.append("b"))
m.add_cascade(label="More", menu=sub)
m.add_command(label="Omega", command=lambda: ran.append("o"))
sub.add_command(label="Inner one", command=lambda: ran.append("i1"))
sub.add_command(label="Inner two", command=lambda: ran.append("i2"))
m.popup(120, 120)
if len(m._rowinfo) != 4: bad("rows: %d" % len(m._rowinfo))
if m.key_move(1) != 0 or m.key_move(1) != 1: bad("down does not skip the separator")
if lit(m) != [1]: bad("one row must be lit, got %r" % lit(m))
m._set_sel(3)                      # what the mouse does
if lit(m) != [3]: bad("mouse and keys must share one lit row, got %r" % lit(m))
m._set_sel(None)
if lit(m) != []: bad("clearing leaves a row lit")
if m.key_move(-1) != 3: bad("up from nothing goes to the last row")
if m.key_move(1) != 0: bad("down from the last row wraps to the first")
m.key_end()
if m._sel != 3: bad("End")
m.key_home()
if m._sel != 0: bad("Home")
m._set_sel(2)
if m.key_right() != "submenu": bad("right on a cascade opens it")
if m._submenu_open is not sub or not sub._posted or sub._sel != 0: bad("submenu not open with its first item lit")
sub.key_move(1)
if sub.key_left() != "closed" or sub._posted or m._submenu_open is not None: bad("left closes the submenu")
if not m._posted: bad("the menu above must stay open")
m._set_sel(2); m.key_activate()
if sub.key_escape() != "closed" or sub._posted: bad("escape closes one level")
m._set_sel(0)
if m.key_right() != "next": bad("right on a plain item asks for the next menu")
if m.key_left() != "prev": bad("left in a top menu asks for the previous menu")
m._set_sel(3); m.key_activate()
if ran != ["o"] or m._posted: bad("enter runs the item and closes the menu: %r" % ran)
m.popup(120, 120)
if m.key_activate() is not False: bad("nothing lit: enter does nothing")
m.key_move(1)
if m.key_escape() != "top" or m._posted: bad("escape closes the top menu")
print("OK")
"""

BAR = PRELUDE + """
ran = []
bar = gui.TkMenuBar(root); bar.pack(side="top", fill="x")
menus = {}
for name in ("File", "Edit", "Help"):
    mm = gui.TkPopupMenu(bar, tearoff=0)
    mm.add_command(label=name + " one", command=lambda n=name: ran.append(n))
    mm.add_command(label=name + " two", command=lambda: None)
    bar.add_cascade(label=name, menu=mm)
    menus[name] = mm
ent = tk.Entry(root); ent.pack()
root.update()
labels = [it[1] for it in bar._items]
if sys.platform != "darwin" and labels[0].cget("underline") != 0: bad("File should have its F underlined")
if not bar.enter_bar(0): bad("enter_bar")
if bar._kb != 0 or labels[0].cget("bg") != bar._HOVER or labels[1].cget("bg") == bar._HOVER: bad("one name must be lit")
bar.key_menu_step(1)
if bar._kb != 1 or bar._open_menu is not None: bad("right moves along the names without opening")
bar.key_menu_step(-1); bar.key_menu_step(-1)
if bar._kb != 2: bad("left from the first name wraps to the last")
bar._open_at(2)
if not menus["Help"]._posted or menus["Help"]._sel != 0: bad("down opens the menu with its first item lit")
bar.key_menu_step(1)
if menus["Help"]._posted or not menus["File"]._posted or bar._kb != 0: bad("right in a menu opens the next one")
bar.key_menu_closed()
if menus["File"]._posted or bar._open_menu is not None or bar._kb != 0: bad("escape closes the menu and keeps the name")
if labels[0].cget("bg") != bar._HOVER: bad("the name must stay lit after escape")
bar.leave_bar()
if bar._kb is not None or any(l.cget("bg") == bar._HOVER for l in labels): bad("leaving must light nothing")
if not bar._mnemonic("e") or not menus["Edit"]._posted: bad("mnemonic e opens Edit")
if bar._mnemonic("z"): bad("an unknown letter does nothing")
bar._open_at(0)
menus["File"].key_activate()       # runs File one; the visit then ends by itself
end = time.time() + 3
while time.time() < end and (bar._kb is not None or bar._open_menu is not None):
    root.update(); time.sleep(0.05)
if ran != ["File"]: bad("command not run: %r" % ran)
if bar._kb is not None or bar._open_menu is not None: bad("the visit did not end after a command")
if any(l.cget("bg") == bar._HOVER for l in labels): bad("a name stays lit after a command")
if sys.platform.startswith("linux"):
    root.focus_force(); root.update(); ent.focus_force(); root.update()
    if root.focus_get() is ent:
        bar.enter_bar(0); bar.leave_bar()
        root.update()
        if root.focus_get() is not ent: bad("the focus must go back to where it was")
print("OK")
"""

EVENT = PRELUDE + """
bar = gui.TkMenuBar(root); bar.pack(side="top", fill="x")
mm = gui.TkPopupMenu(bar, tearoff=0); mm.add_command(label="One", command=lambda: None); bar.add_cascade(label="File", menu=mm)
tk.Entry(root).pack()
root.update(); root.focus_force(); root.update()
if root.focus_get() is None: sys.exit(77)
root.event_generate("<F10>"); root.update()
if bar._kb != 0: bad("F10 should move to the menu names")
root.event_generate("<Escape>"); root.update()
if bar._kb is not None: bad("Escape should leave the menu names")
print("OK")
"""

NAMES = """
import sys
sys.path.insert(0, ROOT)
import gui
names = list(gui._MENU_BAR_HELP)
letters = [gui._MENU_MNEMONICS.get(n) for n in names]
if None in letters: bad = [n for n in names if n not in gui._MENU_MNEMONICS]; print("no letter for %r" % bad); sys.exit(1)
if len(set(letters)) != len(letters): print("letters must be unique: %r" % letters); sys.exit(1)
for n, c in zip(names, letters):
    if c not in n.lower(): print("%s has no letter %s" % (n, c)); sys.exit(1)
print("OK")
"""


def run(code, timeout=120):
    env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
    p = subprocess.run([sys.executable, "-c", "ROOT = %r\n" % ROOT + code],
                       capture_output=True, text=True, timeout=timeout, env=env)
    return p


class MenuKeys(unittest.TestCase):
    def _go(self, code):
        p = run(code)
        if p.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(p.returncode, 0, (p.stdout + p.stderr)[-1500:])
        self.assertIn("OK", p.stdout)

    def test_names_and_letters(self):
        self._go(NAMES)

    def test_popup_keys(self):
        self._go(POPUP)

    def test_bar_keys(self):
        self._go(BAR)

    @unittest.skipUnless(sys.platform.startswith("linux"), "a real key event is only used on Linux")
    def test_f10_event(self):
        self._go(EVENT)


if __name__ == "__main__":
    unittest.main()
