"""Earn it by score (Andy 2026-12-13 18:14-18:18, auto-markers.md).

Every marker always gets the app's best guess. Per KIND of song (start type + feel) each marker keeps a rolling
score of Andy's last 10 answers: RIGHT = he left it or nudged it under a quarter beat; moved elsewhere, added or
deleted = wrong. While a marker is earning (under 8 of the last 10, or fewer than 10 answers) it asks on unsure songs
plus about 1 in 10 sure songs as spot checks; once it has earned it goes quiet and only the spot checks ask, so the
score stays honest and it starts asking again if it slips (a new folder of different songs).
"""
from __future__ import annotations

import hashlib
import threading

import engine as E

MARKERS = ("drop", "section", "intro", "pickup", "fills", "parts")
LAST, NEED = 10, 8
FILE = E.STATE / "earn.json"
_LOCK = threading.Lock()


def kind_of(x: dict, m: dict | None = None) -> str:
    feel = x.get("feel")
    if feel is None:
        try:
            feel = E.song_feel(x, m)
        except Exception:  # noqa: BLE001
            feel = None
    return f"{x.get('opening') or 'other'}|{feel or 'straight'}"


def spot(rel: str) -> bool:
    """About 1 in 10 songs, fixed per song, are spot checks."""
    return int(hashlib.sha1(rel.encode()).hexdigest()[:8], 16) % 10 == 0


def _load() -> dict:
    return E._read(FILE, {})


def scores(kind: str) -> dict:
    return _load().get(kind) or {}


def quiet(kind: str, marker: str) -> bool:
    h = scores(kind).get(marker) or []
    return len(h) >= LAST and sum(h[-LAST:]) >= NEED


def asks(x: dict, marker: str, m: dict | None = None) -> bool:
    """Does this song ask about this marker? Spot checks always do; others only while the marker is earning."""
    return spot(x["rel"]) or not quiet(kind_of(x, m), marker)


def record(kind: str, marker: str, right: bool):
    with _LOCK:
        d = _load()
        h = d.setdefault(kind, {}).setdefault(marker, [])
        h.append(1 if right else 0)
        del h[:-LAST]
        E._write(FILE, d)


def guess_now(song) -> dict:
    """The app's own markers on a song, kept when the batch finishes it, so his Confirm can be scored against them."""
    m = E.load_marks(song.parent).get(song.stem, {})
    return {"drop": m.get("drop"), "section": (m["section"][1] if isinstance(m.get("section"), list) else m.get("section")),
            "intro": m.get("intro_time") if m.get("intro") not in (None, "none", "pickup") else None,
            "pickup": m.get("pickup_time"),
            "fills": [round(float(f["t"]), 3) for f in (m.get("fills") or []) if f.get("by") != "andy" and not f.get("removed") and f.get("t") is not None]}


def keep_guess(song):
    E.save_mark(song, app_guess=guess_now(song))


def _right(a, b, tol) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return abs(float(a) - float(b)) <= tol


def score_confirm(x: dict, song, beat: float, choices=None, sec_choices=None, markers=("drop", "section", "intro", "pickup")) -> dict:
    """On Confirm: each marker the app guessed (or he added) scores right or wrong once per song."""
    m = E.load_marks(song.parent).get(song.stem, {})
    g = m.get("app_guess") or {}
    if not g:  # scanned before guesses were kept: the 1.1.1 / Section choice A is the app's guess
        g = {"drop": (choices or [None])[0], "section": (sec_choices or [None])[0]}
    done = set(m.get("earn_scored") or [])
    now = guess_now(song)
    kind = kind_of(x, m)
    tol = 0.25 * beat
    out = {}
    for mk in markers:
        if mk in done or mk not in g:
            continue
        if mk in ("drop", "section") and g.get(mk) is None:
            continue
        r = _right(g.get(mk), now.get(mk), tol)
        record(kind, mk, r)
        out[mk] = r
        done.add(mk)
    if "parts" not in done and g.get("parts") is not None and m.get("parts") is not None:  # part starts and names (Andy 18:36)
        a_, b_ = g["parts"], m["parts"]
        r = len(a_) == len(b_) and all(abs(float(p["b"]) - float(q["b"])) <= 0.25 and p["name"] == q["name"] for p, q in zip(a_, b_))
        record(kind, "parts", r)
        out["parts"] = r
        done.add("parts")
    if out:
        E.save_mark(song, earn_scored=sorted(done))
    return out


def score_fills(x: dict, song, beat: float) -> bool | None:
    """Fills to check: right when every fill the app placed is still there (nudged under a quarter beat) and he
    added none."""
    m = E.load_marks(song.parent).get(song.stem, {})
    if "fills" in (m.get("earn_scored") or []):
        return None
    app = [float(f["t"]) for f in (m.get("fills") or []) if f.get("by") != "andy" and f.get("t") is not None]
    kept = [float(f["t"]) for f in (m.get("fills") or []) if not f.get("removed") and f.get("t") is not None]
    added = [f for f in (m.get("fills") or []) if f.get("by") == "andy" and not f.get("removed")]
    gone = [f for f in (m.get("fills") or []) if f.get("by") != "andy" and f.get("removed")]
    r = not added and not gone and all(any(abs(a - k) <= 0.25 * beat for k in kept) for a in app)
    record(kind_of(x, m), "fills", r)
    E.save_mark(song, earn_scored=sorted(set(m.get("earn_scored") or []) | {"fills"}))
    return r


def table(prefix: str = "") -> list:
    """Per kind and marker: right of the last answers, and whether it still asks (for the Analyze tray)."""
    out = []
    for kind, mk in sorted(_load().items()):
        for marker, h in mk.items():
            out.append({"kind": kind, "marker": marker, "right": sum(h[-LAST:]), "of": len(h[-LAST:]), "quiet": quiet(kind, marker)})
    return out


