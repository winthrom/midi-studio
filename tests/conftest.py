# v22ze-361: no test opens a sound device, searches for a synthesizer or shows the "Multiple synthesizers were found" window.
# midi_io reads this when it is imported, in this process and in every process a test starts.
import os

os.environ.setdefault("MIDI_STUDIO_NO_SOUND", "1")
