#!/usr/bin/env python3
"""Musical theory data and constants."""

import bisect
import re

GM_INSTRUMENTS = [
    "Acoustic Grand Piano",
    "Bright Acoustic Piano",
    "Electric Grand Piano",
    "Honky-tonk Piano",
    "Electric Piano 1",
    "Electric Piano 2",
    "Harpsichord",
    "Clavinet",
    "Celesta",
    "Glockenspiel",
    "Music Box",
    "Vibraphone",
    "Marimba",
    "Xylophone",
    "Tubular Bells",
    "Dulcimer",
    "Drawbar Organ",
    "Percussive Organ",
    "Rock Organ",
    "Church Organ",
    "Reed Organ",
    "Accordion",
    "Harmonica",
    "Tango Accordion",
    "Nylon Guitar",
    "Steel Guitar",
    "Jazz Guitar",
    "Clean Guitar",
    "Muted Guitar",
    "Overdriven Guitar",
    "Distortion Guitar",
    "Guitar Harmonics",
    "Acoustic Bass",
    "Finger Bass",
    "Pick Bass",
    "Fretless Bass",
    "Slap Bass 1",
    "Slap Bass 2",
    "Synth Bass 1",
    "Synth Bass 2",
    "Violin",
    "Viola",
    "Cello",
    "Contrabass",
    "Tremolo Strings",
    "Pizzicato Strings",
    "Orchestral Harp",
    "Timpani",
    "String Ensemble 1",
    "String Ensemble 2",
    "Synth Strings 1",
    "Synth Strings 2",
    "Choir Aahs",
    "Voice Oohs",
    "Synth Voice",
    "Orchestra Hit",
    "Trumpet",
    "Trombone",
    "Tuba",
    "Muted Trumpet",
    "French Horn",
    "Brass Section",
    "Synth Brass 1",
    "Synth Brass 2",
    "Soprano Sax",
    "Alto Sax",
    "Tenor Sax",
    "Baritone Sax",
    "Oboe",
    "English Horn",
    "Bassoon",
    "Clarinet",
    "Piccolo",
    "Flute",
    "Recorder",
    "Pan Flute",
    "Blown Bottle",
    "Shakuhachi",
    "Whistle",
    "Ocarina",
    "Square Lead",
    "Sawtooth Lead",
    "Calliope Lead",
    "Chiff Lead",
    "Charang Lead",
    "Voice Lead",
    "Fifths Lead",
    "Bass+Lead",
    "New Age Pad",
    "Warm Pad",
    "Polysynth Pad",
    "Choir Pad",
    "Bowed Pad",
    "Metallic Pad",
    "Halo Pad",
    "Sweep Pad",
    "Rain FX",
    "Soundtrack FX",
    "Crystal FX",
    "Atmosphere FX",
    "Brightness FX",
    "Goblins FX",
    "Echoes FX",
    "Sci-fi FX",
    "Sitar",
    "Banjo",
    "Shamisen",
    "Koto",
    "Kalimba",
    "Bagpipe",
    "Fiddle",
    "Shanai",
    "Tinkle Bell",
    "Agogo",
    "Steel Drums",
    "Woodblock",
    "Taiko Drum",
    "Melodic Tom",
    "Synth Drum",
    "Reverse Cymbal",
    "Guitar Fret Noise",
    "Breath Noise",
    "Seashore",
    "Bird Tweet",
    "Telephone Ring",
    "Helicopter",
    "Applause",
    "Gunshot",
]

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

_KEY_SIG_TO_LY = {
    "C": ("c", "major"),
    "G": ("g", "major"),
    "D": ("d", "major"),
    "A": ("a", "major"),
    "E": ("e", "major"),
    "B": ("b", "major"),
    "F#": ("fis", "major"),
    "C#": ("cis", "major"),
    "F": ("f", "major"),
    "Bb": ("bes", "major"),
    "Eb": ("ees", "major"),
    "Ab": ("aes", "major"),
    "Db": ("des", "major"),
    "Gb": ("ges", "major"),
    "Cb": ("ces", "major"),
    "Am": ("a", "minor"),
    "Em": ("e", "minor"),
    "Bm": ("b", "minor"),
    "F#m": ("fis", "minor"),
    "C#m": ("cis", "minor"),
    "G#m": ("gis", "minor"),
    "D#m": ("dis", "minor"),
    "A#m": ("ais", "minor"),
    "Dm": ("d", "minor"),
    "Gm": ("g", "minor"),
    "Cm": ("c", "minor"),
    "Fm": ("f", "minor"),
    "Bbm": ("bes", "minor"),
    "Ebm": ("ees", "minor"),
    "Abm": ("aes", "minor"),
}

