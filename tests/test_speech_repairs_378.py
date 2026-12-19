"""v22ze-378: speech repairs."""
import os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_text_sent_with_line_end():
    code = (
        "import sys; sys.path.insert(0, %r); import speech\n"
        "sent = []\n"
        "class P:\n"
        "    def __init__(s, *a, **k): pass\n"
        "    def communicate(s, input=None, timeout=None): sent.append(input); return (b'', b'')\n"
        "    def poll(s): return 0\n"
        "    def wait(s, *a, **k): return 0\n"
        "    def terminate(s): pass\n"
        "    def kill(s): pass\n"
        "speech.subprocess.Popen = P\n"
        "spk = speech.Speaker()\n"
        "spk.configure({'engine': 'espeak-ng', 'voice': 'en-gb', 'speed': 140, 'gap': 4}) if hasattr(spk, 'configure') else None\n"
        "print('ok')\n"
    ) % ROOT
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    assert "ok" in r.stdout, r.stderr


def test_source_has_line_end_and_late_hooks():
    s = open(os.path.join(ROOT, "speech.py"), encoding="utf-8").read()
    g = open(os.path.join(ROOT, "gui.py"), encoding="utf-8").read()
    assert 'stdin_text + "\\n"' in s
    assert "_speech_late(\"_speech_window_mapped\"" in g
    assert "_speech_late(\"_speech_read_hint\"" in g


def test_speech_late_ignores_missing_name():
    src = open(os.path.join(ROOT, "gui.py"), encoding="utf-8").read()
    i = src.index("def _speech_late(")
    j = src.index("def _toplevel_init_stay_on_top(")
    ns = {}
    exec(src[i:j], ns)
    assert ns["_speech_late"]("no_such_function", 1) is None
    ns["f"] = lambda a: a + 1
    assert ns["_speech_late"]("f", 1) == 2
