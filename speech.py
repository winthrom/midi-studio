"""Speech for MIDI Studio (v22ze-375).

The program speaks through a voice that is already on the computer; it never contacts an online service and bundles no
voice of its own.  This module has no Tk in it: it finds an engine, builds the command line, keeps one queue, and lets a
newer announcement cut off an older one.  Everything that decides WHAT to say lives in gui.py and calls Speaker.speak().

Engines, in the order they are tried (only those present are used):
    espeak-ng, espeak          the same classic engine; all the settings apply
    say                        macOS
    sapi                       Windows (the built-in speech service, through PowerShell)
    spd-say                    speech-dispatcher (Linux); on many systems espeak-ng is behind it
    flite                      small CMU engine
    piper                      (v22ze-380) a local neural voice, tried FIRST when the program, a voice file and a sound player are all found; nothing is sent over the internet
The text goes to the engine on standard input where the engine allows it (so a file name starting with "-" is never taken
for an option), and is cleaned first.
"""
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

DEFAULTS = {
    "on": False,            # this session; speech is silent at every start unless start_on (or --speech) says otherwise
    "start_on": False,      # saved: start with speech on (and say hello once)
    "hints_auto": False,    # saved: read each hint aloud after the name (otherwise Alt+Right reads it)
    "engine": "auto",       # "auto" or one of ENGINES
    "voice": "en-gb",       # an eSpeak voice name, used by espeak-ng and espeak only
    "speed": 140,           # words a minute
    "gap": 4,               # eSpeak: pause between words, in 10 ms units
    "pitch": 50,            # 0..99
    "volume": 100,          # 0..200
    "piper_model": "",      # v22ze-380: path of a Piper voice (.onnx); empty = look in ~/piper-voices
}
LIMITS = {"speed": (60, 450), "gap": (0, 40), "pitch": (0, 99), "volume": (0, 200)}
ENGINES = ("piper", "espeak-ng", "espeak", "say", "sapi", "spd-say", "flite")
NICE = {
    "espeak-ng": "eSpeak NG", "espeak": "eSpeak", "say": "macOS speech (say)",
    "sapi": "Windows speech", "spd-say": "speech-dispatcher (spd-say)", "flite": "Flite", "piper": "Piper",
}
TEST_PHRASE = "Fix Chords. Measure twelve. C sharp."
INSTALL_HELP = (
    "No speech engine was found.  Install one, then try again:\n"
    "  Arch / EndeavourOS:  sudo pacman -S espeak-ng\n"
    "  Debian / Ubuntu / Kubuntu:  sudo apt install espeak-ng\n"
    "  Fedora:  sudo dnf install espeak-ng\n"
    "On a Mac the built-in 'say' is used; on Windows the built-in speech service.\n"
    "For a smoother voice, Piper can be added (see docs/MAINTAINING.md, \"Piper\")."
)
_VOICE_OK = re.compile(r"^[A-Za-z0-9_+\-]{1,40}$")
_WIN_FLAGS = 0x08000000 if os.name == "nt" else 0   # no console window


def clean_settings(d):
    """A settings dict with every value inside its limits (anything missing or wrong falls back to the default)."""
    out = dict(DEFAULTS)
    if isinstance(d, dict):
        for k in out:
            if k not in d:
                continue
            v = d[k]
            if k in ("on", "start_on", "hints_auto"):
                out[k] = bool(v)
            elif k == "engine":
                out[k] = v if v == "auto" or v in ENGINES else "auto"
            elif k == "piper_model":
                out[k] = v if isinstance(v, str) and len(v) <= 500 and "\0" not in v else ""
            elif k == "voice":
                out[k] = v if isinstance(v, str) and _VOICE_OK.match(v) else DEFAULTS["voice"]
            else:
                try:
                    lo, hi = LIMITS[k]
                    out[k] = max(lo, min(hi, int(v)))
                except Exception:
                    pass
    return out


