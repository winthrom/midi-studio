# v22ze-364: loaded by every Python process a test starts (tests/conftest.py puts this folder on PYTHONPATH).  If such a process is still
# running after 50 seconds it writes where it is stuck to stderr and exits, so the test fails with that text instead of a bare timeout.
try:
    import faulthandler
    faulthandler.dump_traceback_later(50, exit=True)
except Exception:
    pass
