# Repo layout (v22ze-341): finished patch scripts live in patches/, and nothing that looks like a certificate request or a
# private key is tracked by git.  Needs git; skipped where there is none (a copy without .git).
import os, shutil, subprocess, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tracked():
    if not shutil.which("git") or not os.path.isdir(os.path.join(ROOT, ".git")):
        raise unittest.SkipTest("no git checkout here")
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        raise unittest.SkipTest("git ls-files failed")
    return out.stdout.split("\n")


class RepoLayout(unittest.TestCase):
    def test_no_patch_scripts_in_the_root(self):
        loose = [f for f in tracked() if f.startswith("patch_") and "/" not in f]
        self.assertEqual(loose, [], "move these into patches/")

    def test_no_patches_folder(self):
        loose = [f for f in tracked() if f.startswith("patches/")]
        self.assertEqual(loose, [], "patch scripts belong in archive/patches/, which git ignores")

    def test_no_certificate_request_or_key(self):
        bad = [f for f in tracked() if f.lower().endswith((".csr", ".pfx", ".p12", ".key"))]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
