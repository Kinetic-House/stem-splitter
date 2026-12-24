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
    logs = []
    monkeypatch.setattr(E, "_log", logs.append)
    server.warm_up()
    assert seen[:4] == ["tree", "tray", "tests", ("train", "")]
    assert [x for x in seen if isinstance(x, tuple) and x[0] == "library"] == [("library", "1960's"), ("library", "1970's")]
    assert any("tests failed" in m for m in logs)


def test_server_starts_the_warm_up():
    src = Path(server.__file__).read_text()
    main = src[src.index('if __name__ == "__main__":'):]
    assert "threading.Thread(target=warm_up, daemon=True).start()" in main
    assert main.index("warm_up") < main.index("srv.serve_forever()")
