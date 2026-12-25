"""What Scan learned from Andy's checks: one store for the whole library (ADR 0089).

Lessons no longer run (Andy's grill Dec 21: Teach Scan gone; Dec 23: old learner cleared out). What earlier lessons
learned stays in the store and the finders still read it (kinds, extra), and every earlier lesson can still be undone.
"""
from __future__ import annotations

import copy
import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine as E  # noqa: E402

STORE = E.STATE / "learned.json"
DIR = E.STATE / "learner"
_LOCK = threading.Lock()


# ---------- the one store ----------
def _seed() -> dict:
    """The first time: everything the app has learned so far, so the learner starts where the app is (Andy 09:05).
    Per-type lessons (typeLearned) from the app-wide settings and from every folder preset, the finders' learned
    numbers from the app-wide tuning. Folder presets disagreeing on a type keep the app-wide one, then the first."""
    raw = E._read(E.STATE / "settings.json", {})
    kinds: dict = {}

    def take(tl):
        for op, topics in (tl or {}).items():
            for topic, val in (topics or {}).items():
                kinds.setdefault(op, {}).setdefault(topic, copy.deepcopy(val))
    take(raw.get("typeLearned"))
    for t in (raw.get("tunings") or {}).values():
        take((t.get("settings") or {}).get("typeLearned"))
    allk = {}
    tu = raw.get("tuning") or {}
    for k in ("section_w", "loop", "fill"):
        if isinstance(tu.get(k), dict):
            allk[k] = copy.deepcopy(tu[k])
    DIR.mkdir(parents=True, exist_ok=True)
    bk = DIR / "settings-before-one-learner.json"
    if not bk.exists():
        bk.write_text(json.dumps(raw, indent=1))
    return {"kinds": kinds, "all": allk, "confirms": _confirms(), "next_lesson": 1,
            "seeded": time.strftime("%Y-%m-%d %H:%M:%S")}


def load() -> dict:
    with _LOCK:
        d = E._read(STORE, None)
        if d is None:
            d = _seed()
            E._write(STORE, d)
        return d


def _save(d: dict):
    with _LOCK:
        E._write(STORE, d)


def kinds() -> dict:
    """{opening: {"drop": {...}, "section": ..., "tempo": ...}} for the whole library."""
    return copy.deepcopy(load().get("kinds") or {})


def extra() -> dict:
    """{"section_w": ..., "loop": ..., "fill": ...}: the finders' learned numbers, the same for every song."""
    return copy.deepcopy(load().get("all") or {})


def set_kind(op: str, topic: str, val):
    d = load()
    if val is None:
        (d.setdefault("kinds", {}).get(op) or {}).pop(topic, None)
    else:
        d.setdefault("kinds", {}).setdefault(op, {})[topic] = val
    _save(d)


def set_extra(key: str, val, merge: bool = False):
    d = load()
    a = d.setdefault("all", {})
    if merge and isinstance(a.get(key), dict):
        a[key].update(val)
    else:
        a[key] = val
    _save(d)


# ---------- when ----------
def _checked() -> dict:
    """rel -> the Check steps he walked on it (train.checked_steps)."""
    try:
        import train
        return train.checked_steps()
    except Exception:  # noqa: BLE001
        return {}


def _confirms() -> int:
    """Songs Andy checked in Check (Andy 19:09 Dec 18: only checked steps teach; a Set elsewhere doesn't count)."""
    return len(_checked())


# ---------- in the server ----------
def _lesson_file(lid: int) -> Path:
    return DIR / f"lesson-{lid}.json"


def lessons() -> list:
    out = []
    for f in sorted(DIR.glob("lesson-*.json"), key=lambda f: -int(f.stem.split("-")[1])):
        try:
            L = json.loads(f.read_text())
        except Exception:  # noqa: BLE001
            continue
        out.append({"id": L["id"], "at": L["at"], "confirms": L.get("confirms"), "songs": L.get("songs"),
                    "results": [{k: r.get(k) for k in ("id", "label", "marker", "verdict", "said", "note")} for r in L["results"]],
                    "changed": len(L.get("changes") or []), "changes": L.get("changes") or [],
                    "applied": L.get("applied"), "undone": L.get("undone"), "redo": L.get("redo"), "use": L.get("use") or []})
    return out


def overview() -> dict:
    """The last lessons, for Undo (no new lessons run)."""
    return {"run": {"running": False}, "lessons": lessons()[:10]}


def _free(s: Path, rel: str | None = None, step: int | None = None, ck: dict | None = None) -> bool:
    """A song a lesson may redo: not set, and (Andy Dec 19) not checked or fixed by him on the step the lesson
    redoes: his checked songs stay unset after Check, and their answers must never be overwritten."""
    m = E.mark_of(s)
    if m.get("confirmed") or m.get("locked") or not s.is_file():
        return False
    if rel is not None:
        steps = (ck if ck is not None else _checked()).get(rel) or set()
        if steps and (step is None or step in steps or (step == 7 and 0 in steps)):  # a regridded song keeps its Bar 1 too
            return False
    return True


def undo(lid: int) -> dict:
    """Undo this lesson: the learned numbers go back, and every song it changed goes back to how it was, unless Andy
    has confirmed it or edited it since (those are left as he made them, and counted)."""
    if (E.job() or {}).get("running"):
        raise ValueError("a job is running; undo when it's done")
    f = _lesson_file(lid)
    L = json.loads(f.read_text())
    if L.get("undone"):
        return {"back": 0, "left": 0}
    d = load()
    if L.get("was"):
        d["kinds"], d["all"] = L["was"]["kinds"], L["was"]["all"]
        _save(d)
    nb = E._nb()
    back = left = 0
    answers = E.folder_answers
    with E.tray_batch():  # each undone song's run-list row, written together
        for c in L.get("changes") or []:
            s = E.rel_to_path(c["rel"])
            try:
                h = nb.history(s)
                if not _free(s) or any(e.get("by") == "andy" for e in h[c["pos"]:]):
                    left += 1
                    continue
                nb.undo(s, to=c["pos"], by="learner")
                if c["marker"] == "one":
                    m = E.mark_of(s)
                    if m.get("drop") is not None:
                        a = answers(s.parent, E.last_answers())
                        E.write_full_warp(s, float(m["drop"]), a.get("feel") == "half")
                        E.clips(s, a)
                E.tray_update(c["rel"], relearned=None)
                back += 1
            except Exception as e:  # noqa: BLE001
                E._log(f"{s.name}: lesson undo skipped ({e})")
                left += 1
    L["undone"] = time.strftime("%Y-%m-%d %H:%M:%S")
    L["undo"] = {"back": back, "left": left}
    f.write_text(json.dumps(L, indent=1, default=str))
    return {"back": back, "left": left}
