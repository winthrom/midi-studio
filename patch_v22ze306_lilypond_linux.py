"""v22ze-306: the "LilyPond Not Found" dialog on Linux and Mac.  The install command for the person's own system (read from
/etc/os-release: apt, pacman, dnf, zypper; brew on a Mac) is now the main thing in the dialog, in a box that can be copied,
with a "Copy command" button and a "Check again" button, so the person can install LilyPond and carry on without
restarting.  The website link is demoted to "other ways".  Windows is unchanged.
Run from the repo root:  python3 patch_v22ze306_lilypond_linux.py
"""
import re, sys


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


HELPER_OLD = "def _ly_missing_dialog(root):\n"
HELPER_NEW = '''def _ly_install_command(osrelease=None):
    # v22ze-306: the package-manager line for this computer, or None when we cannot tell.
    # Linux distributions differ in how current their LilyPond is, so the system's own package is the best source.
    if sys.platform == "darwin":
        return "brew install lilypond"
    if os.name == "nt":
        return None
    try:
        txt = osrelease if osrelease is not None else open("/etc/os-release", encoding="utf-8").read()
    except Exception:
        return None
    ids = set()
    for line in txt.splitlines():
        k, _, v = line.partition("=")
        if k.strip() in ("ID", "ID_LIKE"):
            ids.update(v.strip().strip('"').strip("'").lower().split())
    for names, cmd in (
            ({"debian", "ubuntu", "linuxmint", "pop", "raspbian", "kubuntu", "neon"}, "sudo apt install lilypond"),
            ({"arch", "manjaro", "endeavouros", "garuda", "cachyos"}, "sudo pacman -S lilypond"),
            ({"fedora", "rhel", "centos", "rocky", "almalinux"}, "sudo dnf install lilypond"),
            ({"opensuse", "suse", "sles", "opensuse-leap", "opensuse-tumbleweed"}, "sudo zypper install lilypond"),
            ({"alpine"}, "sudo apk add lilypond"),
            ({"void"}, "sudo xbps-install lilypond")):
        if ids & names:
            return cmd
    return None


def _ly_missing_dialog(root):
'''

HINT_OLD = '''    if os.name != "nt":
        tk.Label(dlg, text="  Linux : apt install lilypond   /   pacman -S lilypond\\n"
                           "  Mac   : brew install lilypond",
                 bg="#161b22", fg=MUTED, font=("TkFixedFont", 9), justify=tk.LEFT,
                 padx=12, pady=6).pack(fill=tk.X, padx=28, pady=(4, 6))
    tk.Button(dlg, text="Open the LilyPond website", bg=BG, fg="#58a6ff", relief=tk.FLAT,
'''
HINT_NEW = '''    if os.name != "nt":
        # v22ze-306: on Linux and Mac the system's own package is the best way to get LilyPond.
        _cmd = _ly_install_command()
        tk.Label(dlg, text="Easiest: install it with your system's package manager.\\n"
                           "Open a terminal, run this line, then click Check again.",
                 bg=BG, fg=FG, font=("TkDefaultFont", 10), justify=tk.CENTER).pack(padx=28, pady=(8, 4))
        if _cmd:
            _box = tk.Entry(dlg, font=("TkFixedFont", 11), justify=tk.CENTER, bg="#161b22", fg="#f0f6fc",
                            readonlybackground="#161b22", relief=tk.FLAT)
            _box.insert(0, _cmd)
            _box.configure(state="readonly")
            _box.pack(fill=tk.X, padx=28, pady=(0, 4), ipady=6)
        else:
            tk.Label(dlg, text="  Debian, Ubuntu, Kubuntu, Mint : sudo apt install lilypond\\n"
                               "  Arch, EndeavourOS, Manjaro   : sudo pacman -S lilypond\\n"
                               "  Fedora                       : sudo dnf install lilypond\\n"
                               "  Mac                          : brew install lilypond",
                     bg="#161b22", fg=FG, font=("TkFixedFont", 9), justify=tk.LEFT,
                     padx=12, pady=6).pack(fill=tk.X, padx=28, pady=(0, 4))

        def _copy_cmd():
            try:
                dlg.clipboard_clear()
                dlg.clipboard_append(_cmd or "sudo apt install lilypond")
            except Exception:
                pass

        def _check_again():
            p = _find_lilypond()
            if p:
                finish(p)
            else:
                messagebox.showinfo("LilyPond", "LilyPond is still not found.\\nWhen the install has finished, "
                                    "click Check again.", parent=dlg)
        _row = tk.Frame(dlg, bg=BG)
        _row.pack(padx=28, pady=(0, 6))
        if _cmd:
            tk.Button(_row, text="Copy command", bg="#21262d", fg=FG, activebackground="#30363d",
                      command=_copy_cmd, **bs).pack(side=tk.LEFT, padx=4)
        tk.Button(_row, text="Check again", bg="#238636", fg="white", activebackground="#2ea043",
                  command=_check_again, **bs).pack(side=tk.LEFT, padx=4)
    tk.Button(dlg, text=("Other ways to get LilyPond (website)" if os.name != "nt" else "Open the LilyPond website"),
              bg=BG, fg="#58a6ff", relief=tk.FLAT,
'''
TEST = '''import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gui


class LyInstallCommand(unittest.TestCase):
    def test_distros(self):
        if os.name == "nt" or sys.platform == "darwin":
            self.skipTest("Linux only")
        f = gui._ly_install_command
        self.assertEqual(f('NAME="Kubuntu"\\nID=ubuntu\\nID_LIKE=debian\\n'), "sudo apt install lilypond")
        self.assertEqual(f('ID=endeavouros\\nID_LIKE=arch\\n'), "sudo pacman -S lilypond")
        self.assertEqual(f('ID="fedora"\\n'), "sudo dnf install lilypond")
        self.assertEqual(f('ID="opensuse-tumbleweed"\\nID_LIKE="opensuse suse"\\n'), "sudo zypper install lilypond")
        self.assertIsNone(f('ID=somethingelse\\n'))
        self.assertIsNone(f(''))


if __name__ == "__main__":
    unittest.main()
'''


def main():
    gc, g = rd("gui.py")
    sc, s = rd("sys_platform.py")
    if "def _ly_install_command" in g:
        print("Already applied. Nothing changed.")
        return 0
    if g.count(HELPER_OLD) != 1 or g.count(HINT_OLD) != 1:
        print("REFUSED: expected text in gui.py not found exactly once. Nothing changed.")
        return 1
    g = g.replace(HELPER_OLD, HELPER_NEW, 1).replace(HINT_OLD, HINT_NEW, 1)
    s = re.sub(r'APP_VERSION = "[^"]*"', 'APP_VERSION = "22ze-306"', s, count=1)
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
    open("tests/test_ly_install_command.py", "w", encoding="utf-8", newline="\n").write(TEST)
    print("Applied v22ze-306: LilyPond Not Found shows the install command for this Linux/Mac, with Copy and Check again.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
