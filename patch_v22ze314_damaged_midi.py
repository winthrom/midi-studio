"""v22ze-314: damaged MIDI files (security test, 2026-11-22).  4,505 deliberately damaged files were fed to the loader
(truncated, corrupted bytes, lying chunk lengths, absurd timing values ...).  No hangs, no runaway recursion.  One real
problem: a file whose header CLAIMS to be gigantic (a 14-byte file saying "4 GB") made the MIDI library try to reserve that
much memory, which can freeze or crash a small computer.  Now: the header length is checked first (a real one is 6 bytes) and
refused with a plain message.  Also: every reading problem now reaches the person as one plain sentence ("This file could not
be opened. It may be damaged, or it may not be a standard MIDI file.") with a short technical detail, instead of raw library text.
A file that is missing or not readable (permissions) keeps its own message.
Run from the repo root:  python3 patch_v22ze314_damaged_midi.py
"""
import re, sys


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


G = [
    ('        read it again.  The file on disk is never changed."""\n        try:\n            return mido.MidiFile(path)\n',
     '        read it again.  The file on disk is never changed."""\n'
     '        # v22ze-314: a header that claims to be gigantic made the MIDI library try to reserve that much memory (found by\n'
     '        # feeding the loader damaged files); a real MIDI header is 6 bytes long.\n'
     '        with open(path, "rb") as _fh:\n'
     '            _head = _fh.read(8)\n'
     '        if _head[:4] == b"MThd" and len(_head) == 8 and int.from_bytes(_head[4:8], "big") > 1000:\n'
     '            raise ValueError("The MIDI header of this file is damaged (it claims to be %d bytes long; a real one is 6)."\n'
     '                             % int.from_bytes(_head[4:8], "big"))\n'
     '        try:\n            return mido.MidiFile(path)\n'),
    ('        mid = cls._read_midi_tolerant(path)\n        song = cls()\n        song.filename = path\n',
     '        try:\n'
     '            mid = cls._read_midi_tolerant(path)\n'
     '        except (FileNotFoundError, PermissionError, IsADirectoryError):\n'
     '            raise\n'
     '        except (OSError, EOFError, ValueError, IndexError, KeyError, struct.error) as _exc314:\n'
     '            raise ValueError(_load_error_text(_exc314)) from _exc314   # v22ze-314: one plain sentence for any damaged file\n'
     '        song = cls()\n        song.filename = path\n'),
    ('def _musescore_paths(which=None):\n',
     'def _load_error_text(exc):\n'
     '    # v22ze-314: what the person reads when a file cannot be read: one plain sentence, then a short technical detail\n'
     '    # (damaged files make the MIDI library print huge numbers; keep it short).\n'
     '    detail = " ".join(str(exc).split())\n'
     '    if len(detail) > 160:\n'
     '        detail = detail[:157] + "..."\n'
     '    return ("This file could not be opened. It may be damaged, or it may not be a standard MIDI file.\\n\\n"\n'
     '            "Detail: %s" % (detail or type(exc).__name__))\n\n\n'
     'def _musescore_paths(which=None):\n'),
]
MD = [
    ('   - Still to review: how `midi_io.py` starts TiMidity; file-path handling on open, drag-in and export; what the problem-report\n'
     '     zip contains; what a deliberately damaged MIDI file does to the loader (feed it broken files).\n',
     '   - DONE (v22ze-314): damaged MIDI files. 4,505 deliberately damaged files (truncated, corrupted bytes, lying chunk\n'
     '     lengths, absurd timing values, 33 hand-made cases such as a 5-byte delta time, tempo 0, division 0, 200,000 notes\n'
     '     at once) went through `Song.from_mid` and the quick checks that follow a load: no hangs, no runaway recursion; every\n'
     '     failure was an ordinary exception (which the Open command already shows in a message box). One real problem: a\n'
     '     header claiming to be gigantic (a 14-byte file saying "4 GB") made the MIDI library reserve that much memory.\n'
     '     Now refused up front (a real header is 6 bytes), and every reading problem shows one plain sentence plus a short\n'
     '     detail. NOT covered: the Score drawing, Separate Hands and Quantize on strange-but-valid files (tempo 0, division 1,\n'
     '     many notes): a second, deeper round could feed those through the tools.\n'
     '   - Still to review: how `midi_io.py` starts TiMidity; file-path handling on open, drag-in and export; what the problem-report\n'
     '     zip contains.\n'),
]
TEST = r'''import os, struct, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _hdr(length=6, fmt=1, ntrk=1, div=480):
    return b"MThd" + struct.pack(">IHHH", length, fmt, ntrk, div)


_NOTE = b"\x00\x90\x3c\x40" + b"\x83\x60\x80\x3c\x40" + b"\x00\xff\x2f\x00"


def _trk(body):
    return b"MTrk" + struct.pack(">I", len(body)) + body


def _write(data):
    fd, p = tempfile.mkstemp(suffix=".mid")
    os.write(fd, data)
    os.close(fd)
    return p


class DamagedMidi(unittest.TestCase):
    def test_gigantic_header_is_refused_quickly(self):
        import gui
        p = _write(_hdr(length=0xFFFFFFFF) + _trk(_NOTE))
        try:
            with self.assertRaises(ValueError) as cm:
                gui.Song.from_mid(p)
        finally:
            os.unlink(p)
        self.assertIn("could not be opened", str(cm.exception))
        self.assertIn("damaged", str(cm.exception))

    def test_ordinary_damage_gives_the_plain_sentence(self):
        import gui
        for data in (b"", b"MThd", _hdr() + b"MTrk\x00\x00\x00\x10\x00\x90",       # cut off
                     _hdr() + _trk(b"\x00\x3c\x40"),                             # running status with nothing before it
                     _hdr() + b"XXXX" + b"\x00" * 20):                           # no track header
            p = _write(data)
            try:
                with self.assertRaises(ValueError) as cm:
                    gui.Song.from_mid(p)
            finally:
                os.unlink(p)
            self.assertIn("could not be opened", str(cm.exception), repr(data[:20]))

    def test_good_file_still_loads(self):
        import gui
        p = _write(_hdr() + _trk(_NOTE))
        try:
            song = gui.Song.from_mid(p)
        finally:
            os.unlink(p)
        self.assertEqual(sum(len(t.notes) for t in song.tracks), 1)

    def test_missing_file_keeps_its_own_message(self):
        import gui
        with self.assertRaises(FileNotFoundError):
            gui.Song.from_mid(os.path.join(tempfile.gettempdir(), "no-such-file-314.mid"))

    def test_error_text_is_short(self):
        import gui
        t = gui._load_error_text(OSError("Message length " + "9" * 500 + " exceeds maximum length 1000000"))
        self.assertLess(len(t), 300)
        self.assertIn("could not be opened", t)


if __name__ == "__main__":
    unittest.main()
'''


