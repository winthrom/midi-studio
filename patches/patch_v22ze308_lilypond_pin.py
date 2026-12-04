"""v22ze-308: the Windows LilyPond download is checked against a pinned SHA-256 before anything is unpacked or run.
The table _LY_PINS maps the exact download address (which names the version and platform) to the checksum of that
file.  A download whose checksum differs is refused (and deleted); an address with no entry is never downloaded.
Also records in docs/MAINTAINING.md what 0.4.2 has done so far (304-308).
Run from the repo root:  python3 patch_v22ze308_lilypond_pin.py
"""
import re, sys


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


G = [
    ('_LY_DL_MB = 45\n',
     '_LY_DL_MB = 45\n'
     '# v22ze-308: the checksum (SHA-256) of each file we are willing to download, keyed by its exact address.  The address\n'
     '# names the version and the platform, so a new version or platform is a new line here.  When _LY_DL_URL changes, add\n'
     '# the new file\'s checksum in the same commit (sha256sum / certutil -hashfile on the real file).  Computed by the\n'
     '# maintainer on 2026-11-20 for lilypond-2.26.0-mingw-x86_64.zip.\n'
     '_LY_PINS = {\n'
     '    _LY_DL_URL: "14ddddc233b469ef60d4ffc1c7f35520f15ac6b58e38cab458c60bdcc3af650c",\n'
     '}\n'),
    ('    import urllib.request, zipfile, shutil\n    d = _ly_data_dir()\n    tmp = os.path.join(d, "download.part")\n',
     '    import urllib.request, zipfile, shutil, hashlib\n    d = _ly_data_dir()\n    tmp = os.path.join(d, "download.part")\n'),
    ('        req = urllib.request.Request(url, headers={"User-Agent": "MIDI-Studio"})\n'
     '        with urllib.request.urlopen(req, timeout=30) as r, open(tmp, "wb") as f:\n',
     '        want = _LY_PINS.get(url)   # v22ze-308: nothing is downloaded, unpacked or run without a known checksum\n'
     '        if not want:\n'
     '            return None, "There is no checksum on file for this LilyPond download, so it was not downloaded."\n'
     '        hasher = hashlib.sha256()\n'
     '        req = urllib.request.Request(url, headers={"User-Agent": "MIDI-Studio"})\n'
     '        with urllib.request.urlopen(req, timeout=30) as r, open(tmp, "wb") as f:\n'),
    ('                f.write(chunk)\n                got += len(chunk)\n                progress("Downloading", got, total)\n'
     '        if not zipfile.is_zipfile(tmp):\n',
     '                f.write(chunk)\n                hasher.update(chunk)\n                got += len(chunk)\n'
     '                progress("Downloading", got, total)\n'
     '        if hasher.hexdigest().lower() != want.lower():\n'
     '            return None, ("The downloaded file does not match the checksum this program expects, so it was NOT used. "\n'
     '                          "It may be damaged or may have been altered. Try again. If it keeps happening, install "\n'
     '                          "LilyPond yourself from lilypond.org and use \\"I already have it - find lilypond...\\".")\n'
     '        if not zipfile.is_zipfile(tmp):\n'),
]
M = [
    ('   - The Windows LilyPond download (fixed GitLab address, `_LY_DL_URL`) has no checksum and the program then runs the\n'
     '     downloaded `lilypond.exe`: pin the SHA-256 of that zip and refuse any other file (the maintainer computes the hash on\n'
     '     the real zip; it cannot be fetched from the build container).\n',
     '   - DONE (v22ze-308): the Windows LilyPond download (fixed GitLab address, `_LY_DL_URL`) is checked against a pinned\n'
     '     SHA-256 (`_LY_PINS`, keyed by the exact address) before anything is unpacked or run; a mismatch or an address with no\n'
     '     entry is refused. The hash was computed by the maintainer on 2026-11-20 on a Linux machine (a file he downloaded\n'
     '     himself; it cannot be fetched from the build container). NOT YET TRIED on Windows: run "Download and set it up for\n'
     '     me" once on a real Windows machine and confirm it passes. Updating LilyPond later means a new address AND a new line\n'
     '     in `_LY_PINS`, in the same commit.\n'),
    ('2. **Help with the browser closed, Linux (open fault, NOT yet investigated).** On a downloaded Linux copy on Kubuntu, asking\n',
     '2. **Help with the browser closed, Linux (FIXED, v22ze-304/305, tested 2026-11-20 on two Kubuntu machines, one with snap\n'
     '   Firefox).** Cause: the AppImage mounts itself under /tmp, and a snap browser cannot see that /tmp. The guide is now copied\n'
     '   to ~/Documents/MIDI-Studio and a notice (shown first, then the guide opens) says so. Also fixed in 0.4.2: the\n'
     '   "LilyPond Not Found" dialog on Linux and Mac now leads with the install command for the person\'s own system (306), and\n'
     '   the Separate Hands "which instrument?" dialog had no Continue button, hidden under its button row (307; affected every\n'
     '   platform since v283). Original report: On a downloaded Linux copy on Kubuntu, asking\n'),
    ('   guide is copied to the temporary folder and how the browser is started) and fix it here. Also still untested: Windows\n'
     '   and macOS with the browser closed.\n',
     '   guide is copied to the temporary folder and how the browser is started) and fix it here. Still untested: Windows\n'
     '   and macOS with the browser closed.\n'),
]
TEST = r'''import hashlib, io, os, sys, tempfile, unittest, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gui


def _zip_bytes():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("lilypond-x/share/readme.txt", "hello")
    return b.getvalue()


class _Resp:
    def __init__(self, data):
        self._b = io.BytesIO(data)
        self.headers = {"Content-Length": str(len(data))}

    def read(self, n=-1):
        return self._b.read(n)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class LilyPondPin(unittest.TestCase):
    def setUp(self):
        import urllib.request
        self.dir = tempfile.mkdtemp()
        self.data = _zip_bytes()
        self._d, self._u, self._pins = gui._ly_data_dir, urllib.request.urlopen, dict(gui._LY_PINS)
        gui._ly_data_dir = lambda: self.dir
        urllib.request.urlopen = lambda req, timeout=30: _Resp(self.data)
        self.url = "https://example.invalid/lilypond-test.zip"

    def tearDown(self):
        import urllib.request
        gui._ly_data_dir, urllib.request.urlopen = self._d, self._u
        gui._LY_PINS.clear(); gui._LY_PINS.update(self._pins)

    def test_real_address_is_pinned(self):
        self.assertRegex(gui._LY_PINS[gui._LY_DL_URL], r"^[0-9a-f]{64}$")

    def test_wrong_checksum_is_refused_and_nothing_unpacked(self):
        gui._LY_PINS[self.url] = "0" * 64
        exe, msg = gui._ly_download_and_setup(self.url, lambda *a: None, lambda: False)
        self.assertIsNone(exe)
        self.assertIn("does not match", msg)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "unpack")))
        self.assertFalse(os.path.exists(os.path.join(self.dir, "download.part")))

    def test_address_without_a_pin_is_refused(self):
        exe, msg = gui._ly_download_and_setup(self.url, lambda *a: None, lambda: False)
        self.assertIsNone(exe)
        self.assertIn("no checksum", msg)

    def test_matching_checksum_goes_on_to_unpack(self):
        gui._LY_PINS[self.url] = hashlib.sha256(self.data).hexdigest()
        exe, msg = gui._ly_download_and_setup(self.url, lambda *a: None, lambda: False)
        self.assertIsNone(exe)                      # the test zip holds no lilypond program ...
        self.assertNotIn("checksum", msg)           # ... but it got past the checksum, to the "program not found" step
        self.assertIn("program file", msg)


if __name__ == "__main__":
    unittest.main()
'''


def main():
    gc, g = rd("gui.py")
    mc, m = rd("docs/MAINTAINING.md")
    sc, s = rd("sys_platform.py")
    if "_LY_PINS" in g:
        print("Already applied. Nothing changed.")
        return 0
    for i, (o, n) in enumerate(G, 1):
        if g.count(o) != 1:
            print("REFUSED: gui.py edit %d: expected text not found exactly once. Nothing changed." % i)
            return 1
    for i, (o, n) in enumerate(M, 1):
        if m.count(o) != 1:
            print("REFUSED: MAINTAINING.md edit %d: expected text not found exactly once. Nothing changed." % i)
            return 1
    for o, n in G:
        g = g.replace(o, n, 1)
    for o, n in M:
        m = m.replace(o, n, 1)
    s = re.sub(r'APP_VERSION = "[^"]*"', 'APP_VERSION = "22ze-308"', s, count=1)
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
    wr("gui.py", g, gc); wr("docs/MAINTAINING.md", m, mc); wr("sys_platform.py", s, sc)
    open("tests/test_ly_pin.py", "w", encoding="utf-8", newline="\n").write(TEST)
    print("Applied v22ze-308: the LilyPond download is checked against a pinned SHA-256.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
