# The learned hand helper (v22ze-369): features, the per-chord limits, moving notes between the staves, and the window choice.
# Every check runs in a separate process (tests/test_gui.py replaces tkinter with a mock for the whole run).  No HANNDS file is used.
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

COMMON = """
import sys
sys.path.insert(0, ROOT)
import gui
TPB = 480
def fail(m):
    print(m); sys.exit(1)
def piece():
    # a right-hand tune above, a left-hand bass line below, one note a beat, all marked as right hand to begin with
    notes = []
    for b in range(24):
        notes.append((b * TPB * 2, 72 + (b * 5) % 9, TPB, 0))
        notes.append((b * TPB * 2, 36 + (b * 3) % 7, TPB, 0))
    return sorted(notes, key=lambda x: (x[0], x[1]))
"""

LOGIC = COMMON + """
notes = piece()
rows, first, last = gui._hl_features(notes, TPB)
if len(rows) != len(notes) or any(len(r) != 30 for r in rows): fail("30 numbers per note")
if len(first) != len(last) or len(first) != 24: fail("one chord group per beat pair: %d" % len(first))
if any(r[5] != 2.0 for r in rows): fail("every chord here holds two notes")
if len({len(gui._HL_MEAN), len(gui._HL_SCALE), len(gui._HL_W)}) != 1 or len(gui._HL_W) != 30: fail("model size")
hands = gui._hand_learned(notes, TPB)
wrong = [(n, h) for n, h in zip(notes, hands) if (h == 1) != (n[1] < 55)]
if wrong: fail("tune right, bass left: %r" % (wrong[:4],))
# a six-note chord that one hand cannot play: no hand may hold more than 5 notes or stretch past 12 semitones
chord = [(0, p, TPB, 0) for p in (48, 52, 55, 60, 64, 67)]
h = gui._hand_learned(chord, TPB, 12, 5)
for hand in (0, 1):
    ps = sorted(n[1] for n, x in zip(chord, h) if x == hand)
    if len(ps) > 5 or (len(ps) > 1 and ps[-1] - ps[0] > 12): fail("limits: hand %d holds %r" % (hand, ps))
h2 = gui._hand_learned(chord, TPB, 12, 3)
for hand in (0, 1):
    if sum(1 for x in h2 if x == hand) > 3: fail("three notes at most per hand")
if gui._hand_learned([], TPB) != [] or gui._hand_learned([(0, 60, TPB, 0)], TPB) != [0]: fail("tiny inputs")
print("OK")
"""

APPLY = COMMON + """
song = gui.Song()
song.ticks_per_beat = TPB
rh = gui.Track(name="Piano (RH)", channel=0, program=0)
lh = gui.Track(name="Piano (LH)", channel=1, program=0)
for (t, p, d, _h) in piece():
    (lh if p >= 55 else rh).notes.append(gui.MidiNote(tick=t, pitch=p, duration=d, velocity=80))   # every note starts in the WRONG staff
song.tracks = [rh, lh]
before = sum(len(t.notes) for t in song.tracks)
gui._hand_learned_apply(song, 0, 1)
after = sum(len(t.notes) for t in song.tracks)
if before != after: fail("notes lost or added: %d -> %d" % (before, after))
if any(n.pitch < 55 for n in song.tracks[0].notes) or any(n.pitch >= 55 for n in song.tracks[1].notes):
    fail("tune should end in the right-hand staff and the bass in the left")
print("OK")
"""

WIRING = """
import os
src = open(os.path.join(ROOT, "gui.py"), encoding="utf-8").read()
for must in ('(4, "Follow the hands, then check each chord with a learned helper (new, try it)")', "if _mode in (1, 2, 3, 4):",
             "if _mode == 4:", "_hand_learned_apply(result, _ri, _li"):
    if src.count(must) != 1: print("missing: " + must); raise SystemExit(1)
print("OK")
"""


def run(script):
    return subprocess.run([sys.executable, "-c", "ROOT = %r\n%s" % (ROOT, script)], capture_output=True, text=True, timeout=120,
                          env=dict(os.environ, MIDI_STUDIO_NO_SOUND="1"))


class LearnedHands(unittest.TestCase):
    def test_features_and_limits(self):
        r = run(LOGIC)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_moves_notes_between_the_staves(self):
        r = run(APPLY)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_window_offers_it_and_separate_hands_runs_it(self):
        r = run(WIRING)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