def clean_text(text, limit=600):
    """What is safe and sensible to speak: no control characters, no leading dash, one line, not too long."""
    t = "".join(" " if (ord(c) < 32 or ord(c) == 127) else c for c in str(text or ""))
    t = t.replace("\u2026", " ").replace("\u2022", " ")
    t = re.sub(r"\s+", " ", t).strip()
    t = t.lstrip("-\u2013\u2014 ")
    if len(t) > limit:
        cut = t.rfind(" ", 0, limit)
        t = t[: cut if cut > limit // 2 else limit].rstrip()
    return t


def anchor_line(lines, anchor):
    """v22ze-389: the index of the line of a text guide that is the heading for a section name such as 'easy-to-play-hand-over-hand'
    (the name is the heading in lower case, punctuation dropped, spaces as dashes).  Contents and bullet lines are skipped.  None if absent."""
    want = str(anchor or "").strip().lower().lstrip("#")
    if not want:
        return None
    for i, ln in enumerate(lines):
        s = ln.strip()
        if not s or len(s) > 100 or s[0] in "-*\u2022":
            continue
        slug = re.sub(r"\s+", "-", re.sub(r"[^\w\s-]", "", s.lower(), flags=re.UNICODE).strip())
        if slug == want:
            return i
    return None


def group_name(w, win):
    """v22ze-391: the title of the labelled box (group) a control sits in, inside window win, else ''."""
    p = getattr(w, "master", None)
    while p is not None and p is not win:
        try:
            if p.winfo_class() in ("Labelframe", "TLabelframe"):
                t = clean_text(str(p.cget("text")))
                if t:
                    return t
            p = p.master
        except Exception:
            break
    return ""


_LIST_START = re.compile(r"^\s*(?:[-*\u2022]\s+|\d+[.)]\s+)")
_NO_SPLIT = frozenset(("e.g", "i.e", "etc", "vs", "mr", "mrs", "dr", "no", "fig", "approx"))


def reflow_text(body):
    """v22ze-396: a hard-wrapped text as one line per statement block: the lines of a paragraph or list item are joined;
    a blank line, a heading or a new list item starts the next.  Returns a list of lines (blank lines kept, never doubled)."""
    out, cur = [], None
    for raw in str(body).split("\n"):
        s = raw.strip()
        if not s:
            if cur is not None:
                out.append(cur)
                cur = None
            if not out or out[-1] != "":
                out.append("")
            continue
        if cur is None:
            cur = raw.rstrip()
        elif _LIST_START.match(raw):
            out.append(cur)
            cur = raw.rstrip()
        else:
            cur += " " + s
    if cur is not None:
        out.append(cur)
    return out


def reading_units(lines):
    """v22ze-396: the statements of those lines, each ending at its full stop (or ! or ?) or at the end of its line:
    [(line index, first column, end column)].  A list marker is not part of a statement."""
    out = []
    for li, line in enumerate(lines):
        if not line.strip():
            continue
        n = len(line)
        m0 = _LIST_START.match(line)
        first = m0.end() if m0 else 0
        s = first
        i = first
        while i < n:
            if line[i] in ".!?":
                j = i
                while j + 1 < n and line[j + 1] in ".!?\"')":
                    j += 1
                if j + 1 >= n or line[j + 1].isspace():
                    words = re.findall(r"[\w.]+$", line[s:i])
                    tok = (words[-1] if words else "").lower().strip(".")
                    if not (tok in _NO_SPLIT or (tok.isdigit() and s == first)):
                        if line[s:j + 1].strip():
                            out.append((li, s, j + 1))
                        s = j + 1
                        while s < n and line[s].isspace():
                            s += 1
                        i = s
                        continue
                i = j + 1
                continue
            i += 1
        if s < n and line[s:].strip():
            out.append((li, s, len(line.rstrip())))
    return out


def toggle_phrase(w):
    """v22ze-396: after a tick box or radio button was used: its name and its new state, e.g. 'Fix, ticked'."""
    try:
        cls = w.winfo_class()
        name = _label_text(w)
        if cls in ("Checkbutton", "TCheckbutton"):
            if cls == "TCheckbutton":
                on = bool(w.instate(["selected"]))
            else:
                on = str(w.getvar(str(w.cget("variable")))) == str(w.cget("onvalue"))
            return "%s, %s" % (name, "ticked" if on else "not ticked")
        if cls in ("Radiobutton", "TRadiobutton"):
            if cls == "TRadiobutton":
                on = bool(w.instate(["selected"]))
            else:
                on = str(w.getvar(str(w.cget("variable")))) == str(w.cget("value"))
            return "%s, %s" % (name, "selected" if on else "not selected")
    except Exception:
        pass
    return ""


def key_name(k):
    """'Bb' -> 'B flat major', 'F#m' -> 'F sharp minor'."""
    m = re.match(r"^([A-Ga-g])([#b]?)(m?)$", str(k or "C").strip())
    if not m:
        return clean_text(k) or "C"
    acc = {"#": " sharp", "b": " flat", "": ""}[m.group(2)]
    return m.group(1).upper() + acc + (" minor" if m.group(3) else " major")


def speakable_key(accel):
    """'Ctrl+Shift+Z' -> 'Control Shift Z'."""
    if not accel:
        return ""
    names = {"ctrl": "Control", "alt": "Alt", "shift": "Shift", "cmd": "Command", "del": "Delete", "esc": "Escape"}
    parts = [p.strip() for p in str(accel).replace("\u2318", "Cmd+").split("+") if p.strip()]
    return " ".join(names.get(p.lower(), p) for p in parts)


def item_text(kind, label, accel="", checked=False):
    """What to say when the keys arrive on a menu item: its name, then what it is or does (selected, submenu), then its key."""
    base = clean_text(str(label or "").split("\t")[0]).lstrip("\u2713 ").strip()
    parts = [base]
    if kind == "cascade":
        parts.append("submenu")
    elif kind == "radio" and checked:
        parts.append("selected")
    k = speakable_key(accel)
    if k:
        parts.append(k)
    return ", ".join(p for p in parts if p)


def _candidates(name):
    if name == "espeak-ng" and os.name == "nt":
        pf = [os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")]
        return [os.path.join(p, "eSpeak NG", "espeak-ng.exe") for p in pf if p]
    return []


def find_engines(path=None):
    """[(name, executable)] for every engine present, in the order they are tried."""
    found = []
    for name in ENGINES:
        if name == "piper":      # v22ze-380: found by Speaker.engines(), which also needs a voice file and a player
            continue
        if name == "say" and sys.platform != "darwin":
            continue
        if name == "sapi":
            if sys.platform != "win32":
                continue
            exe = shutil.which("powershell", path=path) or shutil.which("pwsh", path=path)
        elif name in ("spd-say", "flite") and sys.platform in ("win32",):
            continue
        else:
            exe = shutil.which(name, path=path)
            if not exe:
                for c in _candidates(name):
                    if os.path.isfile(c):
                        exe = c
                        break
        if exe:
            found.append((name, exe))
    return found


def find_piper(path=None):
    """The Piper program, or None.  Only the name 'piper-tts' is looked for on the path: a plain 'piper' is often a different program
    (a mouse-settings tool on Arch), and starting it would open a window."""
    exe = shutil.which("piper-tts", path=path)
    if exe:
        return exe
    if path is None:
        home = os.path.expanduser("~")
        for c in ("/opt/piper-tts/piper", os.path.join(home, "piper", "piper"), os.path.join(home, "piper", "piper.exe"),
                  os.path.join(os.environ.get("ProgramFiles", ""), "Piper", "piper.exe")):
            if c and os.path.isfile(c):
                return c
    return None


def find_piper_model(s):
    """The voice file to use: the one in the settings if it exists, otherwise the first American (then any English) voice in ~/piper-voices.
    A voice is a .onnx file with a .onnx.json file beside it.  '' if there is none."""
    m = os.path.expanduser(str((s or {}).get("piper_model") or ""))
    if m and os.path.isfile(m) and os.path.isfile(m + ".json"):
        return m
    d = os.path.join(os.path.expanduser("~"), "piper-voices")
    try:
        names = sorted(n for n in os.listdir(d) if n.endswith(".onnx") and os.path.isfile(os.path.join(d, n + ".json")))
    except OSError:
        return ""
    for prefix in ("en_US", "en_"):
        for n in names:
            if n.startswith(prefix):
                return os.path.join(d, n)
    return os.path.join(d, names[0]) if names else ""


def player_command(wav, path=None):
    """argv that plays a .wav file with a player already on the computer, or None."""
    if sys.platform == "darwin":
        exe = shutil.which("afplay", path=path)
        return [exe, wav] if exe else None
    if sys.platform == "win32":
        exe = shutil.which("powershell", path=path) or shutil.which("pwsh", path=path)
        if not exe:
            return None
        return [exe, "-NoProfile", "-NonInteractive", "-Command",
                "(New-Object Media.SoundPlayer '%s').PlaySync()" % wav.replace("'", "''")]
    for name, extra in (("paplay", []), ("pw-play", []), ("aplay", ["-q"]), ("play", ["-q"])):
        exe = shutil.which(name, path=path)
        if exe:
            return [exe] + extra + [wav]
    return None


class _PiperJob:
    """Looks like a process to Speaker: makes the sound file with Piper, then plays it; terminate() stops whichever step is running."""

    def __init__(self, runner, argv, text, make_player):
        self._runner = runner
        self._argv = argv
        self._text = text
        self._make_player = make_player
        self._lock = threading.Lock()
        self._cur = None
        self._dead = False

    def _start(self, argv, text):
        with self._lock:
            if self._dead or not argv:
                return None
            self._cur = self._runner(argv, text)
            return self._cur

    def communicate(self, input=None, timeout=None):
        fd, wav = tempfile.mkstemp(suffix=".wav", prefix="midistudio_")
        os.close(fd)
        try:
            p = self._start(self._argv + ["--output_file", wav], self._text)
            if p is None:
                return
            p.communicate(input=input, timeout=timeout)
            if self._dead or getattr(p, "returncode", 0) not in (0, None):
                return
            q = self._start(self._make_player(wav), None)
            if q is not None:
                q.communicate(timeout=timeout)
        finally:
            try:
                os.remove(wav)
            except OSError:
                pass

    def terminate(self):
        with self._lock:
            self._dead = True
            p = self._cur
        if p is not None:
            try:
                p.terminate()
            except Exception:
                pass

    def kill(self):
        with self._lock:
            self._dead = True
            p = self._cur
        if p is not None:
            try:
                p.kill()
            except Exception:
                pass


def build_command(name, exe, text, s):
    """(argv, stdin_text) for one announcement.  s is a cleaned settings dict."""
    s = clean_settings(s)
    if name in ("espeak-ng", "espeak"):
        return [exe, "-v", s["voice"], "-s", str(s["speed"]), "-g", str(s["gap"]), "-p", str(s["pitch"]),
                "-a", str(s["volume"]), "--stdin"], text
    if name == "piper":
        model = find_piper_model(s)
        if not model:
            raise ValueError("no Piper voice file found")
        scale = max(0.5, min(2.0, 140.0 / max(1, s["speed"])))   # speed 140 = the voice's own pace
        return [exe, "--model", model, "--length_scale", "%.2f" % scale], text
    if name == "say":
        return [exe, "-r", str(s["speed"]), "-f", "-"], text
    if name == "sapi":
        rate = max(-10, min(10, round((s["speed"] - 175) / 17)))
        vol = max(0, min(100, s["volume"]))
        script = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                  "$s.Rate = %d; $s.Volume = %d; $s.Speak([Console]::In.ReadToEnd())" % (rate, vol))
        return [exe, "-NoProfile", "-NonInteractive", "-Command", script], text
    if name == "spd-say":
        rate = max(-100, min(100, round((s["speed"] - 175) * 100 / 175)))
        pitch = max(-100, min(100, (s["pitch"] - 50) * 2))
        vol = max(-100, min(100, s["volume"] - 100))
        return [exe, "-w", "-r", str(rate), "-p", str(pitch), "-i", str(vol), "--", text], None
    if name == "flite":
        stretch = max(0.3, min(3.0, 150.0 / max(1, s["speed"])))
        return [exe, "--setf", "duration_stretch=%.2f" % stretch, "-t", text], None
    raise ValueError("unknown engine: %r" % (name,))


def list_voices(name, exe):
    """The English voice names an eSpeak engine offers (empty for the others, or if it cannot say)."""
    if name not in ("espeak-ng", "espeak"):
        return []
    try:
        r = subprocess.run([exe, "--voices=en"], capture_output=True, text=True, timeout=5, creationflags=_WIN_FLAGS)
    except Exception:
        return []
    out = []
    for line in (r.stdout or "").splitlines()[1:]:
        cols = line.split()
        if len(cols) >= 2 and _VOICE_OK.match(cols[1]) and cols[1] not in out:
            out.append(cols[1])
    return out


# ── v22ze-376: describing windows and controls (duck-typed: no tkinter import) ─────────────────────────────────────
_KINDS = {
    "Button": "button", "TButton": "button", "Checkbutton": "checkbox", "TCheckbutton": "checkbox",
    "Radiobutton": "radio button", "TRadiobutton": "radio button", "Entry": "text box", "TEntry": "text box",
    "Spinbox": "number box", "TSpinbox": "number box", "TCombobox": "choice box", "Listbox": "list",
    "Text": "text area", "Scale": "slider", "TScale": "slider", "TNotebook": "tabs", "Treeview": "table",
    "Menubutton": "menu button",   # v22ze-395
}
FOCUS_CLASSES = frozenset(_KINDS)
_LABEL_CLASSES = ("Label", "TLabel", "Message")


def walk(w):
    """Every widget inside w, in the order they were made (a window's own child windows are left out)."""
    try:
        kids = w.winfo_children()
    except Exception:
        return
    for c in kids:
        try:
            if c.winfo_class() in ("Toplevel", "Tk"):
                continue
        except Exception:
            continue
        yield c
        yield from walk(c)


def _cget(w, opt, default=""):
    try:
        return w.cget(opt)
    except Exception:
        return default


_SYMBOL_NAMES = {"\u23ee": "Rewind to start", "\u25c0\u25c0": "Back one measure", "\u25b6\u25b6": "Forward one measure"}


def spoken_name(text):
    """A button's text as it is best said: a picture-only button gets a name; a leading picture or sign is dropped ("+ Track" is "Add Track")."""
    t = clean_text(text).replace("\ufe0f", "").strip()
    if t in _SYMBOL_NAMES:
        return _SYMBOL_NAMES[t]
    if t.startswith("+"):
        rest = t.lstrip("+ ").strip()
        return ("Add " + rest) if rest else "Add"
    i = 0
    while i < len(t) and not t[i].isalnum() and t[i] not in "([":
        i += 1
    return t[i:] if i < len(t) else t


TOOLBAR_NAMES = {"roll": "Piano roll", "list": "MIDI actions list", "sel": "Play selection", "rec": "Record",
                 "click: off": "Metronome click, off", "click: on": "Metronome click, on"}

LAYOUT_TEXT = 'The main window has five bands, one below the next. First, the menu bar: File, Edit and the others; F10 opens it. Second, a row of buttons: rewind to start, back one measure, play, stop, forward one measure, record, the metronome click, add track, and buttons that open the Score, the piano roll, the MIDI actions list and the mixer, and one that plays the selection. Third, the Score: the notes of the piece written as sheet music, with a row of editing tabs above it. Fourth, the track list: one line for each track, and a line for the lyrics when there are lyrics. Fifth, the mixer: a volume slider for each track, and a Background slider. F6 moves between the button row, the score tools, the score, the tracks and the mixer. More windows open on top of the main window: the piano roll, the MIDI actions list, the lyrics and others. Escape closes them.'


def _label_text(w):
    t = _cget(w, "text")
    var = str(_cget(w, "textvariable"))
    if var:
        try:
            t = w.getvar(var)
        except Exception:
            pass
    n = spoken_name(t)
    if getattr(getattr(w, "master", None), "_midi_toolbar", False):   # v22ze-385: the main button row has plainer names for a few buttons
        n = TOOLBAR_NAMES.get(n.lower(), n)
    return n


def command_label(c):
    """The line shown (and read) for a command in the Find a command list."""
    return c["name"] + ("  \u2013  " + c["path"] if c.get("path") else "")


def command_phrase(c):
    """What is said when a command is reached in the Find a command list: its name, where it is, and its key."""
    parts = [c["name"]]
    if c.get("path"):
        parts.append("in " + c["path"])
    k = speakable_key(c.get("accel"))
    if k:
        parts.append(k)
    return ", ".join(parts)


def filter_commands(cmds, query, limit=80):
    """The commands that contain every word typed (in the name or where it is), names that start with the first word first."""
    words = [w for w in str(query or "").lower().split() if w]
    hits = []
    for n, c in enumerate(cmds):
        hay = (c["name"] + " " + c.get("path", "")).lower()
        if all(w in hay for w in words):
            first = 0 if (words and c["name"].lower().startswith(words[0])) else 1
            hits.append((first, n, c))
    hits.sort(key=lambda h: (h[0], h[1]))
    return [h[2] for h in hits[:limit]]


_BOX_CHOICES = {"showinfo": ("OK",), "showwarning": ("OK",), "showerror": ("OK",), "askyesno": ("Yes", "No"), "askquestion": ("Yes", "No"),
                "askokcancel": ("OK", "Cancel"), "askretrycancel": ("Retry", "Cancel"), "askyesnocancel": ("Yes", "No", "Cancel")}


def box_phrase(kind, default=None):
    """v22ze-384: what to add after a message box's words: the choices, which one is selected, and how to choose."""
    names = _BOX_CHOICES.get(kind)
    if not names:
        return ""
    if len(names) == 1:
        return "Press Enter for %s." % names[0]
    d = names[0]
    for n in names:
        if str(default or "").lower() == n.lower():
            d = n
    return "Choices: %s. %s is selected. Tab moves to the next choice and Enter chooses." % (", ".join(names), d)


def choice_buttons(win):
    """The names of the buttons of a small window that is a plain choice (2 to 5 buttons, nothing to type or pick from), else []."""
    names = []
    for c in walk(win):
        try:
            cls = c.winfo_class()
            if cls in ("Entry", "TEntry", "Text", "Spinbox", "TSpinbox", "TCombobox", "Listbox", "Treeview", "Scale", "TScale"):
                return []
            if cls in ("Button", "TButton") and c.winfo_viewable() and str(_cget(c, "state")) != "disabled":
                n = _label_text(c)
                if n:
                    names.append(n)
        except Exception:
            continue
    return names if 2 <= len(names) <= 5 else []


def label_for(w):
    """The name of a box that has none of its own: the label beside it (same grid row, to its left) or just before it."""
    try:
        parent = w.master
        gi = w.grid_info()
        if gi:
            row, col = int(gi.get("row", 0)), int(gi.get("column", 0))
            best = None
            for s in parent.grid_slaves(row=row):
                if s.winfo_class() in _LABEL_CLASSES and int(s.grid_info().get("column", 0)) < col:
                    if best is None or int(s.grid_info()["column"]) > int(best.grid_info()["column"]):
                        best = s
            if best is not None:
                return _label_text(best)
        for level in (parent, getattr(parent, "master", None)):
            if level is None:
                break
            sibs = level.pack_slaves() if level is parent else level.pack_slaves()
            me = w if level is parent else parent
            if me in sibs:
                for s in reversed(sibs[: sibs.index(me)]):
                    if s.winfo_class() in _LABEL_CLASSES:
                        return _label_text(s)
                    if s.winfo_class() not in ("Frame", "TFrame"):
                        break
    except Exception:
        pass
    return ""


def describe_widget(w):
    """What to say when the keys arrive on a control: its name, what kind it is, and its state or value."""
    try:
        cls = w.winfo_class()
    except Exception:
        return ""
    kind = _KINDS.get(cls)
    if not kind:
        return ""
    name = _label_text(w) if cls in ("Button", "TButton", "Checkbutton", "TCheckbutton", "Radiobutton", "TRadiobutton") else ""
    if not name:
        name = label_for(w)
    _ov = getattr(w, "_speech_name", "")   # v22ze-395: a window may give a control a fuller name (a list line says which line it is)
    if _ov:
        name = clean_text(_ov, 400)
    state = ""
    try:
        if cls in ("Checkbutton", "TCheckbutton", "Radiobutton", "TRadiobutton"):
            if cls[0] == "T":
                on = bool(w.instate(["selected"]))
            else:
                v = str(w.getvar(str(w.cget("variable"))))
                on = v == str(w.cget("onvalue" if "Check" in cls else "value"))
            if "Check" in cls:
                state = "checked" if on else "not checked"
            else:
                state = "selected" if on else "not selected"
        elif cls in ("Entry", "TEntry", "Spinbox", "TSpinbox", "TCombobox"):
            v = clean_text(w.get())
            state = v if v else "empty"
        elif cls == "Listbox":
            n = int(w.size())
            sel = w.curselection()
            state = "%d item%s" % (n, "" if n == 1 else "s")
            if sel:
                state += ", " + clean_text(w.get(sel[0])) + " selected"
        elif cls in ("Scale", "TScale"):
            state = clean_text(str(w.get()))   # v22ze-381: a slider at 0 says 0
        elif cls == "TNotebook":
            tabs = w.tabs()
            cur = w.index(w.select())
            name = name or "Tab"
            state = "%s, %d of %d" % (clean_text(w.tab(w.select(), "text")), cur + 1, len(tabs))
    except Exception:
        pass
    if str(_cget(w, "state")) == "disabled":
        state = (state + ", " if state else "") + "unavailable"
    return ", ".join(p for p in (name, kind, state) if p)


def first_control(win):
    """The first control in a window that can take the keyboard: shown, not disabled, not set to be skipped."""
    for c in walk(win):
        try:
            if c.winfo_class() not in FOCUS_CLASSES or not c.winfo_viewable():
                continue
            if str(_cget(c, "state")) == "disabled" or str(_cget(c, "takefocus")) == "0":
                continue
            return c
        except Exception:
            continue
    return None


def window_text(win, min_len=25, limit=220):
    """The sentences shown in a small window (short field labels are left to the controls' own names).  Empty for a busy window."""
    labels = [c for c in walk(win) if c.winfo_class() in _LABEL_CLASSES]
    if len(labels) > 14:
        return ""
    parts = []
    for c in labels:
        t = _label_text(c)
        if len(t) >= min_len:
            parts.append(t.rstrip(". "))
    out = ""
    for p in parts:
        cand = (out + ". " + p) if out else p
        if len(cand) > limit:
            if not out:
                out = clean_text(p, limit)
            break
        out = cand
    return clean_text(out, limit)


class Speaker:
    """One queue and one worker thread.  speak() never blocks and never raises."""

    def __init__(self, settings=None, runner=None, path=None):
        self.s = clean_settings(settings)
        self._runner = runner or self._popen      # tests give a fake runner
        self._path = path
        self._q = queue.Queue()
        self._lock = threading.Lock()
        self._gen = 0
        self._proc = None
        self._thread = None
        self._engines = None
        self.last_error = ""

    # ── engine ──────────────────────────────────────────────────────────
    def engines(self, refresh=False):
        if self._engines is None or refresh:
            es = find_engines(self._path)
            try:   # v22ze-380: Piper goes first when the program, a voice file and a player are all there
                pe = find_piper(self._path)
                if pe and find_piper_model(self.s) and player_command("x.wav", self._path):
                    es = [("piper", pe)] + es
            except Exception:
                pass
            self._engines = es
        return self._engines

    def engine(self):
        """(name, exe) in use: the one chosen in the settings if it is present, otherwise the first found; None if none."""
        es = self.engines()
        if not es:
            return None
        want = self.s.get("engine", "auto")
        for e in es:
            if e[0] == want:
                return e
        return es[0]

    def engine_label(self):
        e = self.engine()
        return NICE.get(e[0], e[0]) if e else "none found"

    # ── speaking ────────────────────────────────────────────────────────
    def _popen(self, argv, stdin_text):
        kw = {"stdin": subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
              "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        if _WIN_FLAGS:
            kw["creationflags"] = _WIN_FLAGS
        return subprocess.Popen(argv, **kw)

    def speak(self, text, interrupt=True, limit=600):
        """Say text.  With interrupt (the usual) whatever is being said or waiting is dropped first.  False if nothing was queued.  limit: longest text said (v22ze-387: message boxes use more, so a long text is not cut off)."""
        try:
            if not self.s.get("on"):
                return False
            t = clean_text(text, limit)
            if not t or self.engine() is None:
                return False
            self._log(t)
            with self._lock:
                if interrupt:
                    self._gen += 1
                    self._drain()
                    self._kill_current()
                self._q.put((self._gen, t))
                if self._thread is None or not self._thread.is_alive():
                    self._thread = threading.Thread(target=self._work, name="speech", daemon=True)
                    self._thread.start()
            return True
        except Exception as e:   # speech must never break the program
            self.last_error = repr(e)
            return False

    def _log(self, text):
        """v22ze-377: with MIDI_STUDIO_SPEECH_LOG=<file> in the environment, every spoken text is written there with the code that asked for it."""
        path = os.environ.get("MIDI_STUDIO_SPEECH_LOG")
        if not path:
            return
        try:
            names = []
            f = sys._getframe(2)
            while f is not None and len(names) < 4:
                names.append("%s:%d" % (f.f_code.co_name, f.f_lineno))
                f = f.f_back
            with open(os.path.expanduser(path), "a", encoding="utf-8") as fh:
                fh.write("%s | %s | %s\n" % (time.strftime("%H:%M:%S"), text, " < ".join(names)))
        except Exception:
            pass

    def stop(self):
        try:
            with self._lock:
                self._gen += 1
                self._drain()
                self._kill_current()
        except Exception:
            pass

    def _drain(self):
        try:
            while True:
                self._q.get_nowait()
        except queue.Empty:
            pass

    def _kill_current(self):
        p, self._proc = self._proc, None
        e = self.engine()
        if p is not None:
            try:
                p.terminate()
            except Exception:
                pass
        if e and e[0] == "spd-say":    # spd-say hands the text to the server, which keeps talking until told to stop
            try:
                subprocess.run([e[1], "-C"], timeout=3, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               creationflags=_WIN_FLAGS)
            except Exception:
                pass

    def _work(self):
        while True:
            try:
                gen, text = self._q.get(timeout=30)
            except queue.Empty:
                return
            if gen != self._gen:
                continue
            e = self.engine()
            if e is None:
                continue
            try:
                argv, stdin_text = build_command(e[0], e[1], text, self.s)
                if e[0] == "piper":
                    p = _PiperJob(self._runner, argv, stdin_text, lambda w: player_command(w, self._path))
                else:
                    p = self._runner(argv, stdin_text)
                with self._lock:
                    if gen != self._gen:
                        try:
                            p.terminate()
                        except Exception:
                            pass
                        continue
                    self._proc = p
                try:
                    p.communicate(input=(stdin_text + "\n").encode("utf-8") if stdin_text is not None else None, timeout=90)   # v22ze-378: a line end stops eSpeak clipping the last word
                except subprocess.TimeoutExpired:
                    p.kill()
                with self._lock:
                    if self._proc is p:
                        self._proc = None
            except Exception as ex:
                self.last_error = repr(ex)
