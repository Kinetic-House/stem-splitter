"""The scoreboard: every marker finder scored on Andy's own answers (ADR 0087, Andy 2026-12-14 05:32-05:38).

One place answers "how good is the app at placing each marker?". For every marker Andy has set by hand (The One,
the next part, Intro, Pickup, tempo, part starts and names, fills, loops) it runs every finder the app has for that
marker on the songs where he set it, and counts:

  right      the finder put it on the same beat as Andy (same bar and name for parts, same bars for loops,
             the same tempo and not half or double for tempo)
  bar        within a bar of his (a second number, never the score)
  extra      the finder added one where he has none (Intro, Pickup, fills, parts): counts against it

"today" is the finder the app uses now (the same code the batch runs: engine.place_one, find_section, ...); the
others are the other finders still in the code, so a better one can be seen and a useless one retired.

Each marker is scored on its own: later markers get Andy's earlier ones (the next part is found from HIS One), so
a better One finder doesn't move the next-part score.

Nothing is ever written to a song: check() runs inside dry(), which swaps every save for a scratch copy in memory.
Run it in its own process (python app/scoreboard.py check), never inside the app's server, because dry() swaps
engine functions for the whole process.

Gate (Andy 05:34): a finder change goes in only when its marker's score goes up and no other marker's goes down
(gate()); the songs a change broke are listed so he can hear them.
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import json
import pickle
import sys
import time
import traceback
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine as E  # noqa: E402

MARKERS = ("one", "next", "intro", "pickup", "tempo", "parts", "fills", "loops", "names", "grid")
NAMES = {"one": "Groove", "next": "Next part", "intro": "Intro", "pickup": "Pickup", "tempo": "Tempo",
         "parts": "Parts", "fills": "Fills", "loops": "Loops", "names": "Part names", "grid": "Grid on the drums"}
GRID_TOL = 0.03  # a bar's 1 within 30 ms of his saved grid counts as right
DIR = E.STATE / "scoreboard"


# ---------- answers whose audio is gone (Andy 2026-12-14 "Honest scoring first") ----------
# The test folders were trashed on 2026-12-13, but his answers on them are kept, and so is what the app heard on
# their stems (state/app/hear, by the old stem path) and their grids (the old per-folder state/undo/<folder>-<hash>/
# beats-cache.pkl). That is enough to run the finders, so those answers are scored too. Nothing is written for them.
OLD_RULES = "2026-12-13 06:40"  # Intro and Pickup became separate markers (ADR 0083); older answers mix them
GHOSTS: dict = {}  # str(old song path) -> {"grid": (beats, downs, note), "marks": {...}, "stems": {type: old stem path}}


def _old_dir(song: Path) -> Path:
    folder = Path(song).parent.resolve()
    return E._aps().STATE / (folder.name + "-" + hashlib.sha1(str(folder).encode()).hexdigest()[:8])


def ghost(song: Path) -> dict | None:
    """What is left of a song whose file is gone: its old grid, its old marks and the stems the app heard.
    None unless there is a grid and a heard drum stem (no finder runs without those)."""
    import hear
    song = Path(song)
    k = str(song)
    if k in GHOSTS:
        return GHOSTS[k]
    d = _old_dir(song)
    try:
        b, dn = pickle.loads((d / "beats-cache.pkl").read_bytes())[song.name]
    except Exception:  # noqa: BLE001
        return None
    stems = {}
    for typ in ("drm", "ton", "vox"):
        for sd in E._stem_dirs(song):
            f = sd / f"{E.base_name(song)} ({typ}).flac"
            if hear.heard(f):
                stems[typ] = f
                break
    if "drm" not in stems or len(b) < 24:
        return None
    marks = (E._read(d / "marks.json", {}) or {}).get(song.stem) or {}
    note = (E._read(d / "grid-notes.json", {}) or {}).get(song.name, "")
    GHOSTS[k] = {"grid": (np.asarray(b, float), np.asarray(dn, float), note), "marks": E.norm_mark(dict(marks)), "stems": stems}
    return GHOSTS[k]


@contextlib.contextmanager
def ghosts():
    """While this is open, a song in GHOSTS reads its old grid, marks and heard stems; every other song is untouched."""
    real = {"beats_for": E.beats_for, "mark_of": E.mark_of, "stem_path": E.stem_path}

    def beats_for(song):
        g = GHOSTS.get(str(Path(song)))
        return g["grid"] if g else real["beats_for"](song)

    def mark_of(song):
        g = GHOSTS.get(str(Path(song)))
        return copy.deepcopy(g["marks"]) if g else real["mark_of"](song)

    def stem_path(song, typ):
        g = GHOSTS.get(str(Path(song)))
        return g["stems"].get(typ) if g else real["stem_path"](song, typ)

    try:
        E.beats_for, E.mark_of, E.stem_path = beats_for, mark_of, stem_path
        yield
    finally:
        E.beats_for, E.mark_of, E.stem_path = real["beats_for"], real["mark_of"], real["stem_path"]


def _title(rel: str) -> str:
    return E.base_name(Path(rel)).strip().lower()


# ---------- nothing is written while scoring ----------
@contextlib.contextmanager
def dry():
    """Every write to a song (marks, grid, warp, tray) goes to a scratch copy in memory for the time of the block."""
    nb = E._nb()
    scratch: dict = {}

    def save_mark(song, **kw):
        k = str(Path(song))
        m = scratch.setdefault(k, real_mark_of(song))
        m.update(kw)
        return dict(m)

    def mark_of(song):
        k = str(Path(song))
        return dict(scratch[k]) if k in scratch else real_mark_of(song)

    def beats_for(song):
        gh = GHOSTS.get(str(Path(song)))
        g = gh["grid"] if gh else nb.grid(song)
        if g is None:
            raise LookupError("no grid yet (the scoreboard never tracks beats)")
        return g

    def nothing(*a, **k):
        return None

    stack = contextlib.ExitStack()
    stack.enter_context(ghosts())  # first, so a song whose audio is gone reads its old marks and heard stems
    real_mark_of = E.mark_of
    swaps = {
        (E, "save_mark"): save_mark, (E, "mark_of"): mark_of, (E, "beats_for"): beats_for,
        (E, "store_beats"): nothing, (E, "pin_intro"): nothing, (E, "write_full_warp"): nothing,
        (E, "_write_bytes"): nothing, (E, "_save_tray"): nothing, (E, "tray_update"): nothing, (E, "_log"): nothing,
        (nb, "_save"): nothing, (nb, "_write_json"): nothing, (nb, "_touch"): nothing,
    }
    old = {k: getattr(*k) for k in swaps}
    try:
        for (mod, name), fn in swaps.items():
            setattr(mod, name, fn)
        yield scratch
    finally:
        for (mod, name), fn in old.items():
            setattr(mod, name, fn)
        stack.close()


# ---------- Andy's answers ----------
def _sec_t(sec):
    return sec[1] if isinstance(sec, (list, tuple)) else sec


def _none(v) -> bool:
    return v is None or v == "none"


def truths(limit: int | None = None, only: str | None = None) -> list[dict]:
    """Every song where Andy set at least one marker by hand, with what he set. A song whose audio is gone (a
    trashed test copy) still counts for The One and the next part when its saved listening and old grid are kept;
    its Intro and Pickup count only if answered since they became separate markers (OLD_RULES), never its tempo.
    The One, next part, Intro, Pickup and tempo come from his answer key (songs he touched one by one, never bulk
    Confirm all); parts, fills and loops from his own edits in the song's notebook (parts_by_andy, fill_checked,
    sec_by_andy or loops marked by him)."""
    out, gone = {}, []
    for rel, a in E.answer_key().items():
        try:
            s = E.rel_to_path(rel)
        except ValueError:
            continue
        if only and only not in rel:
            continue
        if a.get("drop") is None:
            continue
        if not s.is_file():
            gone.append((rel, a, s))
            continue
        intro = None if _none(a.get("intro")) or a.get("intro") == "pickup" else a.get("intro_time")
        try:  # Andy 07:36 Dec 16: the Intro PART's start is the answer; an old Intro mark only where there is no Intro part
            m = E.mark_of(s)
            if m.get("parts_by_andy") and any(p.get("name") == "Intro" for p in m.get("parts") or []):
                intro = E.intro_part_t(s, m)
        except Exception:  # noqa: BLE001
            pass
        pick = a.get("pickup", a.get("pickup_time"))
        out[rel] = {"rel": rel, "one": float(a["drop"]), "next": _sec_t(a.get("section")),
                    "intro": intro, "pickup": pick, "bpm": a.get("bpm"), "src": a.get("source")}
    # answers whose audio is gone: scored from what the app heard, unless the same song is answered on disk too
    # (a test copy of a library song: one answer per song, the one he can still open) or twice among the gone
    have = {_title(r) for r in out}
    for rel, a, s in sorted(gone, key=lambda x: str(x[1].get("at") or ""), reverse=True):
        if _title(rel) in have or ghost(s) is None:
            continue
        have.add(_title(rel))
        intro = None if _none(a.get("intro")) or a.get("intro") == "pickup" else a.get("intro_time")
        out[rel] = {"rel": rel, "one": float(a["drop"]), "next": _sec_t(a.get("section")), "intro": intro,
                    "pickup": a.get("pickup", a.get("pickup_time")), "bpm": a.get("bpm"), "src": a.get("source"),
                    "gone": True, "old_rules": str(a.get("at") or "") < OLD_RULES}
    nb = E._nb()
    for f in sorted((nb.home() / "songs").glob("*/*.json")):
        try:
            d = json.loads(f.read_text())
        except Exception:  # noqa: BLE001
            continue
        m = d.get("marks") or {}
        loops = [x for x in (m.get("loops") or []) if x.get("by") == "andy"]
        has = m.get("parts_by_andy") or m.get("fill_checked") or m.get("sec_by_andy") or loops
        if not has or m.get("drop") is None:
            continue
        ps = [p for p in nb.paths_of(d["id"]) if p.exists()]
        if not ps:
            continue
        try:
            rel = E.path_to_rel(ps[-1])
        except Exception:  # noqa: BLE001
            continue
        if only and only not in rel:
            continue
        t = out.setdefault(rel, {"rel": rel, "one": float(m["drop"]), "next": None, "intro": None, "pickup": None,
                                 "bpm": None, "src": "notebook", "no_key": True})
        if m.get("parts_by_andy") and m.get("parts"):
            t["parts"], t["parts_skip"] = E.parts_marked(m["parts"])  # only the parts he marked; blanks and parts he left alone don't count (Andy 06:55 Dec 15)
            t["next_t"] = _sec_t(m.get("section"))
            t["intro_t"] = m.get("intro_time") if not _none(m.get("intro")) else None
        if m.get("fill_checked"):
            t["fills"] = [float(x["t"][0]) for x in (m.get("fills") or []) if not x.get("removed")]
            t["pickup_t"] = m.get("pickup_time")
        lp = []
        if m.get("sec_by_andy"):
            lp += [float(m[k][0]) for k in ("secA", "secB") if m.get(k)]
        lp += [float(x["b"]) for x in loops]
        if lp:
            t["loops"] = sorted(set(lp))
    for t in out.values():  # Andy 23:55 Dec 15: his grid fixes are the grid's answers
        if t.get("gone"):
            continue
        try:
            g = grid_truth(E.rel_to_path(t["rel"]))
        except Exception:  # noqa: BLE001
            g = None
        if g:
            t["grid"] = g
    rows = sorted(out.values(), key=lambda x: x["rel"])
    return rows[:limit] if limit else rows


def grid_truth(s: Path):
    """His grid for a song he set: the saved warp markers, when the song is confirmed (or locked) AND he changed its
    grid himself (an older map is kept in asd-history, or the saved map has a marker he dragged in: a D flag or a
    straight fix). A grid he only accepted is left out: it is the app's own and would teach nothing."""
    m = E.mark_of(s)
    if not (m.get("confirmed") or m.get("locked")):
        return None
    hist = E._aps().undo_dir(s.parent) / "asd-history"
    edited = hist.is_dir() and any(hist.glob(f"{s.name}.*.asd"))
    if not edited:
        return None
    w = (E.read_asd(s) or {}).get("markers") or []
    return [[float(b), float(t)] for b, t in w] if len(w) >= 2 else None


