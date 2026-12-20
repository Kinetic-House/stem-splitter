"""One learner (ADR 0089, Andy 2026-12-14 08:40-09:07).

Before this there were six ways the app learned from Andy (the old teach-5-songs tuner, earn.py's last-10 count,
the Drop number search, the learned Section finder, the loop and fill lessons, the per-folder To answer lessons),
each with its own store and its own "is it better?" test. Now there is one:

  what it learns from   every song Andy confirmed or set by hand (the scoreboard's truths), the whole library
  what it keeps         one store, STATE/learned.json: per kind of song ("kinds", how the song opens) the Drop
                        numbers and the old per-type answers; for all songs the Section, loop and fill finders'
                        numbers ("all")
  when                  every 5 confirmed songs (questions.answer_confirmed calls on_confirm)
  is it better?         the scoreboard (ADR 0087): before and after, on the same answers, in one process
  verdict per change    Helping = its marker went up and nothing else went down; Neutral = nothing moved;
                        Making it worse = its marker or another one went down
  what happens          Helping changes go in by themselves; every unconfirmed, unlocked song they would move is
                        redone, tagged "relearned" with the lesson's number, and the change is in the song's
                        history. Neutral and worse ones are only shown. Each lesson can be undone.

Confirmed and locked songs never change (since 2026-12-14 the padlock and Confirm are one thing).

The scoring runs in its own process (python app/learner.py lesson): the scoreboard's dry() swaps engine functions for
the whole process, so it must never run inside the app's server. The server waits for it and then redoes the songs.
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine as E  # noqa: E402

EVERY = 5          # Andy 09:02: a lesson after every 5 confirmed songs
# Honest scoring (Andy 2026-12-14 16:06): a fit always looks better on the songs it was fitted to, so a lesson is
# judged on songs it did not learn from. His answers are dealt into FOLDS piles; each pile is scored with numbers
# fitted on the other piles only. It switches by itself only when that held-out score is up by MARGIN or more.
FOLDS = 4
ALL_KEY = {"nobeat": "nobeat", "next": "section_w", "fills": "fill", "grid": "grid", "names": "names", "intro": "intro"}
MIN_SONGS = 8      # answers of a kind before its numbers are fitted at all (was 3 to 5)
MARGIN = 2         # held-out gain needed to count as Helping (was 1, on the same songs it learned from)
STORE = E.STATE / "learned.json"
DIR = E.STATE / "learner"
VERDICT = {"helping": "Helping", "neutral": "Neutral", "worse": "Making it worse"}
_OVERRIDE: dict | None = None   # what a lesson is trying (only inside the lesson's own process)
_LOCK = threading.Lock()
RUN = {"running": False, "step": "", "lesson": None, "error": None}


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
    if _OVERRIDE and "kinds" in _OVERRIDE:
        return copy.deepcopy(_OVERRIDE["kinds"])
    return copy.deepcopy(load().get("kinds") or {})


def extra() -> dict:
    """{"section_w": ..., "loop": ..., "fill": ...}: the finders' learned numbers, the same for every song."""
    if _OVERRIDE and "all" in _OVERRIDE:
        return copy.deepcopy(_OVERRIDE["all"])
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


@contextlib.contextmanager
def trying(kinds_=None, all_=None):
    """Score with other numbers for the time of the block (lesson process only)."""
    global _OVERRIDE
    old = _OVERRIDE
    _OVERRIDE = {"kinds": kinds_ if kinds_ is not None else kinds(), "all": all_ if all_ is not None else extra()}
    try:
        yield
    finally:
        _OVERRIDE = old


# ---------- when ----------
def _checked() -> dict:
    """rel -> the Check steps he walked on it (train.checked_steps)."""
    try:
        import train
        return train.checked_steps()
    except Exception:  # noqa: BLE001
        return {}


def _held() -> set:
    """Songs Andy held back from teaching (train.json "no_teach": true; Andy 02:20 Dec 20: "except the ones that were
    causing me trouble"). They still count as checked, so Teach Scan never redoes them; they just teach nothing."""
    try:
        import train
        return {r for r, x in (train._read().get("songs") or {}).items() if isinstance(x, dict) and x.get("no_teach")}
    except Exception:  # noqa: BLE001
        return set()


def _confirms() -> int:
    """Songs Andy checked in Check (Andy 19:09 Dec 18: only checked steps teach; a Set elsewhere doesn't count)."""
    return len(_checked())


