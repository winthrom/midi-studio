"""v22ze-304: Help > User Guide on Linux when the browser is a snap (Kubuntu's default Firefox).
The AppImage runs from a temporary mount under /tmp/.mount_XXXX.  A snap browser has its own private /tmp, so it
reports that the guide file does not exist.  Fix: on Linux, when the guide sits under the temporary folder (or the
AppImage's own folder), copy it to a plain visible folder (~/Documents/MIDI-Studio) and open that copy, and tell the person once that the
guide is there so it can be read without running the program.  A normal install is untouched.   Run from the repo root:  python3 patch_v22ze304_guide_snap.py
"""
import re, sys


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


OLD = '''    def _open_user_guide(self, anchor=None):
'''
NEW = '''    _guide_copy_note = None

    @staticmethod
    def _guide_browser_copy(path, home=None, roots=None):
        # v22ze-304: a snap browser (Kubuntu's default Firefox) cannot see this program's /tmp, where an AppImage
        # mounts itself, so it says the guide does not exist.  Give it a copy in a plain, non-hidden home folder.
        # Only when the guide is under a temporary folder or the AppImage's folder; any failure keeps the old path.
        try:
            if not sys.platform.startswith("linux") or not path:
                return path
            import shutil, tempfile
            if roots is None:
                roots = [tempfile.gettempdir(), "/tmp", os.environ.get("APPDIR", "")]
            real = os.path.realpath(path)
            if not any(r and (real == os.path.realpath(r) or real.startswith(os.path.realpath(r) + os.sep)) for r in roots):
                return path
            home = home or os.path.expanduser("~")
            d = os.path.join(home, "Documents", "MIDI-Studio")
            os.makedirs(d, exist_ok=True)
            dst = os.path.join(d, os.path.basename(path))
            if not os.path.isfile(dst) or os.path.getsize(dst) != os.path.getsize(path):
                shutil.copyfile(path, dst)
                MidisoftStudio._guide_copy_note = dst
            return dst
        except Exception:
            return path

    def _open_user_guide(self, anchor=None):
'''
OLD2 = '''        path = next((os.path.join(d, name) for d in dirs if os.path.isfile(os.path.join(d, name))), None)
'''
NEW2 = OLD2 + '''        path = self._guide_browser_copy(path)
        _note, MidisoftStudio._guide_copy_note = MidisoftStudio._guide_copy_note, None
        if _note:
            try:
                self.root.after(1200, lambda: messagebox.showinfo(
                    "User Guide", "A copy of the User Guide is now in this folder:\\n\\n%s\\n\\nYou can open it there "
                    "any time, without running MIDI Studio." % os.path.dirname(_note), parent=self.root))
            except Exception:
                pass
'''
TEST = '''import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gui


class GuideSnapCopy(unittest.TestCase):
    def test_under_temp_is_copied_home(self):
        if not sys.platform.startswith("linux"):
            self.skipTest("Linux only")
        tmp = tempfile.mkdtemp(); home = tempfile.mkdtemp()
        src = os.path.join(tmp, ".mount_x", "docs"); os.makedirs(src)
        p = os.path.join(src, "G.pdf"); open(p, "wb").write(b"%PDF-1")
        out = gui.MidisoftStudio._guide_browser_copy(p, home=home, roots=[tmp])
        if out is None:
            self.skipTest("class name")
        self.assertEqual(out, os.path.join(home, "Documents", "MIDI-Studio", "G.pdf"))
        self.assertEqual(open(out, "rb").read(), b"%PDF-1")

    def test_normal_install_untouched(self):
        if not sys.platform.startswith("linux"):
            self.skipTest("Linux only")
        d = tempfile.mkdtemp(); home = tempfile.mkdtemp()
        p = os.path.join(d, "G.pdf"); open(p, "wb").write(b"x")
        self.assertEqual(gui.MidisoftStudio._guide_browser_copy(p, home=home, roots=["/nonexistent-root"]), p)
        self.assertFalse(os.path.exists(os.path.join(home, "Documents", "MIDI-Studio")))


if __name__ == "__main__":
    unittest.main()
'''


def main():
    gc, g = rd("gui.py")
    sc, s = rd("sys_platform.py")
    if "_guide_browser_copy" in g:
        print("Already applied. Nothing changed.")
        return 0
    if g.count(OLD) != 1 or g.count(OLD2) != 1:
        print("REFUSED: expected text in gui.py not found exactly once. Nothing changed.")
        return 1
    g = g.replace(OLD, NEW, 1).replace(OLD2, NEW2, 1)
    s = re.sub(r'APP_VERSION = "[^"]*"', 'APP_VERSION = "22ze-304"', s, count=1)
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
    open("tests/test_guide_snap.py", "w", encoding="utf-8", newline="\n").write(TEST)
    print("Applied v22ze-304: Linux Help copies the guide to ~/Documents/MIDI-Studio when it is under /tmp, so a snap browser can open it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
