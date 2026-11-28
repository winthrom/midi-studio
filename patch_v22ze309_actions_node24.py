"""v22ze-309: move the GitHub Actions we use off Node.js 20 (GitHub is forcing Node 24 and warns about it):
  actions/checkout v4 -> v5, actions/cache v4 -> v5, actions/upload-artifact v4 -> v7,
  actions/download-artifact v4 -> v7, actions/setup-python v5 -> v6  (v5/v6 checkout and v6 setup-python were already in use).
All our jobs run on GitHub's own runners, which are new enough (the new versions need runner 2.327.1 or later).
Run from the repo root:  python3 patch_v22ze309_actions_node24.py
"""
import glob, re, sys

# (old text, new text, how many times it must appear in total across .github/workflows/*.yml)
R = [
    ("actions/checkout@v4", "actions/checkout@v5", 6),
    ("actions/cache@v4", "actions/cache@v5", 1),
    ("actions/upload-artifact@v4", "actions/upload-artifact@v7", 5),
    ("actions/download-artifact@v4", "actions/download-artifact@v7", 5),
    ("actions/setup-python@v5", "actions/setup-python@v6", 3),
]


def rd(p):
    raw = open(p, "rb").read().decode("utf-8")
    return "\r\n" in raw, raw.replace("\r\n", "\n")


def wr(p, t, crlf):
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


def main():
    files = sorted(glob.glob(".github/workflows/*.yml"))
    if not files:
        print("REFUSED: .github/workflows not found (run from the repo root). Nothing changed.")
        return 1
    data = {f: rd(f) for f in files}
    total_new = sum(t.count(n) for _, t in data.values() for _, n, _c in R)
    total_old = {o: sum(t.count(o) for _, t in data.values()) for o, _, _c in R}
    if all(v == 0 for v in total_old.values()):
        print("Already applied. Nothing changed.")
        return 0
    for o, n, c in R:
        if total_old[o] != c:
            print("REFUSED: expected %d x %s, found %d. Nothing changed." % (c, o, total_old[o]))
            return 1
    for f, (crlf, t) in data.items():
        for o, n, c in R:
            t = t.replace(o, n)
        wr(f, t, crlf)
    print("Applied v22ze-309: workflows now use Node 24 versions of checkout, cache, upload/download-artifact, setup-python.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
