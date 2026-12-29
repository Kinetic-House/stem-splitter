"""Train: one 4-step training per unsure song (Andy, 2026-12-14 23:12-23:46, thread "Build the training pages into
the app"). It replaces the 4 Answer tab. Each song goes Start (Intro, Pickup, The One, tempo/count/key) -> Drums
(2-bar groove from The One) -> Parts -> Loops + fills, then Confirm (padlock) or Leave open.

What lives where:
- The song's answers are its real marks (one answer everywhere): The One, parts, loops, fills are saved by the
  normal Save/Confirm path; the drum groove and its tags go on the song's notebook as marks "groove" and "drum_tags".
- STATE/train.json keeps only the training's own progress per song: which step it is on, which steps are done,
  whether he left it open or added it by hand, and lab answers waiting to be taken.
- App guesses for the steps are pluggable (guess()): drum hits from any source folder holding "<song>.json" files
  of {"kick": [s, ...], "snare": [...], "hat": [...], "clap": [...], ...}; new-rule markers from
  STATE/train-guess/<song>.json ({"one": s, "intro": s, "parts": [{"t": s, "name": "Verse"}]}).
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

import engine as E

FILE = E.STATE / "train.json"
GUESS_DIR = E.STATE / "train-guess"
LAB = Path(os.environ.get("STEMAPP_LAB", Path.home() / "Documents" / "Stem Extractor" / "scoreboard-test"))
# the drum guess sources Andy can switch between (Starting guess). ADTOF is the default (finder thread 23:16:
# 82% backbeat agreement vs 65% for the sorter). A source with no folder on disk is listed as not available.
DRUM_SOURCES = {
    "adtof": ("ADTOF", [E.STATE / "drum-guess" / "adtof", LAB / "adtof" / "hits"]),
    "larsnet": ("LarsNet", [E.STATE / "drum-guess" / "larsnet", LAB / "larsnet" / "hits"]),
    "sorter": ("My sorter", [E.STATE / "drum-guess" / "sorter"]),
}
DRUM_ROWS = ("kick", "snare", "clap", "hat", "other")
OTHER_NAMES = ("Tambourine", "Rimshot", "Snap", "Shaker", "Cowbell", "Congas/bongos", "Toms", "Other")
KITS = ("Live", "Programmed", "Tight", "Roomy", "Brushes")
FEELS = ("Straight", "Swung", "Shuffle", "Half-time", "Triplet feel", "Four on the floor", "Breakbeat", "Latin")
_LOCK = threading.Lock()


def _read() -> dict:
    try:
        d = json.loads(FILE.read_text())
        return d if isinstance(d, dict) and isinstance(d.get("songs"), dict) else {"songs": {}}
    except (OSError, ValueError):
        return {"songs": {}}


def _write(d: dict):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1))
    tmp.replace(FILE)


NSTEPS = 8  # 0 Beats (was Start), 1 Drums (tap-in), 2 Parts, 3 Fills (folded into Parts), 4 Chords + key, 5 Vocals, 6 Drum names (Andy 21:30-21:42 Dec 16), 7 Bar 1 (Andy 05:04 Dec 18)


def rename(old_rel: str, new_rel: str):
    """A song renamed by Export (or its undo): its Learn record moves to the new name."""
    with _LOCK:
        d = _read()
        if old_rel in d["songs"] and new_rel not in d["songs"]:
            d["songs"][new_rel] = d["songs"].pop(old_rel)
            _write(d)


def _rec(d: dict, rel: str) -> dict:
    x = d["songs"].setdefault(rel, {"step": 0, "done": [False] * NSTEPS})
    x["done"] = list(x.get("done") or []) + [False] * (NSTEPS - len(x.get("done") or []))
    return x


def lanes_left(rel: str, rec: dict | None = None) -> list:
    """Of the Lane steps (Drums names, Chords, Vocals), the ones a song still has to do (Andy 21:37 Dec 16: set songs
    are reopened for them; their Start / Parts / tap-in answers are kept). A step with no stem is never asked."""
    try:
        s = E.rel_to_path(rel)
    except ValueError:
        return []
    done = list((rec or {}).get("done") or []) + [False] * NSTEPS
    out = []
    for step, stem in ((1, "drm"), (4, "ton"), (5, "vox")):
        flag = 6 if step == 1 else step
        if not done[flag] and E.stem_path(s, stem) is not None:
            out.append(step)
    return out


def view(prefix: str = "") -> dict:
    """The training's progress for the songs under the open folder, plus the live score and the choices lists."""
    d = _read()
    pf = prefix.rstrip("/") + "/" if prefix else ""
    songs = {r: x for r, x in d["songs"].items() if r.startswith(pf)}
    return {"songs": songs, "score": score(songs), "sources": sources(),
            "lists": {"other": OTHER_NAMES, "kit": KITS, "feel": FEELS}}