_KEY_ACCIDENTAL_COUNT = {
    ("c", "major"): 0,
    ("g", "major"): 1,
    ("d", "major"): 2,
    ("a", "major"): 3,
    ("e", "major"): 4,
    ("b", "major"): 5,
    ("fis", "major"): 6,
    ("cis", "major"): 7,
    ("f", "major"): -1,
    ("bes", "major"): -2,
    ("ees", "major"): -3,
    ("aes", "major"): -4,
    ("des", "major"): -5,
    ("ges", "major"): -6,
    ("ces", "major"): -7,
    ("a", "minor"): 0,
    ("e", "minor"): 1,
    ("b", "minor"): 2,
    ("fis", "minor"): 3,
    ("cis", "minor"): 4,
    ("gis", "minor"): 5,
    ("dis", "minor"): 6,
    ("ais", "minor"): 7,
    ("d", "minor"): -1,
    ("g", "minor"): -2,
    ("c", "minor"): -3,
    ("f", "minor"): -4,
    ("bes", "minor"): -5,
    ("ees", "minor"): -6,
    ("aes", "minor"): -7,
}

_SHARP_ORDER_LETTERS = [3, 0, 4, 1, 5, 2, 6]
_FLAT_ORDER_LETTERS = [6, 2, 5, 1, 4, 0, 3]


def key_sig_to_ly(key_str):
    """Convert MIDI key_signature to LilyPond (tonic, mode) pair."""
    return _KEY_SIG_TO_LY.get(key_str, ("c", "major"))


def key_sig_accidentals(key_str):
    """Return (n_sharps, n_flats) for a MIDI key_signature string."""
    tonic, mode = key_sig_to_ly(key_str)
    count = _KEY_ACCIDENTAL_COUNT.get((tonic, mode), 0)
    return (count, 0) if count > 0 else (0, -count)


# ---- v22ze-328: lyrics (read from a MIDI file's lyric events or karaoke .kar words) ------------------------------------
MAX_LYRIC_EVENTS = 20000      # lyric events read from one file; the file itself keeps every one when it is saved
MAX_LYRIC_TEXT = 200          # characters read from one lyric event


class Lyrics:
    """The words of a piece, read only.  syllables = [(tick, text, joined, newline)]: `joined` means the next syllable
    continues the same word (no space after this one); `newline` means a new line of words starts here."""

    def __init__(self):
        self.syllables = []
        self.track = None          # which track of the file held them (0 = the first)
        self.track_name = ""
        self.kind = "lyrics"       # "lyrics" (FF 05 events) or "text" (karaoke .kar words in text events)
        self.encoding = "ascii"
        self.total = 0             # lyric events in the file
        self.limited = False
        self.clipped = 0           # events longer than MAX_LYRIC_TEXT

    def summary(self):
        s = "%d syllables" % len(self.syllables)
        if self.track_name:
            s += " (" + self.track_name + ")"
        if self.limited:
            s += ". This file has %d lyric events; only the first %d are shown. The file itself keeps all of them" % (
                self.total, MAX_LYRIC_EVENTS)
        return s


def decode_lyric_texts(texts):
    """mido reads text events as Latin-1, which keeps the original bytes.  Work out which encoding the file really used
    (UTF-8, then Shift-JIS when it reads as Japanese, then Windows-1252; otherwise Latin-1 as read) and decode every event.  Returns (texts, name)."""
    import codecs
    raws = []
    for t in texts:
        try:
            raws.append(t.encode("latin-1"))
        except UnicodeEncodeError:
            return list(texts), "as read"
    allb = b"".join(raws)
    if all(b < 128 for b in allb):
        return list(texts), "ascii"
    def _plausible(enc, txt):        # Shift-JIS bytes also decode as Windows-1252 (as "\u201a\u00a0"), so Shift-JIS must look like Japanese
        if enc != "shift_jis":
            return True
        hi = [ch for ch in txt if ord(ch) > 127]
        jp = [ch for ch in hi if 0x3000 <= ord(ch) <= 0x30FF or 0x4E00 <= ord(ch) <= 0x9FFF or 0xFF00 <= ord(ch) <= 0xFFEF]
        return bool(hi) and len(jp) * 2 >= len(hi)
    for enc in ("utf-8", "shift_jis", "cp1252"):
        try:
            if not _plausible(enc, allb.decode(enc)):
                continue
        except UnicodeDecodeError:
            continue
        dec = codecs.getincrementaldecoder(enc)(errors="replace")   # a character may be split between two events
        out = [dec.decode(r, final=False) for r in raws]
        if out:
            out[-1] += dec.decode(b"", final=True)
        return out, enc
    return list(texts), "latin-1"


