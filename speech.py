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
The text goes to the engine on standard input where the engine allows it (so a file name starting with "-" is never taken
for an option), and is cleaned first.
"""
import os
import queue
import re
import shutil
import subprocess
import sys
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
}
LIMITS = {"speed": (60, 450), "gap": (0, 40), "pitch": (0, 99), "volume": (0, 200)}
ENGINES = ("espeak-ng", "espeak", "say", "sapi", "spd-say", "flite")
NICE = {
    "espeak-ng": "eSpeak NG", "espeak": "eSpeak", "say": "macOS speech (say)",
    "sapi": "Windows speech", "spd-say": "speech-dispatcher (spd-say)", "flite": "Flite",
}
TEST_PHRASE = "Fix Chords. Measure twelve. C sharp."
INSTALL_HELP = (
    "No speech engine was found.  Install one, then try again:\n"
    "  Arch / EndeavourOS:  sudo pacman -S espeak-ng\n"
    "  Debian / Ubuntu / Kubuntu:  sudo apt install espeak-ng\n"
    "  Fedora:  sudo dnf install espeak-ng\n"
    "On a Mac the built-in 'say' is used; on Windows the built-in speech service."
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


def build_command(name, exe, text, s):
    """(argv, stdin_text) for one announcement.  s is a cleaned settings dict."""
    s = clean_settings(s)
    if name in ("espeak-ng", "espeak"):
        return [exe, "-v", s["voice"], "-s", str(s["speed"]), "-g", str(s["gap"]), "-p", str(s["pitch"]),
                "-a", str(s["volume"]), "--stdin"], text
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


def _label_text(w):
    t = _cget(w, "text")
    var = str(_cget(w, "textvariable"))
    if var:
        try:
            t = w.getvar(var)
        except Exception:
            pass
    return clean_text(t)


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
            state = clean_text(w.get())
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
            self._engines = find_engines(self._path)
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

    def speak(self, text, interrupt=True):
        """Say text.  With interrupt (the usual) whatever is being said or waiting is dropped first.  False if nothing was queued."""
        try:
            if not self.s.get("on"):
                return False
            t = clean_text(text)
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
