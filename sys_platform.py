#!/usr/bin/env python3
"""Platform detection and initialization utilities."""

import json as _settings_json
import os
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime

# Application identity (update APP_VERSION each release)
APP_VERSION = "22ze-341a"
APP_RELEASE = "0.4.3-dev"
APP_FULL_NAME = "Midi-Studio — a Synthesizer in the Spirit of MidiSoft Studio4"
APP_TIMESTAMP = "2026-12-03"  # build date (was: launch time)
APP_TITLE = f"{APP_FULL_NAME}  —  v{APP_RELEASE} (build {APP_VERSION})  {APP_TIMESTAMP}"

# v22ze-218: APP_RELEASE (above) is the number users see and tags are named after; "-dev" while the
# next release is being built; release_tag.sh insists it matches the tag.
APP_RELEASES_API = "https://api.github.com/repos/winthrom/midi-studio/releases/latest"


def release_tuple(v):
    """'v0.3.3', '0.4.0-dev', '0.10.1' -> (0, 3, 3) ... ; None when it is not a version number."""
    import re as _re

    m = _re.match(r"\s*v?(\d+)\.(\d+)\.(\d+)", str(v))
    return tuple(int(x) for x in m.groups()) if m else None


def update_is_newer(latest, current):
    """True when `latest` is a higher release number than `current` (a -dev build of the same
    number is not older than that release)."""
    a, b = release_tuple(latest), release_tuple(current)
    if not a or not b:
        return False
    return a > b


_RELEASE_PREFIX = "https://github.com/winthrom/midi-studio/"
_RELEASE_FALLBACK = "https://github.com/winthrom/midi-studio/releases/latest"


def safe_release_url(u):
    """v22ze-312: the address to open for an update, or the project's own releases page.  An address is accepted only if
    it is text, begins with the project's own GitHub address, and has no spaces or control characters."""
    if isinstance(u, str) and u.startswith(_RELEASE_PREFIX) and len(u) < 300 \
            and all(32 < ord(c) < 127 for c in u):
        return u
    return _RELEASE_FALLBACK


MAX_MIDI_BYTES = 50 * 1024 * 1024     # v22ze-321: the largest MIDI file ever opened (real ones are usually under 1 MB)
MIN_MIDI_LIMIT = 1024 * 1024           # a low memory reading never makes the limit smaller than this
MIDI_MEMORY_FACTOR = 60                # memory needed per byte of file (measured about 20 for the piece itself)
MAX_PATH_CHARS = 4096
MAX_NAME_CHARS = 255