def set_step(rel: str, step: int, done: bool | None = None, at: int | None = None) -> dict:
    """He finished (or went back to) a step. step 0-6; at = the step he is on now."""
    if not 0 <= int(step) < NSTEPS:
        raise ValueError("step is 0-7")
    with _LOCK:
        d = _read()
        x = _rec(d, rel)
        if done is not None:
            ck = set(x.get("checked") or [])  # Andy 19:09-19:10 Dec 18: only steps he walks in Check teach Scan
            x["done"][int(step)] = bool(done)
            (ck.add if done else ck.discard)(int(step))
            x["checked"] = sorted(ck)
        x["step"] = int(at if at is not None else step)
        x["at"] = time.time()
        _write(d)
        return x


def confirmed(rel: str) -> None:
    """Any Confirm (button, padlock, Enter) ticks all 4 steps of a song that is in training (Dec 15: the done flags
    only followed the Train panel's own last step). A song not in training isn't added."""
    with _LOCK:
        d = _read()
        x = d["songs"].get(rel)
        if not x or (len(x.get("done") or []) >= NSTEPS and all(x["done"])):
            return
        x["done"] = [True] * NSTEPS
        x.pop("left_open", None)
        x["confirmed_at"] = x["at"] = time.time()
        _write(d)


def finish(rel: str, how: str) -> dict:
    """End of step 4: "confirm" (the padlock is closed by the normal Confirm) or "open" (Left open list)."""
    if how not in ("confirm", "open"):
        raise ValueError("how is confirm or open")
    with _LOCK:
        d = _read()
        x = _rec(d, rel)
        if how == "confirm":
            x["checked"] = sorted(set(x.get("checked") or []) | {int(x.get("step") or 0)})  # the last step, set at the end of Check
            x["done"] = [True] * NSTEPS
            x.pop("left_open", None)
            x["confirmed_at"] = time.time()
        else:
            x["left_open"] = True
        x["at"] = time.time()
        _write(d)
        return x


ORDER = (0, 2, 3, 1)  # Start, Parts, Loops + fills, Drums (Andy 01:35 Dec 15); ids stay 0 Start, 1 Drums, 2 Parts, 3 Loops


def add(rels: list, on: bool = True, why: str | None = None, steps: list | None = None) -> dict:
    """Right-click a song > Add to training (or take it out again). Other threads add songs the same way (Andy
    00:24: when Claude needs more training data, it loads songs into the Train list): why = a short reason shown on
    the row ("drum groove for ADTOF check"); steps = which of the 4 steps to ask (0-3), the rest start done."""
    with _LOCK:
        d = _read()
        for r in rels:
            x = _rec(d, r)
            if on:
                x["added"] = True
                if why:
                    x["why"] = str(why)[:80]
                if steps is not None:
                    x["done"] = [i not in {int(k) for k in steps} for i in range(4)]
                    x["step"] = next((i for i in ORDER if i in {int(k) for k in steps}), 0) if steps else 0  # first asked step in the order he works (Andy 01:35 Dec 15)
                x.pop("left_open", None)
                x.pop("confirmed_at", None)
            else:
                x.pop("added", None)
        _write(d)
        return {"n": len(rels)}


def _tags(g: dict) -> dict:
    """Library tags read off his groove (Andy 23:31/23:41): kit, feel, what plays 2 and 4 (from the rows), other."""
    rows = g.get("rows") or {}

    def on(row, i):
        return any(len(b) > i and b[i] != "0" for b in (rows.get(row) or []))
    bb = [n for n, row in (("Snare", "snare"), ("Clap", "clap")) if on(row, 4) and on(row, 12)]
    if not bb and on("other", 4) and on("other", 12):
        bb = [g.get("other_name") or "Other"]
    t = {"backbeat": " + ".join(bb) if bb else "None"}
    if g.get("kit"):
        t["kit"] = g["kit"]
    if g.get("feel"):
        t["feel"] = list(g["feel"])
    if any("1" in b or "2" in b for b in (rows.get("other") or [])):
        t["other"] = g.get("other_name") or "Other"
    return t


