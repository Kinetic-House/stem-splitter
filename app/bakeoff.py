"""Re-deciding songs from what the app already heard (hear.py), and the number search the To answer list uses.

The tuning-round buttons (Find better tuning / Use it) are gone: the To answer list's "fix the rest like this"
box (questions.py) uses score/_search here, and "Update N to today's Drop" uses replace_unconfirmed. Only
unconfirmed songs ever change; the old .asd is kept in asd-history.
"""
from __future__ import annotations

import random
import threading
import time
from pathlib import Path

import numpy as np

import engine as E

STEPS = {  # how far each number may move in one round
    "kick_on": (0.25, 0.6), "drums_on": (0.15, 0.5), "p_kick": (0.3, 0.7), "p_bass": (0.2, 0.6),
    "p_other": (0.1, 0.4), "p_drums": (0.1, 0.35), "bars_in": (6, 8), "kit_up": (1.15, 1.6),
    "snare_up": (1.25, 2.0), "dab": (0.3, 0.6), "bass_late": (1.8, 3.5), "backbeat": (0.3, 0.6), "fill": (1.2, 1.6),
}


def _tol(beats) -> float:
    """Right = the same beat: within a third of a beat (at most 0.15 s)."""
    return min(0.15, 0.33 * float(np.median(np.diff(beats))))


def song_data(rel: str) -> dict | None:
    """What the finders heard on one answer song, once: beats, per-beat levels, the band-entry and singer votes.
    (They don't depend on the groove finder's numbers, so a round only re-runs the groove finder.)"""
    s = E.rel_to_path(rel)
    if not E.stem_path(s, "drm"):  # a song whose audio is gone still has its heard stems (scoreboard.ghosts)
        return None
    b, d, _ = E.beats_for(s)
    b, d = np.asarray(b, float), np.asarray(d, float)
    if len(b) < 24:
        return None
    E.suggest_drop(s, b, d)
    seen = E.DROP_SEEN.pop(str(s), {})
    try:
        v = E.vocal_drop(s, b, d)
    except Exception:  # noqa: BLE001
        v = None
    return {"rel": rel, "b": b, "d": d, "L": E._beat_levels(s, b), "density": seen.get("density"), "n": E.bar_len(s),
            "vocal": None if v is None else float(v)}


def _bar_off(x: dict, t: float, truth: float) -> float:
    """How far the groove finder's 1 is from a bar line of his grid (seconds). Bar 1 is the first bar line where the
    Drums or Tonal play (engine.music_bar1 counts back whole bars from the groove), so a groove found a whole number
    of bars after his Bar 1 lands Bar 1 right: only the bar line matters, not which bar (Andy Dec 19)."""
    e = float(t - truth)
    bar = float(np.median(np.diff(x["b"]))) * int(x.get("n", 4) or 4)
    if bar > 0 and t >= truth - _tol(x["b"]):
        e -= round(e / bar) * bar
    return e


def decide(x: dict, g: dict) -> float:
    """The Drop this tuning would place: groove finder with numbers g, then the three-way vote."""
    k = E._groove_drop(x["b"], x["d"], x["L"], None, g=g, n=x.get("n", 4))
    groove = float(x["b"][k]) if k is not None else None
    seen = {"groove": groove, "density": x["density"], "vocal": x["vocal"]}
    t0 = groove if groove is not None else x["density"]
    return E.vote_drop(t0, seen, x["b"])


def score(data: list, ans: dict, g: dict) -> tuple:
    right, err, per = 0, 0.0, {}
    for x in data:
        truth = ans[x["rel"]]["drop"]
        t = decide(x, g)
        e = _bar_off(x, t, truth)
        ok = abs(e) <= _tol(x["b"])
        right += ok
        err += min(abs(e), 8.0)
        per[x["rel"]] = (round(t, 3), ok, round(e, 2))
    return right, -err, per


def _search(data, ans, start, rounds=3, seed=0):
    """Coordinate search: try each number at 7 spots in its range, keep any change that scores better."""
    rnd = random.Random(seed)
    best = dict(start)
    bs = score(data, ans, best)[:2]
    keys = list(STEPS)
    for _ in range(rounds):
        rnd.shuffle(keys)
        moved = False
        for k in keys:
            lo, hi = STEPS[k]
            vals = range(int(lo), int(hi) + 1) if k == "bars_in" else np.linspace(lo, hi, 7)
            for v in vals:
                g = dict(best, **{k: float(v)})
                sc = score(data, ans, g)[:2]
                if sc > bs:
                    best, bs, moved = g, sc, True
        if not moved:
            break
    return best, bs