# ---------- the finders, per marker ----------
def _one_finders(s, b, d, t):
    one = E.place_one(s, b, d)
    seen = one["seen"]
    return {"today": one["t"], "groove": seen.get("groove"), "band entry": seen.get("density"),
            "singer": seen.get("vocal"), "vote": one["voted"]}


def _next_finders(s, b, d, t):
    one = t["one"]
    out = {"today": E.find_section(s, b, d, one)}
    cl = E.section_clues(s, b, d, one)
    for k, name in (("singer", "singer clue"), ("band", "band clue"), ("chords", "chords clue")):
        out[name] = cl.get(k)
    c = [v for v in cl.values() if v is not None]
    out["earliest clue"] = min(c) if c else None
    try:
        import section_learn as SL
        out["learned"] = SL.find(s, b, one, SL.current(s)["w"])
    except Exception:  # noqa: BLE001
        out["learned"] = None
    try:
        import parts as PT
        B, st = PT.starts(s, b, one)
        out["parts chain"] = float(B["t"][st[1]]) if B is not None and len(st) > 1 else None
    except Exception:  # noqa: BLE001
        out["parts chain"] = None
    return out


def _intro_finders(s, b, d, t):
    one = t["one"]
    sp = E._intro_spot(s, b, one, d) if E.INTRO.get("auto") else None
    out = {"today": sp[0] if sp and sp[1] < 0 else None}
    if not E.INTRO.get("auto"):
        sp = E._intro_spot(s, b, one, d)
        out["first instrument"] = sp[0] if sp and sp[1] < 0 else None
    try:
        import parts as PT
        P = PT.find(s, b, one, section_t=t.get("next"))
        ip = next((p for p in P if p.get("name") == "Intro"), None)  # before or after the Groove (Andy 07:36 Dec 16)
        out["parts"] = float(ip["t"]) if ip and "t" in ip else None
    except Exception:  # noqa: BLE001
        out["parts"] = None
    return out