def save_groove(rel: str, g: dict) -> dict:
    """The Drums step's answer: kept on the song (notebook mark "groove") with its library tags ("drum_tags")."""
    song = E.rel_to_path(rel)
    rows = {}
    for r in DRUM_ROWS:
        bars = [str(b)[:16].ljust(16, "0") for b in ((g.get("rows") or {}).get(r) or [])][:2]
        if any(c not in "012" for b in bars for c in b):
            raise ValueError("bad groove")
        rows[r] = bars + ["0" * 16] * (2 - len(bars))
    out = {"bars": 2, "rows": rows, "triplets": sorted({int(i) for i in (g.get("triplets") or []) if 0 <= int(i) < 8}),
           "start": g.get("start"), "start_bar": int(g.get("start_bar") or 0), "source": g.get("source"),
           "other_name": g.get("other_name") if g.get("other_name") in OTHER_NAMES else None,
           "kit": g.get("kit") if g.get("kit") in KITS else None,
           "feel": [f for f in (g.get("feel") or []) if f in FEELS][:3],
           "note": (g.get("note") or "").strip()[:300] or None, "by": "andy", "at": round(time.time())}
    taps = g.get("taps")  # Andy 07:09 Dec 15: his real early/late timing from a played-in take, kept for learning
    if isinstance(taps, list):
        out["taps"] = [[str(t[0]), round(float(t[1]), 3)] for t in taps[:400]
                       if isinstance(t, (list, tuple)) and len(t) == 2 and t[0] in DRUM_ROWS]
    gr = g.get("guess_rows")  # the starting guess as it was, so the score can say how close the app got
    if isinstance(gr, dict):
        out["guess_rows"] = {r: [str(b)[:16] for b in (gr.get(r) or [])][:2] for r in DRUM_ROWS}
    tags = _tags(out)
    E.save_mark(song, groove=out, drum_tags=tags)
    return {"groove": out, "tags": tags}


SKIP_WHY = ("later", "bad", "nobeat", "flag")


def skip(rel: str, why: str, note: str | None = None) -> dict:
    """Learn on rails (Andy 2026-12-15 10:05, ADR 0093): Skip asks why.
    later  = Not now: the song goes to the end of the Learn list (skipped_at orders it last).
    bad    = Bad file: the song moves to Problems as a damaged file (Start never re-runs a damaged file).
    nobeat = No beat: the same as picking No beat in the feel menu (every clip starts at the first sound).
    flag   = not a skip: a note on the song's row (say tapped tempo far from every choice); the song stays."""
    if why not in SKIP_WHY:
        raise ValueError("why is " + ", ".join(SKIP_WHY))
    out: dict = {}
    if why == "bad":
        x = E.tray_row(rel)
        E.tray_update(rel, st="failed", st_before=(x or {}).get("st"),
                      flags=["damaged file? Andy marked it a bad file in Learn"] + list((x or {}).get("flags") or []))
    elif why == "nobeat":
        out["song"] = E.set_nobeat(rel)
    with _LOCK:
        d = _read()
        x = _rec(d, rel)
        if why == "later":
            x["skipped_at"] = time.time()
        elif why == "flag":
            x["why"] = str(note or "check this song")[:80]
        else:
            x["skipped"] = why
            x.pop("skipped_at", None)
        x["at"] = time.time()
        _write(d)
        out["rec"] = x
    return out


def no_drums(rel: str, on: bool = True) -> dict:
    """No drums in this song: the Drums step is skipped (and the tag says so)."""
    song = E.rel_to_path(rel)
    E.save_mark(song, groove=None, drum_tags={"backbeat": "No drums"} if on else None, no_drums=bool(on) or None)
    return {"ok": True}


# ---------- the app's guesses (pluggable) ----------
def _stem(name: str) -> str:
    s = Path(name).stem if name.lower().endswith((".flac", ".wav", ".json")) else name
    for t in (" (ful)", " (drm)"):
        s = s.replace(t, "")
    return s.strip().lower()


def sources() -> list:
    out = []
    for k, (label, dirs) in DRUM_SOURCES.items():
        out.append({"id": k, "label": label, "ok": _drums_ok(k) or any(p.is_dir() for p in dirs)})
    return out


def _drums_ok(source: str) -> bool:
    try:
        import drums
        return bool(getattr(drums, "available", lambda s: True)(source))
    except Exception:  # noqa: BLE001
        return False


