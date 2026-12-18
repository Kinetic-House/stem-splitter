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
RUN_SIZE = 50  # Andy 04:11 Dec 18: a fresh test of ~50 songs, spread across his folders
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
    """Songs the scan has been through, with stems, never set (Andy 04:11 Dec 18: none of his set songs), with a beat,
    never in a run."""
    T = train._read()["songs"]
    try:
        answered = set(E.answer_key())
    except Exception:  # noqa: BLE001
        answered = set()
    out = []
    for x in tray:
        r = x.get("rel") or ""
        if (x.get("st") != "done" or x.get("reviewed") or x.get("pile") == "nobeat" or r in taken or r in answered
                or (T.get(r) or {}).get("confirmed_at") or "/Stems/" in r or r.startswith("@")):
            continue
        try:
            if not E.song_status(E.rel_to_path(r)):
                continue  # no stems yet
        except Exception:  # noqa: BLE001
            continue
        out.append(x)
    return out


def folder_of(rel: str) -> str:
    """The genre folder a song sits in: the first folder under Music Stems."""
    return rel.split("/", 1)[0] if "/" in rel else ""


def _tempo_band(x: dict) -> str:
    """Slow / mid / fast from the BPM in the file name (slow songs are named at half-time)."""
    try:
        bpm = float((E.parse_song_name(E.rel_to_path(x["rel"]).stem) or {}).get("bpm_name") or 0)
    except Exception:  # noqa: BLE001
        bpm = 0.0
    return "?" if not bpm else "slow" if bpm < 95 else "mid" if bpm < 120 else "fast"


def _mix(items: list, n: int) -> list:
    """Up to n of items, taking turns across kinds (how it opens + feel + tempo band), in a fixed shuffled order."""
    import hashlib
    import earn
    by: dict[str, list] = {}
    for x in sorted(items, key=lambda x: hashlib.sha1(x["rel"].encode()).hexdigest()):
        try:
            k = earn.kind_of(x)
        except Exception:  # noqa: BLE001
            k = "other"
        by.setdefault(f"{k}|{_tempo_band(x)}", []).append(x)
    qs = sorted(by.values(), key=lambda q: -len(q))
    out, i = [], 0
    while len(out) < n and any(i < len(q) for q in qs):
        for q in qs:
            if i < len(q) and len(out) < n:
                out.append(q[i])
        i += 1
    return out


def pick(n: int = RUN_SIZE) -> list:
    """The next test (Andy 04:11 Dec 18, "Spread across your folders"): n songs shared out evenly across the genre
    folders (a folder with fewer songs gives all it has and the rest go to the others), and within each folder a mix
    of how songs open, their feel and their tempo. Not "least sure first" any more: the test should look like the
    library he samples from, so every new AI model is judged fairly."""
    tray = E.tray()
    taken = {r for run in _read()["runs"] for r in run["rels"]}
    by: dict[str, list] = {}
    for x in _candidates(tray, taken):
        by.setdefault(folder_of(x["rel"]), []).append(x)
    if not by:
        return []
    share = {f: 0 for f in by}
    left = min(n, sum(len(v) for v in by.values()))
    while left > 0:  # deal one place at a time to folders that still have songs
        for f in sorted(by, key=lambda f: (share[f], f)):
            if left and share[f] < len(by[f]):
                share[f] += 1
                left -= 1
    out = []
    for f in sorted(by):
        out += [x["rel"] for x in _mix(by[f], share[f])]
    return out


def next_run(n: int = RUN_SIZE) -> dict:
    """Make the next run. Andy 04:11 Dec 18: a fresh test may start while an older one is unfinished (Test Mixed 4);
    the newest unfinished run is the current one, and the older one keeps what was done."""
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