def find_lyrics(streams):
    """streams: [(track index, [(tick, "lyrics" or "text", text), ...])].  Lyric events (type "lyrics") win; a karaoke file
    (a text event starting "@K") holds its words in text events.  The track with the most such events is used.  Returns
    Lyrics or None."""
    best = None
    for ti, evs in streams:
        n = sum(1 for e in evs if e[1] == "lyrics")
        if n and (best is None or n > best[0]):
            best = (n, ti, "lyrics")
    def _word_text(t):
        return not (t.startswith("@") or t.startswith("Composer:") or t.startswith("Saved by MIDI Studio"))
    if best is None and any(k == "text" and t.startswith("@K") for _ti, evs in streams for _t, k, t in evs):
        for ti, evs in streams:
            n = sum(1 for _t, k, t in evs if k == "text" and _word_text(t))
            if n and (best is None or n > best[0]):
                best = (n, ti, "text")
    if best is None:
        return None
    _n, ti, kind = best
    evs = []
    for tk, tx_kind, tx in dict(streams)[ti]:
        if tx_kind == kind and (kind == "lyrics" or _word_text(tx)):
            evs.append((tk, tx))
    evs.sort(key=lambda e: e[0])
    ly = Lyrics()
    ly.track, ly.kind, ly.total = ti, kind, len(evs)
    if len(evs) > MAX_LYRIC_EVENTS:
        ly.limited = True
        evs = evs[:MAX_LYRIC_EVENTS]
    texts, ly.encoding = decode_lyric_texts([e[1] for e in evs])
    syl, pending = [], True
    def _word_end():
        if syl:
            t, x, _j, nl = syl[-1]
            syl[-1] = (t, x, False, nl)
    for (tick, _raw), text in zip(evs, texts):
        if len(text) > MAX_LYRIC_TEXT:
            text = text[:MAX_LYRIC_TEXT]
            ly.clipped += 1
        parts = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        for i, part in enumerate(parts):
            if i > 0:
                pending = True
            if part[:1] in ("/", "\\"):          # karaoke: "/" starts a paragraph, "\" a line
                pending = True
                part = part[1:]
            if part == "":
                continue
            core = part.strip(" ")
            if part.startswith(" "):
                _word_end()
            if core in ("", "`"):                # only a space, or the hold marker: no word, but the last word ends
                _word_end()
                continue
            joined = not (part.endswith(" ") or part.endswith("_"))
            syl.append((tick, core.replace("_", " "), joined, pending))
            pending = False
    ly.syllables = syl
    return ly if syl else None


# ---- v22ze-329: karaoke lines -----------------------------------------------------------------------------------------
KARAOKE_LINE_CHARS = 36


def karaoke_lines(lyrics, max_chars=KARAOKE_LINE_CHARS):
    """The lines to show: [(first syllable, one past the last)].  The file's own line breaks are kept; a line longer than
    max_chars is cut between words, and a word longer than that (a file without spaces) between syllables."""
    syl = lyrics.syllables if lyrics else []
    out = []
    start, length, i = 0, 0, 0
    while i < len(syl):
        j = i + 1                                        # the word starting here is syl[i:j]
        while j < len(syl) and syl[j - 1][2] and not syl[j][3]:
            j += 1
        word = sum(len(s[1]) for s in syl[i:j])
        if i > start and (syl[i][3] or length + 1 + word > max_chars):
            out.append((start, i))
            start, length = i, 0
        if word > max_chars:
            for k in range(i, j):
                n = len(syl[k][1])
                if k > start and length + n > max_chars:
                    out.append((start, k))
                    start, length = k, 0
                length += n
        else:
            length += word + (1 if length else 0)
        i = j
    if syl:
        out.append((start, len(syl)))
    return out


def karaoke_pieces(lyrics, line):
    """The text of each syllable of a line (from karaoke_lines), with a space after it where a word ends."""
    first, end = line
    syl = lyrics.syllables
    return [syl[k][1] + ("" if syl[k][2] or k == end - 1 else " ") for k in range(first, end)]


def karaoke_current(ticks, tick):
    """The syllable being sung at `tick` (`ticks` = the syllables' start times, in order), or -1 before the first."""
    return bisect.bisect_right(ticks, tick) - 1


