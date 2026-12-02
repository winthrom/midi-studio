# Lyrics in the printed score and the MusicXML export (v22ze-334).  Files are written to a temporary folder.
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