# which Check step each fit learns from (train.TSTEPS ids): 0 Beats, 7 Bar 1, 2 Parts (fills are checked with them)
TOPIC = {"_one_candidates": 7, "_grid_candidate": 0, "_next_candidate": 2, "_names_candidate": 2,
         "_intro_candidate": 2, "_fills_candidate": 2}


def ready() -> dict:
    """How many checked songs each Check step has to teach with: {beats, bar1, parts}."""
    ck = _checked()
    return {k: sum(1 for v in ck.values() if i in v) for k, i in (("beats", 0), ("bar1", 7), ("parts", 2))}


def due() -> int:
    """Checked songs since the last lesson (Teach Scan's "N new"). Andy 02:14 Dec 20: Teach Scan stayed grey after 24
    new checks: this used to subtract the last lesson's count of CONFIRMED songs (142 on the Mac) from the count of
    CHECKED songs (47), so it read 0. Now: songs whose Check record changed after the last lesson started."""
    try:
        import train
        songs = train._read().get("songs") or {}
    except Exception:  # noqa: BLE001
        return 0
    last = 0.0
    for L in lessons()[:1]:
        try:
            last = time.mktime(time.strptime(L["at"], "%Y-%m-%d %H:%M:%S"))
        except Exception:  # noqa: BLE001
            pass
    return sum(1 for x in songs.values() if isinstance(x, dict) and x.get("checked") and not x.get("no_teach") and float(x.get("at") or 0) > last)


def on_confirm():
    """Every Confirm: after 5 new confirmed songs, a lesson starts by itself (not during a scan).
    Andy 21:59 Dec 16 turned this off (lessons ran from Learn now); Andy 03:01 Dec 18 took Learn now away and made
    learning automatic again ("every set song teaches Scan"), so it is on unless the setting "autoLessons" is Off."""
    # Andy 19:10 Dec 18: "add a button to Teach Scan": lessons run only from that button (Scan page), on the steps he
    # checked. Nothing starts by itself unless the hidden setting autoLessons is turned On.
    if E.settings().get("autoLessons") not in (True, "On"):
        return
    try:
        if due() >= EVERY and not RUN["running"] and not (E.job() or {}).get("running"):
            start()
    except Exception as e:  # noqa: BLE001
        E._log(f"learner: lesson not started ({e})")


# ---------- a lesson (own process) ----------
def _opening(rel: str) -> str | None:
    x = E.tray_row(rel)
    return (x or {}).get("opening")


def _one_candidates(rows, need: int = MIN_SONGS) -> list:
    """Per kind of song with enough of his Ones: the groove finder's numbers that get most of them on the beat."""
    import bakeoff as B
    by: dict = {}
    for t in rows:
        if t.get("no_key"):
            continue
        try:  # a No beat song's Bar 1 is just its first sound: nothing for the groove finder to learn
            if E.mark_of(E.rel_to_path(t["rel"])).get("feel") == "nobeat":
                continue
        except Exception:  # noqa: BLE001
            pass
        op = _opening(t["rel"])
        if op:
            by.setdefault(op, []).append(t)
    out = []
    K = kinds()
    for op, ts in sorted(by.items()):
        if len(ts) < need:
            continue
        data, ans = [], {}
        for t in ts:
            try:
                x = B.song_data(t["rel"])
            except Exception:  # noqa: BLE001
                x = None
            if x:
                data.append(x)
                ans[t["rel"]] = {"drop": float(t["one"])}
        if len(data) < need:
            continue
        cur = {**E.groove_params(), **((K.get(op) or {}).get("drop") or {})}
        best, _ = B._search(data, ans, cur)
        r0 = B.score(data, ans, cur)[0]
        r1 = B.score(data, ans, best)[0]
        if r1 > r0:
            nk = copy.deepcopy(K)
            nk.setdefault(op, {})["drop"] = {k: float(v) for k, v in best.items()}
            out.append({"id": f"one:{op}", "marker": "one", "kind": op,
                        "label": f"Groove on {E.OPENINGS_ALL.get(op, op).lower()} songs", "fit": [r0, r1, len(data)],
                        "kinds": nk})
    return out


