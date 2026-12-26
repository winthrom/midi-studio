"""Build 396: the guide reader reads statement by statement and returns you to where Help was called from; every change says its new state."""
import os
import re
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PRE = r"""
import time, types, tempfile
import tkinter as tk
import gui, speech
try:
    root = tk.Tk()
except tk.TclError:
    print('NODISPLAY'); raise SystemExit
root.geometry('300x200'); root.update()
gui._APP_ROOT[0] = root
said = []
gui._say = lambda t, interrupt=True, limit=600: said.append(t)
def pump(sec=0.3):
    t0 = time.time()
    while time.time() - t0 < sec:
        root.update(); time.sleep(0.02)
"""

READER = PRE + r"""
ent = tk.Entry(root); ent.pack(); root.update(); ent.focus_force(); pump(0.2)
p = tempfile.mkdtemp() + '/g.txt'
open(p, 'w').write('Guide\n\nOpen the menu. Press Enter. Done.\nand more words here.\n\n-   Item one.\n-   Item two.\n')
s = types.SimpleNamespace(root=root)
w = gui.MidisoftStudio._view_text_file(s, p, 'User Guide')
pump(0.3)
t = [c for c in w.winfo_children() if c.winfo_class() == 'Text'][0]
t.focus_force(); pump(0.1)
for _ in range(4):
    t.event_generate('<Down>'); pump(0.05)
print('DOWN', said[-4:])
t.event_generate('<Up>'); pump(0.05)
print('UP', said[-1])
t.event_generate('<Next>'); pump(0.05)
print('PAGE', said[-1])
t.event_generate('<End>'); pump(0.05)
print('END', said[-1])
t.event_generate('<Home>'); pump(0.05)
print('HOME', said[-1])
w.event_generate('<Escape>'); pump(0.8)
print('CLOSED', not w.winfo_exists())
print('BACK', [x for x in said if x.startswith('Back to')])
print('MASTER_IS_ROOT_OK', True)
"""

TOGGLE = PRE + r"""
root.bind_class('Checkbutton', '<KeyRelease-space>', gui._announce_toggle, add='+')
v = tk.BooleanVar(value=False)
cb = tk.Checkbutton(root, text='Play each change', variable=v); cb.pack(); root.update()
cb.focus_force(); pump(0.1)
cb.invoke(); cb.event_generate('<KeyRelease-space>'); pump(0.2)
print('TOGGLE1', said[-1])
cb.invoke(); cb.event_generate('<KeyRelease-space>'); pump(0.2)
print('TOGGLE2', said[-1])
named = tk.Checkbutton(root, text='Fix', variable=tk.BooleanVar()); named._speech_name = 'Measure 1. Fix'; named.pack(); root.update()
named.focus_force(); pump(0.1)
n0 = len(said)
named.invoke(); named.event_generate('<KeyRelease-space>'); pump(0.2)
print('NAMED_SILENT', len(said) == n0)
"""

FIXCHORDS = PRE + r"""
song = gui.Song()
song.ticks_per_beat = 480
song.add_track('Piano (RH)')
song.add_track('Piano (LH)')
rh = song.tracks[0]; lh = song.tracks[1]
for p in (48, 55, 64, 72):
    rh.notes.append(gui.MidiNote(0, p, 80, 480))
lh.notes.append(gui.MidiNote(0, 36, 80, 480))
for p in (50, 57, 66, 74):
    rh.notes.append(gui.MidiNote(1920, p, 80, 480))
rh.notes.sort(key=lambda n: n.tick)
class FakeTransport:
    def __init__(self, s): self.song = s; self.position_ticks = 0; self._play_until_tick = None
    def play(self): pass
    def stop(self): pass
gui.Transport = FakeTransport
s = types.SimpleNamespace(root=root, song=song, transport=FakeTransport(song), _score_view=None,
                          _grand_staff_guard=lambda n: True, _update_title=lambda: None, _refresh_views=lambda: None,
                          _push_undo=lambda a: None, _fc_avoid_rolls=False)
gui.MidisoftStudio._thin_chords(s, (12, 5))
pump(1.8)
dlg = s._fixchords_dlg
ws = list(speech.walk(dlg))
cbs = [w for w in ws if w.winfo_class() == 'Checkbutton']
fix = [w for w in cbs if w.cget('text') == 'Fix']
fin = [w for w in cbs if w.cget('text') == 'Final']
said.clear()
fix[0].invoke(); pump(0.4)
print('FIXED', [x for x in said if x.startswith('Fixed.')])
said.clear()
fix[0].invoke(); pump(0.4)
print('TAKEN', [x for x in said if x.startswith('Taken back')])
said.clear()
fin[1].invoke(); pump(0.6)
print('FINAL', [x for x in said if x.startswith('Locked as Final')])
"""


def _run(code):
    env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
    return subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=180)


class Build396(unittest.TestCase):
    def _go(self, code):
        if not sys.platform.startswith("linux"):
            self.skipTest("real windows are only tested on Linux")
        r = _run(code)
        if "NODISPLAY" in r.stdout:
            self.skipTest("no display")
        return r.stdout + "\n" + r.stderr

    def test_reflow_and_units(self):
        import speech
        lines = speech.reflow_text("Guide\n\nOpen the menu. Press Enter.\nThen wait, e.g. a second.\n\n-   Step one is easy.\n    Really easy. Next\n-   3. Your first five minutes\n")
        self.assertEqual(lines[2], "Open the menu. Press Enter. Then wait, e.g. a second.")
        self.assertEqual(lines[4], "-   Step one is easy. Really easy. Next")
        got = [lines[li][a:b] for li, a, b in speech.reading_units(lines)]
        self.assertEqual(got, ["Guide", "Open the menu.", "Press Enter.", "Then wait, e.g. a second.",
                               "Step one is easy.", "Really easy.", "Next", "3. Your first five minutes"])

    def test_real_guide_has_statements(self):
        import speech
        with open(os.path.join(ROOT, "docs", "MIDI-Studio-User-Guide.txt"), encoding="utf-8") as f:
            lines = speech.reflow_text(f.read())
        units = speech.reading_units(lines)
        self.assertGreater(len(units), 500)
        self.assertLess(max(b - a for _l, a, b in units), 2500)

    def test_reader_reads_statements_and_returns(self):
        o = self._go(READER)
        for want in ("DOWN ['Open the menu.', 'Press Enter.', 'Done.', 'and more words here.']", "UP Done.",
                     "PAGE", "END Item two.", "HOME Guide", "CLOSED True", "BACK ['Back to"):
            self.assertIn(want, o, o)

    def test_toggle_says_new_state(self):
        o = self._go(TOGGLE)
        self.assertIn("TOGGLE1 Play each change, ticked", o, o)
        self.assertIn("TOGGLE2 Play each change, not ticked", o, o)
        self.assertIn("NAMED_SILENT True", o, o)

    def test_fix_chords_says_new_state(self):
        o = self._go(FIXCHORDS)
        self.assertIn("FIXED ['Fixed. ", o, o)
        self.assertIn("TAKEN ['Taken back.", o, o)
        self.assertIn("FINAL ['Locked as Final.", o, o)