def _pickup_finders(s, b, d, t):
    up = E.pickup_spot(s, b, t["one"])  # leads into The One, as the batch does (_auto_pickup)
    return {"today": up[0] if up else None}


def _parts_finders(s, b, d, t):
    import parts as PT
    P = PT.find(s, b, t["one"], section_t=t.get("next_t"), intro_t=t.get("intro_t"))
    N = E.bar_len(s)
    return {"today": [{"b": float(p["rel_bar"] * N), "name": p["name"]} for p in P]}


def _fills_finders(s, b, d, t):
    import fills as FL
    got = FL.find(s, b, d, t["one"], pickup_t=t.get("pickup_t"), part_starts=E.part_times(s))
    return {"today": [float(x["t"][0]) for x in got]}


def _loops_finders(s, b, d, t):
    g = E.read_asd(s) or {}
    bars = max(1, int(E.settings(s.parent).get("sectionBars", 8) or 8))
    out = {}
    r = E.find_loops(s, g.get("markers") or [], bars) if len(g.get("markers") or []) >= 2 else {}
    out["today"] = [float(r["a"][0])] + ([float(r["b"][0])] if r.get("b") else []) if r.get("sure") else []
    m = E.mark_of(s)
    try:
        import parts as PT
        ka, kb = PT.loops_from_parts(s, b, t["one"], m.get("parts") or [], bars) if m.get("parts") else (None, None)
        out["parts"] = [x for x in (ka, kb) if x is not None]
    except Exception:  # noqa: BLE001
        out["parts"] = []
    try:
        import loops
        w = loops.current(s)
        r = loops.find(s, g.get("markers") or [], bars, w)
        out["learned"] = [float(r["a"][0])] + ([float(r["b"][0])] if r.get("b") else []) if r.get("sure") else []
    except Exception:  # noqa: BLE001
        out["learned"] = []
    return out


