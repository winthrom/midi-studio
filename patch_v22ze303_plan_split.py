"""v22ze-303: docs/MAINTAINING.md and APP_RELEASE.  0.4.2 = security and the fixes it needs; the command-line mode and everything
else = 0.4.3.  Records the Linux "Help with the browser closed" fault (not yet investigated).  APP_RELEASE goes back to 0.4.2-dev
(0.4.1 is tagged).   Run from the repo root:  python3 patch_v22ze303_plan_split.py   (apply after patch 302)
"""
import re, sys


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


E = [
    ("### 0.4.2 (planned)\n\n0.4.1 is tagged. Next, in this order:\n\n",
     "### 0.4.2 (planned): security and the fixes it needs\n\n"
     "0.4.1 is tagged. 0.4.2 is the security work and any fixes it requires; the command-line mode and everything else is 0.4.3\n"
     "(decided 2026-11-19).\n\n"),
    ("2. **Command-line mode, so a blind person can use the repairs** (accessibility).",
     "2. **Help with the browser closed, Linux (open fault, NOT yet investigated).** On a downloaded Linux copy on Kubuntu, asking\n"
     "   for the User Guide with the browser closed opened the browser, which then said there was no User Guide file in the\n"
     "   temporary folder. On EndeavourOS the guide opened in a new window without trouble. Find out what differs (how the\n"
     "   guide is copied to the temporary folder and how the browser is started) and fix it here. Also still untested: Windows\n"
     "   and macOS with the browser closed.\n\n"
     "### 0.4.3 (planned): the command line and the rest\n\n"
     "The command-line mode, then the Braille and tactile notes below, then the feature list after them (agreed order).\n\n"
     "1. **Command-line mode, so a blind person can use the repairs** (accessibility)."),
    ("3. Braille music file: look into", "2. Braille music file: look into"),
    ("4. Tactile graphics displays (pin grids", "3. Tactile graphics displays (pin grids"),
    ("### After 0.4.1 (agreed order)\n", "### Feature order for 0.4.3 and later (agreed; editing fingering is first)\n"),
]


def main():
    sc, s = rd("sys_platform.py")
    mc, m = rd("docs/MAINTAINING.md")
    if "0.4.3 (planned)" in m:
        print("Already applied. Nothing changed.")
        return 0
    for i, (o, n) in enumerate(E, 1):
        if m.count(o) != 1:
            print("REFUSED: MAINTAINING.md edit %d: expected text not found exactly once (apply patch 302 first?). Nothing changed." % i)
            return 1
    if s.count('APP_RELEASE = "0.4.1"') != 1:
        print("REFUSED: APP_RELEASE is not exactly 0.4.1. Nothing changed.")
        return 1
    for o, n in E:
        m = m.replace(o, n)
    s = s.replace('APP_RELEASE = "0.4.1"', 'APP_RELEASE = "0.4.2-dev"', 1)
    s = re.sub(r'APP_VERSION = "[^"]*"', 'APP_VERSION = "22ze-303"', s, count=1)
    s = re.sub(r'APP_TIMESTAMP = "[^"]*"', 'APP_TIMESTAMP = "2026-11-19"', s, count=1)
    wr("docs/MAINTAINING.md", m, mc); wr("sys_platform.py", s, sc)
    print("Applied v22ze-303: 0.4.2 = security and fixes; 0.4.3 = command line and the rest; APP_RELEASE 0.4.2-dev.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
