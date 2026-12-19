"""v22ze-380: the Piper engine.  Nothing here makes a sound: processes are fakes that record what they were given."""
import os, stat, sys, threading, time
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import speech


def _home(tmp_path, monkeypatch, names=("en_US-test-medium.onnx",)):
    monkeypatch.setenv("HOME", str(tmp_path)); monkeypatch.setenv("USERPROFILE", str(tmp_path))
    d = tmp_path / "piper-voices"; d.mkdir()
    for n in names:
        (d / n).write_bytes(b""); (d / (n + ".json")).write_text("{}")
    return d


def _exe(tmp_path, name):
    b = tmp_path / "bin"; b.mkdir(exist_ok=True)
    f = b / (name + (".bat" if os.name == "nt" else ""))
    f.write_text("echo"); f.chmod(f.stat().st_mode | stat.S_IEXEC)
    return str(b)


class P:
    def __init__(self, log, argv, text):
        self.log = log; self.argv = argv; self.text = text; self.returncode = 0; self.dead = False
    def communicate(self, input=None, timeout=None):
        self.log.append((self.argv, input)); return (b"", b"")
    def terminate(self): self.dead = True
    def kill(self): self.dead = True


def test_settings_piper_model_is_cleaned():
    assert speech.clean_settings({"piper_model": "/a/b.onnx"})["piper_model"] == "/a/b.onnx"
    assert speech.clean_settings({"piper_model": 5})["piper_model"] == ""
    assert speech.clean_settings({"piper_model": "x" * 600})["piper_model"] == ""
    assert speech.clean_settings({"engine": "piper"})["engine"] == "piper"


def test_voice_file_found_in_home_folder(tmp_path, monkeypatch):
    d = _home(tmp_path, monkeypatch, ("de_DE-a.onnx", "en_GB-b.onnx", "en_US-c.onnx"))
    assert speech.find_piper_model({}) == str(d / "en_US-c.onnx")
    own = tmp_path / "mine.onnx"; own.write_bytes(b""); (tmp_path / "mine.onnx.json").write_text("{}")
    assert speech.find_piper_model({"piper_model": str(own)}) == str(own)
    assert speech.find_piper_model({"piper_model": str(tmp_path / "missing.onnx")}) == str(d / "en_US-c.onnx")
    (d / "en_US-c.onnx.json").unlink(); (d / "en_GB-b.onnx.json").unlink()
    assert speech.find_piper_model({}) == str(d / "de_DE-a.onnx")


def test_no_voice_file_means_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path)); monkeypatch.setenv("USERPROFILE", str(tmp_path))
    assert speech.find_piper_model({}) == ""


def test_only_piper_tts_is_looked_for_on_the_path(tmp_path):
    plain = _exe(tmp_path, "piper")
    assert speech.find_piper(plain) is None          # a plain "piper" may be a mouse-settings program
    other = tmp_path / "b2"; other.mkdir()
    f = other / ("piper-tts" + (".bat" if os.name == "nt" else "")); f.write_text("echo"); f.chmod(f.stat().st_mode | stat.S_IEXEC)
    assert os.path.normcase(speech.find_piper(str(other))) == os.path.normcase(str(f))   # Windows says .BAT


def test_command_uses_voice_and_speed(tmp_path, monkeypatch):
    d = _home(tmp_path, monkeypatch)
    argv, text = speech.build_command("piper", "/x/piper-tts", "File menu", {"speed": 140})
    assert argv == ["/x/piper-tts", "--model", str(d / "en_US-test-medium.onnx"), "--length_scale", "1.00"] and text == "File menu"
    assert speech.build_command("piper", "/x/p", "a", {"speed": 200})[0][-1] == "0.70"
    assert speech.build_command("piper", "/x/p", "a", {"speed": 60})[0][-1] == "2.00"
    assert speech.build_command("piper", "/x/p", "a", {"speed": 450})[0][-1] == "0.50"