def _tempo_finders(s, b, d, t):
    """The tempo the app first tracked (the oldest grid in the song's history), never tracked again here."""
    g0 = None
    for h in E._nb().history(s):
        if h.get("grid_was"):
            g0 = h["grid_was"]
            break
    bb = E.from_groove(g0["beats"] if g0 else b, drop=t.get("one"))  # Andy 07:34 Dec 16: from the Groove on
    return {"today": round(60 / float(np.median(np.diff(bb))), 2) if len(bb) > 2 else None}


STRAIGHT_TRY = (0.95, 0.9, 0.85, 0.8, 0.7)


def _grid_finders(s, b, d, t):
    """Today's grid (the tracker, or Live tempo, or straight when the learned share says so) and the straight grid
    fitted to the drums at other shares. The grid is built from HIS One, as the app does once he set it."""
    import soundfile as sf
    aps = E._aps()
    st = E.settings(s.parent)
    aps.MARKER_EVERY = {"Every bar": 1, "Every 2 bars": 2, "Every 8 bars": 8}.get(st.get("markerEvery", "Every 2 bars"), 0) * E.bar_len(s)
    aps.DRIFT_TOL = float(st.get("driftMs", 30)) / 1000
    live = E.song_is_live(s)
    aps.LIVE_BAR, aps.LIVE_DRM, aps.LIVE_AUTO = (E.bar_len(s) if live else 0), E.stem_path(s, "drm"), live == "auto"
    y, sr = sf.read(str(s), always_2d=True)
    one = float(t["one"])
    tracker = aps.grid_markers(y, sr, b, d, one, True, False, straight=1.0)  # 1.0 = never straight
    sh, bpm, ph = aps.straight_fit(y, sr, b, one, drm=aps.LIVE_DRM)
    N = E.bar_len(s)
    if bpm > 0:
        spb, dur = 60.0 / bpm, len(y) / sr
        flat = aps.straight_markers(one, bpm, int(one / spb / N) * N, int((dur - one) / spb / N) * N, True, ph)
    else:
        flat = None
    thr = 0.0 if live == "pick" else E.straight_fit_learned()
    out = {"today": flat if (thr and sh >= thr and flat) else tracker, "tracker": tracker}
    for x in STRAIGHT_TRY:
        out[f"straight at {int(x * 100)}%"] = flat if (flat and sh >= x) else tracker
    t.setdefault("_share", sh)
    return out


def _names_finders(s, b, d, t):
    """Part names on HIS part starts (so only the naming is scored, not where parts start)."""
    import parts as PT
    B = PT.bar_features(s, b, t["one"])
    if B is None:
        return {"today": None}
    N = E.bar_len(s)
    d0 = int(B["drop"])
    ps = sorted(t["parts"], key=lambda p: p["b"])
    st = sorted({d0 + int(round(p["b"] / N)) for p in ps if p["name"] != "Intro" and p["b"] >= -0.01})
    st = [x for x in st if 0 <= x < len(B["t"]) - 1]
    if not st or st[0] != d0:
        st = [d0] + [x for x in st if x > d0]
    ib = next((d0 + int(round(p["b"] / N)) for p in ps if p["name"] == "Intro"), None)
    got = PT.name(B, st, ib if ib is not None and ib < d0 else None, merge=False)
    return {"today": [{"b": float((p["bar"] - d0) * N), "name": p["name"]} for p in got]}


