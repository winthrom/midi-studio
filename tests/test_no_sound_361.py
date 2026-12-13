"""The test-run switch that keeps tests away from sound devices (v22ze-361).  Runs in a separate process."""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CODE = """
import sys
sys.path.insert(0, ROOT)
import midi_io
if not midi_io.NO_SOUND:
    print("NO_SOUND is not set"); sys.exit(1)
if midi_io.MIDI_OUT_OK:
    print("a MIDI port was opened although no sound was wanted"); sys.exit(1)
print("OK")
"""


class NoSound(unittest.TestCase):
    def test_the_test_runs_open_no_sound_device(self):
        self.assertEqual(os.environ.get("MIDI_STUDIO_NO_SOUND"), "1", "tests/conftest.py sets it for every test run")

    def test_midi_io_starts_without_a_port_when_asked_not_to(self):
        env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
        r = subprocess.run([sys.executable, "-c", "ROOT = %r\n%s" % (ROOT, CODE)], capture_output=True, text=True,
                           timeout=60, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_program_itself_still_starts_its_sound(self):
        with open(os.path.join(ROOT, "midi_io.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn('NO_SOUND = os.environ.get("MIDI_STUDIO_NO_SOUND") == "1"', src)   # only this variable turns it off
        self.assertIn("else:\n    _init_midi()", src)


if __name__ == "__main__":
    unittest.main()
