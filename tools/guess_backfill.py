"""Put back the app's own guesses that were not kept at scan (2026-12-13 to 12-14).

earn.keep_guess threw on every song with a fill, so those songs have no "app_guess" and their Confirm is not
scored. This writes the guess for songs that still show the app's own markers.

    python tools/guess_backfill.py                 # dry run: counts and a list, writes nothing
    python tools/guess_backfill.py "R&B/New R&B"   # dry run on one folder
    python tools/guess_backfill.py --write         # write it (stop the app first, as for the notebook move-over)
    python tools/guess_backfill.py undo <file>     # take one run back out

A song is left alone when it is confirmed or reviewed, when it already has a guess, when it has no markers, or
when Andy set a marker on it (it is in the answer key, carries his own marks, or its history shows his change): then what is on the song is no longer the app's guess. Each run that
writes keeps what it changed in STATE/undo/guess-backfill/<time>.json; the song's notebook history has it too.
Run it with the app's Python from the repo root.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import engine as E  # noqa: E402
import earn  # noqa: E402

MARKERS = {"drop", "section", "intro", "intro_time", "pickup", "pickup_time", "fills"}
WHY = "app_guess (backfill)"


def undo_dir() -> Path:
    return E.STATE / "undo" / "guess-backfill"


def _andy_moved(song, m: dict, rel: str, key: dict) -> bool:
    """Has Andy set a marker on this song? The notebook history says so for changes since the move-over
    (2026-12-14); older hand saves were moved over "by app", so the answer key and his own marks count too."""
    if rel in key or m.get("sec_by_andy") or m.get("parts_by_andy") or m.get("intro_kind") or m.get("intro_note") \
            or m.get("notes") or m.get("note_tags") or m.get("fill_checked") \
            or any(f.get("by") == "andy" for f in (m.get("fills") or [])):
        return True
    for h in E._nb().history(song):
        if h.get("by") == "andy" and MARKERS & (set(h.get("was") or {}) | set(h.get("new_keys") or [])):
            return True
    return False


def plan(prefix: str = "") -> dict:
    """What a run would do: {"write": [(rel, song, guess, old guess)], "skip": {reason: [rel]}}."""
    pre = prefix.rstrip("/") + "/" if prefix else ""
    out = {"write": [], "skip": {}}

    def skip(why, rel):
        out["skip"].setdefault(why, []).append(rel)

    key = E.answer_key()
    for x in E.tray():
        rel = x["rel"]
        if not rel.startswith(pre) or x.get("st") != "done":
            continue
        try:
            s = E.rel_to_path(rel)
            m = E.mark_of(s) if s.is_file() else None
        except (OSError, ValueError):
            m = None
        if m is None:
            skip("file not found", rel)
        elif "drop" in (m.get("app_guess") or {}):
            skip("already has a guess", rel)
        elif x.get("reviewed") or m.get("confirmed") or m.get("locked"):
            skip("confirmed", rel)
        elif m.get("drop") is None:
            skip("no markers", rel)
        elif _andy_moved(s, m, rel, key):
            skip("Andy moved a marker", rel)
        else:
            old = m.get("app_guess")
            out["write"].append((rel, s, {**earn.guess_now(s), **(old or {})}, old))
    return out


def run(prefix: str = "", write: bool = False) -> dict:
    p = plan(prefix)
    res = {"would_write" if not write else "written": len(p["write"]), "skipped": {k: len(v) for k, v in p["skip"].items()}}
    if write and p["write"]:
        f = undo_dir() / (time.strftime("%Y%m%d-%H%M%S") + ".json")
        f.parent.mkdir(parents=True, exist_ok=True)
        E._write(f, {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "prefix": prefix,
                     "songs": [{"rel": rel, "was": old, "now": g} for rel, _, g, old in p["write"]]})
        with E.LOCK:
            for _, s, g, _ in p["write"]:
                E._nb().update(s, by="app", why=WHY, app_guess=g)
        res["undo"] = str(f)
    res["songs"] = [rel for rel, *_ in p["write"]]
    return res


def undo(file) -> int:
    d = json.loads(Path(file).read_text())
    n = 0
    with E.LOCK:
        for e in d["songs"]:
            s = E.rel_to_path(e["rel"])
            m = E.mark_of(s) if s.is_file() else {}
            if m.get("app_guess") != e["now"] or m.get("confirmed"):  # changed since, or already scored: leave it
                continue
            marks = {k: v for k, v in m.items() if k != "app_guess"}
            if e["was"] is not None:
                marks["app_guess"] = e["was"]
            E._nb().put(s, marks, by="app", why=WHY + " undone")
            n += 1
    return n


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["undo"]:
        print(f"{undo(a[1])} songs put back")
        raise SystemExit(0)
    w = "--write" in a
    a = [v for v in a if v != "--write"]
    r = run(a[0] if a else "", write=w)
    songs = r.pop("songs")
    print(json.dumps(r, indent=1))
    if not w:
        print("\n".join(songs[:40]) + (f"\n… and {len(songs) - 40} more" if len(songs) > 40 else ""))
        print("Dry run: nothing written. Add --write to write.")