def main():
    gc, g = rd("gui.py")
    mc, m = rd("docs/MAINTAINING.md")
    sc, s = rd("sys_platform.py")
    if "def _load_error_text" in g:
        print("Already applied. Nothing changed.")
        return 0
    for name, text, edits in (("gui.py", g, G), ("MAINTAINING.md", m, MD)):
        for i, (o, n) in enumerate(edits, 1):
            if text.count(o) != 1:
                print("REFUSED: %s edit %d: expected text not found exactly once. Nothing changed." % (name, i))
                return 1
    if not re.search(r"^import .*\bstruct\b|^import struct", g, re.M):
        g = g.replace("\nimport ", "\nimport struct\nimport ", 1)
    for o, n in G:
        g = g.replace(o, n, 1)
    for o, n in MD:
        m = m.replace(o, n, 1)
    s = re.sub(r'APP_VERSION = "[^"]*"', 'APP_VERSION = "22ze-314"', s, count=1)
    s = re.sub(r'APP_TIMESTAMP = "[^"]*"', 'APP_TIMESTAMP = "2026-11-22"', s, count=1)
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
    open("tests/test_damaged_midi.py", "w", encoding="utf-8", newline="\n").write(TEST)
    print("Applied v22ze-314: a header claiming to be gigantic is refused; damaged files give one plain message.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