# ---- v22ze-329: singing voice, NOT BUILT YET --------------------------------------------------------------------------
class VoiceStub:
    """Where a singing voice will plug in, once the lyrics stages are proven.  Nothing is sung and nothing is shown.
    start() and stop() are called by playback (gui.Transport); stop() may be called from the playback thread, so a real
    voice must not touch the window from it."""
    available = False

    def start(self, song, tick):
        """Playback begins at `tick`; song.lyrics holds the words (or None)."""

    def stop(self):
        """Playback has ended or was stopped."""

    def export_for_singing(self, song, path):
        """Write the melody and words for an outside singing program."""
        raise NotImplementedError("singing is not built yet")


VOICE = VoiceStub()


# ---- v22ze-330: which track sings the words ---------------------------------------------------------------------------
_VOICE_NAME = re.compile(r"\b(vocals?|voice|vox|sing\w*|melody|solo|lead|soprano|alto|tenor|baritone)\b", re.I)
_HAND_NAME = re.compile(r"\b(right|left|rh|lh)\b", re.I)
_KEYBOARD = frozenset(range(0, 8)) | frozenset(range(16, 24))


def find_voice_track(syllable_ticks, tracks, ticks_per_beat):
    """The index of the track that sings the words, or None when no track clearly does.
    tracks: [(name, program, channel, [note start ticks])].  A singing line is (mostly) one note at a time, and its notes
    start where the syllables do.  Maintainer's judgment, not a published method."""
    syl = sorted(set(syllable_ticks))
    if len(syl) < 4:
        return None
    tol = max(1, ticks_per_beat // 8)

    def _near(ticks, t):
        i = bisect.bisect_left(ticks, t - tol)
        return i < len(ticks) and ticks[i] <= t + tol

    best = None
    for i, (name, program, channel, starts) in enumerate(tracks):
        on = sorted(set(starts))
        if channel == 9 or not on or len(on) < 0.8 * len(starts):          # drums, empty, or mostly chords
            continue
        named = bool(_VOICE_NAME.search(name or "")) and "piano" not in (name or "").lower()
        if not named:
            if _HAND_NAME.search(name or ""):
                continue
            if program in _KEYBOARD:       # could be a piano's right hand: only if two other piano tracks remain
                others = sum(1 for k, t in enumerate(tracks) if k != i and t[3] and t[2] != 9 and t[1] in _KEYBOARD)
                if others == 1:
                    continue
        recall = sum(1 for t in syl if _near(on, t)) / float(len(syl))
        precision = sum(1 for t in on if _near(syl, t)) / float(len(on))
        f = 2 * recall * precision / (recall + precision) if recall + precision else 0.0
        if recall < 0.5 or f < (0.35 if named else 0.6):
            continue
        score = f + (0.15 if named else 0.0)
        if best is None or score > best[0]:
            best = (score, i)
    return None if best is None else best[1]


# ---- v22ze-331: the file's volume, expression and pitch bends ---------------------------------------------------------
def volume_reference(events):
    """The loudest channel volume (controller 7) a track's events set, or None when they set none."""
    values = [e.msg.value for e in events if e.msg.type == "control_change" and e.msg.control == 7]
    return max(values) if values else None


def scaled_volume(value, level, reference):
    """The volume to send where the file says `value`, for a track whose slider stands at `level` (its loudest level)."""
    if not reference:
        return level
    return max(0, min(127, int(round(value * level / float(reference)))))


def playback_controls(events):
    """[(tick, kind, value)] in order: "vol" (controller 7), "expr" (11), "bend" (-8192..8191) and "range" (the bend
    range in semitones: controller 6 while registered parameter 0,0 is selected)."""
    out = []
    msb = lsb = None
    for e in sorted(events, key=lambda e: e.tick):
        m = e.msg
        if m.type == "pitchwheel":
            out.append((e.tick, "bend", m.pitch))
        elif m.type == "control_change":
            if m.control == 7:
                out.append((e.tick, "vol", m.value))
            elif m.control == 11:
                out.append((e.tick, "expr", m.value))
            elif m.control == 101:
                msb = m.value
            elif m.control == 100:
                lsb = m.value
            elif m.control in (98, 99):          # a maker's own parameter is selected: controller 6 is not the range
                msb = lsb = None
            elif m.control == 6 and msb == 0 and lsb == 0:
                out.append((e.tick, "range", m.value))
    return out


def chase_controls(controls, tick):
    """{kind: value} in force just before `tick`."""
    return {kind: value for t, kind, value in controls if t < tick}


def background_level(base, percent):   # v22ze-332
    """A background track's level when the background is held at `percent` of its own level."""
    return max(0, min(127, int(round(base * percent / 100.0))))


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


# ---- v22ze-336: instrument changes inside a piece -----------------------------------------------------------------------
def program_changes(events):
    """[(tick, program)] of the instrument changes among a track's events, in time order (two at one tick keep their
    order in the file, so the last one wins)."""
    out = [(e.tick, e.msg.program) for e in events if getattr(e.msg, "type", "") == "program_change"]
    out.sort(key=lambda x: x[0])
    return out


def program_at(events, first, tick):
    """The instrument in force at `tick`: the last change at or before it, else `first` (the opening instrument)."""
    prog = first
    for t, p in program_changes(events):
        if t > tick:
            break
        prog = p
    return prog


# ---- v22ze-337: editing lyrics ----------------------------------------------------------------------------------------
def track_onsets(note_ticks, ticks_per_beat):
    """Where the notes of one line start: the sorted ticks, notes that start together (a chord) counting once."""
    tol = max(1, ticks_per_beat // 16)
    out = []
    for t in sorted(note_ticks):
        if not out or t - out[-1] > tol:
            out.append(t)
    return out


def placed_syllables(syllables, onset_ticks, ticks_per_beat):
    """Like place_syllables (same matching), but each entry is (text, joined, newline) so the words can be written out
    again.  Returns (entries, placed)."""
    on = list(onset_ticks)
    tol = max(1, ticks_per_beat // 4)
    entries = [None] * len(on)
    ptr = placed = 0
    for tick, text, joined, nl in sorted(syllables, key=lambda s: s[0]):
        j = bisect.bisect_left(on, tick, lo=ptr)
        best = None
        for k in (j - 1, j):
            if ptr <= k < len(on) and abs(on[k] - tick) <= tol:
                if best is None or abs(on[k] - tick) < abs(on[best] - tick):
                    best = k
        if best is None:
            continue
        entries[best] = (text, joined, nl)
        ptr = best + 1
        placed += 1
    return entries, placed


def lyric_text_for_notes(syllables, onset_ticks, ticks_per_beat):
    """The words laid out note by note for the editing box: a hyphen after a syllable that the next one continues, _ for a
    note with no syllable of its own, a new line where a line of words starts.  Returns (text, left_out) where left_out is
    how many syllables sit on no note and so are not shown."""
    entries, placed = placed_syllables(syllables, onset_ticks, ticks_per_beat)
    out, glue = [], False
    for e in entries:
        if e is None:
            tok, joined, nl = "_", False, False
        else:
            text, joined, nl = e
            tok = text.replace("-", "\\-").replace(" ", "_")
            if joined:
                tok += "-"
        if nl and out:
            out.append("\n")
        elif out and out[-1] != "\n" and not (glue and e is not None):
            out.append(" ")
        out.append(tok)
        glue = bool(e is not None and joined)
    return "".join(out), len(syllables) - placed


def parse_lyric_text(text):
    """The editing box -> [(kind, text, joined, newline)], kind "syl" or "hold".  A space separates words; - splits a word
    into syllables (a hyphen at the end of a word means the next word continues it); a lone _ is a note that holds the
    syllable before it; _ inside a word is a space; \\- is a real hyphen; each new line starts a new line of words."""
    items, pending = [], True
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        toks = line.split()
        if not toks:
            continue
        for tok in toks:
            if tok == "_":
                items.append(("hold", "", False, False))
                continue
            raw = tok.replace("\\-", "\x00")
            trailing = raw.endswith("-")
            parts = [p.replace("\x00", "-").replace("_", " ") for p in raw.split("-")]
            parts = [p for p in parts if p.strip() != ""]
            for i, p in enumerate(parts):
                items.append(("syl", p, (i < len(parts) - 1) or trailing, pending))
                pending = False
        pending = True
    for k in range(len(items) - 1, -1, -1):          # the last syllable ends its word
        if items[k][0] == "syl":
            items[k] = ("syl", items[k][1], False, items[k][3])
            break
    return items


def fit_lyrics(items, onset_ticks):
    """Lay parse_lyric_text items on the notes in order: a syllable takes the next note, a hold passes one.  Returns
    (syllables, extra, notes_left): syllables = [(tick, text, joined, newline)]; extra = syllables with no note left;
    notes_left = notes after the last item."""
    syl, k, extra = [], 0, 0
    for kind, text, joined, nl in items:
        if k >= len(onset_ticks):
            if kind == "syl":
                extra += 1
            continue
        if kind == "syl":
            syl.append((onset_ticks[k], text, joined, nl))
        k += 1
    return syl, extra, max(0, len(onset_ticks) - k)


def lyric_event_text(text, joined, newline):
    """The text of the lyric event that holds one syllable: a space after it when the word ends, a backslash before it
    when a line of words starts (the karaoke way, which find_lyrics reads back)."""
    return ("\\" if newline else "") + text + ("" if joined else " ")
