"""Test runs: the Tests tab (Andy 2026-12-16 16:30-17:00, thread "Show test folders clearly in Home").

Every song Andy sets in Learn is a test: the app's own guess from the scan (the notebook's app_guess) against his
answer. A test run is a LIST of songs left where they are (no copies). Learn puts the open run's songs on top of the
library with a lightbulb, and the Tests tab shows each run with how many are done and the live score.

STATE/test-runs.json: {"runs": [{"id": 1, "name": "Test Mixed 4", "made": "2026-12-16 10:32", "rels": [...]}]}
The first run is the "Test Mixed 4" folder built that morning (36 songs). A song in a run gets a Learn record with
"test": <run id>, so Confirm stamps confirmed_at on it and train.score() can score it.
"""
from __future__ import annotations

import json
import threading
import time

import engine as E
import status
import train

FILE = E.STATE / "test-runs.json"
SEED_FOLDER = "Test Mixed 4"
RUN_SIZE = 36
_LOCK = threading.Lock()


def _read() -> dict:
    try:
        d = json.loads(FILE.read_text())
        return d if isinstance(d, dict) and isinstance(d.get("runs"), list) else {"runs": []}
    except (OSError, ValueError):
        return {"runs": []}


def _write(d: dict):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1))
    tmp.replace(FILE)


def rename(old_rel: str, new_rel: str):
    """A song renamed by Export (or its undo) keeps its place in every run."""
    with _LOCK:
        d = _read()
        hit = False
        for run in d["runs"]:
            if old_rel in run.get("rels", []):
                run["rels"] = [new_rel if r == old_rel else r for r in run["rels"]]
                hit = True
        if hit:
            _write(d)


def _tag(rels: list, run_id: int):
    """Give each song a Learn record that names its run. Records he already has keep their answers and progress."""
    with train._LOCK:
        d = train._read()
        for r in rels:
            train._rec(d, r)["test"] = int(run_id)
        train._write(d)


def _seed(d: dict, tray: list) -> bool:
    """The first run: the songs of the Test Mixed 4 folder, once it has been scanned."""
    if d["runs"]:
        return False
    pre = SEED_FOLDER + "/"
    rels = sorted(x["rel"] for x in tray if x.get("rel", "").startswith(pre) and "/Stems/" not in x["rel"])
    if not rels:
        return False
    d["runs"].append({"id": 1, "name": SEED_FOLDER, "made": time.strftime("%Y-%m-%d %H:%M"), "rels": rels})
    _tag(rels, 1)
    return True


def _done(x: dict | None, rec: dict) -> bool:
    """Set, by the same rule as the page (status.py = ui/status.js): a song reopened (Left open, or Scan learns from
    it again) is not done until it is set again (Andy, Dec 17)."""
    return status.status_of(x, rec)["finished"]


def _marks(rel: str, rec: dict) -> dict:
    """What Scan got right on one set song, for the library's Scan column (Andy 01:52 Dec 18):
    {"one"|"intro"|"parts"|"drums": "ok" | "fix" | None (not scored on this song)}."""
    sc = train.score({rel: {**rec, "confirmed_at": 1}})
    return {k: (None if not o else "ok" if r == o else "fix") for k, (r, o) in ((k, sc[k]) for k in ("one", "intro", "parts", "drums"))}


def view() -> dict:
    """Every run, newest first: songs, done, the live score; "current" is the newest run not finished yet."""
    tray = E.tray()
    with _LOCK:
        d = _read()
        if _seed(d, tray):
            _write(d)
    by = {x["rel"]: x for x in tray if x.get("rel")}
    T = train._read()["songs"]
    out = []
    for run in reversed(d["runs"]):
        rels = [r for r in run["rels"] if r in by]  # a song removed from the library leaves its run
        done = [r for r in rels if _done(by.get(r), T.get(r) or {})]
        sc = train.score({r: {**(T.get(r) or {}), "confirmed_at": 1} for r in done})  # set any way (padlock, Confirm) counts
        out.append({"id": run["id"], "name": run["name"], "made": run.get("made"), "rels": rels,
                    "done": done, "score": {k: sc[k] for k in ("one", "intro", "parts", "drums")},
                    "marks": {r: _marks(r, T.get(r) or {}) for r in done}})
    cur = next((r["id"] for r in out if len(r["done"]) < len(r["rels"])), None)
    return {"runs": out, "current": cur, "size": RUN_SIZE}


def _candidates(tray: list, taken: set) -> list:
    """Songs the scan has been through, not set yet, with a beat, never in a run."""
    T = train._read()["songs"]
    return [x for x in tray if x.get("st") == "done" and not x.get("reviewed") and x.get("pile") != "nobeat"
            and x.get("rel") not in taken and not (T.get(x["rel"]) or {}).get("confirmed_at") and "/Stems/" not in x["rel"]]


def pick(n: int = RUN_SIZE) -> list:
    """The next run: the songs the app is least sure of, taking turns across kinds of song (how it starts + feel)
    so no one kind fills the run. Hard before Check before Easy within each kind."""
    import earn
    tray = E.tray()
    taken = {r for run in _read()["runs"] for r in run["rels"]}
    rank = {"hard": 0, "check": 1}
    by: dict[str, list] = {}
    for x in _candidates(tray, taken):
        try:
            k = earn.kind_of(x)
        except Exception:  # noqa: BLE001
            k = "other"
        by.setdefault(k, []).append(x)
    qs = [sorted(v, key=lambda x: (rank.get(x.get("pile"), 2), x["rel"])) for v in by.values()]
    qs.sort(key=lambda q: (rank.get(q[0].get("pile"), 2), -len(q)))
    out: list = []
    i = 0
    while len(out) < n and any(i < len(q) for q in qs):
        for q in qs:
            if i < len(q) and len(out) < n:
                out.append(q[i]["rel"])
        i += 1
    return out


def next_run(n: int = RUN_SIZE) -> dict:
    """Make the next run (only once the current one is finished, so two runs never share the top of the list)."""
    v = view()
    if v["current"] is not None:
        raise ValueError("Finish the current test run first.")
    rels = pick(int(n))
    if not rels:
        raise ValueError("No songs left to test: every scanned song is set or already in a run.")
    with _LOCK:
        d = _read()
        rid = max([r["id"] for r in d["runs"]] or [0]) + 1
        d["runs"].append({"id": rid, "name": f"Test run {rid}", "made": time.strftime("%Y-%m-%d %H:%M"), "rels": rels})
        _write(d)
    _tag(rels, rid)
    return view()
