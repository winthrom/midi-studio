"""v22ze-332: "Bring out the voice" becomes a Background slider.
  - Mixer (a strip at the left) and the Lyrics window: one slider, 100% = normal balance.  Lower it and the singing
    track goes to full volume while every other track is held at that share of its own level.  Back to 100% restores them.
  - It works while the music plays.  A track slider you moved by hand in between is taken as that track's new level.
  - The fixed 60% is gone.
Run from the repo root (after 331):  python3 patch_v22ze332_background_slider.py
"""
import sys, os

NEW_TEST = '''    def test_background_slider(self):
        self.run_code("""
import types
song.tracks[0].lyric_voice = True
song.tracks[0].volume = 90
app = types.SimpleNamespace(song=song, transport=tr, _mixer_pane=None)
app.setbg = types.MethodType(gui.MidisoftStudio._set_background, app)
assert gui.background_percent(song) == 100
app.setbg(100)
assert [t.volume for t in song.tracks] == [90, 100]          # nothing to undo
app.setbg(60)
assert [t.volume for t in song.tracks] == [127, 60] and gui.voice_forward_on(song)
assert gui.background_percent(song) == 60
app.setbg(30)
assert [t.volume for t in song.tracks] == [127, 30]          # 30% of its own level, not of 60%
song.tracks[1].volume = 50                                   # moved by hand
app.setbg(40)
assert [t.volume for t in song.tracks] == [127, 20]
app.setbg(0)
assert [t.volume for t in song.tracks] == [127, 0]
app.setbg(100)
assert [t.volume for t in song.tracks] == [90, 50] and not gui.voice_forward_on(song)
assert gui.background_percent(song) == 100
""")
'''

OLD_TEST_START = "    def test_bring_out_the_voice(self):\n"
OLD_TEST_END = '''app.toggle()
assert [t.volume for t in song.tracks] == [90, 33]
""")
'''

THEORY_FN = '''def background_level(base, percent):   # v22ze-332
    """A background track's level when the background is held at `percent` of its own level."""
    return max(0, min(127, int(round(base * percent / 100.0))))
'''

GUI_HELPER = '''def voice_forward_on(song):   # v22ze-331
    return any(getattr(t, "volume_before_forward", None) for t in song.tracks)


def background_percent(song):   # v22ze-332
    """The share of their own level the other tracks are held at while the voice is brought out (100 = normal)."""
    if not voice_forward_on(song):
        return 100
    p = getattr(song, "background_pct", None)
    if p is not None:
        return p
    for t in song.tracks:
        s = getattr(t, "volume_before_forward", None)
        if s and s[0] and not getattr(t, "lyric_voice", False):
            return max(0, min(100, int(round(s[1] * 100.0 / s[0]))))
    return 100
'''

APP_METHOD = '''    def _set_background(self, percent):   # v22ze-332
        """The background slider: the singing track to full volume, the others held at `percent` of their own level.
        100 puts everything back, except a slider that was moved by hand in between, which stays where it was put."""
        song = self.song
        playing = [t for t in song.tracks if t.notes]
        if not any(getattr(t, "lyric_voice", False) for t in playing):
            return
        percent = max(0, min(100, int(percent)))
        if percent == background_percent(song):
            return
        for t in playing:
            saved = getattr(t, "volume_before_forward", None)
            by_hand = bool(saved) and t.volume != saved[1]
            if percent >= 100:
                if saved and not by_hand:
                    t.volume = saved[0]
                if saved:
                    del t.volume_before_forward
                continue
            if getattr(t, "lyric_voice", False):
                new = t.volume if by_hand else 127
                base = saved[0] if saved else t.volume
            else:
                base = t.volume if (by_hand or not saved) else saved[0]
                new = background_level(base, percent)
            t.volume_before_forward = (base, new)
            t.volume = new
        song.background_pct = percent
        song.modified = True
        for t in playing:
            self.transport.set_level(t)
        try:
            mv = getattr(self._mixer_pane, "content", None)
            if mv is not None and hasattr(mv, "sync_levels"):
                mv.sync_levels()
        except Exception as e:
            print("[Mixer] could not move sliders:", e)

    def _open_lyrics_view(self):   # v22ze-329
'''