FINDERS = {"names": _names_finders, "grid": _grid_finders, "one": _one_finders, "next": _next_finders, "intro": _intro_finders, "pickup": _pickup_finders,
           "tempo": _tempo_finders, "parts": _parts_finders, "fills": _fills_finders, "loops": _loops_finders}


def wants(t: dict, mk: str) -> bool:
    """Whether Andy set this marker on this song (only then is it scored)."""
    if mk in ("one",):
        return not t.get("no_key")
    if mk == "next":
        return t.get("next") is not None
    if mk in ("intro", "pickup"):
        return not t.get("no_key") and not t.get("old_rules")  # touched songs: none is an answer too ("extra" when a finder adds one)
    if mk == "tempo":
        return t.get("bpm") is not None and not t.get("gone")  # its first-tracked grid is not kept
    if mk == "names":
        return bool(t.get("parts"))
    if mk == "grid":
        return bool(t.get("grid"))
    return bool(t.get(mk)) or (mk == "fills" and "fills" in t)


# ---------- scoring ----------
def _tol(b):
    return min(0.15, 0.33 * float(np.median(np.diff(b))))


def _score_time(mk, truth, guess, b, n):
    """One song, a marker placed by time (or none): (units, right, bar, extra)."""
    bar = float(np.median(np.diff(b))) * n * 1.05
    if truth is None:
        return 0, 0, 0, int(guess is not None)
    if guess is None:
        return 1, 0, 0, 0
    e = abs(float(guess) - float(truth))
    return 1, int(e <= _tol(b)), int(e <= bar), 0


def _score_list(truth: list, guess: list, tol: float, bar: float):
    """Unordered lists of starts (fills in seconds, loops in beats): each of his is matched to the nearest guess."""
    right = near = 0
    left = list(guess)
    for x in truth:
        if not left:
            break
        j = int(np.argmin([abs(g - x) for g in left]))
        e = abs(left[j] - x)
        if e <= bar:
            near += 1
            right += e <= tol
            left.pop(j)
    return len(truth), right, near, len(left)


def _score_parts(truth: list, guess: list, n: int):
    right = near = 0
    left = list(guess)
    for p in truth:
        c = [q for q in left if q["name"] == p["name"] or (p["name"] == "Outro" and q["name"] in ("Chorus", "Instrumental"))]  # an old Outro answer (no Outro type since 2026-12-14)
        if not c:
            continue
        q = min(c, key=lambda q: abs(q["b"] - p["b"]))
        e = abs(q["b"] - p["b"])
        if e <= n:
            near += 1
            right += e < 0.5
            left.remove(q)
    return len(truth), right, near, len(left)


def _score_grid(truth, guess, n):
    """Every bar's 1 of his grid: right within 30 ms of the guess grid, near within 60 ms."""
    if not guess or len(guess) < 2:
        return 0, 0, 0, 0
    T, G = np.asarray(truth, float), np.asarray(guess, float)
    bars = np.arange(np.ceil(T[0, 0] / n) * n, T[-1, 0] + 1e-6, n)
    if not len(bars):
        return 0, 0, 0, 0
    tt = np.interp(bars, T[:, 0], T[:, 1])
    gb, gt = G[:, 0], G[:, 1]
    sl0 = (gt[1] - gt[0]) / (gb[1] - gb[0]) if gb[1] != gb[0] else 0.0
    sl1 = (gt[-1] - gt[-2]) / (gb[-1] - gb[-2]) if gb[-1] != gb[-2] else 0.0
    tg = np.where(bars < gb[0], gt[0] + (bars - gb[0]) * sl0, np.where(bars > gb[-1], gt[-1] + (bars - gb[-1]) * sl1, np.interp(bars, gb, gt)))
    e = np.abs(tg - tt)
    return len(bars), int((e <= GRID_TOL).sum()), int((e <= 2 * GRID_TOL).sum()), 0


