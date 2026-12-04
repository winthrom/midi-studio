"""v22ze-341: repo cleanup.  Nothing is deleted from your disk except one stale copy of a script.
- The 45 finished patch scripts (patch_v22ze299 ... 337, 339b, 340) move from the repo root into patches/.
  New patch scripts go straight into patches/ and run from the repo root:  python3 patches/patch_NAME.py
- build_user_guide.py in the repo root was an old copy of docs/dev/build_user_guide.py; it is removed.
- .gitignore: *.csr, *.pfx, *.p12 and *.key are never committed (MIDI-Studio.csr stays on your disk; the commands below
  take it out of the repo with git rm --cached).
- docs/MAINTAINING.md: the patch routine says patches/.
- tests/test_repo_layout.py: no patch script in the root, no certificate request or key tracked by git.
Run from the repo root:  python3 patches/patch_v22ze341_cleanup.py
"""
import sys, os, re, glob, shutil


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


def refuse(msg):
    print("REFUSED: " + msg + "  Nothing changed."); sys.exit(1)


TEST = r'''# Repo layout (v22ze-341): finished patch scripts live in patches/, and nothing that looks like a certificate request or a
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

    def test_no_certificate_request_or_key(self):
        bad = [f for f in tracked() if f.lower().endswith((".csr", ".pfx", ".p12", ".key"))]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
'''


def main():
    for f in ("sys_platform.py", "docs/MAINTAINING.md", ".gitignore"):
        if not os.path.exists(f):
            refuse("run this from the repo root (missing %s)" % f)
    sc, s = rd("sys_platform.py")
    mc, m = rd("docs/MAINTAINING.md")
    ic, ig = rd(".gitignore")
    if 'APP_VERSION = "22ze-341"' in s and not glob.glob("patch_v22ze*.py"):
        print("Already applied. Nothing changed."); return
    if 'APP_VERSION = "22ze-340"' not in s:
        refuse("build 340 must be applied first.")
    old = "- Run from the repo root: `python3 patch_NAME.py`."
    if m.count(old) != 1:
        refuse("MAINTAINING.md anchor not found once.")
    m = m.replace(old, "- Put the script in `patches/` and run it from the repo root: `python3 patches/patch_NAME.py`. (Finished scripts stay\n"
                       "  there; the repo root holds none.)")
    if "*.csr" not in ig:
        ig = ig.rstrip("\n") + "\n\n# Certificate requests and keys never go in the repository (v22ze-341)\n*.csr\n*.pfx\n*.p12\n*.key\n"
    os.makedirs("patches", exist_ok=True)
    moved = 0
    for f in sorted(glob.glob("patch_v22ze*.py")):
        dest = os.path.join("patches", f)
        if os.path.exists(dest):
            refuse("%s already exists" % dest)
        shutil.move(f, dest); moved += 1
    if os.path.exists("build_user_guide.py") and os.path.exists(os.path.join("docs", "dev", "build_user_guide.py")):
        os.remove("build_user_guide.py")
    s = re.sub(r'APP_VERSION = "[^"]*"', 'APP_VERSION = "22ze-341"', s, count=1)
    wr("sys_platform.py", s, sc); wr("docs/MAINTAINING.md", m, mc); wr(".gitignore", ig, ic)
    tp = os.path.join("tests", "test_repo_layout.py")
    if not os.path.exists(tp) or rd(tp)[1] != TEST:
        wr(tp, TEST, False)
    import py_compile
    py_compile.compile("sys_platform.py", doraise=True)
    print("Done. Moved %d patch script(s) into patches/." % moved)


main()
