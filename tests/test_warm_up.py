"""Andy 17:09 Dec 24 ("why does loading songs take so long when reloading app?"): the server works out the Lab list,
the training list, the tray and every top folder's song list once as it starts, so a reloaded page finds them kept."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import server  # noqa: E402
import testruns  # noqa: E402
import train  # noqa: E402


def test_warm_up_reads_every_list_and_survives_a_failure(monkeypatch):
    seen = []
    E = server.E
    monkeypatch.setattr(E, "tree", lambda: seen.append("tree") or {"folders": [
        {"rel": "", "depth": 0}, {"rel": "1960's", "depth": 1}, {"rel": "1960's/Motown", "depth": 2}, {"rel": "1970's", "depth": 1}]})
    monkeypatch.setattr(E, "tray_view", lambda: seen.append("tray"))

    def boom():
        seen.append("tests")
        raise RuntimeError("no runs file")
    monkeypatch.setattr(testruns, "view", boom)
    monkeypatch.setattr(train, "view", lambda prefix="": seen.append(("train", prefix)))
    monkeypatch.setattr(E, "library", lambda rel, run=None: seen.append(("library", rel)))
    import health
    monkeypatch.setattr(health, "view", lambda: seen.append("health"))
    logs = []
    monkeypatch.setattr(E, "_log", logs.append)
    server.warm_up()
    assert seen[seen.index("tray") - 1:seen.index("tray") + 4] == ["tree", "tray", ("library", ""), "health", "tests"]
    assert [x for x in seen if isinstance(x, tuple) and x[0] == "library"] == [("library", ""), ("library", "1960's"), ("library", "1970's")]
    assert any("tests failed" in m for m in logs)


def test_server_starts_the_warm_up():
    src = Path(server.__file__).read_text()
    main = src[src.index('if __name__ == "__main__":'):]
    assert "threading.Thread(target=warm_up, daemon=True).start()" in main
    assert main.index("warm_up") < main.index("srv.serve_forever()")


def test_two_callers_build_one_song_list_at_a_time(monkeypatch):
    """The warm-up and a reloaded page asking for the same list at once: the second waits and gets the kept one."""
    import threading
    import time
    E = server.E
    busy, most, calls = [0], [0], []

    def slow(rel, run=None):
        busy[0] += 1
        most[0] = max(most[0], busy[0])
        calls.append(rel)
        time.sleep(0.05)
        busy[0] -= 1
        return {"rel": rel}
    monkeypatch.setattr(E, "_library", slow)
    ts = [threading.Thread(target=E.library, args=("",)) for _ in range(3)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert most[0] == 1 and len(calls) == 3


def test_other_song_lists_do_not_wait(monkeypatch):
    """The warm-up building an era's list never holds up the page's whole-Library list (PR 550 made it wait 3 minutes)."""
    import threading
    import time
    E = server.E
    started = threading.Event()

    def slow(rel, run=None):
        if rel == "1960's":
            started.set()
            time.sleep(1.0)
        return {"rel": rel}
    monkeypatch.setattr(E, "_library", slow)
    t = threading.Thread(target=E.library, args=("1960's",))
    t.start()
    started.wait(1)
    t0 = time.time()
    assert E.library("") == {"rel": ""}
    assert time.time() - t0 < 0.5
    t.join()
