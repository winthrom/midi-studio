"""v22ze-379: a window holding the keyboard itself still gets its first control announced."""
import os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = """
import sys, time
sys.path.insert(0, ROOT)
import gui, speech
try:
    import tkinter as tk
    root = tk.Tk()
except Exception:
    sys.exit(77)
said = []
class P:
    def communicate(self, input=None, timeout=None): return (b"", b"")
    def terminate(self): pass
    def kill(self): pass
sp = speech.Speaker({"on": True}, runner=lambda argv, stdin_text: (said.append(stdin_text), P())[1])
sp._engines = [("espeak-ng", "/fake")]
gui._SPEAKER = sp
win = tk.Toplevel(root); win.title("Holds Focus")
tk.Label(win, text="Choose something before you go on.").pack()
e = tk.Entry(win); e.pack()
root.update()
win.focus_get = lambda: win          # what Windows and macOS report
gui._speech_window_ready(win)
end = time.time() + 3
while time.time() < end and not said: time.sleep(0.01)
if not said or "text box" not in said[-1]:
    print("announcement: %r" % said); sys.exit(1)
print("OK")
"""


def test_window_itself_holding_focus():
    env = dict(os.environ, MIDI_STUDIO_NO_SOUND="1")
    p = subprocess.run([sys.executable, "-c", "ROOT = %r\n" % ROOT + CODE], capture_output=True, text=True, timeout=120, env=env)
    if p.returncode == 77:
        return
    assert p.returncode == 0 and "OK" in p.stdout, (p.stdout + p.stderr)[-1500:]