def _find(dirs, song: Path):
    want = _stem(song.name)
    for p in dirs:
        f = p / (song.stem + ".json")
        if f.is_file():
            return f
        if p.is_dir():
            for g in p.glob("*.json"):
                if _stem(g.name) == want:
                    return g
    return None


def guess(rel: str, source: str = "adtof", drums: bool = False) -> dict:
    """What the app guesses for this song's steps: drum hits (seconds) from the chosen source, plus any new-rule
    markers and lab answers waiting for it. The drum guess (which runs ADTOF etc. and caches its hits on the song)
    only comes when drums=True, i.e. once the song is in the Drums step."""
    song = E.rel_to_path(rel)
    out = {"drums": None, "source": source, "marks": {}, "lab": {}}
    src = DRUM_SOURCES.get(source) if drums else None
    if drums:
        try:  # the finder thread's drums.hits(rel, source) (ADTOF in its own venv, cached per song) wins when it is installed
            import drums as D
            h = D.hits(rel, source, force=True)  # training asks for a guess on any song in the Drums step
            if h:
                out["drums"] = {k: [round(float(t), 3) for t in (h.get(k) or [])] for k in ("kick", "snare", "clap", "hat", "tom", "cymbal", "other")}
                src = None
        except ImportError:
            pass
        except Exception as e:  # noqa: BLE001  a failed run falls back to the lab files
            E._log(f"train: drums.hits failed for {rel} ({e})")
    if src:
        f = _find(src[1], song)
        if f:
            try:
                h = json.loads(f.read_text())
                out["drums"] = {k: [round(float(t), 3) for t in (h.get(k) or [])] for k in ("kick", "snare", "clap", "hat", "tom", "cymbal", "other")}
            except (OSError, ValueError):
                pass
    f = _find([GUESS_DIR], song)
    if f:
        try:
            out["marks"] = json.loads(f.read_text())
        except (OSError, ValueError):
            pass
    x = _read()["songs"].get(rel) or {}
    if x.get("lab"):
        out["lab"] = x["lab"]
    return out


def redo(rel: str, a: dict) -> dict:
    """Andy 02:03 Dec 15: "make the analysation adjust as we go through steps so the ones that depend on the previous
    step get fixed". Works out again, from HIS answers so far (not saved yet), every guess a later step leans on:
    parts from his One + Intro; fills from his One and part starts. a = {drop: s, intro: s|None, parts: [{b, t, name}]
    (his, may be empty), markers: the grid on screen}. Nothing is saved. Parts come back in beats from his One (bars counted straight from it)."""
    song = E.rel_to_path(rel)
    out = {"parts": None, "fills": None, "why": []}
    drop = a.get("drop")
    if drop is None:
        out["why"].append("no One yet")
        return out
    drop = float(drop)
    intro = float(a["intro"]) if a.get("intro") is not None else None
    try:
        b, d, _ = E.beats_for(song)
    except Exception as e:  # noqa: BLE001
        out["why"].append(f"beats: {e}")
        return out
    N = E.bar_len(song)
    import parts as PT
    try:  # Scan's own parts (songformer.py) on the grid on screen, so a new Bar 1 only moves the bars they sit on (Dec 28:
        import songformer as SF  # the old finder below used to replace them)
        import stepset
        out["parts"] = SF.parts_for(song, rel, markers=a["markers"], on_screen=True) if a.get("markers") and stepset.on("partsOn") else None
        if out["parts"] is None:
            P = PT.find(song, b, drop, intro_t=intro)
            from warpmap import WarpMap
            mk = a.get("markers") or []
            out["parts"] = E.parts_on_warp(P, WarpMap(mk) if len(mk) >= 2 else WarpMap.of(song), N)
    except Exception as e:  # noqa: BLE001
        out["why"].append(f"parts: {e}")
    if E.stem_path(song, "drm"):
        try:
            import fills as FL
            starts = [float(p["t"]) for p in (a.get("parts") or []) if p.get("t") is not None and float(p["t"]) > drop + 0.05] or None
            out["fills"] = FL.find(song, b, d, drop, part_starts=starts)
        except Exception as e:  # noqa: BLE001
            out["why"].append(f"fills: {e}")
    return out