def _next_candidate(rows, need: int = MIN_SONGS) -> list:
    import numpy as np
    import section_learn as SL
    items = []
    for t in rows:
        if t.get("next") is None:
            continue
        s = E.rel_to_path(t["rel"])
        try:
            b, _, _ = E.beats_for(s)
            b = np.asarray(b, float)
            F = SL.features(s, b, float(t["one"]))
            k = SL.truth_k(F, float(t["next"]), min(0.15, 0.33 * float(np.median(np.diff(b))))) if F else None
        except Exception:  # noqa: BLE001
            continue
        if k is not None:
            items.append((F, k))
    if len(items) < need:
        return []
    A = extra()
    cur = json.loads(json.dumps(SL.DEFAULT))
    got = A.get("section_w") or {}
    cur["on"] = int(got.get("on", cur["on"]))
    cur["w"].update(got.get("w") or {})
    now = SL.score(items, cur["w"])
    best, new = SL.fit(items, cur)
    if new <= now:
        return []
    na = copy.deepcopy(A)
    na["section_w"] = best
    return [{"id": "next", "marker": "next", "label": "Next part", "fit": [now, new, len(items)], "all": na}]


def _fills_candidate(rows, need: int = MIN_SONGS) -> list:
    """The fill finder's numbers (how much busier, shortest, longest) that find most of his checked fills."""
    import itertools
    import numpy as np
    import fills as FL
    import tuning
    songs = []
    for t in rows:
        if "fills" not in t:
            continue
        s = E.rel_to_path(t["rel"])
        try:
            b, d, _ = E.beats_for(s)
            songs.append((s, np.asarray(b, float), np.asarray(d, float), t))
        except Exception:  # noqa: BLE001
            continue
    if len(songs) < need:
        return []
    keys = list(tuning.RANGES["fill"])
    cur = {**tuning.DEFAULTS["fill"], **(extra().get("fill") or {})}

    def score(prm):
        ok = 0
        for s, b, d, t in songs:
            try:
                got = FL.find(s, b, d, t["one"], prm={**cur, **prm}, part_starts=E.part_times(s))
            except Exception:  # noqa: BLE001
                continue
            tol = min(0.15, 0.33 * float(np.median(np.diff(b))))
            left = [float(x["t"][0]) for x in got]
            for f in t["fills"]:
                j = min(range(len(left)), key=lambda i: abs(left[i] - f), default=None)
                if j is not None and abs(left[j] - f) <= tol:
                    ok += 1
                    left.pop(j)
            ok -= len(left)
        return ok
    now = score({k: cur[k] for k in keys})
    best, best_s = None, now
    for vals in itertools.product(*(tuning.RANGES["fill"][k] for k in keys)):
        cand = dict(zip(keys, vals))
        if cand["shortest"] > cand["longest"]:
            continue
        sc = score(cand)
        if sc > best_s:
            best, best_s = cand, sc
    if not best:
        return []
    na = copy.deepcopy(extra())
    na["fill"] = {**(na.get("fill") or {}), **best}
    return [{"id": "fills", "marker": "fills", "label": "Fills", "fit": [now, best_s, len(songs)], "all": na}]


# ---------- Andy 23:55 Dec 15: grid, part names and Intro learn from his marks too ----------
def _grid_candidate(rows, need: int = 3) -> list:
    """The share of drum hits on a straight grid above which the grid is drawn straight from The One (his grid
    fixes are the answers: scoreboard.grid_truth). Picks the share that gets most of his bars' 1s right."""
    import scoreboard as SB
    use = [t for t in rows if t.get("grid")]
    print(f"    grid: {len(use)} songs with your grid fixes", flush=True)
    if len(use) < need:
        return []
    b = SB.check(markers=("grid",), rows=copy.deepcopy(use))
    F = b["markers"]["grid"]["finders"]
    if not F:
        return []
    now = F.get("today", {}).get("right", 0)
    best = max((k for k in F if k.startswith("straight at")), key=lambda k: (F[k]["right"], int(k.split()[-1][:-1])), default=None)
    if best is None or F[best]["right"] <= now:
        return []
    thr = int(best.split()[-1][:-1]) / 100
    na = copy.deepcopy(extra())
    na["grid"] = {"straight": thr}
    return [{"id": "grid", "marker": "grid", "label": f"Grid: straight from the drums when {int(thr * 100)}%+ of hits fit",
             "fit": [now, F[best]["right"], len(use)], "all": na}]


NAME_TRY = {"alike": (0.86, 0.89, 0.92, 0.95), "sung": (0.2, 0.3, 0.45), "sung_share": (0.35, 0.5, 0.65),
            "break_db": (4.0, 6.0, 9.0), "pre_max": (4, 8), "post_max": (2, 4, 8)}


