"""v22ze-334: lyrics stage 3 -- the words in the printed score (LilyPond) and in the MusicXML export.
  - Each syllable goes under the note that starts where it starts (nearest note start, within a quarter of a beat).
  - A word split into syllables is joined with hyphens; a note with no syllable is skipped (a held or repeated note).
  - Syllables that match no note are left out (the console says how many).
  - Only the singing line gets words (the track the program found for the words); no singing line, no printed words.
  - The .ly file is now written as UTF-8 (the words may hold accents).
Run from the repo root (after 333):  python3 patch_v22ze334_lyrics_print.py
"""
import sys, os

THEORY_CODE = r'''

# ---- v22ze-334: lyrics in print and MusicXML --------------------------------------------------------------------------
def place_syllables(syllables, onset_ticks, ticks_per_beat):
    """Give each syllable the note start it belongs to.

    syllables: Lyrics.syllables = [(tick, text, joined, newline)].  onset_ticks: where the singing line's notes start
    (not the second piece of a tied note), in time order.  Each syllable goes to the nearest unused start at or after the
    previous one, if it is within a quarter of a beat (maintainer's judgment).  Returns (entries, placed): entries is a
    list the length of onset_ticks, each None or (text, syllabic), syllabic being "single", "begin", "middle" or "end";
    placed is how many syllables found a note."""
    on = list(onset_ticks)
    tol = max(1, ticks_per_beat // 4)
    entries = [None] * len(on)
    chosen = []                      # (onset index, text, joined) in order
    ptr = 0
    for tick, text, joined, _nl in sorted(syllables, key=lambda s: s[0]):
        j = bisect.bisect_left(on, tick, lo=ptr)
        best = None
        for k in (j - 1, j):
            if ptr <= k < len(on) and abs(on[k] - tick) <= tol:
                if best is None or abs(on[k] - tick) < abs(on[best] - tick):
                    best = k
        if best is None:
            continue
        chosen.append((best, text, joined))
        ptr = best + 1
    prev_joined = False
    for idx, text, joined in chosen:
        syl = ("middle" if joined else "end") if prev_joined else ("begin" if joined else "single")
        entries[idx] = (text, syl)
        prev_joined = joined
    return entries, len(chosen)


def lyricmode_text(entries):
    r"""LilyPond \lyricmode lines for place_syllables entries: a quoted syllable, -- between the parts of a word,
    _ for a note that has none."""
    toks = []
    for e in entries:
        if e is None:
            toks.append("_")
            continue
        text = e[0].replace("\\", "\\\\").replace('"', '\\"')
        toks.append('"%s"' % text)
        if e[1] in ("begin", "middle"):
            toks.append("--")
    lines, line = [], []
    for t in toks:
        line.append(t)
        if len(line) >= 10 and t != "--":
            lines.append(" ".join(line))
            line = []
    if line:
        lines.append(" ".join(line))
    return lines


def collect_onsets(state, text, piece_ticks):
    """Note starts of one written bar.  text: the bar as LilyPond writes it; piece_ticks: one entry per note or chord
    written (the start tick of its first piece, None for a later piece of a split note), in order.  A note written tied
    to the one before it is not a new start (LilyPond puts one syllable under both).  state: {"ticks": [], "ok": True,
    "tied": False}, carried from bar to bar; "ok" turns False if the bar cannot be matched to its notes."""
    k = 0
    for tok in re.findall(r"<[^>]*>\S*|\S+", text):   # a chord <c e g>4 is one token
        c = tok[:1]
        if c in ("r", "s"):
            state["tied"] = False
            continue
        if not (c == "<" or c in "abcdefg"):
            continue
        if k >= len(piece_ticks):
            state["ok"] = False
            return
        pt = piece_ticks[k]
        k += 1
        was, state["tied"] = state["tied"], ("~" in tok)
        if was or pt is None:
            continue
        state["ticks"].append(pt)
    if k != len(piece_ticks):
        state["ok"] = False
'''

