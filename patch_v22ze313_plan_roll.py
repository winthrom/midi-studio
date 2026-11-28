"""v22ze-313: docs/MAINTAINING.md records the agreed plan of 2026-11-21: 0.4.2 = the remaining security work + piano roll steps
1 to 3 (view-only default with Undo, hand colours, vertical view); 0.4.3 starts with piano roll steps 4 to 7 (fingering on
the roll).  Also notes that a video-to-hands feature was considered and is not planned.  Docs only.
Run from the repo root:  python3 patch_v22ze313_plan_roll.py
"""
import sys

P = "docs/MAINTAINING.md"

E = [
    ("0.4.1 is tagged. 0.4.2 is the security work and any fixes it requires; the command-line mode and everything else is 0.4.3\n"
     "(decided 2026-11-19).\n",
     "0.4.1 is tagged. 0.4.2 is the security work and any fixes it requires (decided 2026-11-19), plus steps 1 to 3 of the piano\n"
     "roll plan below (decided 2026-11-21). Fixes to a patch are numbered with letters (312a, 312b ...). Remaining security work\n"
     "(about 3 or 4 patches): how `midi_io.py` starts TiMidity, file-path handling, the problem-report zip, broken MIDI files.\n"),
    ("The command-line mode, then the Braille and tactile notes below, then the feature list after them (agreed order).\n",
     "Decided 2026-11-21: 0.4.3 starts with steps 4 to 7 of the piano roll plan (finger numbers, reach check, stylised hand,\n"
     "fingering editing on the roll with the companion file); feature 1 below (Editing fingering) is the same work as step 7.\n"
     "Then the command-line mode, the Braille and tactile notes below, and the feature list after them (agreed order). Which\n"
     "release carries the command line is not yet decided.\n"),
    ("### Cleanup after 0.4.2 (agreed 2026-11-21; not a feature, not security)\n",
     '''### Piano roll plan (agreed 2026-11-21; steps 1 to 3 are in 0.4.2, steps 4 to 7 in 0.4.3)

What the roll does today (read from the code 2026-11-21; Undo not yet confirmed by a test): it shows ONE track in one colour
(a selected note is yellow). A click on an empty spot adds a short (1/16) note; a right-click on a note deletes it; the
toolbar has Select All, Delete, Quantize (raw ticks) and Transpose. None of these is recorded for Undo, and the User Guide
describes the roll as a way of looking only. The maintainer uses it only for viewing.

1. **View-only by default** with an "Edit notes" switch that turns on click-to-add and right-click-to-delete; every roll edit
   goes on the Undo list. (A fix: a stray click must not change the music.) Later, note editing is dropped from the roll
   and the only editing there is fingering (step 7), only while fingering numbers are shown.
2. **Hand colours**: when a file has a right-hand and a left-hand track, an optional "Show both hands" draws both, one
   colour each. Blue for the left hand and orange for the right (not red against green: about 1 man in 12 cannot tell
   those apart; blue and orange also hold up in a black-and-white print). Off by default; the Score is unchanged (the
   grand staff already shows the hands). The selected note keeps a yellow outline.
3. **Vertical view, view-only**: time runs down, the keyboard sits at the bottom, notes fall onto it while playing, keys
   light up; hand colours apply. A second way of drawing the same roll, not a second window. The roll's drawing code
   assumes time runs left to right (`_tx`, `_py`, `_xt`, `_yp`), so this redoes the drawing and the mouse handling.
4. **Finger numbers** on the roll notes and on the keys when played. Carries the "suggestion, check it" caution.
5. **Reach check**: from the finger numbers and key positions, mark notes that need a stretch beyond a comfortable reach
   for a hand-size setting, and awkward moves (thumb under, finger passing over, a hand jump faster than a hand can move
   in the time available). Marks use a shape or outline as well as colour. Reach figures need a public source named in a
   code comment. Compare with the effort cost the fingering search uses: they can disagree, which is the point (check
   what the search really measures before claiming it looks for the least difficult fingering).
6. **Stylised hand** at each strike (five fingertip dots per hand over the keys), shown only as a snapshot at each strike:
   nothing between strikes is known, so no invented in-between movement. The time between strikes is used as a computed
   measure (distance and time available). A smooth, clearly schematic glide is an optional later extra. A drawn,
   realistic hand is not planned. The picture needs the "suggestion, check it" caution because a moving hand looks authoritative.
7. **Fingering editing on the roll**, with the companion file (a MIDI file has nowhere to keep fingering; this is feature 1
   in the list below).

Estimate: about 13 to 20 patches in all (steps 1 to 3 about 5 to 9). The maintainer tests the `dev-build` after steps 1, 2
and 3. Each step also updates the User Guide and adds tests.

**Considered, not planned (2026-11-21): video to hands.** Using a video of the player (own camera over own keyboard, audio for
the notes and timing) to decide which hand played each note, and perhaps the fingers. Reasons: two heavy machine-learning
libraries (audio transcription and hand tracking), larger installers on every platform, needs a straight-down camera
angle, crossing hands confuse trackers, and Separate Hands already does well from the notes alone; typing fingerings is
covered by step 7. Scraping YouTube is out (terms of use and copyright). Reopen if teachers ask. For getting MIDI from
a recording, services such as pianotomidi.app exist (paid, closed, no API, uploads audio, we have not tested it).

### Cleanup after 0.4.2 (agreed 2026-11-21; not a feature, not security)
'''),
]


def main():
    try:
        raw = open(P, "rb").read().decode("utf-8")
    except OSError:
        print("REFUSED: %s not found (run from the repo root). Nothing changed." % P)
        return 1
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    if "### Piano roll plan (agreed 2026-11-21" in t:
        print("Already applied. Nothing changed.")
        return 0
    for i, (o, n) in enumerate(E, 1):
        if t.count(o) != 1:
            print("REFUSED: edit %d: expected text not found exactly once. Nothing changed." % i)
            return 1
    for o, n in E:
        t = t.replace(o, n, 1)
    open(P, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("Applied v22ze-313: MAINTAINING.md has the agreed plan: 0.4.2 = security + piano roll steps 1-3; 0.4.3 = steps 4-7.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
