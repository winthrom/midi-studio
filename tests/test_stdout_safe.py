# Console output (v22ze-339a).  A Windows console or pipe (cp1252) cannot show an arrow; printing one used to raise
# UnicodeEncodeError and stop the LilyPond export.  gui now makes stdout and stderr replace what they cannot show.
# Named to sort after test_gui, which mocks Tk before gui is imported.
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SCRIPT = """
import sys
sys.path.insert(0, %r)
sys.stdout.reconfigure(encoding="cp1252", errors="strict")
sys.stderr.reconfigure(encoding="cp1252", errors="strict")
import gui
print("[LY] RH/LH pair \\u2192 single PianoStaff")
print("\\u2192", file=sys.stderr)
print("OK")
"""


class StdoutSafe(unittest.TestCase):
    def test_arrow_on_a_cp1252_stream(self):
        r = subprocess.run([sys.executable, "-I", "-c", SCRIPT % ROOT], capture_output=True, timeout=120)
        out = r.stdout.decode("cp1252", "replace") + r.stderr.decode("cp1252", "replace")
        self.assertEqual(r.returncode, 0, out)
        self.assertIn("OK", out)


if __name__ == "__main__":
    unittest.main()
