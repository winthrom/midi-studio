"""v22ze-300: prepare release 0.4.1.
- sys_platform.py: APP_RELEASE = "0.4.1" (no -dev), build 22ze-300.
- release.yml: a "What's new in 0.4.1" section in the release page text (no backticks or dollar signs inside the heredoc).
- docs/MAINTAINING.md: Done list brought up to date (294 to 299); new to-do lines; the release steps now say to rebuild the PDF.
Rebuild the PDF after applying (python3 docs/dev/build_user_guide.py): its subtitle and footer read the release number from sys_platform.py.
Run from the repo root:  python3 patch_v22ze300_release_041.py
"""
import re, sys


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


WHATS = """          $MACLINE

          **What is new in 0.4.1**

          - Fingering: a new search built from published cost rules, scales fingered by the textbook rule, no numbers on octave pairs.
          - Playing > Octave Lines (two hands)...: suggests splitting fast octave runs between the hands. A suggestion only; Edit > Undo takes it back.
          - Help button and the F1 key in the program's windows, opening the User Guide at the right section.
          - Separate Hands works on keyboard instruments only and asks which one when a file has several. A file that is one track now says it is only drawn on two staves, with a red Caution button on the Score.
          - Two quick notes close together are drawn as two notes, not as one chord, in the Score and in print.
          - Fix File > Quantize: the grid names now mean what they say (1/16 is a sixteenth note). Results differ from 0.4.0, which snapped to a much finer grid. A note snapped onto a barline keeps its length.
          - A faster Score window for long pieces. The User Guide shows its version.

          **Windows, easiest:** download"""

H = [("          $MACLINE\n\n          **Windows, easiest:** download", WHATS)]
M = [("build 22ze-294 (0.4.1 in progress)", "build 22ze-300 (0.4.1 ready to release)"),
     ("PDF carry the build number (293).\n",
      "PDF carry the build number (293); Octave Lines finds runs followed at once by a bass note, honours a Score selection\n"
      "and offers runs of four or more pairs (292, 295, 299); Fix File > Quantize grid names fixed (they were off by a factor\n"
      "of four) and notes snapped onto a barline keep their length (296); two quick notes in one sixteenth slot are drawn as two\n"
      "(297); tablet notes (298); release preparation (300).\n"),
     ("- macOS 3.12 test job:",
      "- Undecided: a notation-only option that draws each note at the beat and keeps the real sounding length underneath, for\n"
      "  performance files (a staccato note draws as a 1/32 now). Rationalize with keep-sound may already do this; check first.\n"
      "- After Quantize at 1/16 about 16 per cent of starts in a performance file (chet1012) stay off the grid, because a note\n"
      "  that would land on another note's slot keeps its time. Changing that rule risks splitting chords between the hands.\n"
      "- macOS 3.12 test job:"),
     ("6. After a release set `APP_RELEASE` back to `X.Y.Z-dev`.\n",
      "6. After a release set `APP_RELEASE` back to `X.Y.Z-dev`.\n"
      "   Before step 2, rebuild the PDF (`python3 docs/dev/build_user_guide.py`) so its subtitle and footer carry the release number.\n")]


def main():
    sc, s = rd("sys_platform.py")
    hc, h = rd(".github/workflows/release.yml")
    mc, m = rd("docs/MAINTAINING.md")
    if 'APP_RELEASE = "0.4.1"' in s:
        print("Already applied. Nothing changed.")
        return 0
    if s.count('APP_RELEASE = "0.4.1-dev"') != 1:
        print("REFUSED: APP_RELEASE line not found once. Nothing changed.")
        return 1
    for name, text, ed in (("release.yml", h, H), ("MAINTAINING.md", m, M)):
        for i, (o, n) in enumerate(ed, 1):
            if text.count(o) != 1:
                print("REFUSED: %s edit %d: expected text not found exactly once (apply patches 294 and 298 first?). Nothing changed." % (name, i))
                return 1
    for o, n in H: h = h.replace(o, n)
    for o, n in M: m = m.replace(o, n)
    s = s.replace('APP_RELEASE = "0.4.1-dev"', 'APP_RELEASE = "0.4.1"', 1)
    s = re.sub(r'APP_VERSION = "[^"]*"', 'APP_VERSION = "22ze-300"', s, count=1)
    s = re.sub(r'APP_TIMESTAMP = "[^"]*"', 'APP_TIMESTAMP = "2026-11-18"', s, count=1)
    wr("sys_platform.py", s, sc); wr(".github/workflows/release.yml", h, hc); wr("docs/MAINTAINING.md", m, mc)
    print("Applied v22ze-300: APP_RELEASE 0.4.1, release page text, plan file. Now rebuild the PDF.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