def _names_candidate(rows, need: int = MIN_SONGS) -> list:
    """The part-naming numbers (parts.NAME_W) that name most of his marked parts right, on his own starts."""
    import numpy as np
    import parts as PT
    import scoreboard as SB
    songs = []
    for t in rows:
        if not t.get("parts") or t.get("gone"):
            continue
        try:
            s = E.rel_to_path(t["rel"])
            b, d, _ = E.beats_for(s)
            B = PT.bar_features(s, np.asarray(b, float), t["one"])
            if B is not None:
                songs.append((s, np.asarray(b, float), np.asarray(d, float), t, B))
        except Exception:  # noqa: BLE001
            continue
    if len(songs) < need:
        print(f"    names: only {len(songs)} songs with named parts (need {need})", flush=True)
        return []

    def score(w):
        ok = 0
        with trying(None, {**extra(), "names": w}):
            for s, b, d, t, _ in songs:
                try:
                    g = SB._names_finders(s, b, d, t)["today"]
                    ok += SB.score_song("names", t, g, b, E.bar_len(s))[1]
                except Exception:  # noqa: BLE001
                    continue
        return ok
    cur = {**PT.NAME_W, **(extra().get("names") or {})}
    now = score(cur)
    best, best_s = None, now
    w = dict(cur)  # one number at a time, twice over (a full grid is too slow for every pile)
    for _ in range(2):
        for k, vals in NAME_TRY.items():
            for v in vals:
                cand = {**w, k: v}
                sc = score(cand)
                if sc > best_s:
                    best, best_s, w = dict(cand), sc, dict(cand)
    print(f"    names: {len(songs)} songs, today {now} right, best {best_s}", flush=True)
    if not best:
        return []
    na = copy.deepcopy(extra())
    na["names"] = best
    return [{"id": "names", "marker": "names", "label": "Part names", "fit": [now, best_s, len(songs)], "all": na}]


INTRO_TRY = {"min_bars": (1, 2, 3, 4), "db": (-6.0, -3.0, 0.0, 3.0, 6.0)}


def _intro_candidate(rows, need: int = MIN_SONGS) -> list:
    """The Intro finder's numbers (how many bars before The One at least, how loud an instrument must be to count)
    that put it on most of his Intros without adding ones he doesn't have."""
    import itertools
    import numpy as np
    import scoreboard as SB
    songs = []
    for t in rows:
        if not SB.wants(t, "intro") or t.get("gone"):
            continue
        try:
            s = E.rel_to_path(t["rel"])
            b, d, _ = E.beats_for(s)
            songs.append((s, np.asarray(b, float), np.asarray(d, float), t))
        except Exception:  # noqa: BLE001
            continue
    if len(songs) < need:
        print(f"    intro: only {len(songs)} songs (need {need})", flush=True)
        return []

    def score(p):
        pts = 0
        with trying(None, {**extra(), "intro": p}):
            for s, b, d, t in songs:
                try:
                    sp = E._intro_spot(s, b, t["one"], d)
                    g = sp[0] if sp and sp[1] < 0 else None
                    u, r, near, x = SB.score_song("intro", t, g, b, E.bar_len(s))
                    pts += r - x
                except Exception:  # noqa: BLE001
                    continue
        return pts
    cur = {"min_bars": E.INTRO["min_bars"], "db": 0.0, **(extra().get("intro") or {})}
    now = score(cur)
    best, best_s = None, now
    for mb, db in itertools.product(INTRO_TRY["min_bars"], INTRO_TRY["db"]):
        cand = {"min_bars": mb, "db": db}
        if cand == {k: cur[k] for k in cand}:
            continue
        sc = score(cand)
        if sc > best_s:
            best, best_s = cand, sc
    print(f"    intro: {len(songs)} songs, today {now} points, best {best_s} {best}", flush=True)
    if not best:
        return []
    na = copy.deepcopy(extra())
    na["intro"] = best
    return [{"id": "intro", "marker": "intro", "label": f"Intro finder: {best['min_bars']}+ bars, level {best['db']:+.0f} dB",
             "fit": [now, best_s, len(songs)], "all": na}]


def _fold(rel: str) -> int:
    """Which pile a song is dealt into: the same pile every lesson, whatever else is in the library."""
    return int(hashlib.sha1(rel.encode()).hexdigest(), 16) % FOLDS


