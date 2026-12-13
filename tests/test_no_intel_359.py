"""Intel Macs are no longer built (v22ze-359).  Reads the workflow files; no window."""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


class NoIntel(unittest.TestCase):
    def test_the_mac_workflow_has_no_intel_job(self):
        s = _read(".github", "workflows", "macos.yml")
        self.assertNotIn("macos-15-intel", s)
        self.assertNotIn("publish-test-intel", s)
        self.assertNotIn("macos-x86_64", s)

    def test_the_apple_silicon_job_is_still_there(self):
        s = _read(".github", "workflows", "macos.yml")
        self.assertIn("runs-on: macos-15", s)
        self.assertIn("publish-test:", s)
        self.assertIn("MIDI-Studio-macos-arm64.zip", s)

    def test_the_workflow_is_valid_yaml(self):
        try:
            import yaml
        except Exception:
            raise unittest.SkipTest("PyYAML is not installed")
        d = yaml.safe_load(_read(".github", "workflows", "macos.yml"))
        self.assertIn("jobs", d)
        self.assertFalse([j for j in d["jobs"] if "intel" in j])

    def test_the_guide_no_longer_offers_an_intel_download(self):
        s = _read("docs", "USER_GUIDE.md")
        self.assertNotIn("MIDI-Studio-macos-intel.zip", s)


if __name__ == "__main__":
    unittest.main()