def test_command_without_a_voice_raises(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path)); monkeypatch.setenv("USERPROFILE", str(tmp_path))
    with pytest.raises(ValueError):
        speech.build_command("piper", "/x/p", "a", {})


def test_piper_goes_first_only_with_program_voice_and_player(tmp_path, monkeypatch):
    _home(tmp_path, monkeypatch)
    bindir = tmp_path / "bin"; bindir.mkdir()
    f = bindir / ("piper-tts" + (".bat" if os.name == "nt" else "")); f.write_text("echo"); f.chmod(f.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setattr(speech, "player_command", lambda wav, path=None: ["play", wav])
    sp = speech.Speaker({}, path=str(bindir))
    first = sp.engines(refresh=True)[0]
    assert first[0] == "piper" and os.path.normcase(first[1]) == os.path.normcase(str(f))
    monkeypatch.setattr(speech, "player_command", lambda wav, path=None: None)
    assert all(e[0] != "piper" for e in sp.engines(refresh=True))
    monkeypatch.setattr(speech, "player_command", lambda wav, path=None: ["play", wav])
    monkeypatch.setenv("HOME", str(tmp_path / "nowhere")); monkeypatch.setenv("USERPROFILE", str(tmp_path / "nowhere"))
    assert all(e[0] != "piper" for e in sp.engines(refresh=True))


def test_job_makes_the_sound_then_plays_it():
    log = []; made = []
    def runner(argv, text):
        p = P(log, argv, text); made.append(p); return p
    job = speech._PiperJob(runner, ["piper-tts", "--model", "m.onnx"], "File menu", lambda w: ["play", w])
    job.communicate(input=b"File menu\n", timeout=5)
    assert len(log) == 2
    first, second = log[0][0], log[1][0]
    assert first[:3] == ["piper-tts", "--model", "m.onnx"] and first[-2] == "--output_file" and first[-1].endswith(".wav")
    assert second == ["play", first[-1]] and log[0][1] == b"File menu\n"
    assert not os.path.exists(first[-1])             # the temporary sound file is removed


def test_job_stopped_before_it_starts_does_nothing():
    log = []
    job = speech._PiperJob(lambda a, t: P(log, a, t), ["piper-tts"], "x", lambda w: ["play", w])
    job.terminate()
    job.communicate(input=b"x", timeout=5)
    assert log == []


def test_job_stopped_while_making_does_not_play():
    log = []; made = []
    class Slow(P):
        def communicate(self, input=None, timeout=None):
            made.append(self); job.terminate(); return (b"", b"")
    job = speech._PiperJob(lambda a, t: Slow(log, a, t), ["piper-tts"], "x", lambda w: ["play", w])
    job.communicate(input=b"x", timeout=5)
    assert len(made) == 1 and made[0].dead


def test_failed_piper_does_not_play():
    log = []
    class Bad(P):
        def __init__(self, *a): super().__init__(*a); self.returncode = 1
    job = speech._PiperJob(lambda a, t: Bad(log, a, t), ["piper-tts"], "x", lambda w: ["play", w])
    job.communicate(input=b"x", timeout=5)
    assert len(log) == 1 and log[0][0][0] == "piper-tts"      # Piper ran; the player never started


def test_speaker_speaks_through_piper(tmp_path, monkeypatch):
    d = _home(tmp_path, monkeypatch)
    log = []
    monkeypatch.setattr(speech, "player_command", lambda wav, path=None: ["play", wav])
    sp = speech.Speaker({"on": True}, runner=lambda argv, text: P(log, argv, text))
    sp._engines = [("piper", "/x/piper-tts")]
    assert sp.speak("File menu")
    end = time.time() + 5
    while time.time() < end and len(log) < 2:
        time.sleep(0.01)
    assert len(log) == 2 and "--model" in log[0][0] and log[0][1] == b"File menu\n" and log[1][0][0] == "play"