TEST = r'''# Lyrics in the printed score and the MusicXML export (v22ze-334).  Files are written to a temporary folder.
# Named to sort after test_gui, which mocks Tk before gui is imported.
import os, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import mido
import theory
import gui


class Place(unittest.TestCase):
    def test_syllables_go_to_the_nearest_note_start(self):
        syl = [(0, "Hel", True, True), (480, "lo", False, False), (1000, "my", False, False), (1440, "friend", False, False)]
        ent, placed = theory.place_syllables(syl, [0, 480, 960, 1440], 480)
        self.assertEqual(placed, 4)
        self.assertEqual(ent, [("Hel", "begin"), ("lo", "end"), ("my", "single"), ("friend", "single")])

    def test_a_note_with_no_syllable_is_skipped_and_a_far_syllable_is_left_out(self):
        ent, placed = theory.place_syllables([(0, "a", False, True), (2000, "z", False, False)], [0, 480, 960], 480)
        self.assertEqual(placed, 1)
        self.assertEqual(ent, [("a", "single"), None, None])
        self.assertEqual(theory.lyricmode_text(ent), ['"a" _ _'])

    def test_middle_syllable_and_quotes(self):
        ent, _ = theory.place_syllables([(0, "a", True, True), (10, "b", True, False), (20, 'c"d', False, False)],
                                        [0, 10, 20], 480)
        self.assertEqual([e[1] for e in ent], ["begin", "middle", "end"])
        self.assertEqual(theory.lyricmode_text(ent), ['"a" -- "b" -- "c\\"d"'])


class Onsets(unittest.TestCase):
    def test_tied_note_and_chord_tokens(self):
        st = {"ticks": [], "ok": True, "tied": False}
        theory.collect_onsets(st, "c'4 <e' g'>8 d'8~ d'4 r4", [0, 480, 720, None, 1440][:4])
        self.assertTrue(st["ok"])
        self.assertEqual(st["ticks"], [0, 480, 720])
        # a note tied from the previous bar's last note is not a new start
        st2 = {"ticks": [], "ok": True, "tied": True}
        theory.collect_onsets(st2, "c'1", [1920])
        self.assertEqual(st2["ticks"], [])

    def test_wrong_count_turns_ok_off(self):
        st = {"ticks": [], "ok": True, "tied": False}
        theory.collect_onsets(st, "c'4 d'4", [0])
        self.assertFalse(st["ok"])


def make_song(with_voice_name=True, shift=0):
    tpb = 480
    notes = [(0, 480), (480, 480), (960, 480), (1440, 1440), (2880, 480), (3360, 480)]   # the 4th note crosses the barline
    words = ["Hel", "lo ", "my ", "dear ", "old", "friend "]
    ev = []
    for (st, du), w in zip(notes, words):
        ev.append((st + shift, 1, mido.Message("note_on", note=64, velocity=80, channel=1)))
        ev.append((st, 0, mido.MetaMessage("lyrics", text=w)))
        ev.append((st + shift + du, 0, mido.Message("note_off", note=64, velocity=0, channel=1)))
    ev.sort(key=lambda e: (e[0], e[1]))
    mid = mido.MidiFile(type=1, ticks_per_beat=tpb)
    t = mido.MidiTrack()
    t.append(mido.MetaMessage("track_name", name="Voice" if with_voice_name else "Strings", time=0))
    t.append(mido.Message("program_change", channel=1, program=54 if with_voice_name else 48, time=0))
    last = 0
    for tick, _o, m in ev:
        m.time = tick - last
        last = tick
        t.append(m)
    mid.tracks.append(t)
    b = mido.MidiTrack()                      # a second instrument: the singing line is only looked for among two or more
    b.append(mido.MetaMessage("track_name", name="Bass", time=0))
    b.append(mido.Message("program_change", channel=2, program=33, time=0))
    for i in range(4):
        b.append(mido.Message("note_on", channel=2, note=40, velocity=80, time=0 if i == 0 else 0))
        b.append(mido.Message("note_off", channel=2, note=40, velocity=0, time=960))
    mid.tracks.append(b)
    p = os.path.join(tempfile.mkdtemp(), "v.mid")
    mid.save(p)
    return gui.Song.from_mid(p)


class Print(unittest.TestCase):
    def test_the_words_are_written_under_the_singing_line(self):
        s = make_song()
        d = tempfile.mkdtemp()
        p = os.path.join(d, "a.ly")
        plan = []
        s.to_ly(p, lyrics_plan=plan)
        txt = open(p, encoding="utf-8").read()
        self.assertIn('"Hel" -- "lo"', txt)
        self.assertIn("\\lyricsto", txt)
        self.assertEqual(sorted(plan[0]["marks"]), [0, 480, 960, 1440, 2880, 3360])   # the tied second piece starts no word
        if shutil.which("lilypond"):
            r = subprocess.run(["lilypond", "-o", os.path.join(d, "a"), p], capture_output=True, text=True, timeout=300)
            self.assertEqual(r.returncode, 0, r.stderr[-500:])
            self.assertNotIn("warning", (r.stderr + r.stdout).lower())

    def test_no_singing_line_no_words(self):
        s = make_song(with_voice_name=False, shift=240)   # no track whose notes start with the words
        p = os.path.join(tempfile.mkdtemp(), "b.ly")
        s.to_ly(p)
        self.assertNotIn("\\lyricsto", open(p, encoding="utf-8").read())

    def test_words_can_be_left_out(self):
        s = make_song()
        p = os.path.join(tempfile.mkdtemp(), "c.ly")
        plan = []
        s.to_ly(p, lyrics=False, lyrics_plan=plan)
        self.assertNotIn("\\lyricsto", open(p, encoding="utf-8").read())
        self.assertEqual(len(plan[0]["marks"]), 6)


class XML(unittest.TestCase):
    def test_lyrics_in_musicxml(self):
        try:
            import ly.musicxml
        except ImportError:
            self.skipTest("python-ly is not installed")
        s = make_song()
        p = os.path.join(tempfile.mkdtemp(), "x.ly")
        plan = []
        s.to_ly(p, lyrics=False, lyrics_plan=plan)
        txt = open(p, encoding="utf-8").read().replace("\\absolute {", "{")
        txt = gui._strip_ly_block(txt, "layout")
        gui._ly_xml_enable_marks()
        w = ly.musicxml.writer()
        w.parse_text(txt)
        doc = w.musicxml()
        self.assertEqual(gui._add_musicxml_lyrics(doc, s, plan[0]), 6)
        part = doc.tree.getroot().findall("part")[plan[0]["part"]]
        got = [(e.findtext("lyric/text"), e.findtext("lyric/syllabic"))
               for e in part.iter("note") if e.find("lyric") is not None]
        self.assertEqual(got, [("Hel", "begin"), ("lo", "end"), ("my", "single"), ("dear", "single"),
                               ("old", "begin"), ("friend", "end")])
        for e in part.iter("note"):                       # the tied second piece of "dear" carries no word
            if any(t.get("type") == "stop" for t in e.findall("tie")):
                self.assertIsNone(e.find("lyric"))


if __name__ == "__main__":
    unittest.main()
'''

