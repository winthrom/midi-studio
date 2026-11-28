"""v22ze-305: the "guide copied to ~/Documents/MIDI-Studio" notice (patch 304) now appears BEFORE the guide opens and waits
for OK, so it no longer competes with the PDF viewer (on KDE, closing the notice closed Okular).   Run from the repo root:
python3 patch_v22ze305_guide_notice_first.py   (apply after patch 304)
"""
import re, sys


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


OLD = '''                self.root.after(1200, lambda: messagebox.showinfo(
                    "User Guide", "A copy of the User Guide is now in this folder:\\n\\n%s\\n\\nYou can open it there "
                    "any time, without running MIDI Studio." % os.path.dirname(_note), parent=self.root))
'''
NEW = '''                messagebox.showinfo(   # v22ze-305: shown first and waited for, so it cannot fight the viewer for focus
                    "User Guide", "A copy of the User Guide is now in this folder:\\n\\n%s\\n\\nYou can open it there "
                    "any time, without running MIDI Studio.\\n\\nClick OK and the guide will open." % os.path.dirname(_note),
                    parent=self.root)
'''


def main():
    gc, g = rd("gui.py")
    sc, s = rd("sys_platform.py")
    if "v22ze-305: shown first" in g:
        print("Already applied. Nothing changed.")
        return 0
    if g.count(OLD) != 1:
        print("REFUSED: expected text not found exactly once (apply patch 304 first?). Nothing changed.")
        return 1
    g = g.replace(OLD, NEW, 1)
    s = re.sub(r'APP_VERSION = "[^"]*"', 'APP_VERSION = "22ze-305"', s, count=1)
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
    print("Applied v22ze-305: the guide-copy notice is shown first, then the guide opens.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
