"""v22ze-312: two security fixes for 0.4.2.
1. The update check opened whatever address GitHub's answer contained.  Now it is opened only if it begins with
   https://github.com/winthrom/midi-studio/ (and has no spaces or control characters); anything else becomes the
   project's own releases page.  Checked where the answer is read (sys_platform.fetch_latest_release) and again just
   before the browser is opened.
2. "Open in MuseScore" started a bare program name (mscore, musescore ...), so whichever program of that name came first
   in the search path ran.  Now each name is looked up with shutil.which and the full path is started; a program that
   exists but cannot start (OSError) is skipped, not a crash.
Run from the repo root:  python3 patch_v22ze312_security_urls.py
"""
import re, sys


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


SP = [
    ('def fetch_latest_release(url=None, timeout=6):\n',
     '_RELEASE_PREFIX = "https://github.com/winthrom/midi-studio/"\n'
     '_RELEASE_FALLBACK = "https://github.com/winthrom/midi-studio/releases/latest"\n\n\n'
     'def safe_release_url(u):\n'
     '    """v22ze-312: the address to open for an update, or the project\'s own releases page.  An address is accepted only if\n'
     '    it is text, begins with the project\'s own GitHub address, and has no spaces or control characters."""\n'
     '    if isinstance(u, str) and u.startswith(_RELEASE_PREFIX) and len(u) < 300 \\\n'
     '            and all(32 < ord(c) < 127 for c in u):\n'
     '        return u\n'
     '    return _RELEASE_FALLBACK\n\n\n'
     'def fetch_latest_release(url=None, timeout=6):\n'),
    ('        "url": d.get("html_url") or "https://github.com/winthrom/midi-studio/releases/latest",\n',
     '        "url": safe_release_url(d.get("html_url")),\n'),
]
GUI = [
    ('    fetch_latest_release,\n', '    fetch_latest_release,\n    safe_release_url,\n'),
    ('                    webbrowser.open(info["url"])\n', '                    webbrowser.open(safe_release_url(info["url"]))\n'),
    ('def _ly_install_command(osrelease=None):\n',
     'def _musescore_paths(which=None):\n'
     '    # v22ze-312: full paths of the MuseScore programs found on this computer (shutil.which), best name first.\n'
     '    import shutil\n'
     '    which = which or shutil.which\n'
     '    out = []\n'
     '    for name in ("mscore4", "musescore4", "mscore", "musescore", "MuseScore4"):\n'
     '        p = which(name)\n'
     '        if p and p not in out:\n'
     '            out.append(p)\n'
     '    return out\n\n\n'
     'def _ly_install_command(osrelease=None):\n'),
    ('        musescore_bins = ["mscore4", "musescore4", "mscore", "musescore", "MuseScore4"]\n'
     '        launched = False\n'
     '        for bin_name in musescore_bins:\n'
     '            try:\n'
     '                subprocess.Popen([bin_name, path])\n'
     '                launched = True\n'
     '                break\n'
     '            except FileNotFoundError:\n'
     '                continue\n',
     '        launched = False\n'
     '        for exe in _musescore_paths():   # v22ze-312: full path from shutil.which, not a bare name\n'
     '            try:\n'
     '                subprocess.Popen([exe, path])\n'
     '                launched = True\n'
     '                break\n'
     '            except OSError:\n'
     '                continue\n'),
]
MD = [
    ('   - The update check opens the address from GitHub\'s answer: open it only if it starts with\n'
     '     `https://github.com/winthrom/midi-studio/`.\n',
     '   - DONE (v22ze-312): the update check opens the address from GitHub\'s answer only if it starts with\n'
     '     `https://github.com/winthrom/midi-studio/` (`sys_platform.safe_release_url`, checked when the answer is read and\n'
     '     again before the browser is opened); anything else becomes the project\'s releases page.\n'),
    ('   - MuseScore is started by a bare program name (`subprocess.Popen([bin_name, path])`): look it up with `shutil.which` and\n'
     '     use the full path.\n',
     '   - DONE (v22ze-312): MuseScore is looked up with `shutil.which` and started by its full path (`_musescore_paths`). On\n'
     '     Windows and macOS MuseScore is usually not on the search path, so the person still gets the "open it yourself"\n'
     '     instructions there; looking in the usual install folders is a possible later improvement.\n'),
]
TU = [
    ('"html_url": "http://x/y", "name": "Test"}',
     '"html_url": "https://github.com/winthrom/midi-studio/releases/tag/v0.4.1", "name": "Test"}'),
    ('        self.assertEqual(r["url"], "http://x/y")\n',
     '        # v22ze-312: only the project\'s own address is passed on (see tests/test_safe_urls.py for the rest)\n'
     '        self.assertEqual(r["url"], "https://github.com/winthrom/midi-studio/releases/tag/v0.4.1")\n'),
]
TEST = r'''import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sys_platform as sp
import gui

FALLBACK = "https://github.com/winthrom/midi-studio/releases/latest"


class SafeReleaseUrl(unittest.TestCase):
    def test_own_pages_pass(self):
        for u in ("https://github.com/winthrom/midi-studio/releases/tag/v0.4.1",
                  "https://github.com/winthrom/midi-studio/releases/latest"):
            self.assertEqual(sp.safe_release_url(u), u)

    def test_everything_else_becomes_the_releases_page(self):
        for u in ("https://evil.example/winthrom/midi-studio/", "http://github.com/winthrom/midi-studio/x",
                  "https://github.com.evil.com/winthrom/midi-studio/x", "https://github.com/winthrom/midi-studio-evil/x",
                  "https://github.com/winthrom/midi-studio", "file:///etc/passwd", "javascript:alert(1)", "",
                  None, 5, ["https://github.com/winthrom/midi-studio/"],
                  "https://github.com/winthrom/midi-studio/x y", "https://github.com/winthrom/midi-studio/x\n",
                  "https://github.com/winthrom/midi-studio/" + "a" * 400):
            self.assertEqual(sp.safe_release_url(u), FALLBACK, repr(u))

    def test_answer_from_github_is_checked(self):
        import io, urllib.request

        class R(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        real = urllib.request.urlopen
        try:
            urllib.request.urlopen = lambda *a, **k: R(json.dumps(
                {"tag_name": "v9.9.9", "html_url": "https://evil.example/download", "name": "x"}).encode())
            info = sp.fetch_latest_release()
        finally:
            urllib.request.urlopen = real
        self.assertEqual(info["url"], FALLBACK)
        self.assertEqual(info["version"], "9.9.9")


class MuseScorePaths(unittest.TestCase):
    def test_full_paths_only(self):
        found = {"mscore": "/usr/bin/mscore", "MuseScore4": "/opt/ms/MuseScore4"}
        self.assertEqual(gui._musescore_paths(which=found.get), ["/usr/bin/mscore", "/opt/ms/MuseScore4"])

    def test_nothing_found(self):
        self.assertEqual(gui._musescore_paths(which=lambda n: None), [])

    def test_same_program_listed_once(self):
        self.assertEqual(gui._musescore_paths(which=lambda n: "/usr/bin/mscore"), ["/usr/bin/mscore"])


if __name__ == "__main__":
    unittest.main()
'''