MIXER_SYNC = '''    def sync_levels(self):   # v22ze-332
        """Move the sliders to the levels the tracks now have, without rebuilding the strip (one may be in use)."""
        try:
            song = self.app.song
            for i, v in getattr(self, "_level_vars", {}).items():
                if i < len(song.tracks) and v.get() != song.tracks[i].volume:
                    v.set(song.tracks[i].volume)
            bv = getattr(self, "_background_var", None)
            if bv is not None and bv.get() != background_percent(song):
                bv.set(background_percent(song))
        except Exception as e:
            print("[Mixer] could not move sliders:", e)

'''


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


def refuse(msg):
    print("REFUSED: " + msg + "  Nothing changed."); sys.exit(1)


PENDING = {}


def get(path):
    if path not in PENDING:
        PENDING[path] = rd(path)
    return PENDING[path]


def edit(path, pairs):
    crlf, t = get(path)
    for old, new, marker in pairs:
        if marker in t:
            continue
        if t.count(old) != 1:
            refuse("anchor not found exactly once in %s: %r" % (path, old[:70]))
        t = t.replace(old, new)
    PENDING[path] = (crlf, t)


def main():
    files = ("gui.py", "sys_platform.py", "theory.py", "docs/USER_GUIDE.md", "docs/MAINTAINING.md",
             "tests/test_mixer_levels.py")
    for f in files:
        if not os.path.exists(f):
            refuse("run this from the repo root (missing %s)" % f)
    if "def voice_forward_on(" not in rd("gui.py")[1]:
        refuse("build 331 (Mixer levels) must be applied first.")
    before = {f: rd(f)[1] for f in files}

    edit("theory.py", [
        ('VOICE_FORWARD_OTHERS = 0.6        # "Bring out the voice": the other tracks\' share of their level '
         "(maintainer's judgment)\n", THEORY_FN, "def background_level("),
    ])
    edit("sys_platform.py", [
        ('APP_VERSION = "22ze-331"', 'APP_VERSION = "22ze-332"', 'APP_VERSION = "22ze-332"'),
    ])
    edit("gui.py", [
        ("    VOICE_FORWARD_OTHERS,\n", "    background_level,\n", "    background_level,\n"),
        ('def voice_forward_on(song):   # v22ze-331\n'
         '    return any(getattr(t, "volume_before_forward", None) for t in song.tracks)\n',
         GUI_HELPER, "def background_percent("),
        # Mixer: the slider strip
        ("        if any(getattr(t, \"lyric_voice\", False) for _i, t, _n in _visible):   # v22ze-331\n"
         "            _on = voice_forward_on(self.app.song)\n"
         "            tk.Button(fr, text=\"Normal\\nbalance\" if _on else \"Bring out\\nthe voice\",\n"
         "                      font=(\"TkDefaultFont\", fnt_b, \"bold\"),\n"
         "                      command=lambda: self.after_idle(self.app._toggle_voice_forward)\n"
         "                      ).pack(side=tk.LEFT, padx=(4, 6), pady=4, anchor=\"n\")\n",
         "        self._level_vars = {}   # v22ze-332\n"
         "        self._background_var = None\n"
         "        if any(getattr(t, \"lyric_voice\", False) for _i, t, _n in _visible):\n"
         "            bcol = tk.Frame(fr, bg=\"#16213e\", relief=tk.RAISED, bd=1, padx=4, pady=4)\n"
         "            bcol.pack(side=tk.LEFT, fill=tk.Y, padx=(4, 6))\n"
         "            tk.Label(bcol, text=\"Background\", bg=\"#16213e\", fg=\"white\",\n"
         "                     font=(\"TkDefaultFont\", fnt)).pack()\n"
         "            self._background_var = tk.IntVar(value=background_percent(self.app.song))\n"
         "            tk.Scale(bcol, from_=100, to=0, variable=self._background_var, orient=tk.VERTICAL,\n"
         "                     bg=\"#16213e\", fg=\"white\", troughcolor=\"#0f3460\", highlightthickness=0,\n"
         "                     length=scale_len,\n"
         "                     command=lambda v: self.app._set_background(int(float(v)))).pack()\n",
         "self._background_var = tk.IntVar("),
        ("            vv = tk.IntVar(value=tr.volume)\n",
         "            vv = tk.IntVar(value=tr.volume)\n"
         "            self._level_vars[i] = vv   # v22ze-332\n",
         "self._level_vars[i] = vv"),
        ("        self._strips = []\n        self._zoom = 1.0\n        self._build()\n\n",
         "        self._strips = []\n        self._zoom = 1.0\n        self._build()\n\n" + MIXER_SYNC,
         "def sync_levels(self):"),
        # Lyrics window
        ('        self._voice_btn = tk.Button(tb, text="Bring out the voice", takefocus=0,   # v22ze-331\n'
         '                                    command=lambda: self.app._toggle_voice_forward())\n'
         '        self._voice_btn.pack(side=tk.LEFT, padx=(14, 2), pady=2)\n',
         '        self._bg = None   # v22ze-332\n'
         '        if any(getattr(t, "lyric_voice", False) for t in app.song.tracks):\n'
         '            tk.Label(tb, text="Background:").pack(side=tk.LEFT, padx=(14, 2))\n'
         '            self._bg = tk.Scale(tb, from_=0, to=100, orient=tk.HORIZONTAL, length=150, takefocus=0,\n'
         '                                highlightthickness=0, showvalue=True,\n'
         '                                command=lambda v: self.app._set_background(int(float(v))))\n'
         '            self._bg.set(background_percent(app.song))\n'
         '            self._bg.pack(side=tk.LEFT, padx=(0, 2))\n'
         '            self._bg.bind("<ButtonRelease-1>", lambda e: self.canvas.focus_set(), add="+")\n',
         "self._bg = tk.Scale("),
        ('        label = "Normal balance" if voice_forward_on(self.app.song) else "Bring out the voice"\n'
         '        if self._voice_btn.cget("text") != label:   # v22ze-331\n'
         '            self._voice_btn.configure(text=label)\n',
         '        if self._bg is not None:   # v22ze-332\n'
         '            want = background_percent(self.app.song)\n'
         '            if int(self._bg.get()) != want:\n'
         '                self._bg.set(want)\n',
         "if self._bg is not None:"),
    ])
    # the app method replaces the toggle
    crlf, t = get("gui.py")
    if "def _set_background(self" not in t:
        a = t.find("    def _toggle_voice_forward(self):   # v22ze-331\n")
        b = t.find("    def _open_lyrics_view(self):   # v22ze-329\n")
        if a < 0 or b < a or t.count("def _toggle_voice_forward(self)") != 1:
            refuse("the old toggle was not found in gui.py")
        t = t[:a] + APP_METHOD + t[b + len("    def _open_lyrics_view(self):   # v22ze-329\n"):]
        PENDING["gui.py"] = (crlf, t)
    # the Lyrics window made before the slider existed must not be left asking for a missing name
    edit("docs/USER_GUIDE.md", [
        ("- **Bring out the voice** (a button in the Mixer and in the Lyrics window, for a file with a singing track): sets "
         "the singing track to full volume and the other tracks to 60% of their level. Press it again (**Normal balance**) "
         "to go back; a slider you moved in between stays where you put it. Saving keeps the levels you hear.\n",
         "- **Background** (a slider in the Mixer and in the Lyrics window, for a file with a singing track): 100% is the "
         "normal balance. Lower it and the singing track goes to full volume while every other track is held at that share "
         "of its own level, so you choose how far the music steps back. Put it back to 100% to restore the levels; a track "
         "slider you moved in between stays where you put it. It works while the music plays. Saving keeps the levels you "
         "hear.\n",
         "- **Background** (a slider"),
    ])
    edit("docs/MAINTAINING.md", [
        ("The singing line (v22ze-330):",
         "Background slider (v22ze-332): `MidisoftStudio._set_background(percent)` keeps `(level before, level now)` in\n"
         "`Track.volume_before_forward`; a track whose volume differs from `level now` was moved by hand and is rebased.\n"
         "`gui.background_percent(song)` reads `song.background_pct` (not saved).  The Mixer pane moves its sliders with\n"
         "`sync_levels` and never rebuilds while one is in use.\n"
         "The singing line (v22ze-330):",
         "Background slider (v22ze-332):"),
    ])
    edit("tests/test_mixer_levels.py", [])
    crlf, tt = get("tests/test_mixer_levels.py")
    if "def test_background_slider" not in tt:
        a = tt.find(OLD_TEST_START)
        e = tt.find(OLD_TEST_END)
        if a < 0 or e < a:
            refuse("the old Bring out the voice test was not found")
        tt = tt[:a] + NEW_TEST + tt[e + len(OLD_TEST_END):]
        PENDING["tests/test_mixer_levels.py"] = (crlf, tt)
    changed = {f: v for f, v in PENDING.items() if v[1] != before[f]}
    for f, (cr, t) in changed.items():
        wr(f, t, cr)
    import py_compile
    for f in ("gui.py", "theory.py", "sys_platform.py", "tests/test_mixer_levels.py"):
        py_compile.compile(f, doraise=True)
    print("Done." if changed else "Already applied. Nothing changed.")


main()
