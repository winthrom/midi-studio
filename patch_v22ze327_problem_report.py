"""v22ze-327: Help > Send a Problem Report reviewed and tightened.
  - The window lists exactly which files go into the zip (name, size, what it is) and lets you open each one to read it.
  - Home folder, user name and computer name are replaced in the logs and system file; file names of pieces are replaced
    by file-1.mid, file-2.mid ... so the logs do not name your music.
  - The temporary copy of the piece is always deleted; the original piece goes in under a fixed name (piece-original.mid).
  - Limits: note 20,000 characters, each log 2 MiB (newest part kept), 20 logs, a piece over 10 MiB is left out.
  - The zip is written through a temporary file (a failure leaves nothing half-written); the time-stamped Desktop name is
    kept and never overwrites an earlier report (-2, -3 ...).
Run from the repo root (after 326):  python3 patch_v22ze327_problem_report.py
"""
import sys, os

TEST = r'''# The problem-report zip (v22ze-327).  The helpers live in sys_platform.py and need no window; one window check runs in a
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
'''

HELPERS = r'''

# ---- v22ze-327: the problem-report zip --------------------------------------------------------------------------------
REPORT_MAX_NOTE_CHARS = 20000                 # the person's note
REPORT_MAX_LOGS = 20                          # the program keeps 20 anyway
REPORT_MAX_LOG_BYTES = 2 * 1024 * 1024        # per log: the newest part is kept
REPORT_MAX_PIECE_BYTES = 10 * 1024 * 1024     # a bigger piece is left out, with a sentence saying so
_REPORT_EXTS = (".mid", ".midi", ".kar", ".rmi", ".mxl", ".musicxml", ".xml", ".ly", ".pdf", ".brf")


def check_report_note(text):
    """None when the note may go in the report; otherwise one plain sentence."""
    if len(text or "") > REPORT_MAX_NOTE_CHARS:
        return "Your note is longer than %d characters. Please shorten it." % REPORT_MAX_NOTE_CHARS
    return None


def _personal_names():
    homes, words = [], set()
    home = os.path.expanduser("~")
    if home and home != "~":
        homes.append(home)
        words.add(os.path.basename(home.rstrip("/\\")))
    try:
        import getpass
        words.add(getpass.getuser())
    except Exception:
        pass
    try:
        import socket
        words.add(socket.gethostname().split(".")[0])
    except Exception:
        pass
    return homes, sorted(w for w in words if w)


def scrub_report_text(text, homes=None, words=None):
    """Replace the home folder, any /home/<name>, /Users/<name> or C:\\Users\\<name>, the user name and the computer name."""
    import re
    if homes is None or words is None:
        h, w = _personal_names()
        homes = h if homes is None else homes
        words = w if words is None else words
    t = str(text)
    for h in sorted(homes, key=len, reverse=True):
        for form in {h, h.replace("\\", "/"), h.replace("/", "\\")}:
            if form:
                t = t.replace(form, "~")
    t = re.sub(r"(?i)/(?:home|Users)/[^/\s\"']+", "~", t)
    t = re.sub(r"(?i)[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s\"']+", "~", t)
    for w in words:
        if len(w) >= 3:
            t = re.sub(r"(?i)(?<![A-Za-z0-9])" + re.escape(w) + r"(?![A-Za-z0-9])", "<name>", t)
    return t


def _file_like(s):
    return isinstance(s, str) and "\n" not in s and 0 < len(s) <= 300 and s.lower().endswith(_REPORT_EXTS)


def _collect_names(obj, found):
    if isinstance(obj, str):
        if _file_like(obj):
            found.setdefault(os.path.basename(obj.replace("\\", "/")), None)
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect_names(v, found)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _collect_names(v, found)


def _clean_value(obj, aliases, homes, words):
    import re
    if isinstance(obj, str):
        if _file_like(obj):
            return aliases[os.path.basename(obj.replace("\\", "/"))]
        s = obj
        for k in sorted(aliases, key=len, reverse=True):
            s = s.replace(k, aliases[k])

        def other(m):
            nm = m.group(0)
            if re.match(r"(?i)^file-\d+\.", nm) or nm.lower().endswith(".py"):
                return nm
            if nm not in aliases:
                aliases[nm] = "file-%d%s" % (len(aliases) + 1, os.path.splitext(nm)[1].lower())
            return aliases[nm]
        s = re.sub(r"(?i)[^\s\"'/\\:<>|*?]+\.(?:mid|midi|kar|rmi|mxl|musicxml|xml|ly|pdf|brf)\b", other, s)
        return scrub_report_text(s, homes, words)
    if isinstance(obj, dict):
        return {_clean_value(k, aliases, homes, words): _clean_value(v, aliases, homes, words) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean_value(v, aliases, homes, words) for v in obj]
    return obj


def _read_tail(path, limit):
    with open(path, "rb") as fh:
        fh.seek(0, os.SEEK_END)
        size = fh.tell()
        fh.seek(max(0, size - limit))
        data = fh.read()
    if size > limit and b"\n" in data:
        data = data.split(b"\n", 1)[1]            # drop the half line at the cut
    return data.decode("utf-8", "replace")


def build_report_plan(note, system_lines, log_paths, piece_now=None, piece_path=None, include_piece=False, homes=None, words=None):
    """What goes into the report zip, as ([(member name, bytes, what it is)], [sentences about anything left out]).
    The window shows this list and write_report_zip() writes exactly it."""
    import json
    if homes is None or words is None:
        h, w = _personal_names()
        homes = h if homes is None else homes
        words = w if words is None else words
    plan, notes = [], []
    plan.append(("description.txt", (str(note).strip() + "\n").encode("utf-8"), "Your note, exactly as you typed it."))
    sysn = scrub_report_text("\n".join(system_lines) + "\n", homes, words)
    plan.append(("system.txt", sysn.encode("utf-8"), "Program version, system, Python and Tk versions, screen size, "
                 "and how big the open piece is (counts only, no music)."))
    parsed = []                                   # [(member, [object or raw string])]
    found = {}
    for i, p in enumerate(list(log_paths)[-REPORT_MAX_LOGS:]):
        try:
            text = _read_tail(p, REPORT_MAX_LOG_BYTES)
        except OSError:
            continue
        base = os.path.basename(p)
        import re
        member = "logs/" + base if re.match(r"^session-\d{8}-\d{6}\.jsonl$", base) else "logs/log-%02d.jsonl" % (i + 1)
        items = []
        for ln in text.split("\n"):
            if not ln.strip():
                continue
            try:
                ob = json.loads(ln)
            except ValueError:
                ob = ln
            _collect_names(ob, found)
            items.append(ob)
        parsed.append((member, items))
    aliases = {}
    for nm in found:
        aliases[nm] = "file-%d%s" % (len(aliases) + 1, os.path.splitext(nm)[1].lower())
    for member, items in parsed:
        lines = []
        for ob in items:
            c = _clean_value(ob, aliases, homes, words)
            lines.append(c if isinstance(c, str) else json.dumps(c, default=str))
        data = ("\n".join(lines) + "\n").encode("utf-8")
        while len(data) > REPORT_MAX_LOG_BYTES and len(lines) > 1:   # cleaning can make a line longer: keep the newest part
            lines = lines[len(lines) // 10 + 1:]
            data = ("\n".join(lines) + "\n").encode("utf-8")
        plan.append((member, data, "What the program did in one session (menu items, counts, errors). "
                     "Your home folder, user name and file names are replaced."))
    if include_piece:
        if piece_now:
            if len(piece_now) > REPORT_MAX_PIECE_BYTES:
                notes.append("The piece as it is now is over %d MB, so it is left out." % (REPORT_MAX_PIECE_BYTES // 1048576))
            else:
                plan.append(("piece-as-it-is-now.mid", bytes(piece_now), "The open piece as it is now, written as a MIDI file. "
                             "This is your music, and its own track names and text are not changed."))
        if piece_path and os.path.isfile(piece_path):
            try:
                big = os.path.getsize(piece_path) > REPORT_MAX_PIECE_BYTES
            except OSError:
                big = True
            if big:
                notes.append("The original file is over %d MB (or could not be read), so it is left out." % (REPORT_MAX_PIECE_BYTES // 1048576))
            else:
                try:
                    with open(piece_path, "rb") as fh:
                        plan.append(("piece-original.mid", fh.read(), "The file you opened, unchanged. This is your music, "
                                     "and its own track names and text are not changed. Its name is not kept."))
                except OSError:
                    notes.append("The original file could not be read, so it is left out.")
    return plan, notes


def next_report_path(folder, stamp):
    """folder/midistudio-report-<stamp>.zip, or -2, -3 ... when that name is already taken (a report is never overwritten)."""
    base = os.path.join(folder, "midistudio-report-" + stamp)
    for n in range(1, 100):
        p = base + (".zip" if n == 1 else "-%d.zip" % n)
        if not os.path.lexists(p):
            return p
    raise OSError("There are already too many reports with that time in the name.")


def write_report_zip(path, plan):
    """Write exactly `plan` as a zip at `path`, through a temporary file (a failure leaves nothing half-written)."""
    import zipfile
    err = check_save_path(path)
    if err:
        raise OSError(err)

    def _w(tmp):
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for name, data, _what in plan:
                z.writestr(name, data)
    atomic_write(path, _w)
'''