def score_song(mk: str, t: dict, guess, b, n: int):
    if mk == "one":
        return _score_time(mk, t["one"], guess, b, n)
    if mk in ("next", "intro", "pickup"):
        return _score_time(mk, t.get(mk), guess, b, n)
    if mk == "tempo":
        if guess is None:
            return 1, 0, 0, 0
        ok = abs(float(guess) / float(t["bpm"]) - 1) <= 0.03
        return 1, int(ok), int(ok), 0
    if mk == "names":  # his parts with the same name on the same bar (starts are his, so only names can miss)
        g = {round(q["b"]): q["name"] for q in (guess or [])}
        ok = sum(1 for p in t["parts"] if g.get(round(p["b"])) == p["name"])
        return len(t["parts"]), ok, ok, 0
    if mk == "grid":
        return _score_grid(t["grid"], guess, n)
    if mk == "parts":
        sk = t.get("parts_skip") or []
        return _score_parts(t["parts"], [q for q in (guess or []) if not E.in_skip(q["b"], sk)], n)  # a guess where he marked nothing isn't wrong
    beat = float(np.median(np.diff(b)))
    if mk == "fills":
        return _score_list(t["fills"], guess or [], _tol(b), beat * n * 1.05)
    if mk == "loops":
        u, r, near, _ = _score_list(t["loops"], guess or [], 0.5, n * 1.05)
        return u, r, near, 0  # a second good loop he didn't pick isn't wrong (his loops are just good ones)
    raise KeyError(mk)


def check(markers=MARKERS, limit: int | None = None, only: str | None = None, progress=None, rows=None) -> dict:
    """Score every finder on every answer. Writes nothing to any song. rows: these answers (truths()) instead of
    reading them again (a lesson scores before and after on the very same answers)."""
    tool = Path(E._fp().ASDTOOL)
    if not tool.is_file():  # 2026-12-14: a checkout without the built tool reads no warps, so parts/fills/loops score wrong
        raise RuntimeError(f"no asdtool at {tool}: build it or link tools/asdtool/bin from the app's checkout")
    rows = truths(limit, only) if rows is None else rows
    board = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "songs": len(rows), "markers": {},
             "gone": sorted(t["rel"] for t in rows if t.get("gone"))}  # answers scored from saved listening only
    for t in rows:  # rows handed in by a lesson: make sure their old grids and stems are loaded
        if t.get("gone"):
            ghost(E.rel_to_path(t["rel"]))
    per = {mk: {} for mk in markers}
    with dry():
        for i, t in enumerate(rows):
            s = E.rel_to_path(t["rel"])
            try:
                b, d, _ = E.beats_for(s)
                b, d = np.asarray(b, float), np.asarray(d, float)
            except Exception as e:  # noqa: BLE001
                t["skip"] = f"no grid ({e})"
                continue
            if len(b) < 24:
                continue
            n = E.bar_len(s)
            for mk in markers:
                if not wants(t, mk):
                    continue
                try:
                    guesses = FINDERS[mk](s, b, d, t)
                except Exception as e:  # noqa: BLE001
                    if t.get("gone") and isinstance(e, (E._hear().NotHeard, FileNotFoundError)):
                        # the finder needs something never heard on this song while it was on disk: not scored
                        # for this marker (a miss here would be the missing audio's, not the finder's)
                        t.setdefault("unheard", {})[mk] = str(e)
                        continue
                    guesses = {"today": None}
                    t.setdefault("errors", {})[mk] = f"{type(e).__name__}: {e}"
                    if "--trace" in sys.argv:
                        traceback.print_exc()
                for name, g in guesses.items():
                    u, r, near, x = score_song(mk, t, g, b, n)
                    f = per[mk].setdefault(name, {"of": 0, "right": 0, "bar": 0, "extra": 0, "songs": {}})
                    f["of"] += u
                    f["right"] += r
                    f["bar"] += near
                    f["extra"] += x
                    f["songs"][t["rel"]] = {"g": _plain(g), "r": r, "of": u, "x": x, "b": near}
            if progress:
                progress(i + 1, len(rows), t["rel"])
    for mk in markers:
        board["markers"][mk] = {"name": NAMES[mk], "finders": per[mk],
                                "truth": {t["rel"]: _plain(_truth_of(t, mk)) for t in rows
                                          if wants(t, mk) and mk not in (t.get("unheard") or {})}}
    board["unheard"] = {t["rel"]: t["unheard"] for t in rows if t.get("unheard")}
    board["skipped"] = {t["rel"]: t["skip"] for t in rows if t.get("skip")}
    board["errors"] = {t["rel"]: t["errors"] for t in rows if t.get("errors")}
    return board


def _truth_of(t, mk):
    return t.get("bpm") if mk == "tempo" else t.get("parts") if mk == "names" else t.get(mk)


def _plain(x):
    if isinstance(x, (np.floating, float)):
        return round(float(x), 3)
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    if isinstance(x, dict):
        return {k: _plain(v) for k, v in x.items()}
    return x


