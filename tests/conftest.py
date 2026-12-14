# v22ze-361: no test opens a sound device, searches for a synthesizer or shows the "Multiple synthesizers were found" window.
# midi_io reads this when it is imported, in this process and in every process a test starts.
import os

os.environ.setdefault("MIDI_STUDIO_NO_SOUND", "1")

# v22ze-364: a process a test starts that hangs reports where, after 50 seconds (tests/_hangguard/sitecustomize.py).
if os.environ.get("MIDI_STUDIO_HANG_GUARD", "1") != "0":
    _guard = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_hangguard")
    _old = os.environ.get("PYTHONPATH", "")
    if _guard not in _old.split(os.pathsep):
        os.environ["PYTHONPATH"] = _guard + (os.pathsep + _old if _old else "")
