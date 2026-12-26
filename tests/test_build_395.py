"""Build 395: Fix Chords by keyboard and ear."""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CODE = r"""
import time, types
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
gui.messagebox.showinfo = lambda *a, **k: said.append('BOX ' + str(a[1]))
song = gui.Song()
song.ticks_per_beat = 480
rh = song.add_track('Piano (RH)')
lh = song.add_track('Piano (LH)')
rh = song.tracks[0]; lh = song.tracks[1]
# one right-hand chord C3..C5 (24 semitones, too wide) at measure 1, a narrow left hand note, and a second chord later
for p in (48, 55, 64, 72):
    rh.notes.append(gui.MidiNote(0, p, 80, 480))
lh.notes.append(gui.MidiNote(0, 36, 80, 480))
for p in (50, 57, 66, 74):
    rh.notes.append(gui.MidiNote(1920, p, 80, 480))
rh.notes.sort(key=lambda n: n.tick)
played = []
class FakeTransport:
    def __init__(self, s): self.song = s; self.position_ticks = 0; self._play_until_tick = None
    def play(self): played.append((self.song, self.position_ticks, self._play_until_tick))
    def stop(self): pass
gui.Transport = FakeTransport
s = types.SimpleNamespace(root=root, song=song, transport=FakeTransport(song), _score_view=None,
                          _grand_staff_guard=lambda n: True, _update_title=lambda: None, _refresh_views=lambda: None,
                          _push_undo=lambda a: None, _fc_avoid_rolls=False)
gui.MidisoftStudio._thin_chords(s, (12, 5))
def pump(sec=0.3):
    t0 = time.time()
    while time.time() - t0 < sec:
        root.update(); time.sleep(0.02)
pump(1.8)
dlg = s._fixchords_dlg
ws = list(speech.walk(dlg))
btn = {w.cget('text'): w for w in ws if w.winfo_class() == 'Button'}
print('BUTTONS', sorted(btn))
print('OPENING', [x for x in said if 'still open' in x])
cbs = [w for w in ws if w.winfo_class() == 'Checkbutton']
fix = [w for w in cbs if w.cget('text') == 'Fix']
print('FIX_COUNT', len(fix))
print('NAME', speech.describe_widget(fix[0])[:90])
mbs = [w for w in ws if w.winfo_class() == 'Menubutton']
print('MENU_NAME', speech.describe_widget(mbs[0])[:70] if mbs else None)
# focus chooses the line
fix[1].focus_force(); root.update(); pump(0.2)
print('SELECTED', 'Measure 2' in speech.describe_widget(fix[1]), [e['bar'] for e in []])
# Hear original = chord alone
fix[0].focus_force(); pump(0.1)
btn['Hear original'].invoke(); pump(0.1)
song0, pos, stop = played[-1]
print('ORIG_NOTES', sorted(n.pitch for t in song0.tracks for n in t.notes), pos <= 0 + 0, stop > pos)
# tick Fix (leave out/move), then hear changed
fix[0].invoke(); pump(2.2)
print('AFTER_FIX_SAID', [x for x in said if x.startswith('Changed') or x.startswith('Done')])
n_before = len(played)
btn['Hear changed'].invoke(); pump(0.1)
song1, pos, stop = played[-1]
print('CHANGED_NOTES', sorted(n.pitch for t in song1.tracks for n in t.notes))
print('CONTEXT_EXISTS', 'Hear in context' in btn)
print('PLAYEACH', any(w.winfo_class() == 'Checkbutton' and w.cget('text') == 'Play each change' for w in ws))
"""


class Build395(unittest.TestCase):
    def _go(self):
        if not sys.platform.startswith("linux"):
            self.skipTest("real windows are only tested on Linux")
        env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
        r = subprocess.run([sys.executable, "-c", CODE], cwd=ROOT, env=env, capture_output=True, text=True, timeout=180)
        if "NODISPLAY" in r.stdout:
            self.skipTest("no display")
        return r.stdout + "\n" + r.stderr

    def test_fix_chords_window(self):
        o = self._go()
        for want in ("'Hear in context'", "'Hear original'", "'Hear changed'", "lines, 2 still open", "FIX_COUNT 2",
                     "NAME Measure 1, right hand, 4 notes, chord 1. Fix.", "MENU_NAME Measure 1, right hand, 4 notes, chord 1. Change, menu button",
                     "SELECTED True", "CONTEXT_EXISTS True", "PLAYEACH True"):
            self.assertIn(want, o, o)

    def test_original_chord_alone(self):
        o = self._go()
        self.assertIn("ORIG_NOTES [36, 48, 55, 64, 72]", o, o)

    def test_chord_only_song_helper(self):
        import gui
        song = gui.Song()
        song.ticks_per_beat = 480
        song.add_track("A")
        song.add_track("B")
        song.add_track("C")
        a, b, c = song.tracks[-3:]
        a.notes = [gui.MidiNote(0, 60, 80, 480), gui.MidiNote(1000, 62, 80, 480)]
        b.notes = [gui.MidiNote(5, 40, 80, 100)]
        c.notes = [gui.MidiNote(0, 90, 80, 480)]
        n = len(song.tracks)
        ts, stop = gui._chord_only_song(song, song.tracks, (n - 3, n - 2), -20, 20)
        got = sorted(x.pitch for t in ts.tracks for x in t.notes)
        self.assertEqual(got, [40, 60])
        self.assertTrue(20 < stop <= 20 + 2 * 480 + 1)
        self.assertEqual(sorted(x.pitch for x in a.notes), [60, 62])   # the song itself is untouched
