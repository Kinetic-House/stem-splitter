"""The server's listening helper (app/apart.py): Andy's Mac froze Dec 28 with the server at 13.8 GB an hour before."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import apart  # noqa: E402


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setattr(apart, "ON", True)
    yield
    if apart._EX["ex"] is not None:
        apart._EX["ex"].shutdown(wait=True)
    apart._EX.update(ex=None, n=0, busy=0)


def test_off_runs_in_place():
    assert apart.call("os.getpid") == os.getpid()


def test_helper_is_replaced_after_a_few_songs(on, monkeypatch):
    monkeypatch.setattr(apart, "TASKS", 2)
    a, b, c = [apart.call("os.getpid") for _ in range(3)]
    assert a == b != c and os.getpid() not in (a, b, c)


def test_a_heavy_helper_is_replaced(on, monkeypatch):
    a = apart.call("os.getpid")
    monkeypatch.setattr(apart, "MAX_MB", 1)
    assert apart._EX["mb"] > 1 and apart.call("os.getpid") != a


def test_helper_ends_when_nobody_asks(on):
    apart.call("os.getpid")
    at = apart._EX["at"]
    assert not apart.rest(at + 5) and apart.rest(at + apart.IDLE + 1) and apart._EX["ex"] is None


def test_errors_come_through_and_a_dead_helper_falls_back(on):
    with pytest.raises(FileNotFoundError):
        apart.call("os.stat", "/no/such/file")
    import signal
    pid = apart.call("os.getpid")
    os.kill(pid, signal.SIGKILL)
    assert apart.call("os.getpid") in (os.getpid(), apart.call("os.getpid"))


def test_memory_is_logged_once_per_gb(monkeypatch):
    log = []
    monkeypatch.setattr(apart.E, "_log", log.append)
    apart.LAST.append("/api/song/chords A Song")
    said = 0
    for mb in (300, 1500, 1600, 2100, 2000, 2100, None, 700, 1500):
        said = apart.note(mb, said)
    assert len(log) == 3 and "2.1 GB" in log[1] and "A Song" in log[0]
    assert apart.memory_mb() > 5


def test_a_worker_ends_with_its_server(tmp_path):
    """A killed server leaves no worker behind."""
    import signal
    import subprocess
    import time
    f = tmp_path / "srv.py"
    f.write_text(f"""import sys, time
sys.path.insert(0, {str(Path(apart.__file__).parent)!r})
import apart
if __name__ == "__main__":
    apart.ON = True
    print(apart.call("os.getpid"), flush=True)
    time.sleep(60)
""")
    p = subprocess.Popen([sys.executable, str(f)], stdout=subprocess.PIPE, text=True, env={**os.environ, "STEMAPP_STATE": str(tmp_path)})
    kid = int(p.stdout.readline())
    assert kid != p.pid
    p.send_signal(signal.SIGKILL)
    p.wait()
    for _ in range(80):
        try:
            os.kill(kid, 0)
            if "Z" in Path(f"/proc/{kid}/stat").read_text().rsplit(")", 1)[-1][:3]:
                return
        except (ProcessLookupError, FileNotFoundError):
            return
        time.sleep(0.1)
    raise AssertionError("the worker is still there")
