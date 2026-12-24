"""Dec 24 review: one job claim. Checking and claiming the job slot is one step, so two quick presses (Scan, Export,
Key check) can't start two jobs at once."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402


def test_a_second_claim_is_refused_until_the_first_ends(monkeypatch):
    monkeypatch.setattr(E, "JOB", dict(E.JOB, running=False))
    E.claim_job("keys", 3, step="Key check")
    assert E.JOB["running"] and E.JOB["kind"] == "keys" and E.JOB["total"] == 3 and E.JOB["step"] == "Key check"
    with pytest.raises(RuntimeError):
        E.claim_job("export", 1)
    assert E.JOB["kind"] == "keys"
    E.release_job()
    E.claim_job("export", 1)
    assert E.JOB["kind"] == "export"


def test_key_check_claims_before_its_thread_starts(monkeypatch):
    import keys
    monkeypatch.setattr(E, "JOB", dict(E.JOB, running=False))
    started = []
    monkeypatch.setattr(keys.threading, "Thread", lambda target, args, daemon: type("T", (), {"start": lambda self: started.append(args)})())
    keys.start(["a", "b"])
    with pytest.raises(RuntimeError):
        keys.start(["c"])  # the first hasn't even run yet: still refused
    assert started == [(["a", "b"],)]