# ---------- score: the app's guess vs his answer, on the songs he trained ----------
def on_a_one(song, guess: float, his: float, tol: float = 0.15) -> bool:
    """Andy 04:21 UTC Dec 27 ("score it that way"): Scan's Bar 1 is right when it lands on a real 1, a whole number of
    bars from his Bar 1 on his grid. Which bar starts the song (intro or verse) is his taste; a 1 on beat 2 or 4 puts
    every bar in Live off. No grid: only the exact spot counts."""
    import numpy as np
    import notebook as nb
    try:
        g = nb.grid(song)
    except Exception:  # noqa: BLE001
        g = None
    if g is None or len(g[0]) < 2:
        return False
    b = g[0]
    ia, ib = int(np.argmin(np.abs(b - guess))), int(np.argmin(np.abs(b - his)))
    if abs(b[ia] - guess) > tol or abs(b[ib] - his) > tol:
        return False
    return (ia - ib) % E.bar_len(song) == 0


def score(songs: dict) -> dict:
    tol = 0.15
    out = {k: [0, 0] for k in ("beats", "one", "intro", "parts", "drums", "part_lines")}
    for rel, x in songs.items():
        import hiswork
        w = hiswork.Work(None, x)  # the steps by name (hiswork.py)
        bar1_only = not x.get("confirmed_at") and (w.ticked("bar1") or w.walked("bar1") or w.walked("beats"))  # a Beats + Bar 1 check
        # Andy 2026-12-22 (parts grill): parts he walked in a Parts test count before the song is set
        parts_ok = bool(x.get("confirmed_at")) or w.ticked("parts") or w.walked("parts")
        if not x.get("confirmed_at") and not bar1_only and not parts_ok:  # Andy 16:33 Dec 18 (warp first): a checked Bar 1 counts unset
            continue
        try:
            m = E.mark_of(E.rel_to_path(rel)) or {}
        except Exception:  # noqa: BLE001
            continue
        g = m.get("app_guess") or {}
        intro = E.intro_part_t(E.rel_to_path(rel), m) if any(p.get("name") == "Intro" for p in m.get("parts") or []) else (m.get("intro_time") if m.get("intro") not in (None, "none", "pickup") else None)  # Andy 07:36 Dec 16: the Intro part
        for k, a, b in (("one", g.get("drop"), m.get("drop")), ("intro", g.get("intro"), intro)):
            one_ok = x.get("confirmed_at") or w.ticked("bar1") or w.walked("bar1")
            if ("drop" not in g and k == "one") or (bar1_only and k != "one") or (k == "one" and not one_ok):
                continue
            out[k][1] += 1
            if (a is None and b is None) or (a is not None and b is not None and abs(float(a) - float(b)) <= tol) or \
                    (k == "one" and a is not None and b is not None and on_a_one(E.rel_to_path(rel), float(a), float(b), tol)):
                out[k][0] += 1
        # Beats (Andy 23:49-23:54 Dec 19). Only songs where Scan kept a beat guess: reading the warp file of every
        # set song made the Lab stick on "Loading test" (Andy 00:27 Dec 20)
        if ("tempo" in g or "feel" in g) and (w.walked("beats") or (x.get("confirmed_at") and not bar1_only)):
            import earn
            r = earn.beats_right(g, m, earn.beats_now(E.rel_to_path(rel), m))
            if r is not None:
                out["beats"][1] += 1
                out["beats"][0] += int(r)
        if parts_ok and g.get("parts") is not None and m.get("parts") is not None:
            pa, pb = g["parts"], m["parts"]
            import partscore
            c = partscore.for_song(E.rel_to_path(rel), pb, pa)  # one rule for parts (partscore.py): same bar, same name
            out["parts"][1] += 1
            out["parts"][0] += int(c["all_right"])
            out["part_lines"][0] += c["right"]  # Andy's card 2026-12-22: each part line right or not
            out["part_lines"][1] += c["of"]
        if bar1_only and not x.get("confirmed_at"):
            continue
        gr = m.get("groove") or {}
        if gr.get("guess_rows"):
            same = all(gr["guess_rows"].get(r) == gr["rows"].get(r) for r in ("kick", "snare", "hat"))
            out["drums"][1] += 1
            out["drums"][0] += int(same)
    return out


# ---------- import the lab pages' answers (Andy 23:25: all of them, as training answers) ----------
def _lib_index():
    """song stem (lower, no stem tag) -> rel, for every full song the notebooks know (built once per import)."""
    idx = {}
    try:
        for p in E.ROOT.rglob("*"):
            if p.suffix.lower() in (".flac", ".wav") and E.is_full_song(p) and not E._set_aside_path(p):
                idx.setdefault(_stem(p.name), E.path_to_rel(p))
    except OSError:
        pass
    return idx


