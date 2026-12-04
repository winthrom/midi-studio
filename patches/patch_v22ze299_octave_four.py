"""v22ze-299: Octave Lines offers a run of FOUR or more fast octave pairs (was eight).  Measured on the seven test files
(after Separate Hands): the two Revolutionary Etude files give 3 and 4 runs (the second gains measures 45-46, 6 pairs);
the two Appassionata movements, Fantaisie-Impromptu, Boogie and the Prelude give none at four; three would start offering short
bass runs in the Prelude, so four it is.   Run from the repo root:  python3 patch_v22ze299_octave_four.py
"""
import re, sys


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


G = [("def _octave_runs(song, rh_i, lh_i, min_strikes=8, max_gap_s=0.2, tick_range=None):",
      "def _octave_runs(song, rh_i, lh_i, min_strikes=4, max_gap_s=0.2, tick_range=None):   # v22ze-299: was 8"),
     ("share (eight or more pairs, five or more a ", "share (four or more pairs, five or more a ")]
D = [("A run is eight or more octave pairs in a row", "A run is four or more octave pairs in a row")]
T = [("        song = _song(gui, 6, gui.Song().ticks_per_beat // 4)\n        self.assertEqual(gui._octave_runs(song, 0, 1), [])\n",
      "        song = _song(gui, 3, gui.Song().ticks_per_beat // 4)\n        self.assertEqual(gui._octave_runs(song, 0, 1), [])\n"),
     ("        song = _song(gui, 10, q, other=[(3 * q, 84, q)])\n        self.assertEqual(gui._octave_runs(song, 0, 1), [])\n",
      "        song = _song(gui, 7, q, other=[(3 * q, 84, q)])   # v22ze-299: three free pairs on each side of the busy note: no run of four\n        self.assertEqual(gui._octave_runs(song, 0, 1), [])\n")]


def main():
    gc, g = rd("gui.py"); uc, u = rd("docs/USER_GUIDE.md"); tc, t = rd("tests/test_octave_lines.py")
    if "min_strikes=4" in g:
        print("Already applied. Nothing changed.")
        return 0
    for name, text, ed in (("gui.py", g, G), ("User Guide", u, D), ("tests/test_octave_lines.py", t, T)):
        for i, (o, n) in enumerate(ed, 1):
            if text.count(o) != 1:
                print("REFUSED: %s edit %d: expected text not found exactly once. Nothing changed." % (name, i))
                return 1
    for o, n in G: g = g.replace(o, n)
    for o, n in D: u = u.replace(o, n)
    for o, n in T: t = t.replace(o, n)
    sc, s = rd("sys_platform.py")
    s = re.sub(r'APP_VERSION = "[^"]*"', 'APP_VERSION = "22ze-299"', s, count=1)
    s = re.sub(r'APP_TIMESTAMP = "[^"]*"', 'APP_TIMESTAMP = "2026-11-17"', s, count=1)
    wr("gui.py", g, gc); wr("docs/USER_GUIDE.md", u, uc); wr("tests/test_octave_lines.py", t, tc); wr("sys_platform.py", s, sc)
    import py_compile
    py_compile.compile("gui.py", doraise=True); py_compile.compile("sys_platform.py", doraise=True)
    print("Applied v22ze-299: Octave Lines offers runs of four or more pairs.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