# ---------- the Tuning tab (UI audit 2026-12-13 items 6-8) ----------
ASK_FILE = E.STATE / "earn-ask.json"
UNDO_DIR = E.STATE / "undo" / "tuning-reset"


def forced(rel: str) -> list:
    """Markers Andy asked to train more on this song (Ask 5 more): asked even when the marker is quiet."""
    return list((E._read(ASK_FILE, {}) or {}).get(rel) or [])


def _kind_rows(prefix: str, kind: str) -> list:
    out = []
    for x in E.tray():
        if x.get("st") != "done" or x.get("reviewed") or x.get("pile") == "nobeat" or (prefix and not x["rel"].startswith(prefix)):
            continue
        try:
            if kind_of(x) == kind:
                out.append(x)
        except Exception:  # noqa: BLE001
            pass
    return out


def ask_more(prefix: str, kind: str, marker: str, n: int = 5) -> dict:
    """Ask 5 more: 5 unconfirmed songs of this kind go to the top of To answer and ask about this marker, quiet or not."""
    with _LOCK:
        d = E._read(ASK_FILE, {}) or {}
        pool = [x for x in _kind_rows(prefix, kind) if marker not in (d.get(x["rel"]) or [])]
        pool.sort(key=lambda x: ({"hard": 0, "check": 1}.get(x.get("pile"), 2), x["rel"]))  # the shakiest first
        picked = [x["rel"] for x in pool[:n]]
        for r in picked:
            d.setdefault(r, []).append(marker)
        E._write(ASK_FILE, d)
    return {"songs": picked, "left": max(0, len(pool) - len(picked))}


def unforce(rel: str):
    with _LOCK:
        d = E._read(ASK_FILE, {}) or {}
        if d.pop(rel, None) is not None:
            E._write(ASK_FILE, d)


TOPIC_OF = {"drop": "drop", "section": "section", "intro": "intro", "pickup": "pickup"}


def reset(prefix: str, kind: str, marker: str) -> dict:
    """Reset learnings: this kind's score for the marker is cleared (so it asks again) and what its start type learned
    for that marker goes back to the default tuning. Confirmed songs never change. Undo puts both back."""
    import time
    raw = E._read(E.STATE / "settings.json", {})
    op = kind.split("|")[0]
    with _LOCK:
        d = _load()
        old_hist = (d.get(kind) or {}).get(marker)
        undo = {"kind": kind, "marker": marker, "hist": old_hist, "learned": []}
        if old_hist is not None:
            d[kind].pop(marker, None)
            E._write(FILE, d)
    key = {"drop": "drop", "section": "section", "intro": "intro", "pickup": "pickup"}.get(marker)
    if key:
        places = [("app", raw.get("typeLearned") or {})] + [("preset:" + nm, ((t.get("settings") or {}).get("typeLearned") or {})) for nm, t in (raw.get("tunings") or {}).items()]
        name = (raw.get("folder_tuning") or {}).get(prefix.rstrip("/"))
        for where, tl in places:
            if where != "app" and where != "preset:" + str(name):
                continue
            if key in (tl.get(op) or {}):
                undo["learned"].append([where, op, key, tl[op].pop(key)])
        if undo["learned"]:
            E._write(E.STATE / "settings.json", raw)
    UNDO_DIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    E._write(UNDO_DIR / f"{stamp}.json", undo)
    return {"undo": stamp, "learned": len(undo["learned"]), "had": len(old_hist or [])}


def reset_undo(stamp: str) -> dict:
    f = UNDO_DIR / f"{stamp}.json"
    u = E._read(f, None)
    if not u:
        return {"error": "nothing to undo"}
    with _LOCK:
        d = _load()
        if u.get("hist") is not None:
            d.setdefault(u["kind"], {})[u["marker"]] = u["hist"]
            E._write(FILE, d)
    if u.get("learned"):
        raw = E._read(E.STATE / "settings.json", {})
        for where, op, key, val in u["learned"]:
            tl = raw.setdefault("typeLearned", {}) if where == "app" else raw["tunings"][where[7:]].setdefault("settings", {}).setdefault("typeLearned", {})
            tl.setdefault(op, {})[key] = val
        E._write(E.STATE / "settings.json", raw)
    f.rename(f.with_suffix(".undone"))
    return {"ok": True}


def overview(prefix: str = "") -> dict:
    """Every finder, per kind of song in this folder: right of its last answers, and whether it asks."""
    d = _load()
    kinds = {}
    for x in E.tray():
        if x.get("st") != "done" or x.get("pile") == "nobeat" or (prefix and not x["rel"].startswith(prefix)):
            continue
        try:
            k = kind_of(x)
        except Exception:  # noqa: BLE001
            continue
        kinds[k] = kinds.get(k, 0) + 1
    asked = E._read(ASK_FILE, {}) or {}
    rows = []
    for k in sorted(set(kinds) | {k for k in d if not prefix}, key=lambda k: -kinds.get(k, 0)):
        for mk in MARKERS:
            h = ((d.get(k) or {}).get(mk) or [])[-LAST:]
            op, fl = (k.split("|") + ["straight"])[:2]
            fn = E.FEELS.get(fl, fl) if isinstance(E.FEELS, dict) else fl
            rows.append({"label": f"{E.OPENINGS_ALL.get(op, 'Other start')} · {fn}", "kind": k, "marker": mk, "right": sum(h), "of": len(h), "quiet": quiet(k, mk), "songs": kinds.get(k, 0),
                         "forced": sum(1 for r, v in asked.items() if mk in v and (not prefix or r.startswith(prefix)))})
    return {"rows": rows, "last": LAST, "need": NEED}
