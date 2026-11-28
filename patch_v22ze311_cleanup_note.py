"""v22ze-311: docs/MAINTAINING.md gets a "Cleanup after 0.4.2" item: a read-only look for dead (unused) code.
Docs only.   Run from the repo root:  python3 patch_v22ze311_cleanup_note.py
"""
import sys

P = "docs/MAINTAINING.md"
ANCHOR = "### Design notes (agreed, not built)\n"
NEW = '''### Cleanup after 0.4.2 (agreed 2026-11-21; not a feature, not security)

- **Look for dead (unused) code.** Read-only first: run `vulture` (functions and classes nothing calls) and pylint's unused
  checks (imports, variables, arguments; pylint already runs in `lint.yml`, check how strictly) over `gui.py` (about 24,000
  lines, some leftovers from earlier versions are likely) and the other files, and give the maintainer a short list of
  likely dead code. Expect false alarms in a Tk program (buttons and menus call functions by name, and tests call some
  directly), so every hit needs a human look; nothing is deleted without showing it first. This is not the same as test
  coverage (which lines the tests run): dead code is never run, but untested code is often in daily use.
- Codecov was removed in v22ze-310 (the project was never set up there, nobody read the reports). If other people start
  contributing, coverage numbers become more useful: add the step back with a Codecov token.

'''


def main():
    try:
        raw = open(P, "rb").read().decode("utf-8")
    except OSError:
        print("REFUSED: %s not found (run from the repo root). Nothing changed." % P)
        return 1
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    if "### Cleanup after 0.4.2" in t:
        print("Already applied. Nothing changed.")
        return 0
    if t.count(ANCHOR) != 1:
        print("REFUSED: anchor heading not found exactly once. Nothing changed.")
        return 1
    t = t.replace(ANCHOR, NEW + ANCHOR, 1)
    open(P, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("Applied v22ze-311: MAINTAINING.md lists the dead-code cleanup after 0.4.2.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