def _held_out(fn, rows, cands, before, progress=print) -> dict:
    """{candidate id: board}: every song scored with numbers fitted WITHOUT that song's pile. A pile whose fit
    finds nothing better keeps today's numbers, so it scores as before."""
    import scoreboard as SB
    parts: dict = {c["id"]: [] for c in cands}
    for k in range(FOLDS):
        test = [t for t in rows if _fold(t["rel"]) == k]
        if not test:
            continue
        progress(f"  held-out pile {k + 1} of {FOLDS} ({len(test)} songs)")
        try:
            got = {c["id"]: c for c in fn([t for t in rows if _fold(t["rel"]) != k], need=max(3, MIN_SONGS // 2))}
        except Exception as e:  # noqa: BLE001
            progress(f"  pile {k + 1} not fitted ({e})")
            got = {}
        rels = {t["rel"] for t in test}
        for cid in parts:
            c = got.get(cid)
            if c is None:
                parts[cid].append(SB.only(before, rels))
            else:
                with trying(c.get("kinds"), c.get("all")):
                    parts[cid].append(SB.check(rows=copy.deepcopy(test)))
    return {cid: SB.merge(bs) for cid, bs in parts.items()}


def _nobeat_candidate(ck: dict, progress=print, need: int = 3):
    """The No beat numbers (engine.NOBEAT: shortest beat span, how steady a drumless song must be) that sort most of
    the songs he checked right: his No beat answers vs the songs he gave a beat. Needs `need` No beat answers."""
    import numpy as np
    rows = []
    for rel, steps in ck.items():
        if 0 not in steps:
            continue
        try:
            s = E.rel_to_path(rel)
            m = E.mark_of(s)
            b, _, _ = E.beats_for(s)
        except Exception:  # noqa: BLE001
            continue
        x = E.tray_row(rel, {}) or {}
        drm = E.stem_path(s, "drm")
        rows.append({"nobeat": m.get("feel") == "nobeat", "span": float(b[-1] - b[0]) if len(b) > 1 else 0.0,
                     "no_drums": drm is None or "Silent stems" in str(drm.parent),
                     "steady": float((x.get("count_health") or {}).get("steady") or 0)})
    yes = sum(r["nobeat"] for r in rows)
    progress(f"    no beat: {yes} of {len(rows)} checked songs")
    if yes < need or len(rows) - yes < need:
        return None
    say = lambda p: sum((r["span"] < p["min_s"] or (r["no_drums"] and r["steady"] < p["steady"])) == r["nobeat"] for r in rows)  # noqa: E731
    cur = {**E.NOBEAT, **(extra().get("nobeat") or {})}
    now = say(cur)
    best = max(({"min_s": a, "steady": round(float(t), 2)} for a in (30.0, 45.0, 60.0, 90.0) for t in np.arange(0.3, 0.91, 0.05)),
               key=lambda p: (say(p), -abs(p["steady"] - cur["steady"]) - abs(p["min_s"] - cur["min_s"]) / 100))
    got = say(best)
    na = copy.deepcopy(extra())
    na["nobeat"] = best
    return {"id": "nobeat", "label": f"No beat: under {best['min_s']:.0f} s of beats, or no drums and steadiness under {best['steady']:.2f}",
            "marker": "nobeat", "kind": None, "verdict": "helping" if got > now else "neutral",
            "said": f"No beat {now} → {got} of {len(rows)} right", "gate": None, "fit": [now, got, len(rows)], "held_out": False,
            "kinds": None, "all": na}


def _verdict(g: dict, marker: str) -> str:
    if g["ok"] and g["after"].get(marker, 0) - g["before"].get(marker, 0) >= MARGIN:
        return "helping"
    if g["down"] or g["after"].get(marker, 0) < g["before"].get(marker, 0):
        return "worse"
    return "neutral"


def _say(g: dict, marker: str) -> str:
    """'The One 23 -> 25' plus whatever else moved."""
    import scoreboard as SB
    bits = [f"{SB.NAMES[marker]} {g['before'].get(marker, 0)} → {g['after'].get(marker, 0)}"]
    for mk in g["down"]:
        if mk != marker:
            bits.append(f"{SB.NAMES[mk]} {g['before'][mk]} → {g['after'][mk]}")
    return ", ".join(bits)


def lesson(progress=print, only=None, save=True) -> dict:
    """Try every fit on Andy's answers and score each on the scoreboard, before and after. Writes nothing to songs."""
    import scoreboard as SB
    d = load()
    lid = int(d.get("next_lesson", 1))
    n_conf = _confirms()
    progress("reading your answers")
    rows = SB.truths()
    ck = {r: st for r, st in _checked().items() if r not in _held()}  # Andy 02:20 Dec 20: songs he holds back don't teach
    have = {t["rel"] for t in rows}
    for t in rows:  # a song he set AND checked or fixed Bar 1 on: its Bar 1 is an answer, whatever the notebook row says
        if 7 in ck.get(t["rel"], ()):
            t["no_key"] = False
    for rel, steps in ck.items():  # Andy 19:10 Dec 18: a Beats + Bar 1 test check counts too (a draft, not set)
        if rel in have or not (steps & {0, 7}):
            continue
        try:
            s = E.rel_to_path(rel)
            m = E.mark_of(s)
        except Exception:  # noqa: BLE001
            continue
        if m.get("drop") is None or not s.is_file():
            continue
        t = {"rel": rel, "one": float(m["drop"]), "next": None, "intro": None, "bpm": None, "src": "check", "no_key": 7 not in steps}  # a Bar 1 he checked or fixed IS an answer (Dec 19: these were never scored or learned from)
        if 0 in steps:
            try:
                g = SB.grid_truth(s, checked=True)
            except Exception:  # noqa: BLE001
                g = None
            if g:
                t["grid"] = g
        rows.append(t)
    rows = [t for t in rows if t["rel"] in ck]  # only songs he checked teach (and only the steps he checked, below)
    progress(f"{len(rows)} checked songs: scoring today's finders")
    before = SB.check(rows=copy.deepcopy(rows))
    cands, held = [], {}
    fns = (_one_candidates, _next_candidate, _fills_candidate, _grid_candidate, _names_candidate, _intro_candidate)
    if only:  # learner.py try grid names intro: only these, nothing written
        fns = [f for f in fns if any(o in f.__name__ for o in only)]
    for fn in fns:
        try:
            progress(f"fitting: {fn.__name__.strip('_').replace('_candidates', '').replace('_candidate', '')}")
            step = TOPIC.get(fn.__name__)
            frows = [t for t in rows if step is None or step in ck.get(t["rel"], ())]
            if not frows:
                progress("  no checked songs for this step yet")
                continue
            with SB.ghosts():  # answers whose audio is gone are learned from too (their saved listening)
                got = fn(frows)
                if got:
                    held.update(_held_out(fn, frows, got, before, progress))
                    sub = SB.only(before, {t["rel"] for t in frows})
                    for c in got:
                        c["before"] = sub
            cands += got
        except Exception as e:  # noqa: BLE001
            progress(f"{fn.__name__} skipped ({e})")
    results = []
    for c in cands:
        g = SB.gate(c.get("before") or before, held[c["id"]], c["marker"])  # judged on songs the numbers were not fitted to (the same checked songs)
        results.append({"id": c["id"], "label": c["label"], "marker": c["marker"], "kind": c.get("kind"),
                        "verdict": _verdict(g, c["marker"]), "said": _say(g, c["marker"]), "gate": g, "fit": c["fit"],
                        "held_out": True, "kinds": c.get("kinds"), "all": c.get("all")})
    use = [r for r in results if r["verdict"] == "helping"]
    board = before
    if len(use) > 1:  # several helping: together they must still help (one finder's change can move the next one's)
        K, A = kinds(), extra()
        for r in use:
            if r.get("kinds"):
                K[r["kind"]] = r["kinds"][r["kind"]]
            if r.get("all"):
                key = ALL_KEY[r["marker"]]
                A[key] = r["all"][key]
        progress("checking the helping ones together")
        with trying(K, A):
            both = SB.check(rows=copy.deepcopy(rows))
        pts = lambda b: {mk: v.get("right", 0) - v.get("extra", 0) for mk, v in SB.summary(b).items()}  # noqa: E731
        pb, pa = pts(before), pts(both)
        if any(pa[mk] < pb[mk] for mk in pb) or not any(pa[mk] > pb[mk] for mk in pb):
            best = max(use, key=lambda r: r["gate"]["after"][r["marker"]] - r["gate"]["before"][r["marker"]])
            for r in use:
                if r is not best:
                    r["verdict"], r["note"] = "neutral", "helped alone but not together with the others"
            use = [best]
        else:
            board = both
    if use and len(use) == 1:
        with trying(use[0].get("kinds"), use[0].get("all")):
            board = SB.check(rows=copy.deepcopy(rows))
    try:  # Andy's card 23:56 Dec 19: his No beat answers teach Scan to spot songs with no steady beat
        nb = _nobeat_candidate(ck, progress)
    except Exception as e:  # noqa: BLE001
        nb = None
        progress(f"no beat skipped ({e})")
    if nb:
        results.append(nb)
        if nb["verdict"] == "helping":
            use = use + [nb]
    out = {"id": lid, "at": time.strftime("%Y-%m-%d %H:%M:%S"), "confirms": n_conf, "songs": len(rows),
           "before": SB.summary(before), "after": SB.summary(board), "results": results,
           "use": [r["id"] for r in use], "applied": False, "changes": []}
    if save:
        SB.save(board)
    return out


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
    return {"due": due(), "every": EVERY, "run": dict(RUN), "lessons": lessons()[:10], "ready": ready()}


def start() -> dict:
    """Run a lesson now: score in its own process, then (here, in the server) put the helping changes in."""
    if RUN["running"]:
        return {"started": False, "why": "Scan is already learning"}
    if (E.job() or {}).get("running"):
        return {"started": False, "why": "a scan is running; it learns when the scan is done"}
    DIR.mkdir(parents=True, exist_ok=True)
    RUN.update(running=True, step="Learning from your answers", lesson=None, error=None)

    def go():
        try:
            lid = int(load().get("next_lesson", 1))
            log = open(DIR / "last-lesson.log", "w")
            p = subprocess.run([sys.executable, str(Path(__file__).resolve()), "lesson"],
                               cwd=str(Path(__file__).resolve().parent), stdout=log, stderr=subprocess.STDOUT,
                               env=dict(os.environ), timeout=3 * 3600)
            if p.returncode != 0 or not _lesson_file(lid).exists():
                raise RuntimeError(f"the lesson stopped (see {DIR / 'last-lesson.log'})")
            RUN.update(lesson=lid, step="Putting in what helped")
            apply(lid)
        except Exception as e:  # noqa: BLE001
            RUN["error"] = str(e)
            E._log(f"learner: {e}")
        finally:
            RUN.update(running=False, step="")
    threading.Thread(target=go, daemon=True).start()
    return {"started": True}


def apply(lid: int) -> dict:
    """Keep the helping changes in the store, then redo every unconfirmed, unlocked song they move."""
    f = _lesson_file(lid)
    L = json.loads(f.read_text())
    if L.get("applied"):
        return {"n": len(L.get("changes") or [])}
    d = load()
    L["was"] = {"kinds": copy.deepcopy(d.get("kinds") or {}), "all": copy.deepcopy(d.get("all") or {})}
    use = [r for r in L["results"] if r["id"] in L["use"]]
    for r in use:
        if r.get("kinds"):
            d.setdefault("kinds", {})[r["kind"]] = r["kinds"][r["kind"]]
        if r.get("all"):
            key = ALL_KEY[r["marker"]]
            d.setdefault("all", {})[key] = r["all"][key]
    d["confirms"] = L["confirms"]
    d["next_lesson"] = lid + 1
    _save(d)
    L["applied"] = time.strftime("%Y-%m-%d %H:%M:%S")
    f.write_text(json.dumps(L, indent=1, default=str))
    if use:
        _redo(L, use)
    return {"n": len(L.get("changes") or [])}


def _todo(op: str | None = None) -> list:
    out = []
    for x in E.tray():
        if x.get("st") != "done" or x.get("reviewed"):
            continue
        if op and x.get("opening") != op:
            continue
        out.append(x["rel"])
    return out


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


def _redo(L: dict, use: list):
    """Redo the songs (a job, like a scan): each changed song keeps where its history was, for Undo this lesson."""
    import numpy as np
    import bakeoff as B
    import questions as Q
    nb = E._nb()
    plan = []
    for r in use:
        if r["marker"] == "nobeat":  # new scans use it; nothing to redo on scanned songs
            continue
        if r["marker"] == "one":
            plan += [(rel, r) for rel in _todo(r["kind"])]
        else:
            plan += [(rel, r) for rel in _todo()]
    E.JOB.update(running=True, kind="relearn", step=f"Scan learned #{L['id']}: redoing unconfirmed songs", song="", done=0,
                 total=len(plan), error=None, stop=False)
    changes = []
    ck = _checked()
    STEP = {"one": 7, "next": 2, "fills": 2}

    def go():
        E._WHO.v = "learner"
        try:
            for rel, r in plan:
                if E.JOB.get("stop"):
                    break
                s = E.rel_to_path(rel)
                E.JOB.update(song=s.stem)
                try:
                    if not _free(s, rel, STEP.get(r["marker"]), ck):
                        continue
                    pos = nb.position(s)
                    m = E.mark_of(s)
                    moved = False
                    if r["marker"] == "one":
                        moved = bool(B.redecide(rel))
                    elif r["marker"] == "next":
                        moved = bool(Q._resection(rel))
                    elif r["marker"] == "fills" and m.get("drop") is not None and not m.get("fill_checked"):
                        import fills as FL
                        b, d, _ = E.beats_for(s)
                        got = FL.find(s, np.asarray(b, float), np.asarray(d, float), float(m["drop"]), part_starts=E.part_times(s))
                        mine = [f for f in (m.get("fills") or []) if f.get("by") == "andy"]
                        old = [f for f in (m.get("fills") or []) if f.get("by") != "andy" and not f.get("removed")]
                        sig = lambda fs: sorted(round(float(f["t"][0]), 1) for f in fs)  # noqa: E731
                        if sig(got) != sig(old):
                            E.save_mark(s, fills=FL.merge([dict(f, by="app") for f in got], mine) + [f for f in mine if f.get("removed")])
                            moved = True
                    if moved:
                        E.save_mark(s, relearned=L["id"])
                        E.tray_update(rel, relearned=L["id"])
                        changes.append({"rel": rel, "name": s.stem, "marker": r["marker"], "pos": pos})
                except Exception as e:  # noqa: BLE001
                    E._log(f"{s.name}: not redone ({e})")
                finally:
                    E.JOB["done"] += 1
            E._log(f"Scan learned #{L['id']}: {len(changes)} unset song{'s' if len(changes) != 1 else ''} redone")
        finally:
            E.JOB.update(running=False, step="", song="")
            L["changes"] = changes
            _lesson_file(L["id"]).write_text(json.dumps(L, indent=1, default=str))
    threading.Thread(target=go, daemon=True).start()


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
                    a = answers(s.parent, E._read(E.STATE / "last-answers.json", {}))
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


def main(argv):
    if argv[:1] == ["lesson"]:
        DIR.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        L = lesson(lambda s: print(f"{time.time() - t0:5.0f}s  {s}", flush=True))
        _lesson_file(L["id"]).write_text(json.dumps(L, indent=1, default=str))
        for r in L["results"]:
            print(f"{VERDICT[r['verdict']]:16s} {r['label']}: {r['said']}")
        print("nothing to try" if not L["results"] else f"use: {L['use']}")
    elif argv[:1] == ["try"]:  # Andy 23:55 Dec 15: score new lessons before and after, write nothing
        t0 = time.time()
        L = lesson(lambda s: print(f"{time.time() - t0:5.0f}s  {s}", flush=True), only=argv[1:] or None, save=False)
        for mk, v in L["before"].items():
            a = L["after"].get(mk, {})
            print(f"{v.get('name', mk):20s} songs-units {v.get('of', 0):6}  right {v.get('right', 0):6} -> {a.get('right', 0):6}  extra {v.get('extra', 0):4} -> {a.get('extra', 0):4}  best finder: {v.get('best')} ({v.get('best_right')})")
        for r in L["results"]:
            g = r.get("gate") or {}
            print(f"{VERDICT[r['verdict']]:16s} {r['label']}: {r['said']}  (fit on all songs: {r['fit'][0]} -> {r['fit'][1]} on {r['fit'][2]} songs; held-out {g.get('before', {}).get(r['marker'])} -> {g.get('after', {}).get(r['marker'])})")
        print("nothing to try" if not L["results"] else f"would use: {L['use']}")
    elif argv[:1] == ["show"]:
        print(json.dumps(overview(), indent=1, default=str))
    else:
        print("usage: learner.py lesson | try [grid names intro] | show")


if __name__ == "__main__":
    # the finders import "learner" by name: make that THIS module, or the numbers a lesson tries (trying()) are
    # never seen by them and every candidate scores the same as today (found 2026-12-16 on the Mac try run)
    sys.modules.setdefault("learner", sys.modules[__name__])
    main(sys.argv[1:])
