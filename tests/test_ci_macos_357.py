"""The macOS test job's Homebrew step (v22ze-357).  Reads the workflow file; no window."""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _step():
    with open(os.path.join(ROOT, ".github", "workflows", "tests.yml"), encoding="utf-8") as f:
        txt = f.read()
    i = txt.index("name: Install system dependencies (macOS)")
    j = txt.index("    - name:", i + 10)
    return txt[i:j]


class MacBrewStep(unittest.TestCase):
    def test_it_installs_only_portaudio_and_never_fluidsynth(self):
        s = _step()
        self.assertIn("brew install portaudio", s)
        self.assertNotIn("brew install fluidsynth", s)

    def test_it_cannot_upgrade_or_run_long(self):
        s = _step()
        self.assertIn("timeout-minutes: 8", s)
        self.assertIn("continue-on-error: true", s)
        for k in ("HOMEBREW_NO_AUTO_UPDATE", "HOMEBREW_NO_INSTALL_UPGRADE"):
            self.assertIn(k, s)

    def test_the_release_build_still_gets_fluidsynth(self):
        with open(os.path.join(ROOT, "packaging", "macos", "fetch_payload.sh"), encoding="utf-8") as f:
            self.assertIn("brew install fluidsynth", f.read())

    def test_the_workflow_is_valid_yaml(self):
        try:
            import yaml
        except Exception:
            raise unittest.SkipTest("PyYAML is not installed")
        with open(os.path.join(ROOT, ".github", "workflows", "tests.yml"), encoding="utf-8") as f:
            self.assertIn("jobs", yaml.safe_load(f))


if __name__ == "__main__":
    unittest.main()