# ---------- boards in pieces (held-out scoring: each piece is scored with numbers fitted without it) ----------
def only(board: dict, rels) -> dict:
    """The board for these songs alone."""
    rels = set(rels)
    out = {"at": board.get("at"), "songs": len(rels), "markers": {},
           "skipped": {r: v for r, v in (board.get("skipped") or {}).items() if r in rels},
           "errors": {r: v for r, v in (board.get("errors") or {}).items() if r in rels},
           "unheard": {r: v for r, v in (board.get("unheard") or {}).items() if r in rels}}
    for mk, M in board["markers"].items():
        F = {}
        for name, f in M["finders"].items():
            songs = {r: x for r, x in f["songs"].items() if r in rels}
            if songs:
                F[name] = {"of": sum(x["of"] for x in songs.values()), "right": sum(x["r"] for x in songs.values()),
                           "bar": sum(x.get("b", 0) for x in songs.values()), "extra": sum(x["x"] for x in songs.values()),
                           "songs": songs}
        out["markers"][mk] = {"name": M["name"], "finders": F,
                              "truth": {r: v for r, v in (M.get("truth") or {}).items() if r in rels}}
    return out


def merge(boards: list) -> dict:
    """One board from boards of different songs."""
    out = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "songs": sum(b.get("songs", 0) for b in boards), "markers": {},
           "skipped": {}, "errors": {}, "unheard": {}}
    for b in boards:
        out["unheard"].update(b.get("unheard") or {})
        out["skipped"].update(b.get("skipped") or {})
        out["errors"].update(b.get("errors") or {})
        for mk, M in b["markers"].items():
            O = out["markers"].setdefault(mk, {"name": M["name"], "finders": {}, "truth": {}})
            O["truth"].update(M.get("truth") or {})
            for name, f in M["finders"].items():
                g = O["finders"].setdefault(name, {"of": 0, "right": 0, "bar": 0, "extra": 0, "songs": {}})
                for k in ("of", "right", "bar", "extra"):
                    g[k] += f[k]
                g["songs"].update(f["songs"])
    return out


# ---------- reading the board ----------
def summary(board: dict) -> dict:
    """Per marker: today's finder's numbers and the best finder on the board."""
    out = {}
    for mk, M in board["markers"].items():
        F = M["finders"]
        if not F:
            out[mk] = {"name": M["name"], "of": 0}
            continue
        key = lambda name: (F[name]["right"] - F[name]["extra"], F[name]["bar"])  # noqa: E731
        best = max(F, key=key)
        td = F.get("today") or {}
        out[mk] = {"name": M["name"], "of": td.get("of", 0), "right": td.get("right", 0), "bar": td.get("bar", 0),
                   "extra": td.get("extra", 0), "best": best, "best_right": F[best]["right"], "best_extra": F[best]["extra"],
                   "wrong": sorted(r for r, x in td.get("songs", {}).items() if x["r"] < x["of"] or x["x"]),
                   "second": second_guess(F)}
    return out


def second_guess(F: dict) -> dict:
    """Andy 05:37: another finder stays only as a faint second guess if it is right where today's finder is wrong.
    {finder: songs it would rescue}, best first; finders that rescue none are not listed."""
    td = (F.get("today") or {}).get("songs", {})
    out = {}
    for name, f in F.items():
        if name == "today":
            continue
        n = sum(1 for r, x in f["songs"].items() if x["r"] > td.get(r, {}).get("r", 0))
        if n:
            out[name] = n
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def gate(before: dict, after: dict, marker: str) -> dict:
    """Andy 05:34: a change goes in only if its marker's score goes up and no other marker's score goes down.
    A score = right minus extra (an added Intro he doesn't have counts against it). broken = songs right before,
    wrong after, per marker (to hear)."""
    sb, sa = summary(before), summary(after)
    pts = lambda x: x.get("right", 0) - x.get("extra", 0)  # noqa: E731
    up = pts(sa.get(marker, {})) > pts(sb.get(marker, {}))
    down = [mk for mk in sa if mk in sb and pts(sa[mk]) < pts(sb[mk])]
    broken = {}
    for mk in sa:
        tb = (before["markers"].get(mk, {}).get("finders", {}).get("today") or {}).get("songs", {})
        ta = (after["markers"][mk]["finders"].get("today") or {}).get("songs", {})
        br = sorted(r for r, x in ta.items() if r in tb and (x["r"] < tb[r]["r"] or x["x"] > tb[r]["x"]))
        if br:
            broken[mk] = br
    return {"ok": up and not down, "up": up, "down": down, "broken": broken,
            "before": {mk: pts(v) for mk, v in sb.items()}, "after": {mk: pts(v) for mk, v in sa.items()}}


def save(board: dict) -> Path:
    DIR.mkdir(parents=True, exist_ok=True)
    f = DIR / f"board-{time.strftime('%Y%m%d-%H%M%S')}.json"
    f.write_text(json.dumps(board, indent=1, default=str))
    (DIR / "latest.json").write_text(json.dumps(board, default=str))
    return f


_LATEST: dict = {"key": None, "b": None}