def _rel_for(path: str | None, name: str | None, idx) -> str | None:
    if path:
        p = Path(path)
        if p.is_file():
            try:
                return E.path_to_rel(p)
            except Exception:  # noqa: BLE001
                pass
    if name:
        if idx[0] is None:
            idx[0] = _lib_index()
        return idx[0].get(_stem(name))
    return None


def import_lab(files: list | None = None) -> dict:
    """Read the lab pages' answer files and park each answer on its song's training record (lab): The One picks,
    snare checks, drum grooves. The song's markers are NOT moved here; the Start step shows a lab pick as a dashed
    flag, already taken when he opens it, so one Enter saves it the normal way (grid rebuilt on Confirm)."""
    dl = Path.home() / "Downloads"
    files = [Path(f) for f in files] if files else [LAB / "one-clash-answers.json", dl / "one-clash-answers.json",
                                                    dl / "drum-groove-answers.json", LAB / "drum-groove-answers.json",
                                                    dl / "snare-check-answers.json", LAB / "snare-check-answers.json"]
    idx = [None]
    got = {"one": 0, "groove": 0, "snare": 0, "missing": [], "files": []}
    with _LOCK:
        d = _read()
        seen = set()
        for f in files:
            if not f.is_file() or f.name in seen:
                continue
            seen.add(f.name)
            try:
                j = json.loads(f.read_text())
            except (OSError, ValueError):
                continue
            got["files"].append(str(f))
            items = j if isinstance(j, list) else j.get("songs") or j.get("answers") or []
            for a in items:
                if not isinstance(a, dict):
                    continue
                rel = _rel_for(a.get("path") or a.get("mix"), a.get("song"), idx)
                if not rel:
                    got["missing"].append(a.get("song"))
                    continue
                x = _rec(d, rel)
                lab = x.setdefault("lab", {})
                if "time" in a and a.get("pick"):  # one-clash picker
                    lab["one"] = {"t": float(a["time"]), "pick": a["pick"], "new": a.get("new_time"), "his": a.get("his_time"),
                                  "note": a.get("note") or ""}
                    x["added"] = True
                    x["done"][0] = True  # Andy 23:25: imported answers start out done
                    got["one"] += 1
                elif "groove" in a:  # drum groove page
                    gr = {r: (a["groove"].get(r) or {}).get("bars") for r in ("kick", "snare", "hat")}
                    lab["groove"] = {"rows": gr, "triplet_beats": a.get("triplet_beats") or [], "kit": a.get("kit"),
                                     "feel": a.get("feel") or [], "backbeat": a.get("backbeat"), "note": a.get("note") or "",
                                     "done": bool(a.get("done")), "loop_start": a.get("loop_start")}
                    x["added"] = True
                    x["done"][1] = x["done"][1] or bool(a.get("done"))
                    got["groove"] += 1
                elif "answer" in a or "snare" in a:  # snare check
                    lab.setdefault("snare", []).append({k: a.get(k) for k in ("bar", "start", "answer", "snare", "note")})
                    got["snare"] += 1
        _write(d)
    got["missing"] = sorted({m for m in got["missing"] if m})[:50]
    return got


def mark_checked(rel: str, steps) -> None:
    """Andy's card 23:51 Dec 19: a fix he makes anywhere (not only in Check) is a checked answer for the step it
    changed (0 Beats: tempo, feel, warp markers; 7 Bar 1), so it teaches Scan. Steps he never touched teach nothing."""
    steps = {int(i) for i in steps or ()}
    if not steps:
        return
    with _LOCK:
        d = _read()
        x = _rec(d, rel)
        ck = set(x.get("checked") or [])
        if steps <= ck:
            return
        x["checked"] = sorted(ck | steps)
        x["at"] = time.time()
        _write(d)


def checked_steps() -> dict:
    """Andy 19:09-19:10 Dec 18: Scan learns only from what he checked in Check, step by step: a full Check teaches every
    step, a Beats + Bar 1 test check teaches Beats and Bar 1. rel -> set of steps (0 Beats, 7 Bar 1, 2 Parts, 1 Drums,
    4 Chords + key). A Set elsewhere (padlock) ticks every step done but teaches nothing. Older records count nothing:
    their done flags also came from imports and Sets (37 "Beats done" songs on the Mac, Dec 18), so they start clean."""
    out = {}
    for rel, x in (_read().get("songs") or {}).items():
        ck = x.get("checked")
        if ck:
            out[rel] = set(int(i) for i in ck)
    return out
