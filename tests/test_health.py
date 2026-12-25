"""The library health button's numbers (app/health.py, Andy's grill Dec 24 2026): the percent counts songs Scan has
done with no problem mark, of every song; problems are listed by kind, Library and Downloads together."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import engine as E  # noqa: E402
import health  # noqa: E402

LIB = [{"rel": "a", "unscanned": True}, {"rel": "b"}, {"rel": "c", "locked": True}, {"rel": "d", "locked": True},
       {"rel": "e"}, {"rel": "f"}]
TRAY = [{"rel": "b", "st": "done"}, {"rel": "c", "st": "done"}, {"rel": "d", "st": "done", "exported": True},
        {"rel": "e", "st": "failed", "flags": ["can't decode"]}, {"rel": "f", "st": "failed", "flags": ["no beat grid"]}]


def test_status_rules_match_the_library_list():
    t = {x["rel"]: x for x in TRAY}
    got = [health.lib_status(d, t.get(d["rel"]), {"c"} if d["rel"] == "c" else set()) for d in LIB]
    assert got == [("Not scanned", None), ("Ready", None), ("Exporting", None), ("Exported", None), ("Problem", "damaged"), ("Problem", "failed")]


def test_view_counts_health_and_problems(monkeypatch):
    import downloads
    monkeypatch.setattr(E, "library", lambda rel: {"songs": LIB})
    monkeypatch.setattr(E, "tray", lambda: TRAY)
    monkeypatch.setattr(health, "_sending", lambda: set())
    monkeypatch.setattr(downloads, "view", lambda: {"rows": [{"status": "Problem", "why": "not lossless"}, {"status": "Problem", "why": "no genre"},
                                                             {"status": "Problem", "why": "not lossless"}, {"status": "Downloading"},
                                                             {"status": "Processing", "why": "filed, splitting next"}, {"status": "Processing", "why": "splitting"}]})
    monkeypatch.setattr(downloads, "_VIEW", {"at": 0.0, "sig": None, "out": None})
    v = health.view()
    assert (v["total"], v["healthy"], v["pct"]) == (6, 3, 50)  # b Ready, c Set, d Exported; a waits for Scan, e f are problems
    # Needs you = every orange status (look "wait") + broken files (look "bad", listed first): Andy's card 20:28 Dec 24
    needs = {r["label"]: (r["n"], r["tab"], r["look"]) for r in v["needs"]}
    assert needs == {"Not lossless": (2, "downloads", "wait"), "Problem · damaged file": (1, "home", "bad"), "Needs a genre": (1, "downloads", "wait"),
                     "Problem · Scan couldn't finish": (1, "home", "bad"), "Waiting for Split and scan": (1, "downloads", "wait"),
                     "Not scanned": (1, "home", "wait"), "Set, not exported": (1, "export", "wait")}
    assert [r["look"] for r in v["needs"]][:2] == ["bad", "bad"]
    steps = {r["label"]: r["n"] for r in v["steps"]}
    assert steps["Downloading"] == 1 and steps["Processing"] == 1 and steps["Ready"] == 1 and steps["Exported"] == 1
    assert "Not scanned" not in steps and "Set" not in steps
