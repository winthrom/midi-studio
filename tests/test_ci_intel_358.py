"""The Intel Mac job installs fluid-synth without Homebrew upgrading cmake (v22ze-358).  Reads the workflow; no window."""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _intel():
    with open(os.path.join(ROOT, ".github", "workflows", "macos.yml"), encoding="utf-8") as f:
        txt = f.read()
    return txt[txt.index("  intel:"):]


class IntelFluidsynth(unittest.TestCase):
    def test_fluidsynth_is_installed_before_the_fetch_step_and_without_dependency_handling(self):
        s = _intel()
        a = s.index("brew install --ignore-dependencies fluid-synth")
        self.assertLess(a, s.index("bash packaging/macos/fetch_payload.sh"))
        self.assertIn("grep -vx cmake", s)                                  # cmake is left out of the dependencies it installs
        self.assertIn('HOMEBREW_NO_INSTALL_UPGRADE: "1"', s)

    def test_a_failure_of_that_step_does_not_stop_the_job(self):
        s = _intel()
        i = s.index("brew install $deps")
        block = s[i:s.index("      - name: Fetch payload", i)]
        for line in block.splitlines():
            if line.strip().startswith("brew install"):
                self.assertTrue(line.rstrip().endswith("|| true"), line)

    def test_the_apple_silicon_job_and_the_payload_script_are_untouched(self):
        with open(os.path.join(ROOT, ".github", "workflows", "macos.yml"), encoding="utf-8") as f:
            txt = f.read()
        self.assertNotIn("ignore-dependencies", txt[:txt.index("  intel:")])
        with open(os.path.join(ROOT, "packaging", "macos", "fetch_payload.sh"), encoding="utf-8") as f:
            self.assertIn("brew list fluidsynth >/dev/null 2>&1 || brew install fluidsynth", f.read())

    def test_the_workflow_is_valid_yaml(self):
        try:
            import yaml
        except Exception:
            raise unittest.SkipTest("PyYAML is not installed")
        with open(os.path.join(ROOT, ".github", "workflows", "macos.yml"), encoding="utf-8") as f:
            self.assertIn("jobs", yaml.safe_load(f))


if __name__ == "__main__":
    unittest.main()