NEW_DIALOG = r'''    def _problem_report(self):   # v22ze-210, v22ze-327
        """Help > Send a Problem Report: makes one zip the tester emails.  Nothing is sent by the program.
        The window lists exactly what goes into the zip; each file can be opened and read first."""
        old = getattr(self, "_report_dlg", None)
        if old is not None and old.winfo_exists():
            old.lift(); return
        BG, FG = "#0d1117", "#f0f6fc"
        dlg = tk.Toplevel(self.root)
        dlg.title("Send a Problem Report")
        dlg.configure(bg=BG)
        self._report_dlg = dlg
        row = tk.Frame(dlg, bg=BG)          # packed first, at the bottom, so a small screen can never hide the buttons
        row.pack(side="bottom", pady=(6, 10))
        tk.Button(row, text="Create the report", command=lambda: state["make"](), bg="#238636", fg="white",
                  relief=tk.FLAT, padx=12, pady=4).pack(side="left", padx=4)
        tk.Button(row, text="Show the log folder", command=self._show_log_folder, bg="#21262d", fg=FG,
                  relief=tk.FLAT, padx=12, pady=4).pack(side="left", padx=4)
        tk.Button(row, text="Close", command=dlg.destroy, bg="#21262d", fg=FG,
                  relief=tk.FLAT, padx=12, pady=4).pack(side="left", padx=4)
        tk.Label(dlg, text="This makes ONE zip file on your computer. Nothing is sent by the program: "
                           "you email the zip yourself, to the person who gave you MIDI Studio. "
                           "The list below is exactly what goes into it. Select a line and press View to read it.",
                 bg=BG, fg="#8b949e", justify="left", anchor="w", wraplength=520).pack(fill="x", padx=12, pady=(10, 6))
        tk.Label(dlg, text="What went wrong, and what did you expect?", bg=BG, fg=FG,
                 anchor="w").pack(fill="x", padx=12)
        txt = tk.Text(dlg, height=5, width=60, bg="#161b22", fg=FG, insertbackground=FG, relief=tk.FLAT, wrap="word")
        txt.pack(fill="both", expand=True, padx=12, pady=(2, 6))
        inc = tk.IntVar(value=0)
        state = {"plan": [], "notes": [], "note": txt, "include": inc}
        self._report_state = state
        lst = tk.Listbox(dlg, height=6, width=70, bg="#161b22", fg=FG, relief=tk.FLAT, exportselection=False)
        info = tk.StringVar(value="")

        def _piece_now():
            import tempfile
            with tempfile.TemporaryDirectory(prefix="midistudio_rep_") as d:   # always removed, even after an error
                p = os.path.join(d, "piece.mid")
                sg = self.song
                keep = (getattr(sg, "filename", None), getattr(sg, "modified", None))
                try:
                    sg.to_mid(p)                      # to_mid renames the piece and marks it saved: undo that
                finally:
                    sg.filename = keep[0]
                    if keep[1] is not None:
                        sg.modified = keep[1]
                with open(p, "rb") as fh:
                    return fh.read()

        def _plan():
            import glob, platform
            now, probs = None, []
            if inc.get():
                try:
                    now = _piece_now()
                except Exception:
                    probs.append("The piece as it is now could not be written, so it is left out.")
            sysinfo = [
                "MIDI Studio " + str(APP_RELEASE) + " (build " + str(APP_VERSION) + ")",
                "System: " + platform.platform(),
                "Python: " + platform.python_version(),
                "Tk: " + str(self.root.tk.call("info", "patchlevel")),
                "Screen: " + str(self.root.winfo_screenwidth()) + "x" + str(self.root.winfo_screenheight()),
                "Piece now: " + str(_tlog_state(self)),
            ]
            plan, notes = build_report_plan(
                txt.get("1.0", "end"), sysinfo, sorted(glob.glob(os.path.join(_tlog_dir(), "session-*.jsonl"))),
                piece_now=now, piece_path=getattr(self.song, "filename", None), include_piece=bool(inc.get()))
            return plan, probs + notes

        def _refresh(*_a):
            try:
                plan, notes = _plan()
            except Exception as exc:
                plan, notes = [], ["Could not list the files: " + str(exc)]
            state["plan"], state["notes"] = plan, notes
            lst.delete(0, "end")
            for name, data, what in plan:
                lst.insert("end", "%s   (%s)" % (name, ("%.1f KB" % (len(data) / 1024.0)) if len(data) >= 1024 else "%d bytes" % len(data)))
            info.set(chr(10).join(notes))
            if lst.size():
                lst.selection_set(0)

        def _view():
            sel = lst.curselection()
            if not sel or sel[0] >= len(state["plan"]):
                return
            name, data, what = state["plan"][sel[0]]
            if name == "description.txt":
                name, data, what = _plan()[0][0]
            w = tk.Toplevel(dlg)
            w.title(name)
            w.configure(bg=BG)
            tk.Label(w, text=what, bg=BG, fg="#8b949e", justify="left", anchor="w", wraplength=560).pack(fill="x", padx=10, pady=(8, 4))
            if name.endswith(".mid"):
                body = "(A MIDI file is not text. It holds %d bytes of your music; it cannot be shown here.)" % len(data)
            else:
                body = data.decode("utf-8", "replace")
                if len(body) > 200000:
                    body = body[:200000] + chr(10) + "... (the rest is in the file)"
            t = tk.Text(w, width=90, height=24, bg="#161b22", fg=FG, relief=tk.FLAT, wrap="none")
            t.insert("1.0", body)
            t.configure(state="disabled")
            t.pack(fill="both", expand=True, padx=10, pady=4)
            tk.Button(w, text="Close", command=w.destroy, bg="#21262d", fg=FG, relief=tk.FLAT, padx=12, pady=4).pack(pady=(0, 8))

        tk.Checkbutton(dlg, text="Also include the piece that is open (optional)", variable=inc, bg=BG, fg=FG,
                       selectcolor="#161b22", activebackground=BG, activeforeground=FG, anchor="w",
                       command=_refresh).pack(fill="x", padx=12)
        lst.pack(fill="x", padx=12, pady=(4, 2))
        tk.Button(dlg, text="View the selected file", command=_view, bg="#21262d", fg=FG,
                  relief=tk.FLAT, padx=10, pady=2).pack(anchor="w", padx=12)
        tk.Label(dlg, textvariable=info, bg=BG, fg="#d29922", justify="left", anchor="w", wraplength=520).pack(fill="x", padx=12)
        msg = tk.StringVar(value="")
        state["msg"], state["list"], state["refresh"] = msg, lst, _refresh
        tk.Label(dlg, textvariable=msg, bg=BG, fg="#3fb950", justify="left", anchor="w", wraplength=520).pack(fill="x", padx=12, pady=(4, 0))

        def _make():
            err = check_report_note(txt.get("1.0", "end").strip())
            if err:
                msg.set(err); return
            home = os.path.expanduser("~")
            outdir = os.path.join(home, "Desktop") if os.path.isdir(os.path.join(home, "Desktop")) else home
            try:
                _refresh()
                path = next_report_path(outdir, time.strftime("%Y%m%d-%H%M%S"))
                write_report_zip(path, state["plan"])
                _tlog("report_created", zip=os.path.basename(path), with_piece=bool(inc.get()))
                msg.set("Saved: " + path + chr(10) + "It holds exactly the " + str(len(state["plan"])) +
                        " files listed above. Email it to the person who gave you MIDI Studio.")
            except Exception as exc:
                msg.set("Could not make the report: " + str(exc))
        state["make"] = _make
        _refresh()

'''


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


