"""The macOS and Windows test jobs try a failed window test again (v22ze-365).  Reads .github/workflows/tests.yml; no window."""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _yml():
    with open(os.path.join(ROOT, ".github", "workflows", "tests.yml"), encoding="utf-8") as f:
        return f.read()


class Reruns(unittest.TestCase):
    def test_the_plugin_is_installed_in_the_job(self):
        self.assertIn("pytest-rerunfailures", _yml())

    def test_linux_is_strict_and_the_other_systems_rerun_twice(self):
        s = _yml()
        self.assertIn("--reruns ${{ runner.os == 'Linux' && '0' || '2' }}", s)
        self.assertIn("--reruns-delay 3", s)

    def test_the_workflow_is_valid_yaml(self):
        try:
            import yaml
        except Exception:
            raise unittest.SkipTest("PyYAML is not installed")
        d = yaml.safe_load(_yml())
        self.assertIn("jobs", d)


if __name__ == "__main__":
    unittest.main()