def latest() -> dict | None:
    """The last saved board. Kept in memory until the file changes: the questions list asks once per song and topic
    (~9,000 times), and parsing the 260 KB file each time made the page take ~30 s to load (Dec 15). Read-only."""
    f = DIR / "latest.json"
    try:
        st = f.stat()
    except OSError:
        return None
    key = (st.st_mtime_ns, st.st_size)
    if _LATEST["key"] != key:
        try:
            _LATEST.update(b=json.loads(f.read_text()), key=key)
        except Exception:  # noqa: BLE001
            return None
    return _LATEST["b"]


def running() -> dict | None:
    try:
        r = json.loads((DIR / "running.json").read_text())
    except Exception:  # noqa: BLE001
        return None
    return r if time.time() - r.get("t", 0) < 600 else None  # a run that stopped saying anything for 10 min is gone


def overview() -> dict:
    """For the Tuning drop-down: today's numbers per marker, when it was last checked, songs it gets wrong."""
    b = latest()
    return {"at": b["at"] if b else None, "songs": b["songs"] if b else 0, "running": running(),
            "markers": summary(b) if b else {}, "trend": trend()}


_TREND: dict = {"key": None, "t": {}}


def trend(n: int = 8) -> dict:
    """Andy 2026-12-15 09:39 (Learn ring -> "What the app has learned"): each marker's score over the last n checks,
    oldest first, {marker: [[at, right, of], ...]}. Read from the saved board-*.json files, kept until a new one lands."""
    try:
        fs = sorted(DIR.glob("board-*.json"))[-n:]
    except OSError:
        return {}
    key = tuple(f.name for f in fs)
    if _TREND["key"] != key:
        out: dict = {}
        for f in fs:
            try:
                b = json.loads(f.read_text())
                for mk, x in summary(b).items():
                    out.setdefault(mk, []).append([str(b.get("at") or "")[:16], x.get("right", 0), x.get("of", 0)])
            except Exception:  # noqa: BLE001
                continue
        _TREND.update(key=key, t=out)
    return _TREND["t"]


def start_check() -> dict:
    """The app's Check now button: runs check in its own process (dry() must never run inside the server)."""
    import os
    import subprocess
    if running():
        return {"started": False, "why": "already checking"}
    if (E.job() or {}).get("running"):
        return {"started": False, "why": "a scan is running; check again when it's done"}
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / "running.json").write_text(json.dumps({"i": 0, "n": 0, "t": time.time()}))
    log = open(DIR / "last-check.log", "w")
    subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "check"], cwd=str(Path(__file__).resolve().parent),
                     stdout=log, stderr=subprocess.STDOUT, env=dict(os.environ), start_new_session=True)
    return {"started": True}


def table(board: dict) -> str:
    """A plain text board (for the before/after posts)."""
    lines = []
    for mk, x in summary(board).items():
        if not x.get("of"):
            lines.append(f"{x['name']:10s}  no answers yet")
            continue
        extra = f", {x['extra']} added where you have none" if x.get("extra") else ""
        best = "" if x["best"] == "today" else f"  (best: {x['best']} {x['best_right']})"
        lines.append(f"{x['name']:10s}  {x['right']}/{x['of']} same beat, {x['bar']} within a bar{extra}{best}")
    return "\n".join(lines)


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description="Score every marker finder on Andy's answers (writes nothing to songs).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--markers", default=",".join(MARKERS))
    c.add_argument("--limit", type=int)
    c.add_argument("--only", help="only songs whose path contains this")
    c.add_argument("--out", help="write the board here instead of the app's scoreboard folder")
    c.add_argument("--trace", action="store_true")
    g = sub.add_parser("gate")
    g.add_argument("before")
    g.add_argument("after")
    g.add_argument("marker")
    sub.add_parser("show")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        DIR.mkdir(parents=True, exist_ok=True)
        t0 = time.time()

        def prog(i, n, rel):
            if not a.out:
                (DIR / "running.json").write_text(json.dumps({"i": i, "n": n, "t": time.time()}))
            print(f"{i}/{n} {Path(rel).name[:60]} ({time.time() - t0:.0f}s)", flush=True)
        try:
            board = check(tuple(a.markers.split(",")), a.limit, a.only, prog)
        finally:
            (DIR / "running.json").unlink(missing_ok=True)
        board["secs"] = round(time.time() - t0, 1)
        if a.out:
            Path(a.out).write_text(json.dumps(board, indent=1, default=str))
        else:
            print("saved", save(board))
        print(table(board))
    elif a.cmd == "gate":
        r = gate(json.loads(Path(a.before).read_text()), json.loads(Path(a.after).read_text()), a.marker)
        print(json.dumps(r, indent=1))
    else:
        b = latest()
        print(table(b) if b else "no board yet")


if __name__ == "__main__":
    main(sys.argv[1:])
