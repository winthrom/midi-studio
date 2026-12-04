"""v22ze-310: remove the Codecov upload step from .github/workflows/tests.yml.  Nobody reads those reports (the project was
never set up on codecov.io), the step cannot fail the build, and it is what shows the "Node.js 20 is deprecated ...
actions/github-script" notice under Tests.  The tests themselves are unchanged.   Run from the repo root:
python3 patch_v22ze310_no_codecov.py
"""
import sys

P = ".github/workflows/tests.yml"
OLD = ("\n    - name: Upload coverage\n      uses: codecov/codecov-action@v5\n      with:\n"
       "        files: ./coverage.xml\n        fail_ci_if_error: false\n")


def main():
    try:
        raw = open(P, "rb").read().decode("utf-8")
    except OSError:
        print("REFUSED: %s not found (run from the repo root). Nothing changed." % P)
        return 1
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    if "codecov" not in t:
        print("Already applied. Nothing changed.")
        return 0
    if t.count(OLD) != 1:
        print("REFUSED: the Codecov step is not exactly as expected. Nothing changed.")
        return 1
    t = t.replace(OLD, "", 1)
    open(P, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("Applied v22ze-310: the Codecov upload step is removed from tests.yml.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
