"""v22ze-382: the User Guide as text and Word files, with checksums; the Help items; the Start-here page."""
import hashlib, os, re, sys, unittest, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")


def _read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


class GuideFormats(unittest.TestCase):
    def test_start_here_page(self):
        md = _read("docs", "USER_GUIDE.md")
        self.assertIn("# Start here: using the program without the screen", md)
        self.assertIn("(#start-here-using-the-program-without-the-screen)", md)
        for key in ("F10", "F6", "Ctrl+K", "Ctrl+Tab", "Alt+Up", "Alt+A", "Esc", "F1"):
            self.assertIn("**" + key, md.split("# Start here", 1)[1].split("# 1. What", 1)[0], key)
        # the twelve numbered sections the page lists are the real ones
        heads = re.findall(r"(?m)^# (\d+)\. (.+)$", md)
        page = md.split("# Start here", 1)[1].split("# 1. What", 1)[0]
        for n, title in heads:
            self.assertIn("Section %s, *" % n, page, "section %s" % n)
        self.assertEqual(len(heads), 12)

    def test_text_file(self):
        t = open(os.path.join(DOCS, "MIDI-Studio-User-Guide.txt"), encoding="utf-8").read()
        self.assertIn("MIDI Studio User Guide", t)
        self.assertIn("Start here: using the program without the screen", t)
        self.assertIn("Ctrl+K", t)
        self.assertNotIn("](#", t)       # no leftover link markup

    def test_word_file_has_real_headings(self):
        p = os.path.join(DOCS, "MIDI-Studio-User-Guide.docx")
        self.assertTrue(zipfile.is_zipfile(p))
        z = zipfile.ZipFile(p)
        doc = z.read("word/document.xml").decode("utf-8")
        self.assertIn('w:val="Heading1"', doc)
        self.assertIn('w:val="Heading2"', doc)
        self.assertIn("Start here: using the program without the screen", doc)
        self.assertNotIn("<w:drawing", doc)      # no picture carries information alone
        self.assertNotIn("documentProtection", z.read("word/settings.xml").decode("utf-8") if "word/settings.xml" in z.namelist() else "")
        self.assertIn("en-US", z.read("word/styles.xml").decode("utf-8"))

    def test_checksums_match_the_files(self):
        lines = [l for l in _read("docs", "GUIDE-CHECKSUMS.txt").splitlines() if re.match(r"^[0-9a-f]{64}  ", l)]
        self.assertEqual(sorted(l.split("  ")[1] for l in lines), ["MIDI-Studio-User-Guide.docx", "MIDI-Studio-User-Guide.pdf", "MIDI-Studio-User-Guide.txt"])
        for l in lines:
            h, name = l.split("  ")
            data = open(os.path.join(DOCS, name), "rb").read()
            if name.endswith(".txt"):
                data = data.replace(b"\r\n", b"\n")
            self.assertEqual(hashlib.sha256(data).hexdigest(), h, name)


class HelpItems(unittest.TestCase):
    def test_help_menu_and_tips(self):
        g = _read("gui.py")
        self.assertIn('label="User Guide (text)"', g)
        self.assertIn('label="User Guide (Word)"', g)
        self.assertIn('"User Guide (text)":', g)
        self.assertIn('"User Guide (Word)":', g)
        self.assertIn("def _open_guide_file(self, ext):", g)

    def test_the_files_travel_with_the_packages(self):
        self.assertIn("MIDI-Studio-User-Guide.$ext", _read("packaging", "linux", "stage_app.sh"))
        self.assertIn("MIDI-Studio-User-Guide.docx", _read("packaging", "windows", "midi-studio.iss"))
        self.assertIn('"docx"', _read("packaging", "macos", "midi-studio.spec"))
        for wf in ("windows.yml", "macos.yml", "release.yml"):
            self.assertIn("MIDI-Studio-User-Guide.docx", _read(".github", "workflows", wf), wf)
