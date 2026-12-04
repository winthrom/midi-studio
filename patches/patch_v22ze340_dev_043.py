"""v22ze-340: after the 0.4.2 release the program goes back to a development version, 0.4.3-dev.
- sys_platform.py: APP_RELEASE = "0.4.3-dev", APP_VERSION 22ze-340.
- docs/MAINTAINING.md: the opening line names the new build.
- docs/USER_GUIDE.md: subtitle "0.4.3-dev v340" (the PDF is rebuilt separately: copy it over docs/).
Run from the repo root:  python3 patch_v22ze340_dev_043.py
"""
import sys, os, re


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


def refuse(msg):
    print("REFUSED: " + msg + "  Nothing changed."); sys.exit(1)


def main():
    for f in ("sys_platform.py", "docs/MAINTAINING.md", "docs/USER_GUIDE.md"):
        if not os.path.exists(f):
            refuse("run this from the repo root (missing %s)" % f)
    sc, s = rd("sys_platform.py")
    mc, m = rd("docs/MAINTAINING.md")
    gc, g = rd("docs/USER_GUIDE.md")
    if 'APP_RELEASE = "0.4.3-dev"' in s:
        print("Already applied. Nothing changed."); return
    if s.count('APP_RELEASE = "0.4.2"') != 1:
        refuse('APP_RELEASE = "0.4.2" not found once (is 339 applied?).')
    old = "build 22ze-339 (0.4.2 ready to release)"
    if m.count(old) != 1:
        refuse("MAINTAINING.md opening line not found once.")
    m = m.replace(old, "build 22ze-340 (0.4.3-dev, after release 0.4.2)")
    s = s.replace('APP_RELEASE = "0.4.2"', 'APP_RELEASE = "0.4.3-dev"', 1)
    s = re.sub(r'APP_VERSION = "[^"]*"', 'APP_VERSION = "22ze-340"', s, count=1)
    g = re.sub(r"(?m)^subtitle: .*$", "subtitle: For MIDI Studio 0.4.3-dev v340", g, count=1)
    wr("sys_platform.py", s, sc); wr("docs/MAINTAINING.md", m, mc); wr("docs/USER_GUIDE.md", g, gc)
    import py_compile
    py_compile.compile("sys_platform.py", doraise=True)
    print("Done.")


main()