GUI_XML = '''def _add_musicxml_lyrics(xml_doc, song, plan):   # v22ze-334
    """Put the words into a python-ly MusicXML document.  plan: {"part": index of the part that holds the singing line,
    "marks": {note start tick: (text, syllabic)}}.  Each note of that part that starts at a marked tick gets a <lyric>
    (a later piece of a tied note starts elsewhere, so gets none).  Returns how many words were written."""
    root = xml_doc.tree.getroot()
    parts = root.findall("part")
    if not plan or plan.get("part") is None or plan["part"] >= len(parts):
        return 0
    marks = plan.get("marks") or {}
    ticks = sorted(marks)
    if not ticks:
        return 0
    import bisect as _bis
    tol = max(1, song.ticks_per_beat // 16 + 1)
    mmap = song.get_measure_map()
    written, div = 0, 1
    for mi, m in enumerate(parts[plan["part"]].findall("measure")):
        a = m.find("attributes")
        if a is not None and a.find("divisions") is not None:
            div = int(a.find("divisions").text)
        if mi >= len(mmap):
            break
        ms, me, num, den = mmap[mi][1], mmap[mi][2], mmap[mi][3], mmap[mi][4]
        bar_div = max(1, div * 4 * num / den)
        pos = last = 0
        for e in m:
            if e.tag == "backup":
                pos -= int(e.findtext("duration"))
            elif e.tag == "forward":
                pos += int(e.findtext("duration"))
            elif e.tag == "note":
                d = int(e.findtext("duration") or 0)
                ch = e.find("chord") is not None
                s = last if ch else pos
                if not ch:
                    last = pos
                    pos += d
                if ch or e.find("pitch") is None or e.find("rest") is not None:
                    continue
                target = ms + s * (me - ms) / bar_div
                j = _bis.bisect_left(ticks, target - tol)
                if j >= len(ticks) or ticks[j] > target + tol:
                    continue
                text, syl = marks.pop(ticks[j])
                ticks.pop(j)
                ly = ET.SubElement(e, "lyric", {"number": "1"})
                ET.SubElement(ly, "syllabic").text = syl
                ET.SubElement(ly, "text").text = text
                written += 1
    return written


def _musicxml_true_ties(song):'''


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
    files = ("gui.py", "theory.py", "sys_platform.py", "docs/USER_GUIDE.md", "docs/MAINTAINING.md")
    for f in files:
        if not os.path.exists(f):
            refuse("run this from the repo root (missing %s)" % f)
    if "def _track_is_grand(" not in rd("gui.py")[1] or "never taken for a keyboard" not in rd("gui.py")[1]:
        refuse("build 333 must be applied first.")
    before = {f: rd(f)[1] for f in files}

    edit("sys_platform.py", [('APP_VERSION = "22ze-333"', 'APP_VERSION = "22ze-334"', 'APP_VERSION = "22ze-334"')])

    # ---- theory.py: the pure parts
    crlf, t = get("theory.py")
    if "def place_syllables(" not in t:
        t = t.rstrip("\n") + "\n" + THEORY_CODE
        PENDING["theory.py"] = (crlf, t)

    # ---- gui.py
    edit("gui.py", [
        ("    find_lyrics,\n", "    find_lyrics,\n    place_syllables,\n    lyricmode_text,\n    collect_onsets,\n",
         "    place_syllables,\n"),
        # the bar builder says where each note it writes starts
        ("            build_measure_str.tied_out = set()\n",
         "            build_measure_str.tied_out = set()\n            build_measure_str.piece_ticks = []   # v22ze-334\n",
         "build_measure_str.piece_ticks = []"),
        ('                    mstr_kind.append("staccato" if _sfx == "-." else "note")   # v22ze-265\n',
         '                    mstr_kind.append("staccato" if _sfx == "-." else "note")   # v22ze-265\n'
         '                    build_measure_str.piece_ticks.append(cursor_start + tick if _pi == 0 else None)   # v22ze-334\n',
         "build_measure_str.piece_ticks.append("),
        ("                        marks=None, omarks=None):\n"
         '            """Write a single \\\\absolute voice variable with per-measure time sigs.\n',
         "                        marks=None, omarks=None, onsets_out=None):\n"
         '            """Write a single \\\\absolute voice variable with per-measure time sigs.\n',
         "marks=None, omarks=None, onsets_out=None):"),
        ("                mstr = build_measure_str(mn, ms, tpm)\n",
         "                mstr = build_measure_str(mn, ms, tpm)\n"
         "                if onsets_out is not None:   # v22ze-334: where this bar's notes start, for the words\n"
         "                    collect_onsets(onsets_out, mstr, list(getattr(build_measure_str, \"piece_ticks\", [])))\n",
         "collect_onsets(onsets_out, mstr"),
        # to_ly: switches, UTF-8
        ("    def to_ly(self, path, show_bar_numbers=True, staff_size=16, short_rests=False):\n",
         "    def to_ly(self, path, show_bar_numbers=True, staff_size=16, short_rests=False, lyrics=True,\n"
         "              lyrics_plan=None):\n",
         "lyrics=True,\n              lyrics_plan=None):"),
        ('        with open(path, "w") as f:\n            print(f"[LY] Writing: {path}")\n',
         '        with open(path, "w", encoding="utf-8") as f:   # v22ze-334: LilyPond reads UTF-8\n'
         '            print(f"[LY] Writing: {path}")\n',
         'with open(path, "w", encoding="utf-8") as f:   # v22ze-334'),
        # the singing line's staff
        ('                    write_voice(f, vbase, notes, clef, mmap, _density_map, emit_spacing=True,\n'
         '                                fixed_clef=getattr(tr, "clef_mode", "auto") in ("treble", "bass"),\n'
         '                                marks=_marks_of(tr, "upper") if clef == "treble" else None,   # v22ze-325\n'
         '                                omarks=_octave_of(tr, "upper"))   # v22ze-326\n'
         '                    entry = (\n'
         '                        "    \\\\new Staff \\\\with {\\n"\n'
         '                        \'      instrumentName = #(ms-nm "\' + (_sn := _ly_reg_staff(tr))[0] + \'")\\n\'\n'
         '                        \'      shortInstrumentName = #(ms-sn "\' + _sn[1] + \'")\\n\'\n'
         '                        "    } { \\\\" + vbase + " }"\n'
         '                    )\n',
         '                    _lyr = None   # v22ze-334: the words go under the singing line\n'
         '                    _syl = getattr(getattr(self, "lyrics", None), "syllables", None)\n'
         '                    if getattr(tr, "lyric_voice", False) and _syl:\n'
         '                        _lyr = {"ticks": [], "ok": True, "tied": False}\n'
         '                    write_voice(f, vbase, notes, clef, mmap, _density_map, emit_spacing=True,\n'
         '                                fixed_clef=getattr(tr, "clef_mode", "auto") in ("treble", "bass"),\n'
         '                                marks=_marks_of(tr, "upper") if clef == "treble" else None,   # v22ze-325\n'
         '                                omarks=_octave_of(tr, "upper"),   # v22ze-326\n'
         '                                onsets_out=_lyr)\n'
         '                    _words = []\n'
         '                    if _lyr is not None:\n'
         '                        if not _lyr["ok"]:\n'
         '                            print("[LY] words skipped: the bars could not be matched to the notes")\n'
         '                        else:\n'
         '                            _ent, _placed = place_syllables(_syl, _lyr["ticks"], tpb)\n'
         '                            print("[LY] words: %d of %d syllables placed" % (_placed, len(_syl)))\n'
         '                            if _placed * 10 < len(_syl) * 6:\n'
         '                                print("[LY] words skipped: only %d of %d syllables found a note" % (_placed, len(_syl)))\n'
         '                                _placed = 0\n'
         '                            if _placed:\n'
         '                                _words = lyricmode_text(_ent)\n'
         '                                if lyrics_plan is not None:\n'
         '                                    lyrics_plan.append({"track": ti, "marks": {\n'
         '                                        _lyr["ticks"][k]: e for k, e in enumerate(_ent) if e}})\n'
         '                    if _words and lyrics:\n'
         '                        W(f, vbase + "Words = \\\\lyricmode {")\n'
         '                        for _wl in _words:\n'
         '                            W(f, "  " + _wl)\n'
         '                        W(f, "}\\n")\n'
         '                    _staff_open = (\n'
         '                        "    \\\\new Staff \\\\with {\\n"\n'
         '                        \'      instrumentName = #(ms-nm "\' + (_sn := _ly_reg_staff(tr))[0] + \'")\\n\'\n'
         '                        \'      shortInstrumentName = #(ms-sn "\' + _sn[1] + \'")\\n\'\n'
         '                        "    } ")\n'
         '                    if _words and lyrics:\n'
         '                        entry = (_staff_open + "<<\\n"\n'
         '                                 \'      \\\\new Voice = "\' + vbase + \'" { \\\\\' + vbase + " }\\n"\n'
         '                                 \'      \\\\new Lyrics \\\\lyricsto "\' + vbase + \'" { \\\\\' + vbase + "Words }\\n"\n'
         '                                 "    >>")\n'
         '                    else:\n'
         '                        entry = _staff_open + "{ \\\\" + vbase + " }"\n'
         '                    if lyrics_plan and lyrics_plan[-1].get("track") == ti and "part" not in lyrics_plan[-1]:\n'
         '                        lyrics_plan[-1]["part"] = len(score_entries)   # which staff of the score, counted from 0\n',
         "_lyr = None   # v22ze-334"),
        # MusicXML: the words are added after python-ly has done its part (python-ly drops quoted words and misplaces skips)
        ("def _musicxml_true_ties(song):", GUI_XML, "def _add_musicxml_lyrics("),
        ("                self.song.to_ly(ly_path, short_rests=bool(getattr(self, '_short_rests_var', None) and "
         "self._short_rests_var.get()))   # same generator PDF export uses\n",
         "                _lyr_plan = []   # v22ze-334\n"
         "                self.song.to_ly(ly_path, short_rests=bool(getattr(self, '_short_rests_var', None) and "
         "self._short_rests_var.get()),\n"
         "                                lyrics=False, lyrics_plan=_lyr_plan)   # same generator PDF export uses\n",
         "lyrics=False, lyrics_plan=_lyr_plan)"),
        ("            _fix_musicxml_octave_shift(xml_doc)   # v22ze-245\n            atomic_write(path, xml_doc.write)\n",
         "            _fix_musicxml_octave_shift(xml_doc)   # v22ze-245\n"
         "            for _p in _lyr_plan:   # v22ze-334\n"
         "                _n = _add_musicxml_lyrics(xml_doc, self.song, _p)\n"
         "                print(\"[MusicXML] words written: %d\" % _n)\n"
         "            atomic_write(path, xml_doc.write)\n",
         "_add_musicxml_lyrics(xml_doc, self.song, _p)"),
    ])

    # ET must be importable in gui.py
    crlf, t = get("gui.py")
    if "\nimport xml.etree.ElementTree as ET" not in t and "\nfrom xml.etree import ElementTree as ET" not in t \
            and "import xml.etree.ElementTree as ET\n" not in t:
        edit("gui.py", [("from xml.dom import minidom\n", "from xml.dom import minidom\nimport xml.etree.ElementTree as ET   # v22ze-334\n",
                         "import xml.etree.ElementTree as ET")])

    edit("docs/USER_GUIDE.md", [
        ("Saving the file keeps that order. If no track clearly fits the words, the order is not changed.\n",
         "Saving the file keeps that order. If no track clearly fits the words, the order is not changed.\n"
         "- **Words in print and MusicXML**: the words are printed under the singing line, and **Save as MusicXML** puts them "
         "in the file too. Each syllable goes under the note that starts where the syllable starts; a word of several "
         "syllables gets hyphens; a note with no syllable of its own (a held or repeated note) is left blank. A syllable that "
         "matches no note is left out, and if fewer than six in ten find a note nothing is printed (the words probably belong to another track). The words need the singing line (see above): if the program could not tell which track "
         "sings, nothing is printed.\n",
         "**Words in print and MusicXML**"),
    ])
    edit("docs/MAINTAINING.md", [
        ("Stage 3 (lyrics in print, LilyPond and MusicXML: word\n"
         "to note matching, hyphens, melismas) and stage 4 (typing and editing lyrics, Undo, follow-the-notes) are still to do.\n",
         "Stage 3 DONE (v22ze-334): `Song.to_ly` writes `\\\\new Voice` plus `\\\\new Lyrics \\\\lyricsto` for the `lyric_voice` track.\n"
         "`build_measure_str.piece_ticks` says where each written note starts; `theory.collect_onsets` turns that and the bar text\n"
         "into the note starts LilyPond counts (a note tied from the one before takes no syllable of its own);\n"
         "`theory.place_syllables` gives each syllable the nearest start within a quarter beat; `lyricmode_text` writes the words\n"
         "(`_` for a note with none, `--` inside a word).  MusicXML does NOT use the LilyPond words (python-ly drops quoted\n"
         "words and misplaces skips): `to_ly(lyrics=False, lyrics_plan=[...])` returns where the words go and\n"
         "`_add_musicxml_lyrics` writes `<lyric>` by note position.  If the bars cannot be matched to the notes the words are\n"
         "skipped and the console says so.  Stage 4 (typing and editing lyrics, Undo, follow-the-notes) is still to do.\n",
         "Stage 3 DONE (v22ze-334)"),
    ])
    changed = {f: v for f, v in PENDING.items() if v[1] != before[f]}
    for f, (cr, t) in changed.items():
        wr(f, t, cr)
    test = os.path.join("tests", "test_lyrics_print.py")
    if not os.path.exists(test) or rd(test)[1] != TEST:
        wr(test, TEST, False)
        changed[test] = None
    import py_compile
    for f in ("gui.py", "theory.py", "sys_platform.py", test):
        py_compile.compile(f, doraise=True)
    print("Done." if changed else "Already applied. Nothing changed.")


main()