def refuse(msg):
    print("REFUSED: " + msg + "  Nothing changed."); sys.exit(1)


def edit(path, pairs):
    crlf, t = rd(path)
    t0 = t
    for old, new, marker in pairs:
        if marker in t:
            continue
        if t.count(old) != 1:
            refuse("anchor not found exactly once in %s: %r" % (path, old[:70]))
        t = t.replace(old, new)
    if t != t0:
        wr(path, t, crlf)
        return True
    return False


def replace_dialog():
    crlf, t = rd("gui.py")
    if "def _problem_report(self):   # v22ze-210, v22ze-327" in t:
        return False
    a = t.find("    def _problem_report(self):   # v22ze-210")
    b = t.find("    def _where_dialog(self):", a)
    if a < 0 or b < 0:
        refuse("the problem-report dialog was not found")
    t = t[:a] + NEW_DIALOG + t[b:]
    wr("gui.py", t, crlf)
    return True


def main():
    for f in ("gui.py", "sys_platform.py", "docs/USER_GUIDE.md", "docs/MAINTAINING.md"):
        if not os.path.exists(f):
            refuse("run this from the repo root (missing %s)" % f)
    ch = edit("sys_platform.py", [
        ('APP_VERSION = "22ze-326"', 'APP_VERSION = "22ze-327"', 'APP_VERSION = "22ze-327"'),
        ("\n\ndef fetch_latest_release(url=None, timeout=6):", HELPERS + "\n\ndef fetch_latest_release(url=None, timeout=6):",
         "def build_report_plan("),
    ])
    ch |= edit("gui.py", [
        ("    atomic_write,\n    check_midi_path,\n", "    atomic_write,\n    build_report_plan,\n    check_midi_path,\n    check_report_note,\n",
         "    build_report_plan,\n    check_midi_path,"),
        ("    fetch_latest_release,\n    remove_old_temp_files,\n",
         "    fetch_latest_release,\n    next_report_path,\n    remove_old_temp_files,\n",
         "    next_report_path,\n"),
        ("    safe_release_url,\n", "    safe_release_url,\n    write_report_zip,\n", "    write_report_zip,\n"),
    ])
    ch |= replace_dialog()
    ch |= edit("docs/USER_GUIDE.md", [
        ("1. Type what went wrong and what you expected.\n2. Tick **Also include the piece that is open** only if you are happy to share the music. Otherwise leave it unticked.\n3. Click **Create the report**. The zip appears on your Desktop (or in your home folder). The window shows where.\n",
         "1. Type what went wrong and what you expected.\n2. Tick **Also include the piece that is open** only if you are happy to share the music. Otherwise leave it unticked.\n3. Look at the list in the window. It is **exactly** the files that go into the zip, with their sizes. Select a line and press **View the selected file** to read it first.\n4. Click **Create the report**. The zip appears on your Desktop (or in your home folder) with the date and time in its name; an earlier report is never overwritten. The window shows where.\n",
         "Look at the list in the window. It is **exactly**"),
        ("4. Email that zip to the person who gave you MIDI Studio, or to **winthrom@hotmail.com**.\n",
         "5. Email that zip to the person who gave you MIDI Studio, or to **winthrom@hotmail.com**.\n",
         "5. Email that zip to the person who gave you MIDI Studio"),
        ("The zip holds your note, the recent logs, and basic details of your computer (the program version, the system, the screen size). A report like this is the most useful thing you can send: it shows exactly what happened, in order.\n",
         "The zip holds your note, the recent logs, and basic details of your computer (the program version, the system, the screen size). In the logs and the details, your home folder, your user name and your computer's name are replaced by `~` and `<name>`, and the names of your music files are replaced by `file-1.mid`, `file-2.mid` and so on. The program replaces the names it recognises, so read the logs in the window if you want to be sure. If you tick the box, the piece goes in twice: as it is now, and as you opened it (under the fixed name `piece-original.mid`). A MIDI file is your music, and the names inside it, such as track names, are not changed. The temporary copy the program makes is always deleted. Limits: a note up to 20,000 characters; each log is cut to its newest 2 MB; a piece over 10 MB is left out, and the window says so. A report like this is the most useful thing you can send: it shows exactly what happened, in order.\n",
         "In the logs and the details, your home folder"),
    ])
    ch |= edit("docs/MAINTAINING.md", [
        ("   - Still to review: what the problem-report zip contains (personal paths in the logs, the temporary copy of the piece).\n",
         "   - Problem-report zip done (v22ze-327): the window lists exactly what goes in (the zip is written from that same list,\n"
         "     `sys_platform.build_report_plan` / `write_report_zip`, and a test checks they match); home folder, user name and\n"
         "     computer name are replaced; piece file names become file-1.mid ...; the temporary copy is always deleted; the original\n"
         "     goes in as piece-original.mid; limits: note 20,000 characters, logs 2 MiB each (newest part), 20 logs, pieces 10 MiB.\n"
         "     Names are replaced only where recognised (known extensions, the user's own names); MIDI contents are not altered.\n"
         "   - Still to do: one table of every input limit (text boxes, counts) with just-under and just-over tests; an optional\n"
         "     deeper fuzz round (Score drawing, Separate Hands and Quantize on strange-but-valid files).\n",
         "Problem-report zip done (v22ze-327)"),
        ("(about 3 or 4 patches): how `midi_io.py` starts TiMidity, file-path handling, the problem-report zip, broken MIDI files.\n",
         "(about 3 or 4 patches): how `midi_io.py` starts TiMidity, file-path handling, the problem-report zip, broken MIDI files.\n"
         "Decided 2026-11-29: 0.4.2 ALSO includes the clef, octave-mark and arrow-key work (patches 324 to 326) and all four lyric\n"
         "stages: (1) read, show and keep lyric events and .kar files, (2) a karaoke window with syllable highlight, (3) lyrics in\n"
         "print, LilyPond and MusicXML, (4) typing and editing lyrics. Transpose for singers comes after (not yet scheduled).\n",
         "Decided 2026-11-29: 0.4.2 ALSO includes"),
    ])
    p = os.path.join("tests", "test_problem_report.py")
    if not os.path.exists(p) or open(p, encoding="utf-8").read() != TEST:
        open(p, "w", encoding="utf-8", newline="\n").write(TEST); ch = True
    import py_compile
    for f in ("gui.py", "sys_platform.py"):
        py_compile.compile(f, doraise=True)
    print("Done." if ch else "Already applied. Nothing changed.")


main()