def available_memory_bytes():
    """Free memory for a new piece, in bytes, or None when it cannot be read (then the fixed cap is used)."""
    try:
        if sys.platform.startswith("linux"):
            with open("/proc/meminfo") as f:
                for line in f:
                    if line.startswith("MemAvailable:"):
                        return int(line.split()[1]) * 1024
            return None
        if sys.platform.startswith("win"):
            import ctypes

            class _MemStatus(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            ms = _MemStatus()
            ms.dwLength = ctypes.sizeof(ms)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
                return int(ms.ullAvailPhys)
            return None
        if sys.platform == "darwin":
            return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") // 4    # a cautious stand-in for "free"
    except Exception:
        pass
    return None


def midi_size_limit(avail="auto"):
    """The largest MIDI file to open: the smaller of the fixed cap and free memory / 60, never below 1 MB."""
    if avail == "auto":
        avail = available_memory_bytes()
    limit = MAX_MIDI_BYTES
    if isinstance(avail, int) and not isinstance(avail, bool) and avail > 0:
        limit = min(limit, max(MIN_MIDI_LIMIT, avail // MIDI_MEMORY_FACTOR))
    return limit


def check_midi_path(path, limit=None):
    """None when the file may be opened; otherwise one plain sentence saying why not.  Nothing is read."""
    import stat as _stat
    if not isinstance(path, str) or not path:
        return "No file was chosen."
    if len(path) > MAX_PATH_CHARS or len(os.path.basename(path)) > MAX_NAME_CHARS:
        return "The file name or folder path is too long."
    if any(ord(c) < 32 or ord(c) == 127 for c in path):
        return "The file name contains characters that are not allowed (such as a line break)."
    try:
        st = os.stat(path)
    except OSError:
        return "That file could not be found or cannot be read."
    if not _stat.S_ISREG(st.st_mode):
        return "That is not an ordinary file (it may be a folder or a device)."
    if not os.access(path, os.R_OK):
        return "That file could not be found or cannot be read."
    if st.st_size == 0:
        return "That file is empty."
    if limit is None:
        limit = midi_size_limit()
    if st.st_size > limit:
        return ("That file is %.1f MB. The largest this computer can open safely right now is %.1f MB. "
                "A real MIDI file is usually under 1 MB, so this may not be a MIDI file."
                % (st.st_size / 1048576.0, limit / 1048576.0))
    return None


def check_save_path(path):
    """None when `path` may be written to; otherwise one plain sentence.  Nothing is written."""
    import stat as _stat
    if not isinstance(path, str) or not path:
        return "No file name was chosen."
    if len(path) > MAX_PATH_CHARS or len(os.path.basename(path)) > MAX_NAME_CHARS:
        return "The file name or folder path is too long."
    if any(ord(c) < 32 or ord(c) == 127 for c in path):
        return "The file name contains characters that are not allowed (such as a line break)."
    full = os.path.abspath(path)
    folder = os.path.dirname(full)
    if not os.path.isdir(folder):
        return "That folder does not exist."
    if not os.access(folder, os.W_OK | os.X_OK):
        return "You do not have permission to save in that folder."
    if os.path.lexists(full):
        try:
            st = os.stat(full)
        except OSError:
            return "That name is a link to something that does not exist."
        if not _stat.S_ISREG(st.st_mode):
            return "That name belongs to a folder or device, not an ordinary file."
        if not os.access(full, os.W_OK):
            return "That file is read-only."
    return None


def atomic_write(path, writer):
    """Call writer(temporary_path), then put the result at `path` in one step.  A failure, a full disk or a crash leaves any
    existing file exactly as it was, and the temporary file is removed.  Raises whatever the writer raised."""
    import tempfile
    target = os.path.realpath(path)            # a link to a file stays a link; the file it points to is replaced
    fd, tmp = tempfile.mkstemp(prefix=".midistudio-", suffix=".part", dir=os.path.dirname(target))
    os.close(fd)
    try:
        writer(tmp)
        if os.path.getsize(tmp) == 0:
            raise OSError("Nothing was written, so the existing file was left as it is.")
        if not sys.platform.startswith("win"):
            try:
                if os.path.exists(target):
                    shutil.copymode(target, tmp)
                else:
                    os.chmod(tmp, 0o644)
            except OSError:
                pass
        os.replace(tmp, target)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def remove_old_temp_files(prefix, suffix, max_age_seconds=86400, directory=None):
    """Delete this program's own old temporary files: ordinary files (not links) that we own, whose names start with
    `prefix` and end with `suffix` and that are older than max_age_seconds.  Returns how many were removed."""
    import stat as _stat
    import tempfile
    folder = directory or tempfile.gettempdir()
    try:
        names = os.listdir(folder)
    except OSError:
        return 0
    now, removed = time.time(), 0
    for nm in names:
        if not (nm.startswith(prefix) and nm.endswith(suffix)):
            continue
        p = os.path.join(folder, nm)
        try:
            st = os.lstat(p)
            if not _stat.S_ISREG(st.st_mode):
                continue
            if hasattr(os, "getuid") and st.st_uid != os.getuid():
                continue
            if now - st.st_mtime < max_age_seconds:
                continue
            os.remove(p)
            removed += 1
        except OSError:
            continue
    return removed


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


def fetch_latest_release(url=None, timeout=6):
    """Ask GitHub for the newest published (non-pre-release) release.  Returns
    {"tag": "v0.3.3", "version": "0.3.3", "url": page, "name": title}.  Raises on any problem."""
    import json as _json
    import ssl as _ssl
    import urllib.request as _rq

    req = _rq.Request(
        url or APP_RELEASES_API,
        headers={"User-Agent": "MIDI-Studio-update-check", "Accept": "application/vnd.github+json"},
    )
    ctx = None
    try:
        ctx = _ssl.create_default_context()
        if not ctx.get_ca_certs():
            raise ValueError("no CA certificates")
    except Exception:
        try:
            import certifi as _certifi

            ctx = _ssl.create_default_context(cafile=_certifi.where())
        except Exception:
            ctx = None
    with (
        _rq.urlopen(req, timeout=timeout, context=ctx)
        if ctx is not None
        else _rq.urlopen(req, timeout=timeout)
    ) as r:
        d = _json.loads(r.read().decode("utf-8"))
    tag = str(d.get("tag_name", ""))
    if not release_tuple(tag):
        raise ValueError("unexpected release tag: " + tag)
    return {
        "tag": tag,
        "version": ".".join(str(x) for x in release_tuple(tag)),
        "url": safe_release_url(d.get("html_url")),
        "name": d.get("name") or tag,
    }


# Sterling Lions Club links
LIONS_DONATE_URL = "https://e-clubhouse.org/sites/sterlingva/page-10.php"
LIONS_WEBSITE_URL = "https://e-clubhouse.org/sites/sterlingva"

# Settings persistence
_SETTINGS_PATH = os.path.expanduser("~/.midistudio_settings.json")


def load_settings():
    """Load user settings from disk."""
    try:
        with open(_SETTINGS_PATH, "r") as f:
            return _settings_json.load(f)
    except Exception:
        return {}


def save_settings(d):
    """Save user settings to disk."""
    try:
        with open(_SETTINGS_PATH, "w") as f:
            _settings_json.dump(d, f)
    except Exception as e:
        print(f"[Settings] Could not save: {e}", file=sys.stderr)


# TiMidity launch flags
TIMIDITY_ARGS = [
    "-iA",
    "-B8,8",
    "-Os",
    "-s",
    "44100",
    "--reverb=d",
    "--chorus=d",
]
TIMIDITY_HINT = "timidity " + " ".join(TIMIDITY_ARGS)


def detect_linux_distro():
    """Detect Linux distro family for setup instructions."""
    if platform.system() != "Linux":
        return None
    try:
        with open("/etc/os-release") as f:
            text = f.read().lower()
    except OSError:
        return None
    for family, needles in (
        ("arch", ("id=arch", "id_like=arch", "manjaro", "endeavouros")),
        ("debian", ("id=debian", "id=ubuntu", "id_like=debian", "mint")),
        ("fedora", ("id=fedora", "id=rhel", "id=centos")),
        ("suse", ("id=opensuse", "id_like=suse")),
    ):
        if any(n in text for n in needles):
            return family
    return None


def find_soundfont():
    """Find a SoundFont .sf2 file on the system."""
    import glob

    paths = [
        "/usr/share/soundfonts/default.sf2",
        "/usr/share/soundfonts/FluidR3_GM.sf2",
        "/usr/share/sounds/sf2/FluidR3_GM.sf2",
        "/usr/share/fluidsynth/FluidR3_GM.sf2",
        "/opt/homebrew/share/sounds/sf2/FluidR3_GM.sf2",
        "/usr/local/share/sounds/sf2/FluidR3_GM.sf2",
    ]
    for path in paths:
        if os.path.isfile(path):
            return path
    for hit in glob.glob("/usr/share/**/*.sf2", recursive=True):
        return hit
    return None
