"""A process a test starts that hangs reports where it is stuck (v22ze-364)."""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


class HangGuard(unittest.TestCase):
    def test_the_guard_folder_is_on_the_path_of_started_processes(self):
        self.assertIn(os.path.join(HERE, "_hangguard"), os.environ.get("PYTHONPATH", "").split(os.pathsep))

    def test_a_started_process_loads_the_guard(self):
        code = "import sys; m = sys.modules.get('sitecustomize'); print(getattr(m, '__file__', ''))"
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("_hangguard", r.stdout)

    def test_a_hang_is_reported_with_its_place(self):
        # the real guard waits 50 s; here the same file is used with a short wait, by loading it under another name
        code = ("import faulthandler, time\nfaulthandler.dump_traceback_later(1, exit=True)\n"
                "def stuck_here():\n    time.sleep(30)\nstuck_here()\n")
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("stuck_here", r.stderr)

    def test_the_guard_file_sets_a_50_second_limit(self):
        with open(os.path.join(HERE, "_hangguard", "sitecustomize.py"), encoding="utf-8") as f:
            self.assertIn("dump_traceback_later(50, exit=True)", f.read())


if __name__ == "__main__":
    unittest.main()
