# The problem-report zip (v22ze-327).  The helpers live in sys_platform.py and need no window; one window check runs in a
# separate process and is skipped when there is no display.
import json, os, subprocess, sys, tempfile, unittest, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sys_platform as sp

HOMES = ["/home/zebedee"]
WORDS = ["zebedee", "quasar-pc"]


def log_line(**kw):
    return json.dumps(kw)


def put(path, data):
    with open(path, "wb" if isinstance(data, bytes) else "w") as fh:
        fh.write(data)


class Scrub(unittest.TestCase):
    def test_home_and_names_removed(self):
        t = "/home/zebedee/Music/x and C:\\Users\\Zebedee\\Desktop and /Users/other/a and quasar-pc and ZEBEDEE."
        out = sp.scrub_report_text(t, HOMES, WORDS)
        for bad in ("zebedee", "Zebedee", "other", "quasar", "ZEBEDEE", "Users"):
            self.assertNotIn(bad, out)
        self.assertIn("~", out)

    def test_short_names_are_left_alone(self):
        self.assertEqual(sp.scrub_report_text("ab ab", [], ["ab"]), "ab ab")

    def test_word_inside_longer_word_is_kept(self):
        self.assertEqual(sp.scrub_report_text("zebedeeish", [], ["zebedee"]), "zebedeeish")


