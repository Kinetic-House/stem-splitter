"""Earn it by score (Andy 2026-12-13 18:14-18:18, auto-markers.md).

Every marker always gets the app's best guess. Per KIND of song (start type + feel) each marker keeps a rolling
score of Andy's last 10 answers: RIGHT = he left it or nudged it under a quarter beat; moved elsewhere, added or
deleted = wrong. While a marker is earning (under 8 of the last 10, or fewer than 10 answers) it asks on unsure songs
plus about 1 in 10 sure songs as spot checks; once it has earned it goes quiet and only the spot checks ask, so the
score stays honest and it starts asking again if it slips (a new folder of different songs).

ADR 0089 (Andy 2026-12-14 09:01): the score now comes from the scoreboard (board_hist), the same numbers the one
learner is judged by; the old rolling count in earn.json is still written but no longer decides anything.
"""
from __future__ import annotations

import hashlib
import threading

import engine as E

MARKERS = ("drop", "section", "intro", "fills", "parts")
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


BOARD_MK = {"drop": "one", "section": "next", "intro": "intro", "fills": "fills", "parts": "parts"}
_BOARD = {"at": None, "hist": {}}


def board_hist(kind: str, marker: str) -> list:
    """ADR 0089 (Andy 09:01): one score everywhere. This kind's right/wrong for the marker, from the scoreboard's
    latest check (today's finder on his answers), oldest answer first; the last LAST count."""
    import scoreboard as SB
    b = SB.latest()
    if not b:
        return []
    if _BOARD["at"] != b.get("at"):
        tray = {x["rel"]: x for x in E.tray()}
        order = {r: i for i, r in enumerate(E.answer_key())}
        hist: dict = {}
        for mk_e, mk_b in BOARD_MK.items():
            songs = (((b.get("markers") or {}).get(mk_b) or {}).get("finders", {}).get("today") or {}).get("songs", {})
            for rel in sorted(songs, key=lambda r: order.get(r, 10 ** 6)):
                x = tray.get(rel)
                if not x:
                    continue
                try:
                    k = kind_of(x)
                except Exception:  # noqa: BLE001
                    continue
                v = songs[rel]
                hist.setdefault(k, {}).setdefault(mk_e, []).append(int(v["r"] >= v["of"] and not v.get("x")))
        _BOARD.update(at=b.get("at"), hist=hist)
    return list(((_BOARD["hist"].get(kind) or {}).get(marker)) or [])


def quiet(kind: str, marker: str) -> bool:
    h = board_hist(kind, marker)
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
    """The app's own markers on a song, kept when the batch finishes it, so his Confirm can be scored against them.
    Andy Dec 19: the beats too (tempo, feel, warp markers), so his Beats answers score and teach Scan."""
    m = E.mark_of(song)
    return {"drop": m.get("drop"), "section": (m["section"][1] if isinstance(m.get("section"), list) else m.get("section")),
            "intro": m.get("intro_time") if m.get("intro") not in (None, "none", "pickup") else None,
            "fills": [_fill_start(f) for f in (m.get("fills") or []) if f.get("by") != "andy" and not f.get("removed") and f.get("t") is not None],
            **beats_now(song, m)}


def beats_now(song, m: dict | None = None) -> dict:
    """The song's beats as they stand: {"tempo": whole BPM it plays at, "feel": Straight / Shuffle / Triplet / No beat,
    "warp": [[beat, seconds], ...]} (keys left out when there is no warp yet)."""
    import warpmap
    m = m if m is not None else E.mark_of(song)
    out = {}
    try:
        mk = (E.read_asd(song) or {}).get("markers") or []
    except Exception:  # noqa: BLE001
        mk = []
    if len(mk) >= 2:
        out["tempo"] = warpmap.song_tempo(mk)
        out["warp"] = [[round(float(b), 3), round(float(t), 4)] for b, t in mk]
    else:  # Scan writes no warp since Dec 21 ("Scan listens, you set timing"): its tempo is md_beat_this's beats
        try:
            import numpy as np
            b = np.asarray(E.beats_for(song)[0], float)
            if len(b) > 4:
                out["tempo"] = int(round(60.0 / float(np.median(np.diff(b)))))
        except Exception:  # noqa: BLE001
            pass
    try:
        out["feel"] = E.song_feel(E.tray_row(E.path_to_rel(song), {}) or {}, m) or "straight"
    except Exception:  # noqa: BLE001
        pass
    return out


