"""The one job log behind the library health button (Andy's grill Dec 24 2026): every job, in the app or not, shows
under Running now while it runs and under Finished (last 5, newest first) once it ends."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import engine as E  # noqa: E402
import jobs  # noqa: E402


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("STEMAPP_HOME", str(tmp_path))
    monkeypatch.setattr(E, "JOB", dict(E.JOB, running=False, error=None, log=[]))
    jobs._APP.update(seen=False)
    return tmp_path


def test_a_tool_job_runs_then_finishes(home):
    with jobs.run("filing", "Filing Motown") as jid:
        jobs.update(jid, done=3, total=10, song="My Girl")
        v = jobs.view()
        assert [r["label"] for r in v["running"]] == ["Filing Motown"] and v["running"][0]["done"] == 3
    v = jobs.view()
    assert v["running"] == [] and v["finished"][0]["label"] == "Filing Motown" and v["finished"][0]["error"] is None
    assert (home / "Logs" / "jobs.json").is_file()


def test_an_error_is_kept_on_the_finished_line():
    with pytest.raises(ValueError):
        with jobs.run("cloud", "Cloud scan on Modal"):
            raise ValueError("no network")
    assert jobs.view()["finished"][0]["error"] == "ValueError: no network"


def test_a_tool_that_died_shows_as_stopped():
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    jobs.start("filing", "Filing R&B", pid=p.pid)
    v = jobs.view()
    assert v["running"] == [] and v["finished"][0]["error"] == "Stopped unexpectedly"


def test_finished_shows_the_last_five_newest_first():
    for i in range(8):
        jobs.finish(jobs.start("scan", f"Job {i}"))
    assert [r["label"] for r in jobs.view()["finished"]] == ["Job 7", "Job 6", "Job 5", "Job 4", "Job 3"]


def test_the_apps_own_job_is_watched():
    E.JOB.update(running=True, kind="batch", step="Listening", total=4, done=1, song="Getting Older")
    jobs._app_tick()
    run = jobs.view()["running"]
    assert run[0]["label"] == "Scan" and run[0]["done"] == 1 and run[0]["song"] == "Getting Older" and run[0]["start"]
    E.JOB.update(done=4)
    jobs._app_tick()
    E.JOB.update(running=False)
    jobs._app_tick()
    fin = jobs.view()["finished"][0]
    assert fin["label"] == "Scan" and fin["n"] == 4 and fin["error"] is None
    jobs._app_tick()
    assert len(jobs.view()["finished"]) == 1  # written once


def test_a_split_is_named_split_and_scan():
    E.JOB.update(running=True, kind="batch", step="Split", song="waiting for stems from Modal")
    jobs._app_tick()
    assert jobs.view()["running"][0]["label"] == "Split and scan"


def test_the_x_stops_a_tool_job(home, tmp_path):
    import os
    import time
    code = ("import sys, time; sys.path.insert(0, %r); import jobs\n"
            "with jobs.run('filing', 'Filing R&B'):\n    time.sleep(30)\n") % str(ROOT / "app")
    p = subprocess.Popen([sys.executable, "-c", code], env={**os.environ, "STEMAPP_HOME": str(home)})
    for _ in range(100):
        run = jobs.view()["running"]
        if run:
            break
        time.sleep(0.05)
    assert jobs.stop(run[0]["id"])["ok"]
    p.wait(timeout=10)
    assert jobs.view()["finished"][0]["error"] == "Stopped by you"


def test_the_x_on_the_apps_job_is_the_footers_stop(monkeypatch):
    called = []
    monkeypatch.setattr(E, "stop_job", lambda: called.append(1) or {"ok": True})
    assert jobs.stop("app") == {"ok": True} and called
