"""v22ze-301: a rolling "dev-build" pre-release, like the existing "mac-test" one, for Windows and Linux.
Every push to main that builds well updates it with MIDI-Studio-Setup.exe, MIDI-Studio-windows-x64.zip,
MIDI-Studio-x86_64.AppImage and the current User Guide PDF, and says in its text that the build is untested and not for
everyday use.  Public repository: anyone can open  https://github.com/winthrom/midi-studio/releases/tag/dev-build
- windows.yml and linux.yml each get a "publish-dev" job (push to main only; a failure does not turn the commit red).
- release.yml: the Windows and Linux caller jobs now allow contents: write (a called workflow that asks for it makes the
  whole release workflow invalid otherwise; the new jobs are skipped on tags).
- docs/MAINTAINING.md: one paragraph.
Run from the repo root:  python3 patch_v22ze301_dev_build.py
"""
import re, sys


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


NOTES = ('NOTES="Development build (untested, not for everyday use) from commit ${GITHUB_SHA::7}, $(date -u +%Y-%m-%d). '
         'This is the program as it is being worked on and it may have faults. For everyday use download the latest release instead. '
         'Windows: MIDI-Studio-Setup.exe (install) or MIDI-Studio-windows-x64.zip (no install). Linux: MIDI-Studio-x86_64.AppImage. '
         'The User Guide PDF is the current one. Windows shows unknown publisher because the build is not signed. '
         'This page is replaced by each newer good build. Please report problems with Help > Send a Problem Report."')

COMMON = """          %s
          if ! gh release create dev-build --repo "$GITHUB_REPOSITORY" --prerelease --target "$GITHUB_SHA" \\
              --title "Development build (rolling, untested)" --notes "$NOTES" 2>/dev/null; then
            gh release edit dev-build --repo "$GITHUB_REPOSITORY" --prerelease --title "Development build (rolling, untested)" --notes "$NOTES"
          fi
          gh api -X PATCH "repos/$GITHUB_REPOSITORY/git/refs/tags/dev-build" -f sha="$GITHUB_SHA" -F force=true || true
""" % NOTES

WIN_JOB = """
  publish-dev:
    # a public download for testers without a GitHub login; main branch pushes only, never tagged releases
    needs: build
    if: ${{ github.event_name == 'push' && github.ref == 'refs/heads/main' }}
    runs-on: ubuntu-24.04
    continue-on-error: true
    permissions:
      contents: write
    steps:
      - uses: actions/checkout@v4
      - uses: actions/download-artifact@v4
        with:
          path: dl
          pattern: MIDI-Studio-windows-*
          merge-multiple: true
      - name: Update the rolling "dev-build" pre-release
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          ls -l dl
          test -f dl/MIDI-Studio-Setup.exe
          test -f dl/MIDI-Studio-windows-x64.zip
""" + COMMON + """          gh release upload dev-build dl/MIDI-Studio-Setup.exe dl/MIDI-Studio-windows-x64.zip docs/MIDI-Studio-User-Guide.pdf --repo "$GITHUB_REPOSITORY" --clobber
"""

LIN_JOB = """
  publish-dev:
    # a public download for testers without a GitHub login; main branch pushes only, never tagged releases
    needs: appimage
    if: ${{ github.event_name == 'push' && github.ref == 'refs/heads/main' }}
    runs-on: ubuntu-24.04
    continue-on-error: true
    permissions:
      contents: write
    steps:
      - uses: actions/download-artifact@v4
        with:
          name: MIDI-Studio-linux-x86_64
          path: dl
      - name: Update the rolling "dev-build" pre-release
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          ls -l dl
          test -f dl/MIDI-Studio-x86_64.AppImage
""" + COMMON + """          gh release upload dev-build dl/MIDI-Studio-x86_64.AppImage --repo "$GITHUB_REPOSITORY" --clobber
"""

WIN_ANCHOR = "          name: MIDI-Studio-windows-x64\n          path: MIDI-Studio-windows-x64.zip\n"
LIN_ANCHOR = "          name: MIDI-Studio-linux-x86_64\n          path: dist/linux/MIDI-Studio-x86_64.AppImage\n"
REL = [("  windows:\n    uses: ./.github/workflows/windows.yml\n    secrets: inherit\n",
        "  windows:\n    uses: ./.github/workflows/windows.yml\n    secrets: inherit\n    permissions:\n      contents: write   # the called workflow has a job that asks for it; it is skipped on tags\n"),
       ("  linux:\n    uses: ./.github/workflows/linux.yml\n    secrets: inherit\n",
        "  linux:\n    uses: ./.github/workflows/linux.yml\n    secrets: inherit\n    permissions:\n      contents: write   # the called workflow has a job that asks for it; it is skipped on tags\n")]
MAIN_ANCHOR = "- macOS 3.12 test job:"
MAIN_NEW = ("- Development builds: `windows.yml` and `linux.yml` each end with a `publish-dev` job that updates the rolling `dev-build`\n"
            "  pre-release (public, marked untested) on every good push to main, as `macos.yml` does for `mac-test`. Link for testers:\n"
            "  https://github.com/winthrom/midi-studio/releases/tag/dev-build . Not run on tags. The callers in `release.yml` allow\n"
            "  `contents: write` for it; remove that line only together with the jobs.\n"
            "- macOS 3.12 test job:")


def main():
    wc, w = rd(".github/workflows/windows.yml")
    lc, l = rd(".github/workflows/linux.yml")
    rc, r = rd(".github/workflows/release.yml")
    mc, m = rd("docs/MAINTAINING.md")
    if "publish-dev:" in w:
        print("Already applied. Nothing changed.")
        return 0
    checks = [("windows.yml", w, WIN_ANCHOR), ("linux.yml", l, LIN_ANCHOR), ("MAINTAINING.md", m, MAIN_ANCHOR)] + \
             [("release.yml", r, o) for o, n in REL]
    for name, text, anchor in checks:
        if text.count(anchor) != 1:
            print("REFUSED: %s: expected text not found exactly once. Nothing changed." % name)
            return 1
    if not w.endswith(WIN_ANCHOR) or not l.endswith(LIN_ANCHOR):
        print("REFUSED: the workflow file does not end where expected. Nothing changed.")
        return 1
    w = w + WIN_JOB
    l = l + LIN_JOB
    for o, n in REL:
        r = r.replace(o, n)
    m = m.replace(MAIN_ANCHOR, MAIN_NEW)
    sc, s = rd("sys_platform.py")
    s = re.sub(r'APP_VERSION = "[^"]*"', 'APP_VERSION = "22ze-301"', s, count=1)
    s = re.sub(r'APP_TIMESTAMP = "[^"]*"', 'APP_TIMESTAMP = "2026-11-18"', s, count=1)
    wr(".github/workflows/windows.yml", w, wc); wr(".github/workflows/linux.yml", l, lc)
    wr(".github/workflows/release.yml", r, rc); wr("docs/MAINTAINING.md", m, mc); wr("sys_platform.py", s, sc)
    print("Applied v22ze-301: rolling dev-build pre-release for Windows and Linux.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