def main():
    sc, s = rd("sys_platform.py")
    gc, g = rd("gui.py")
    mc, m = rd("docs/MAINTAINING.md")
    tc, tu = rd("tests/test_update_check.py")
    if "def safe_release_url" in s:
        print("Already applied. Nothing changed.")
        return 0
    for name, text, edits in (("sys_platform.py", s, SP), ("gui.py", g, GUI), ("MAINTAINING.md", m, MD), ("tests/test_update_check.py", tu, TU)):
        for i, (o, n) in enumerate(edits, 1):
            if text.count(o) != 1:
                print("REFUSED: %s edit %d: expected text not found exactly once. Nothing changed." % (name, i))
                return 1
    for o, n in SP:
        s = s.replace(o, n, 1)
    for o, n in GUI:
        g = g.replace(o, n, 1)
    for o, n in MD:
        m = m.replace(o, n, 1)
    for o, n in TU:
        tu = tu.replace(o, n, 1)
    s = re.sub(r'APP_VERSION = "[^"]*"', 'APP_VERSION = "22ze-312"', s, count=1)
    s = re.sub(r'APP_TIMESTAMP = "[^"]*"', 'APP_TIMESTAMP = "2026-11-21"', s, count=1)
    import py_compile, tempfile, os
    for txt in (s, g):
        t = tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8"); t.write(txt); t.close()
        try:
            py_compile.compile(t.name, doraise=True)
        except Exception as e:
            print("REFUSED: result does not compile (%s). Nothing changed." % e)
            return 1
        finally:
            os.unlink(t.name)
    wr("sys_platform.py", s, sc); wr("gui.py", g, gc); wr("docs/MAINTAINING.md", m, mc); wr("tests/test_update_check.py", tu, tc)
    open("tests/test_safe_urls.py", "w", encoding="utf-8", newline="\n").write(TEST)
    print("Applied v22ze-312: update address checked before opening; MuseScore started by full path.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