def replace_unconfirmed(prefix: str | None = None, only_off: bool = False, rels=None, sample: int = 0):
    """Give unconfirmed songs today's Drop, Section and warp (only_off: just those whose saved warp's Drop is
    off today's pick). Old .asd files go to asd-history; confirmed songs are never touched."""
    if E.JOB["running"]:
        return {"error": "a job is running"}
    todo = [x for x in E.tray() if x.get("st") == "done" and not x.get("reviewed")
            and (not prefix or x["rel"].startswith(prefix)) and (not only_off or x.get("saved_off"))
            and (not rels or x["rel"] in rels)]
    if sample and len(todo) > sample:  # Andy 2026-12-12 20:13: a test on N songs of different types first
        todo = _spread(todo, sample)
    E.JOB.update(running=True, kind="retune", step="Re-placing markers", song="", done=0, total=len(todo), error=None)

    def go():
        moved = 0
        try:
            for x in todo:
                if E.JOB.get("stop"):
                    E._log("stopped by request (between songs)")
                    break
                E.JOB.update(song=Path(x["rel"]).stem)
                try:
                    moved += bool(redecide(x["rel"]))
                except Exception as e:  # noqa: BLE001
                    E._log(f"{Path(x['rel']).name}: not re-placed ({e})")
                E.JOB["done"] += 1
            E._log(f"{moved} unconfirmed song{'s' if moved != 1 else ''} got today's Drop and a new warp "
                   f"(old warps kept in asd-history)")
        finally:
            E.JOB.update(running=False, step="", song="", stop=False)
    E.JOB["stop"] = False
    threading.Thread(target=go, daemon=True).start()
    return {"n": len(todo), "rels": [x["rel"] for x in todo]}


def _spread(todo: list, n: int) -> list:
    """n songs spread over the kinds of song: take turns between (how it opens, first reason), most common first."""
    groups: dict = {}
    for x in sorted(todo, key=lambda x: x["rel"]):
        k = (x.get("opening") or "?", (x.get("pile_why") or ["?"])[0].split(" (")[0][:40])
        groups.setdefault(k, []).append(x)
    order = sorted(groups, key=lambda k: -len(groups[k]))
    out, artists = [], {}

    def artist(x):
        st = Path(x["rel"]).stem
        return st.split(" - ")[0].strip().lower()
    while len(out) < n and any(groups[k] for k in order):
        for k in order:
            if groups[k] and len(out) < n:
                # within a kind, the artist used least so far (Andy 20:2x: 24 of 50 were Barry White)
                g = groups[k]
                i = min(range(len(g)), key=lambda j: (artists.get(artist(g[j]), 0), abs(j - len(g) // 2)))
                x = g.pop(i)
                artists[artist(x)] = artists.get(artist(x), 0) + 1
                out.append(x)
    return out


def redecide(rel: str) -> bool:
    """One unconfirmed song with today's tuning: if its Drop moves, rewrite its warp (old one kept) and markers,
    and re-sort its pile. Returns True when the Drop moved."""
    import shutil
    s = E.rel_to_path(rel)
    m = E.mark_of(s)
    if m.get("confirmed") or m.get("locked") or not s.is_file():
        return False
    try:  # Andy Dec 19: a song whose Beats or Bar 1 he checked or fixed keeps them, set or not
        import train
        if train.checked_steps().get(rel, set()) & {0, 7}:
            return False
    except Exception:  # noqa: BLE001
        pass
    x = song_data(rel)
    if not x:
        return False
    t = decide(x, E.groove_params())
    g = E.groove_for(s, x["b"], t, x["L"])  # ADR 0074: this song type's own numbers, once Andy's answers taught them
    if g:
        t = decide(x, g)
    b, d = x["b"], x["d"]
    try:  # Bar 1 = the first bar line where the Drums or Tonal play, as a scan places it (engine.place_one)
        t = float(E.music_bar1(s, b, t, downs=d))
    except Exception:  # noqa: BLE001
        pass
    old = m.get("drop")
    k = E._groove_drop(b, d, x["L"], None, g=g, n=x.get("n", 4))
    E.DROP_SEEN[str(s)] = {"groove": None if k is None else float(b[k]), "density": x["density"], "vocal": x["vocal"]}
    try:
        sec = E.find_section(s, b, d, t)
    except Exception:  # noqa: BLE001
        sec = None
    flags = [f for f in (E.tray_row(rel, {}).get("flags") or [])
             if "drop" not in f.lower()]
    pile = E.drop_pile(s, b, t, "finders' vote", flags, sec)
    E.tray_update(rel, saved_off=0.0, **pile)
    if old is not None and abs(float(old) - t) <= _tol(b):
        return False
    asd = s.with_name(s.name + ".asd")
    if asd.exists():
        bk = E._aps().undo_dir(s.parent) / "asd-history"
        bk.mkdir(exist_ok=True)
        shutil.copy2(asd, bk / f"{s.name}.{int(time.time())}.asd")
    E.save_mark(s, drop=round(t, 4), drop_how="new tuning", confirmed=False)
    answers = E.folder_answers(s.parent, E._read(E.STATE / "last-answers.json", {}))
    E.write_full_warp(s, t, answers.get("feel") == "half")
    if sec is not None:
        E._auto_section(s, b, t, sec)
    E.clips(s, answers)
    return True
