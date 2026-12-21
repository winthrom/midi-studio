"""The version string has the form 22ze-<build number> and is not older than the newest build test."""
import glob
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Version(unittest.TestCase):
    def test_version_is_not_behind_the_builds(self):
        import sys_platform
        m = re.match(r"^22ze-(\d+)$", sys_platform.APP_VERSION)
        self.assertTrue(m, sys_platform.APP_VERSION)
        newest = 0
        for p in glob.glob(os.path.join(ROOT, "tests", "test_*_[0-9][0-9][0-9].py")):
            newest = max(newest, int(re.search(r"_(\d{3})\.py$", p).group(1)))
        self.assertGreaterEqual(int(m.group(1)), newest, "bump APP_VERSION in sys_platform.py with every build")
