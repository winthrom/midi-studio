"""v22ze-339: prepare release 0.4.2.
- sys_platform.py: APP_RELEASE = "0.4.2" (no -dev), build 22ze-339, date 2026-12-03.
- release.yml: "What is new in 0.4.1" becomes "What is new in 0.4.2" (no backticks or dollar signs inside the heredoc).
- docs/USER_GUIDE.md: subtitle carries 0.4.2 v339 (the PDF is rebuilt separately: copy it over docs/).
- docs/MAINTAINING.md: opening line, release notes for later: right-click help is planned for 0.4.3.
Run from the repo root:  python3 patch_v22ze339_release_042.py
"""
import sys, os, re


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


def refuse(msg):
    print("REFUSED: " + msg + "  Nothing changed."); sys.exit(1)


NEW = """          **What is new in 0.4.2**

          - Words: a file with lyric events or a karaoke (.kar) file shows its words above the score. View > Lyrics (karaoke) opens a large window that lights the syllable being sung. The words appear in the printed score and in MusicXML, and View > Edit lyrics lets you type or change them (Edit > Undo takes it back). A singing line sits first in the track list, and a Background slider in the Mixer lowers the music behind it.
          - Clefs and octave marks: each track has its own clef, clef marks can be changed by hand in the Score, octave marks (8va, 8vb, 15ma, 15mb) can be added by hand, and the arrow keys move the selected notes.
          - Instrument changes in the middle of a piece are kept, played and saved. The Mixer volumes are saved with the file and follow the volume, expression and pitch bends stored in it.
          - New piano rolls, vertical and horizontal, that redraw much faster. The older roll is gone.
          - Fixes: a drum track is no longer taken for a keyboard (so no false Caution), no false tie between repeated notes across a barline, and the Separate Hands instrument window has its Continue button.
          - Safer: Open checks the file first and refuses one that is too big for the computer; damaged or absurd MIDI files give a plain message; saving writes a temporary file first, so a full disk cannot ruin your old file; other programs are started by full path with a clean environment; the Windows LilyPond download is checked against a known fingerprint; the update address is checked before it is opened. Problem reports can be saved as a zip to send.
          - The User Guide is brought up to date, and on Linux the Help button copies it to Documents/MIDI-Studio so a snap browser can open it.
          - Mac: still not tested by the author. The Mac download is experimental.
"""


def main():
    for f in ("sys_platform.py", ".github/workflows/release.yml", "docs/MAINTAINING.md", "docs/USER_GUIDE.md"):
        if not os.path.exists(f):
            refuse("run this from the repo root (missing %s)" % f)
    sc, s = rd("sys_platform.py")
    hc, h = rd(".github/workflows/release.yml")
    mc, m = rd("docs/MAINTAINING.md")
    gc, g = rd("docs/USER_GUIDE.md")
    if 'APP_RELEASE = "0.4.2"' in s:
        print("Already applied. Nothing changed."); return
    if s.count('APP_RELEASE = "0.4.2-dev"') != 1:
        refuse("APP_RELEASE line not found once.")
    if "def parse_lyric_text(" not in rd("theory.py")[1] or 'APP_VERSION = "22ze-338"' not in s:
        refuse("build 338 (and 337) must be applied first.")
    i = h.index("          **What is new in 0.4.1**")
    j = h.index("          **Windows, easiest:**")
    h = h[:i] + NEW + "\n" + h[j:]
    for o, n in (
        ("build 22ze-300 (0.4.1 ready to release)", "build 22ze-339 (0.4.2 ready to release)"),
        ("### Cleanup after 0.4.2 (agreed 2026-11-21; not a feature, not security)\n",
         "### Right-click help (idea 2026-12-03; for 0.4.3)\n\n"
         "Michael's idea: a real right-click (button 3) on a button or tab opens the User Guide at its section, like F1 does in a\n"
         "window. On Linux Tk draws its own menus, so the same works on menu items (bind `<Button-3>` and `<F1>` on the menu\n"
         "and use `menu.index(\"active\")`; a posted menu holds the keyboard, which is why F1 does nothing there now). On Windows\n"
         "and macOS the menus are the system's and Tk gets no such events, so a menu item cannot do it there; use a \"Guide\" entry\n"
         "at the foot of each menu instead. NOT YET TRIED. Buttons and tabs are ordinary widgets and work everywhere.\n\n"
         "### Cleanup after 0.4.2 (agreed 2026-11-21; not a feature, not security)\n")):
        if m.count(o) != 1:
            refuse("MAINTAINING.md anchor not found once: %r" % o[:50])
        m = m.replace(o, n)
    g = re.sub(r"(?m)^subtitle: .*$", "subtitle: For MIDI Studio 0.4.2 v339", g, count=1)
    s = s.replace('APP_RELEASE = "0.4.2-dev"', 'APP_RELEASE = "0.4.2"', 1)
    s = re.sub(r'APP_VERSION = "[^"]*"', 'APP_VERSION = "22ze-339"', s, count=1)
    s = re.sub(r'APP_TIMESTAMP = "[^"]*"', 'APP_TIMESTAMP = "2026-12-03"', s, count=1)
    wr("sys_platform.py", s, sc); wr(".github/workflows/release.yml", h, hc)
    wr("docs/MAINTAINING.md", m, mc); wr("docs/USER_GUIDE.md", g, gc)
    import py_compile
    py_compile.compile("sys_platform.py", doraise=True)
    print("Done.")


main()