class Plan(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.logs = []
        for i, nm in enumerate(["session-20261101-100000.jsonl", "odd name.jsonl"]):
            p = os.path.join(self.d, nm)
            lines = [log_line(t="10:00:0%d" % i, e="op", name="Fix Chords", file="My Secret Song.mid", home="/home/zebedee/x"),
                     log_line(t="10:00:09", e="error", tb="Traceback\n  File \"/home/zebedee/app/gui.py\", line 5\nOSError: 'My Secret Song.mid' on quasar-pc"),
                     "not json at all /home/zebedee/y Other Piece.kar"]
            put(p, "\n".join(lines) + "\n")
            self.logs.append(p)

    def plan(self, **kw):
        a = dict(note="It broke.", system_lines=["System: Linux quasar-pc"], log_paths=self.logs, homes=HOMES, words=WORDS)
        a.update(kw)
        return sp.build_report_plan(**a)

    def names(self, plan):
        return [n for n, _, _ in plan]

    def test_member_names_are_fixed(self):
        plan, notes = self.plan()
        self.assertEqual(self.names(plan), ["description.txt", "system.txt", "logs/session-20261101-100000.jsonl", "logs/log-02.jsonl"])

    def test_logs_hold_nothing_personal(self):
        plan, _ = self.plan()
        blob = b"".join(d for n, d, _ in plan if n != "description.txt").decode("utf-8")
        for bad in ("zebedee", "quasar", "My Secret Song", "Other Piece"):
            self.assertNotIn(bad, blob)
        self.assertIn("file-1.mid", blob)
        self.assertIn("Fix Chords", blob)            # what the program did is kept

    def test_same_file_gets_same_alias(self):
        plan, _ = self.plan()
        a = dict((n, d.decode()) for n, d, _ in plan)
        self.assertEqual(a["logs/session-20261101-100000.jsonl"].count("file-1.mid"), a["logs/log-02.jsonl"].count("file-1.mid"))

    def test_note_is_kept_exactly(self):
        plan, _ = self.plan(note="  my note about zebedee  ")
        self.assertEqual(plan[0][1].decode(), "my note about zebedee\n")

    def test_piece_only_when_asked_and_fixed_names(self):
        orig = os.path.join(self.d, "My Secret Song.mid")
        put(orig, b"MThd" + b"0" * 20)
        plan, _ = self.plan(include_piece=False, piece_now=b"MThdX", piece_path=orig)
        self.assertFalse([n for n in self.names(plan) if n.startswith("piece")])
        plan, _ = self.plan(include_piece=True, piece_now=b"MThdX", piece_path=orig)
        self.assertIn("piece-as-it-is-now.mid", self.names(plan))
        self.assertIn("piece-original.mid", self.names(plan))
        self.assertNotIn(b"Secret", b"".join(n.encode() for n in self.names(plan)))

    def test_big_piece_left_out_just_over(self):
        orig = os.path.join(self.d, "big.mid")
        for size, kept in ((sp.REPORT_MAX_PIECE_BYTES, True), (sp.REPORT_MAX_PIECE_BYTES + 1, False)):
            put(orig, b"a" * size)
            plan, notes = self.plan(include_piece=True, piece_path=orig)
            self.assertEqual("piece-original.mid" in self.names(plan), kept)
            self.assertEqual(bool(notes), not kept)

    def test_log_is_cut_to_newest_part(self):
        big = os.path.join(self.d, "session-20261102-100000.jsonl")
        with open(big, "w") as f:
            for i in range(60000):
                f.write(log_line(t="x", e="op", n=i, pad="p" * 20) + "\n")
        plan, _ = self.plan(log_paths=[big])
        data = dict((n, d) for n, d, _ in plan)["logs/session-20261102-100000.jsonl"]
        self.assertLessEqual(len(data), sp.REPORT_MAX_LOG_BYTES)
        last = json.loads(data.decode().strip().split("\n")[-1])
        self.assertEqual(last["n"], 59999)
        for ln in data.decode().strip().split("\n"):
            json.loads(ln)                           # no half line at the cut

    def test_only_newest_twenty_logs(self):
        paths = []
        for i in range(25):
            p = os.path.join(self.d, "session-20261103-1000%02d.jsonl" % i)
            put(p, log_line(t="x", e="op") + "\n"); paths.append(p)
        plan, _ = self.plan(log_paths=paths)
        logs = [n for n in self.names(plan) if n.startswith("logs/")]
        self.assertEqual(len(logs), sp.REPORT_MAX_LOGS)
        self.assertIn("logs/session-20261103-100024.jsonl", logs)
        self.assertNotIn("logs/session-20261103-100000.jsonl", logs)

    def test_missing_log_is_skipped(self):
        plan, _ = self.plan(log_paths=self.logs + [os.path.join(self.d, "gone.jsonl")])
        self.assertEqual(len([n for n in self.names(plan) if n.startswith("logs/")]), 2)


class Note(unittest.TestCase):
    def test_note_limit_just_under_and_over(self):
        self.assertIsNone(sp.check_report_note("a" * sp.REPORT_MAX_NOTE_CHARS))
        self.assertIsNone(sp.check_report_note(""))
        self.assertIsInstance(sp.check_report_note("a" * (sp.REPORT_MAX_NOTE_CHARS + 1)), str)


class Writing(unittest.TestCase):
    def test_zip_equals_plan_and_name_never_overwrites(self):
        d = tempfile.mkdtemp()
        plan = [("description.txt", b"hello\n", "n"), ("logs/a.jsonl", b"{}\n", "l")]
        p1 = sp.next_report_path(d, "20261129-120000")
        self.assertTrue(p1.endswith("midistudio-report-20261129-120000.zip"))
        sp.write_report_zip(p1, plan)
        p2 = sp.next_report_path(d, "20261129-120000")
        self.assertTrue(p2.endswith("midistudio-report-20261129-120000-2.zip"))
        sp.write_report_zip(p2, plan)
        with zipfile.ZipFile(p1) as z:
            self.assertEqual(z.namelist(), [n for n, _, _ in plan])
            self.assertEqual(z.read("description.txt"), b"hello\n")
        self.assertEqual(sorted(os.listdir(d)), ["midistudio-report-20261129-120000-2.zip", "midistudio-report-20261129-120000.zip"])

    def test_bad_folder_is_refused_with_a_sentence(self):
        with self.assertRaises(OSError):
            sp.write_report_zip("/nonexistent-folder-xyz/r.zip", [("a", b"b", "c")])


WINDOW = """
import sys, os, glob, json, tempfile, types, zipfile
sys.path.insert(0, ROOT)
home = tempfile.mkdtemp(); os.makedirs(os.path.join(home, "Desktop"))
os.environ["HOME"] = home; os.environ["USERPROFILE"] = home
import gui
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
def fail(m): print(m); sys.exit(1)
os.makedirs(gui._tlog_dir(), exist_ok=True)
with open(os.path.join(gui._tlog_dir(), "session-20261101-100000.jsonl"), "w") as fh:
    fh.write(json.dumps({"t": "1", "e": "op", "file": "Private Tune.mid", "p": home + "/x"}) + "\\n")
rh = gui.Track(name="P", channel=0, program=0)
rh.notes.append(gui.MidiNote(0, 60, 80, 480, 0))
song = gui.Song(); song.tracks = [rh]
src = os.path.join(home, "Private Tune.mid"); song.to_mid(src); song.filename = src; song.modified = True
class A: pass
app = A(); app.root = root; app.song = song
app._show_log_folder = lambda: None
before = set(glob.glob(os.path.join(tempfile.gettempdir(), "midistudio_rep_*")))
gui.MidisoftStudio._problem_report(app)
st = app._report_state
st["include"].set(1); st["refresh"]()
names = [n for n, _, _ in st["plan"]]
for n in ("description.txt", "system.txt", "piece-as-it-is-now.mid", "piece-original.mid"):
    if n not in names: fail("missing in plan: " + n)
if len(st["list"].get(0, "end")) != len(names): fail("the window list differs from the plan")
st["note"].insert("1.0", "something broke")
st["make"]()
zips = glob.glob(os.path.join(home, "Desktop", "midistudio-report-*.zip"))
if len(zips) != 1: fail("zip not made: %r %r" % (zips, st["msg"].get()))
with zipfile.ZipFile(zips[0]) as z:
    if z.namelist() != names: fail("zip differs from the plan: %r vs %r" % (z.namelist(), names))
    blob = b"".join(z.read(n) for n in z.namelist() if n.endswith((".txt", ".jsonl")))
if b"Private Tune" in blob or home.encode() in blob: fail("personal text in the zip")
if set(glob.glob(os.path.join(tempfile.gettempdir(), "midistudio_rep_*"))) != before: fail("temporary copy left behind")
if song.filename != src or song.modified is not True: fail("the open piece was renamed or marked saved by the report")
print("OK")
"""


class Window(unittest.TestCase):
    def test_dialog_lists_what_goes_in_and_cleans_up(self):
        r = subprocess.run([sys.executable, "-I", "-c", "ROOT = %r\n%s" % (ROOT, WINDOW)], capture_output=True, text=True, timeout=120)
        if r.returncode == 77:
            self.skipTest("no display")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("OK", r.stdout)


if __name__ == "__main__":
    unittest.main()