def beats_right(g: dict, m: dict, now: dict) -> bool | None:
    """Scan got the Beats right when the tempo (half or double counts as wrong) and the feel needed no fix. (Andy's card
    23:54 Dec 19 also counted warp markers; dropped Dec 21, see below.) None = Scan kept no beat guess on this song (scanned before Dec 19)."""
    if "tempo" not in g and "feel" not in g:
        return None
    if (g.get("feel") or "straight") != (now.get("feel") or "straight"):
        return False
    if now.get("feel") == "nobeat":  # No beat: the feel is the whole answer
        return True
    if g.get("tempo") is not None and now.get("tempo") is not None and not tempo_close(g["tempo"], now["tempo"]):
        return False
    # Andy's grill Dec 21 02:10: his checks score md_beat_this's TEMPO (and Bar 1). He warps every song by hand now, so
    # his own warp markers no longer count against Scan (Dec 19 they did, when Scan wrote the warp).
    return True


TEMPO_TOL = 0.03


def tempo_close(a, b, tol: float = TEMPO_TOL) -> bool:
    """Scan's tempo counts as right within 3% of Andy's (Dec 21 09:3x: 17 of 18 checks were 1-3 BPM off because he
    rounds to the band's feel); half or double is always wrong."""
    a, b = float(a), float(b)
    return b > 0 and abs(a - b) / b <= tol


def _fill_start(f) -> float:
    """A fill's start in seconds. Fills are saved as "t": [start, end]; float() of that list threw, so no guess was
    kept on any song with a fill and Confirm's scoring was skipped (2026-12-13 to 12-14)."""
    t = f["t"]
    return round(float(t[0] if isinstance(t, (list, tuple)) else t), 3)


def keep_guess(song):
    E.save_mark(song, app_guess=guess_now(song))


def _right(a, b, tol) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return abs(float(a) - float(b)) <= tol


def score_confirm(x: dict, song, beat: float, choices=None, sec_choices=None, markers=("drop", "section", "intro")) -> dict:
    """On Confirm: each marker the app guessed (or he added) scores right or wrong once per song."""
    m = E.mark_of(song)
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
        import partscore
        r = partscore.for_song(song, m["parts"], g["parts"])["all_right"]  # one rule for parts (partscore.py)
        record(kind, "parts", r)
        out["parts"] = r
        done.add("parts")
    if out:
        E.save_mark(song, earn_scored=sorted(done))
    return out


def score_fills(x: dict, song, beat: float) -> bool | None:
    """Fills to check: right when every fill the app placed is still there (nudged under a quarter beat) and he
    added none."""
    m = E.mark_of(song)
    if "fills" in (m.get("earn_scored") or []):
        return None
    app = [_fill_start(f) for f in (m.get("fills") or []) if f.get("by") != "andy" and f.get("t") is not None]
    kept = [_fill_start(f) for f in (m.get("fills") or []) if not f.get("removed") and f.get("t") is not None]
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


def reset(prefix: str, kind: str, marker: str) -> dict:
    """Reset learnings: this kind's score for the marker is cleared (so it asks again) and what its start type learned
    for that marker goes back to the default tuning. Confirmed songs never change. Undo puts both back."""
    import time
    op = kind.split("|")[0]
    with _LOCK:
        d = _load()
        old_hist = (d.get(kind) or {}).get(marker)
        undo = {"kind": kind, "marker": marker, "hist": old_hist, "learned": []}
        if old_hist is not None:
            d[kind].pop(marker, None)
            E._write(FILE, d)
    key = {"drop": "drop", "section": "section", "intro": "intro"}.get(marker)
    if key:  # ADR 0089: what the kind learned is in the one learner's store
        import learner
        got = (learner.kinds().get(op) or {}).get(key)
        if got is not None:
            undo["learned"].append(["learner", op, key, got])
            learner.set_kind(op, key, None)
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
        import learner
        raw = E._read(E.STATE / "settings.json", {})
        for where, op, key, val in u["learned"]:
            if where == "learner":
                learner.set_kind(op, key, val)
                continue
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
            h = board_hist(k, mk)[-LAST:]  # ADR 0089: from the scoreboard
            op, fl = (k.split("|") + ["straight"])[:2]
            fn = E.FEELS.get(fl, fl) if isinstance(E.FEELS, dict) else fl
            rows.append({"label": f"{E.OPENINGS_ALL.get(op, 'Other start')} · {fn}", "kind": k, "marker": mk, "right": sum(h), "of": len(h), "quiet": quiet(k, mk), "songs": kinds.get(k, 0),
                         "forced": sum(1 for r, v in asked.items() if mk in v and (not prefix or r.startswith(prefix)))})
    return {"rows": rows, "last": LAST, "need": NEED}
