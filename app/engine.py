"""The stem app's engine (ADR 0067-0070): library, prep tray, the batch run, per-song edits and export.

Rules it keeps:
- The full song's warp map is only ever written when it doesn't exist yet, or when Andy edits the song (ADR 0069).
- Stems are never warped on their own: their .asd is a straight copy of the full song's markers (ADR 0069).
- A batch asks its questions first, then runs without stopping; songs it was unsure about are flagged (ADR 0070).
- Originals are never edited. App state lives on the internal disk, never in the music folder.
"""
from __future__ import annotations

import json
import os
import pickle
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO))

ROOT = Path(os.environ.get("STEMAPP_ROOT", "/Volumes/Andy 4TB/Music Stems"))
STATE = Path(os.environ.get("STEMAPP_STATE", Path.home() / "Documents" / "Stem Extractor" / "state" / "app"))
MODAL = os.environ.get("STEMAPP_MODAL", str(Path.home() / "Documents" / "Stem Extractor" / "app" / ".venv" / "bin" / "modal"))
AUDIO = {".flac", ".wav"}
STEM_TAG = re.compile(r" \((drm|vox|ton|ful|fill|perc|bgv)\)$")
TYPES = ("drm", "ton", "vox", "fill")
LOCK = threading.RLock()

DEFAULT_ANSWERS = {"drm": "drop", "vt": "first", "pick": "next", "feel": "auto"}
DEFAULT_SETTINGS = {
    "nOrder": "BPM_Key Artist - Song (tag)", "nKey": "A#m", "nBpm": "Whole (118)", "nOff": "On (+1)", "nClash": "V2",
    "nArt": "Plain (no apostrophes/accents)",
    "startDb": {"drm": -20, "fill": -20, "vox": -40, "ton": -40},
    "gainWarnDb": 12,
    "loopBars": 8, "loopOn": "Off",
    "launch": {"ful": "Trigger", "drm": "Trigger", "ton": "Trigger", "vox": "Trigger", "fill": "Gate"},
    "quant": "Global", "velocity": 0,
}
LAUNCH_MODES = ["Trigger", "Gate", "Toggle", "Repeat"]
QUANTS = ["Global", "None", "8 Bars", "4 Bars", "2 Bars", "1 Bar", "1/2", "1/2T", "1/4", "1/4T", "1/8", "1/8T", "1/16", "1/16T", "1/32"]


def clip_settings(folder: Path, base: str, typ: str) -> dict:
    """Loop brace + launch settings for one clip's .asd: the song's own choices from the track view, else the
    folder defaults from Settings (loop 8 bars from the Drop, off; Live's default launch; fills Gate)."""
    s = settings()
    m = load_marks(folder).get(base, {})
    out = {}
    loop = m.get("loop")
    if loop is None and s.get("loopBars"):
        loop = [0.0, 4.0 * float(s["loopBars"])]
    if loop:
        out["loop_start_beat"], out["loop_end_beat"] = float(loop[0]), float(loop[1])
    out["loop_on"] = bool(m["loop_on"]) if "loop_on" in m else s.get("loopOn") == "On"
    mode = (m.get("launch") or {}).get(typ) or (s.get("launch") or {}).get(typ) or ("Gate" if typ == "fill" else "Trigger")
    quant = (m.get("quant") or {}).get(typ) or m.get("quant_all") or s.get("quant") or "Global"
    out["launch_mode"] = LAUNCH_MODES.index(mode) if mode in LAUNCH_MODES else 0
    out["launch_quantization"] = QUANTS.index(quant) if quant in QUANTS else 0
    vel = m.get("velocity", s.get("velocity", 0))
    out["velocity"] = max(0.0, min(1.0, float(vel) / 100.0))
    return out


# ---------- small helpers ----------
def _aps():
    import app_steps
    return app_steps


def _fp():
    import format_proof
    return format_proof


def rel_to_path(rel: str) -> Path:
    p = (ROOT / rel).resolve()
    if p != ROOT.resolve() and ROOT.resolve() not in p.parents:
        raise ValueError("outside the library")
    return p


def path_to_rel(p: Path) -> str:
    return p.resolve().relative_to(ROOT.resolve()).as_posix()


def _read(f: Path, default):
    try:
        return json.loads(f.read_text())
    except Exception:
        return default


def _write(f: Path, obj):
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(f.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1))
    tmp.replace(f)


def settings():
    s = dict(DEFAULT_SETTINGS)
    s.update(_read(STATE / "settings.json", {}))
    return s


def save_settings(new: dict):
    s = settings()
    s.update(new or {})
    _write(STATE / "settings.json", s)
    return s


def is_full_song(p: Path) -> bool:
    if p.suffix.lower() not in AUDIO or p.name.startswith("."):
        return False
    return not STEM_TAG.search(p.stem) or p.stem.endswith(" (ful)")


def stems_dir(song: Path) -> Path:
    return song.parent / "Stems"


def renamed() -> dict:
    """Stems renamed at export: {full song path: {type: stem path}} (the app still finds them afterwards)."""
    return _read(STATE / "renamed.json", {})


FUL = " (ful)"


def base_name(song: Path) -> str:
    """The song's name without the " (ful)" a finished full song gets (Andy 2026-12-11): stems keep this name."""
    return song.stem[: -len(FUL)] if song.stem.endswith(FUL) else song.stem


def stem_path(song: Path, typ: str) -> Path | None:
    r = renamed().get(str(song), {}).get(typ)
    if r and Path(r).exists():
        return Path(r)
    for d in (stems_dir(song), song.parent, stems_dir(song) / "_Silent stems to check", song.parent / "_Silent stems to check"):
        f = d / f"{base_name(song)} ({typ}).flac"
        if f.exists():
            return f
    return None


def marks_file(folder: Path) -> Path:
    return _aps().undo_dir(folder) / "marks.json"


def load_marks(folder: Path) -> dict:
    return _read(marks_file(folder), {})


def save_mark(song: Path, **kw):
    with LOCK:
        m = load_marks(song.parent)
        e = m.get(song.stem, {})
        e.update({k: v for k, v in kw.items()})
        m[song.stem] = e
        _write(marks_file(song.parent), m)
        return e


# ---------- library ----------
def tree(max_depth: int = 3):
    out = []

    def walk(d: Path, depth: int):
        try:
            kids = sorted([k for k in d.iterdir() if k.is_dir() and not k.name.startswith(("_", ".")) and k.name != "Stems"],
                          key=lambda k: k.name.lower())
        except OSError:
            return
        for k in kids:
            out.append({"rel": path_to_rel(k), "name": k.name, "depth": depth})
            if depth + 1 < max_depth:
                walk(k, depth + 1)

    if ROOT.is_dir():
        out.insert(0, {"rel": "", "name": ROOT.name, "depth": 0})
        walk(ROOT, 1)
    return {"root": str(ROOT), "folders": out, "online": ROOT.is_dir()}


def song_status(p: Path) -> str:
    if stem_path(p, "drm") or stem_path(p, "vox") or stem_path(p, "ton"):
        return "stems ready"
    return ""


def ls(rel: str):
    d = rel_to_path(rel)
    files = []
    if d.is_dir():
        for p in sorted(d.iterdir(), key=lambda q: q.name.lower()):
            if p.is_file() and is_full_song(p):
                files.append({"rel": path_to_rel(p), "name": p.name, "status": song_status(p)})
    return {"rel": rel, "name": d.name, "files": files}


def songs_under(rel: str):
    d = rel_to_path(rel)
    out = []
    for dp, dns, fns in os.walk(d):
        dns[:] = sorted(n for n in dns if not n.startswith(("_", ".")) and n != "Stems")
        for n in sorted(fns):
            p = Path(dp) / n
            if is_full_song(p):
                out.append(path_to_rel(p))
    return out


# ---------- prep tray ----------
def tray():
    return _read(STATE / "tray.json", [])


def _save_tray(t):
    _write(STATE / "tray.json", t)


def tray_add(rels):
    with LOCK:
        t = tray()
        have = {x["rel"] for x in t}
        for r in rels:
            p = rel_to_path(r)
            if r in have or not p.is_file():
                continue
            done = bool(song_status(p)) and has_warp(p)
            t.append({"rel": r, "name": p.name, "st": "done" if done else "waiting", "steps": {}, "flags": []})
            have.add(r)
        _save_tray(t)
        return t


def tray_remove(rels):
    with LOCK:
        t = [x for x in tray() if x["rel"] not in set(rels) or x["st"] == "running"]
        _save_tray(t)
        return t


def tray_update(rel, **kw):
    with LOCK:
        t = tray()
        for x in t:
            if x["rel"] == rel:
                x.update(kw)
        _save_tray(t)


def tray_step(rel, step, val):
    with LOCK:
        t = tray()
        for x in t:
            if x["rel"] == rel:
                x.setdefault("steps", {})[step] = val
        _save_tray(t)


# ---------- beats ----------
def beats_for(song: Path):
    """Beat This beats + downbeats (cached per folder, same cache as the review page) and the tempo note."""
    import numpy as np
    st = _aps().undo_dir(song.parent)
    cf, nf = st / "beats-cache.pkl", st / "grid-notes.json"
    with LOCK:
        cache = pickle.loads(cf.read_bytes()) if cf.exists() else {}
        notes = _read(nf, {})
    if song.name not in cache:
        b, d, note = _fp().song_beats(song)
        with LOCK:
            cache = pickle.loads(cf.read_bytes()) if cf.exists() else {}
            cache[song.name] = (b, d)
            cf.write_bytes(pickle.dumps(cache))
            notes = _read(nf, {})
            notes[song.name] = note
            _write(nf, notes)
    b, d = cache[song.name]
    return np.asarray(b, float), np.asarray(d, float), notes.get(song.name, "")


DROP_DEFAULT = {"dens": 0.7, "drm": 0.2, "kick": 0.3, "bass": 0.3, "other": 0.3}


def drop_params(song: Path | None = None):
    """The Drop finder's thresholds (tunable in the Beat finder, per group)."""
    import tuning
    return tuning.current(song)["drop"]


def _drop_parts(song: Path, beats, downs):
    """Per-bar levels of the parts the Drop rule listens to, each relative to its own groove level:
    drums, kick (drm < 150 Hz), bass (ton < 150 Hz), other instruments (ton 150 Hz-8 kHz), vocals."""
    import numpy as np
    aps = _aps()
    ph = int(np.argmin(abs(beats - downs[len(downs) // 2]))) % 4 if len(downs) else 0
    bars = beats[ph::4]
    parts = []
    for tag, band in (("drm", None), ("drm", (20, 150)), ("ton", (20, 150)), ("ton", (150, 8000)), ("vox", None)):
        f = stem_path(song, tag)
        parts.append(np.clip(aps.stem_bar_levels(f, bars, band), 0, 1) if f else np.zeros(len(bars) - 1))
    return bars, np.vstack(parts)


def _pick_drop(bars, P, prm):
    """Andy 2026-12-11 (Superstition 11.2 s): the Drop is the first bar where the kick, the bass and the other
    instruments are all in (3 of 4 bars). Vocals don't count; a drum intro without kick (handclaps) doesn't either."""
    import numpy as np
    dens = P[:4].sum(axis=0)
    ok = (dens >= prm["dens"] * np.median(dens)) & (P[0] >= prm["drm"]) & (P[1] >= prm["kick"]) & (P[2] >= prm["bass"]) & (P[3] >= prm["other"])
    i = next((i for i in range(len(ok) - 3) if ok[i] and ok[i:i + 4].sum() >= 3), 0)
    flat = float(np.std(dens[: max(8, len(dens) // 3)])) < 0.15 * max(1e-6, float(np.median(dens)))
    return i, bool(flat and i <= 1)


def suggest_drop(song: Path, beats, downs):
    """Density finder on the stems, with thresholds learned from Andy's marks. Returns (time, how, flat)."""
    if not stem_path(song, "drm") or len(beats) < 24:
        return float(downs[0] if len(downs) else beats[0]), "first downbeat (no stems yet)", False
    bars, P = _drop_parts(song, beats, downs)
    i, flat = _pick_drop(bars, P, drop_params(song))
    return float(bars[i]), "density finder", flat


# ---------- learning from Andy's Drops ----------
LESSONS = STATE / "drop-lessons.jsonl"


def learn_drop(song: Path, andy_t: float, suggested):
    """Keep what the finder heard on a song Andy marked by hand, then re-tune the thresholds so they match as many
    of his marks as possible (ties keep the current values). Runs in the background after a Save."""
    import numpy as np
    try:
        b, d, _ = beats_for(song)
        bars, P = _drop_parts(song, b, d)
        rec = {"song": str(song), "andy": round(float(andy_t), 3), "suggested": suggested, "t": time.time(),
               "bars": [round(float(x), 3) for x in bars], "P": np.round(P, 3).tolist()}
        with LOCK:
            old = [json.loads(l) for l in LESSONS.read_text().splitlines() if l.strip()] if LESSONS.exists() else []
            old = [o for o in old if o["song"] != rec["song"]] + [rec]
            LESSONS.write_text("".join(json.dumps(o) + "\n" for o in old))
        retune(old)
    except Exception as e:  # noqa: BLE001
        _log(f"learn: {song.name} skipped ({e})")


def _hits(lessons, prm):
    import numpy as np
    n = 0
    for o in lessons:
        bars = np.array(o["bars"]); P = np.array(o["P"])
        i, _ = _pick_drop(bars, P, prm)
        bar_s = float(np.median(np.diff(bars))) if len(bars) > 1 else 2.0
        n += abs(float(bars[i]) - o["andy"]) < 0.3 * bar_s
    return n


def retune(lessons=None):
    import itertools
    if lessons is None:
        lessons = [json.loads(l) for l in LESSONS.read_text().splitlines() if l.strip()] if LESSONS.exists() else []
    if not lessons:
        return None
    cur = drop_params(); best, best_n = cur, _hits(lessons, cur)
    grid = {"dens": [0.5, 0.6, 0.7, 0.8], "drm": [0.1, 0.2, 0.3], "kick": [0.1, 0.2, 0.3, 0.4, 0.5],
            "bass": [0.1, 0.2, 0.3, 0.4, 0.5], "other": [0.1, 0.2, 0.3, 0.4, 0.5]}
    keys = list(grid)
    for vals in itertools.product(*(grid[k] for k in keys)):
        prm = dict(zip(keys, vals)); n = _hits(lessons, prm)
        if n > best_n:
            best, best_n = prm, n
    _write(STATE / "drop-tuning.json", {"params": best, "right": best_n, "of": len(lessons), "before": _hits(lessons, cur), "at": time.time()})
    _log(f"learn: Drop finder now right on {best_n}/{len(lessons)} of Andy's marks ({best})")
    JOB["learn"] = {"right": best_n, "of": len(lessons)}
    return best, best_n, len(lessons)


def learn_status():
    t = _read(STATE / "drop-tuning.json", {})
    return {"right": t.get("right"), "of": t.get("of"), "params": drop_params()}


# ---------- song view ----------
def has_warp(audio: Path) -> bool:
    """An .asd counts as a warp only with 2+ markers; Live also writes analysis-only .asd files when it opens a song."""
    g = read_asd(audio)
    return bool(g) and "markers" in g and len(g["markers"] or []) >= 2


def read_asd(audio: Path):
    asd = audio.with_name(audio.name + ".asd")
    if not asd.exists():
        return None
    try:
        g = _fp().tool("read", asd)
    except BaseException as e:  # noqa: BLE001  (tool raises SystemExit on a bad file)
        return {"error": str(e)}
    return {"markers": g["markers"], "mode": g["warp"]["Mode"], "start": g["clip"]["LoopStart"],
            "end": g["clip"]["LoopEnd"], "loop_on": g["clip"]["LoopOn"], "saved": g["default_clip_saved"]}


def song_info(rel: str, compute_beats: bool = True):
    song = rel_to_path(rel)
    out = {"rel": rel, "name": song.name, "key": key_of(song.stem), "stems": [], "flags": [], "mark": load_marks(song.parent).get(song.stem, {})}
    full = read_asd(song)
    out["warp"] = full
    if compute_beats:
        try:
            b, d, note = beats_for(song)
            out["beats"] = [round(float(x), 4) for x in b]
            out["downs"] = [round(float(x), 4) for x in d]
            out["tempo_note"] = note
            if full is None or "markers" not in (full or {}):
                t, how, flat = suggest_drop(song, b, d)
                out["suggested"] = {"t": round(t, 4), "how": how}
        except Exception as e:  # shown in the page
            out["beats_error"] = f"{type(e).__name__}: {e}"
    log = {e["stem"]: e for e in _read(_aps().undo_dir(song.parent) / "warp-stems.json", [])}
    for typ in TYPES:
        f = stem_path(song, typ)
        if not f:
            continue
        e = log.get(f.name, {})
        a = read_asd(f)
        out["stems"].append({"tag": typ, "rel": path_to_rel(f), "silent": "_Silent" in str(f.parent),
                             "start_beat": (a or {}).get("start"), "first_sound": e.get("first_sound"),
                             "match": e.get("markers_match")})
    for x in tray():
        if x["rel"] == rel:
            out["flags"] = x.get("flags", [])
    return out


def key_of(stem: str):
    m = re.match(r"^([A-G][#b]?m?) - ", stem) or re.search(r" - ([A-G][#b]?m?)$", stem) or re.match(r"^\d+(?:\.\d+)?_([A-G][#b]?m?) ", stem)
    return m[1] if m else ""


# ---------- write the warp (only when missing, or when Andy edits) ----------
def _ledger_mark(song: Path, rel_name: str, target: Path):
    aps = _aps()
    lf, led = aps._asd_ledger(song.parent)
    led[rel_name] = aps._sha(target)
    lf.write_text(json.dumps(led, indent=1))


def write_full_warp(song: Path, drop_t: float | None, half: bool):
    """Full-song .asd from Beat This + the Drop. Called by the batch only when no .asd exists yet (ADR 0069)."""
    aps = _aps()
    aps.CLIP_FOR = lambda typ, base: clip_settings(song.parent, song.stem, typ)
    dj = None
    if drop_t is not None:
        dj = aps.undo_dir(song.parent) / f"drop-{abs(hash(song.name))}.json"
        dj.write_text(json.dumps({song.stem: drop_t}))
    try:
        aps.warp_full(song.parent, dj, only=[song.name], half=bool(half))
    finally:
        if dj and dj.exists():
            dj.unlink()


def clips(song: Path, answers: dict):
    aps = _aps()
    sd = settings().get("startDb") or {}
    aps.START_DB.update({k: float(v) for k, v in sd.items() if k in aps.START_DB})
    if "drm" in sd:
        aps.START_DB["fill"] = float(sd["drm"])
    files = {f: (song, t) for t in ("drm", "ton", "vox") if (f := stem_path(song, t)) and "_Silent" not in str(f.parent)}
    aps.CLIP_FOR = lambda typ, base: clip_settings(song.parent, song.stem, typ)
    import tuning
    tp = tuning.current(song)
    aps.PICKUP_BEATS = float(tp["start"]["pickup"])
    if (settings().get("group_tuning") or {}):  # a group setting also sets that group's start levels
        aps.START_DB.update({k: float(tp["start"][k]) for k in ("drm", "ton", "vox")}); aps.START_DB["fill"] = aps.START_DB["drm"]
    aps.warp_stems(song.parent, drm_from=answers.get("drm", "drop"), vt_from=answers.get("vt", "first"),
                   pickup=answers.get("pick", "next"), files=files)


def save_song(rel: str, edit: dict):
    """Andy's edits from the track view. The only path that rewrites an existing full-song warp (ADR 0069);
    the stems then get the new copy."""
    song = rel_to_path(rel)
    asd = song.with_name(song.name + ".asd")
    fields = {k: edit[k] for k in ("intro", "intro_time", "intro_beat", "starts", "ends", "drums_from", "vt_from", "pickup", "start_db", "fill",
                                   "loop", "loop_on", "launch", "quant", "quant_all", "velocity") if k in edit}
    before = load_marks(song.parent).get(song.stem, {})
    if "drop" in edit:
        fields["drop"] = edit["drop"]
    fields["confirmed"] = True
    mark = save_mark(song, **fields)
    import tuning
    if str(song) in (settings().get("teach") or []):  # a teaching song: refresh what the app heard on it
        threading.Thread(target=tuning.features, args=(song, True), daemon=True).start()
    if asd.exists() and (edit.get("markers") or edit.get("regrid") or "drop" in edit or "half" in edit):
        backup = _aps().undo_dir(song.parent) / "asd-history"  # every warp edit keeps the old map
        backup.mkdir(exist_ok=True)
        shutil.copy2(asd, backup / f"{song.name}.{int(time.time())}.asd")
    clip_only = any(k in edit for k in ("loop", "loop_on", "launch", "quant", "quant_all", "velocity"))
    if edit.get("markers") or (clip_only and asd.exists() and not (edit.get("regrid") or "drop" in edit or "half" in edit)):
        if edit.get("markers"):
            mk = sorted([[float(b), float(t)] for b, t in edit["markers"]])
        else:  # same map, new loop brace / launch settings
            mk = (read_asd(song) or {}).get("markers") or []
        if len(mk) < 2:
            raise ValueError("a warp needs at least two markers")
        _fp().write_one(song, mk, "ComplexPro", *ful_range(song, mk), clip=clip_settings(song.parent, song.stem, "ful"))
        _ledger_mark(song, song.name, asd)
    elif edit.get("regrid") or "drop" in edit or "half" in edit:
        if asd.exists():
            asd.unlink()  # Andy asked for a new grid: drop the old map (a copy is kept in the history folder)
        write_full_warp(song, mark.get("drop"), bool(edit.get("half")))
        if (mark.get("starts") or {}).get("ful") is not None or (mark.get("ends") or {}).get("ful") is not None:
            full_range(song)
    if mark.get("intro") not in (None, "none") and mark.get("intro_time") is not None and mark.get("intro_beat") is not None \
            and ("intro_time" in edit or "intro_beat" in edit or edit.get("markers") or edit.get("regrid") or "drop" in edit or "half" in edit):
        pin_intro(song, float(mark["intro_beat"]), float(mark["intro_time"]))
    if ("starts" in edit or "ends" in edit) and not (edit.get("markers") or edit.get("regrid") or "drop" in edit or "half" in edit):
        full_range(song)  # Start/End moved on the full song: same map, new clip range
    clips(song, _read(STATE / "last-answers.json", DEFAULT_ANSWERS))
    fill = mark.get("fill")
    if fill or "fill" in edit or stem_path(song, "fill"):
        cut_fill(song, fill)
    tray_flags_clear(rel)
    return song_info(rel, compute_beats=False)


def ful_range(song: Path, mk) -> tuple[float, float]:
    """The full song's Start and End markers (beats): Andy's from the track view, else 1.1.1 to the last marker."""
    m = load_marks(song.parent).get(song.stem, {})
    st, en = (m.get("starts") or {}).get("ful"), (m.get("ends") or {}).get("ful")
    a = float(st) if st is not None else 0.0
    b = float(en) if en is not None else float(mk[-1][0])
    return a, max(b, a + 1)


def full_range(song: Path):
    g = read_asd(song)
    if g and len(g.get("markers") or []) >= 2:
        mk = g["markers"]
        _fp().write_one(song, mk, "ComplexPro", *ful_range(song, mk), clip=clip_settings(song.parent, song.stem, "ful"))
        _ledger_mark(song, song.name, song.with_name(song.name + ".asd"))


def pin_intro(song: Path, beat: float, t: float):
    """The Intro is a warp marker in the full song's map (as in Live): its hit is pinned to its whole beat before the
    Drop, so the intro sits on the grid even when it was played looser than the groove. Kept through re-grids."""
    g = read_asd(song)
    if not g or len(g.get("markers") or []) < 2 or beat >= 0:
        return False
    mk = [[float(b), float(s)] for b, s in g["markers"] if abs(float(b) - beat) > 0.5 or float(b) == 0.0]
    mk = sorted(mk + [[beat, t]])
    i = mk.index([beat, t])
    if (i > 0 and mk[i - 1][1] >= t) or (i < len(mk) - 1 and mk[i + 1][1] <= t):
        raise ValueError("the Intro sits past a neighbouring warp marker; move it or that marker")
    _fp().write_one(song, mk, "ComplexPro", *ful_range(song, mk), clip=clip_settings(song.parent, song.stem, "ful"))
    _ledger_mark(song, song.name, song.with_name(song.name + ".asd"))
    return True


def cut_fill(song: Path, fill):
    """(fill) file (Preset 1: only drum fills get their own files): the drum stem from the Fill box's start to its
    end, starting on its first hit with no silence padding. Its .asd is the full song's warp map cut to the piece,
    so it sits on the same grid when dragged in; launch Gate by default. A new file: originals are never edited."""
    import soundfile as sf
    old = stem_path(song, "fill")
    if not fill:
        if old:  # Andy removed the Fill: take the app-made file away
            for f in (old, old.with_name(old.name + ".asd")):
                if f.exists():
                    f.unlink()
        return None
    drm = stem_path(song, "drm")
    g = read_asd(song)
    if not drm or not g or "markers" not in g:
        return None  # not split yet: the Fill is kept in the marks and cut when the batch has made the drum stem
    a, b = float(fill[0]), float(fill[1])
    info = sf.info(str(drm))
    y, sr = sf.read(str(drm), start=max(0, int(a * info.samplerate)), stop=int(b * info.samplerate), always_2d=True)
    dest = old or (stems_dir(song) / f"{base_name(song)} (fill).flac")
    dest.parent.mkdir(exist_ok=True)
    sf.write(str(dest), y, sr, subtype="PCM_24", format="FLAC")
    mk, pos = _fp().derive_markers(g["markers"], a, b, a)
    if len(mk) < 2:
        raise ValueError("the Fill is too short")
    _fp().write_one(dest, mk, "Beats", mk[0][0], mk[-1][0], detect={"delta": 0.005, "gap_ms": 20.0, "k": 4},
                    clip={**clip_settings(song.parent, song.stem, "fill"), "loop_start_beat": mk[0][0], "loop_end_beat": mk[-1][0]})
    _ledger_mark(song, "Stems/" + dest.name, dest.with_name(dest.name + ".asd"))
    save_mark(song, fill_pos=pos)
    return dest


def tray_flags_clear(rel):
    tray_update(rel, flags=[], reviewed=True)


# ---------- the batch ----------
JOB = {"running": False, "log": [], "step": "", "song": "", "done": 0, "total": 0, "error": None, "kind": ""}
JOB["learn"] = {k: v for k, v in _read(STATE / "drop-tuning.json", {}).items() if k in ("right", "of")}


def _log(msg):
    line = time.strftime("%H:%M:%S ") + msg
    with LOCK:
        JOB["log"].append(line)
        JOB["log"] = JOB["log"][-400:]
        try:  # kept on disk too, so a restart doesn't lose it
            STATE.mkdir(parents=True, exist_ok=True)
            with open(STATE / "run-log.txt", "a") as f:
                f.write(time.strftime("%Y-%m-%d ") + line + "\n")
        except OSError:
            pass


def job():
    with LOCK:
        return dict(JOB, log=JOB["log"][-80:])


def start_batch(answers: dict):
    with LOCK:
        if JOB["running"]:
            raise RuntimeError("a run is already going")
        todo = [x["rel"] for x in tray() if x["st"] in ("waiting", "queued", "failed")]
        if not todo:
            raise RuntimeError("nothing waiting in the tray")
        a = dict(DEFAULT_ANSWERS)
        a.update(answers or {})
        _write(STATE / "last-answers.json", a)
        for r in todo:
            tray_update(r, st="queued")
        JOB.update(running=True, log=[], step="", song="", done=0, total=len(todo), error=None, kind="batch")
    threading.Thread(target=_run_batch, args=(todo, a), daemon=True).start()


def _run_batch(rels, answers):
    try:
        by_folder = {}
        for r in rels:
            by_folder.setdefault(rel_to_path(r).parent, []).append(rel_to_path(r))
        for folder, songs in by_folder.items():
            _batch_folder(folder, songs, answers)
        _log("Batch finished.")
    except Exception as e:  # noqa: BLE001
        JOB["error"] = f"{type(e).__name__}: {e}"
        _log("STOPPED: " + JOB["error"])
        _log(traceback.format_exc()[-1500:])
        for r in rels:  # songs not reached go back to waiting, so Start picks them up again
            if next((x for x in tray() if x["rel"] == r and x["st"] in ("queued", "running")), None):
                tray_update(r, st="waiting")
    finally:
        JOB["running"] = False


def _batch_folder(folder: Path, songs: list[Path], answers: dict):
    import soundfile as sf
    _log(f"{folder.name}: {len(songs)} songs")
    # 1 Check
    ok = []
    for s in songs:
        JOB.update(step="Check", song=s.name)
        r = path_to_rel(s)
        tray_update(r, st="running")
        try:
            info = sf.info(str(s))
            if info.frames < info.samplerate * 5:
                raise ValueError("shorter than 5 s")
            if not key_of(s.stem):
                raise ValueError("no Mixed In Key key in the name; scan it with Mixed In Key first")
            ok.append(s)
            tray_step(r, "check", "ok")
        except Exception as e:  # noqa: BLE001
            tray_update(r, st="failed", flags=[str(e) if isinstance(e, ValueError) else f"can't read: {e}"])
            _log(f"skip {s.name}: {e}")
    # 2 Grid
    for s in list(ok):
        JOB.update(step="Grid", song=s.name)
        try:
            beats_for(s)
            tray_step(path_to_rel(s), "grid", "ok")
        except Exception as e:  # noqa: BLE001  one bad file never stops the batch
            ok.remove(s)
            tray_update(path_to_rel(s), st="failed", flags=[f"can't decode the audio (damaged file?): {str(e)[:120]}"])
            tray_step(path_to_rel(s), "grid", "failed")
            _log(f"skip {s.name}: grid failed ({e})")
    # 3 Split (only songs with no stems yet)
    need = [s for s in ok if not song_status(s)]
    if need:
        JOB.update(step="Split", song=f"{len(need)} songs on Modal")
        _split(folder, need)
    for s in ok:
        tray_step(path_to_rel(s), "split", "ok" if song_status(s) else "failed")
    # 4 Drop + full-song warp (never rebuilt if it exists, ADR 0069) 5 Clips
    marks = load_marks(folder)
    for s in ok:
        r = path_to_rel(s)
        if not song_status(s):
            tray_update(r, st="failed", flags=[SPLIT_BUSY.get(str(folder)) or "split failed (see Log)"])
            continue
        try:
            _drop_and_clips(s, r, marks, answers)
        except Exception as e:  # noqa: BLE001
            tray_update(r, st="failed", flags=[f"warp failed: {str(e)[:120]}"])
            _log(f"{s.name}: warp failed ({e})")


SPLIT_BUSY = {}


def _drop_and_clips(s, r, marks, answers):
    if True:
        JOB.update(step="Drop + warp", song=s.name)
        asd = s.with_name(s.name + ".asd")
        flags = []
        b, d, note = beats_for(s)
        if not has_warp(s):
            if asd.exists():  # Live's own analysis file (no saved warp): keep a copy, then write ours
                bk = _aps().undo_dir(s.parent) / "asd-history"; bk.mkdir(exist_ok=True)
                shutil.copy2(asd, bk / f"{s.name}.{int(time.time())}.analysis.asd")
                asd.unlink()
            m = marks.get(s.stem, {})
            if m.get("confirmed") and m.get("drop") is not None:
                t, how, flat = float(m["drop"]), "marked by Andy", False
            else:
                t, how, flat = suggest_drop(s, b, d)
                save_mark(s, drop=round(t, 4), drop_how=how, confirmed=False)
            half = answers.get("feel") == "half"
            write_full_warp(s, t, half)
            flags += _drop_flags(s, b, d, t, how, flat)
        else:
            _log(f"keep existing warp: {s.name}")
        if "MISMATCH" in note or "folded" in note or "filled" in note:
            flags.append("tempo: " + note.split(" (")[0].lower())
        tray_step(r, "drop", "ok")
        JOB.update(step="Clips", song=s.name)
        clips(s, answers)
        mk = load_marks(s.parent).get(s.stem) or {}
        if not mk.get("fill") and not mk.get("confirmed"):  # fill finder (tunable): a fill in the bar before the Drop
            try:
                import tuning
                drm = stem_path(s, "drm")
                if drm and mk.get("drop") is not None:
                    _, dd, _ = beats_for(s)
                    fl = tuning.predict_fill({"fill": tuning._drum16(drm, dd), "downs": list(dd)}, tuning.current(s), float(mk["drop"]))
                    if fl:
                        mk = save_mark(s, fill=fl, fill_how="fill finder")
                        _log(f"{s.name}: fill found {fl[0]:.2f}-{fl[1]:.2f}s")
            except Exception as e:  # noqa: BLE001
                _log(f"{s.name}: fill finder skipped ({e})")
        if mk.get("fill"):
            cut_fill(s, mk["fill"])
        flags += _stem_flags(s)
        tray_step(r, "clips", "ok")
        tray_update(r, st="done", flags=flags, reviewed=False)
        JOB["done"] += 1
        _log(f"{s.name}: done{' (unsure: ' + '; '.join(flags) + ')' if flags else ''}")


def _drop_flags(s, beats, downs, t, how, flat):
    import numpy as np
    import soundfile as sf
    aps = _aps()
    flags = []
    if flat:
        flags.append("no clear Drop")
    if how.startswith("first downbeat"):
        flags.append("Drop is a guess")
    try:
        y, sr = sf.read(s, always_2d=True)
        gb, P, lv, st = aps.bar_patterns(y, sr, beats, downs)
        import tuning
        q = tuning.current(s)["intro"]
        gi, _ = aps.find_groove(gb, P, lv, st, sim_thr=q["sim"], run=int(q["run"]), loud_frac=q["loud"], max_spread=q["spread"])
        if gi is not None:
            bar_s = 4 * float(np.median(np.diff(beats)))
            g = float(gb[gi])
            # Andy 2026-12-11: an intro that already grooves (groove finder earlier than the band entry) becomes the
            # Intro marker and is not a problem; only a groove point AFTER the Drop is a real disagreement.
            if g < t - bar_s * 1.1:
                _auto_intro(s, beats, t, g)
            elif g > t + bar_s * 1.1:
                flags.append("finders disagree on the Drop")
    except Exception:
        pass
    g = read_asd(s)
    if g and "markers" in g:
        mk = g["markers"]
        bars = (mk[-1][0] - mk[0][0]) / 4
        if len(mk) > bars / 8 + 3:
            flags.append("lots of drift markers")
        # tempo at the Drop vs the whole song
        import numpy as np
        bs = np.array([m[0] for m in mk]); ts = np.array([m[1] for m in mk])
        k = int(np.searchsorted(bs, 0.0))
        if 0 < k < len(bs) - 1 and len(bs) > 3:
            local = 60 * (bs[k + 1] - bs[k]) / max(1e-6, ts[k + 1] - ts[k])
            whole = 60 * (bs[-1] - bs[0]) / max(1e-6, ts[-1] - ts[0])
            if abs(local / whole - 1) > 0.03:
                flags.append(f"tempo at Drop {local:.1f} vs {whole:.1f}")
    return flags


def _auto_intro(s, beats, drop_t, groove_t):
    """Mark the grooving intro as the song's Intro (a pinned warp marker), unless one is set already."""
    import numpy as np
    m = load_marks(s.parent).get(s.stem, {})
    if m.get("intro") not in (None, "none") or m.get("intro_time") is not None:
        return
    bt = np.asarray(beats, float)
    ig, it = int(np.argmin(abs(bt - groove_t))), int(np.argmin(abs(bt - drop_t)))
    ib = ig - it
    ib = int(round(ib / 4) * 4)  # the groove finder works in whole bars: an auto Intro lands on a bar's 1
    ig = it + ib
    if ib >= 0 or ig < 0:
        return
    t = float(bt[ig])
    save_mark(s, intro="downbeat" if ib % 4 == 0 else "pickup", intro_time=round(t, 4), intro_beat=ib, intro_how="groove finder")
    try:
        pin_intro(s, float(ib), t)
    except Exception as e:  # noqa: BLE001
        _log(f"{s.name}: intro pin skipped ({e})")
    _log(f"{s.name}: Intro at {t:.2f}s ({ib} beats), grooving intro before the Drop")


def _stem_flags(s):
    flags = []
    for typ in ("drm", "vox", "ton"):
        f = stem_path(s, typ)
        if f and "_Silent" in str(f.parent):
            flags.append(f"silent {typ}")
    flags += gain_flags(s)
    return flags


def stem_level_db(f: Path) -> float:
    import numpy as np
    import soundfile as sf
    acc, n = 0.0, 0
    for blk in sf.blocks(str(f), blocksize=1 << 18, always_2d=True):
        acc += float((blk.astype("float64") ** 2).sum()); n += blk.size
    return 10 * np.log10(acc / max(1, n) + 1e-12)


def gain_flags(s: Path):
    """Gain warning: a stem more than N dB under the folder's median for its type (Preset 1)."""
    import numpy as np
    thr = float(settings().get("gainWarnDb", 12))
    cache_f = _aps().undo_dir(s.parent) / "levels.json"
    with LOCK:
        lv = _read(cache_f, {})
    out = []
    for typ in ("drm", "vox", "ton"):
        f = stem_path(s, typ)
        if not f or "_Silent" in str(f.parent):
            continue
        if f.name not in lv:
            lv[f.name] = stem_level_db(f)
        same = [v for k, v in lv.items() if k.endswith(f"({typ}).flac")]
        if len(same) >= 4 and lv[f.name] < float(np.median(same)) - thr:
            out.append(f"{typ} low")
    with LOCK:
        _write(cache_f, lv)
    return out


def _other_split_running(folder: Path) -> bool:
    out = subprocess.run(["pgrep", "-af", "modal_app.py"], capture_output=True, text=True).stdout
    return any(str(folder) in line and str(STATE) not in line for line in out.splitlines())


def _split(folder: Path, songs: list[Path]):
    if _other_split_running(folder):
        SPLIT_BUSY[str(folder)] = "another split is already running on this folder; Start again when it finishes"
        _log(f"split skipped: another modal run is working on {folder}")
        return
    SPLIT_BUSY.pop(str(folder), None)
    """Modal split (warp-first: whole song, untrimmed, FLAC) of just these songs, through a folder of links on the
    internal disk. Stems land in FOLDER/Stems as 'Song (drm).flac'."""
    link = STATE / "split" / (folder.name + "-" + str(abs(hash(str(folder))))[:8])
    if link.exists():
        shutil.rmtree(link)
    link.mkdir(parents=True)
    for s in songs:
        (link / s.name).symlink_to(s)
    cmd = [MODAL, "run", str(REPO / "modal_app.py"), "--folder", str(link), "--warp-first", "--fmt", "flac", "--cap", "100000"]
    _log("split: " + " ".join(cmd[1:]))
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    p = subprocess.Popen(cmd, cwd=str(REPO), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    for line in p.stdout:
        line = line.rstrip()
        if line:
            _log("  " + line[:300])
    p.wait()
    dest = stems_dir(songs[0])
    dest.mkdir(exist_ok=True)
    moved = 0
    for f in link.rglob("*"):
        if f.is_file() and not f.is_symlink() and f.suffix.lower() in (".flac", ".wav") and STEM_TAG.search(f.stem):
            sub = dest / "_Silent stems to check" if "_Silent" in str(f.parent) else dest
            sub.mkdir(exist_ok=True)
            if not (sub / f.name).exists():
                shutil.move(str(f), sub / f.name)
                moved += 1
    _log(f"split: {moved} stem files moved to {dest}")
    if p.returncode != 0:
        _log(f"split: modal exited with {p.returncode}")


# ---------- export: rename + tags ----------
def _parse_full(stem: str):
    s = re.sub(r" \(ful\)$", "", stem)
    m = re.match(r"^([A-G][#b]?m?) - (?:(\d+(?:\.\d+)?) - )?(.*)$", s)
    if m:
        key, rest = m[1], m[3]
    else:
        m = re.match(r"^(.*) - ([A-G][#b]?m?)$", s)
        key, rest = (m[2], m[1]) if m else ("", s)
    m = re.match(r"^\d+(?:\.\d+)?_([A-G][#b]?m?) (.*)$", rest)
    if m:
        key, rest = key or m[1], m[2]
    artist, _, title = rest.partition(" - ")
    if not title:
        artist, title = "", rest
    return key, artist.strip(), title.strip()


def _bpm(song: Path):
    g = read_asd(song)
    if g and "markers" in g and len(g["markers"]) >= 2:
        mk = g["markers"]
        return 60 * (mk[-1][0] - mk[0][0]) / max(1e-6, mk[-1][1] - mk[0][1])
    return None


def format_name(key, bpm, artist, title, tag, s=None, offset="", clash=""):
    from stemsplit import naming
    s = s or settings()
    ks = s.get("nKey", "A#m")
    if key:
        if ks == "A#min":
            key = naming.normalise_key(key, "long")
        elif ks == "Bbm":
            flats = {"A#": "Bb", "C#": "Db", "D#": "Eb", "F#": "Gb", "G#": "Ab"}
            root = key[:2] if len(key) > 1 and key[1] == "#" else key[:1]
            key = flats.get(root, root) + key[len(root):]
        elif ks.startswith("Camelot"):
            key = camelot(key)
        else:
            key = naming.normalise_key(key, "short")
    b = "" if bpm is None else (f"{bpm:.2f}" if s.get("nBpm", "").startswith("2") else str(int(round(bpm))))
    if s.get("nArt", "").startswith("Plain"):
        artist = naming.plain_part(artist, artist=True) if artist else ""
        title = naming.plain_part(title) if title else title
    kb = {"BPM_Key": f"{b or 'x'}_{key or 'x'}", "Key_BPM": f"{key or 'x'}_{b or 'x'}"}
    order = s.get("nOrder", "BPM_Key Artist - Song (tag)")
    body = f"{artist} - {title}" if artist else title
    extra = "".join(" " + x for x in (clash, offset if s.get("nOff", "").startswith("On") else "") if x)
    if order.startswith("BPM_Key"):
        return f"{kb['BPM_Key']} {body}{extra} ({tag})"
    if order.startswith("Key_BPM"):
        return f"{kb['Key_BPM']} {body}{extra} ({tag})"
    if order == "Artist - Song - BPM_Key (tag)":
        return f"{body} - {kb['BPM_Key']}{extra} ({tag})"
    if order == "Artist - Song - Key_BPM (tag)":
        return f"{body} - {kb['Key_BPM']}{extra} ({tag})"
    return f"{body}{' - ' + key if key else ''}{extra} ({tag})"


CAMELOT = {"Abm": "1A", "G#m": "1A", "B": "1B", "Ebm": "2A", "D#m": "2A", "F#": "2B", "Gb": "2B", "Bbm": "3A", "A#m": "3A",
           "Db": "3B", "C#": "3B", "Fm": "4A", "Ab": "4B", "G#": "4B", "Cm": "5A", "Eb": "5B", "D#": "5B", "Gm": "6A",
           "Bb": "6B", "A#": "6B", "Dm": "7A", "F": "7B", "Am": "8A", "C": "8B", "Em": "9A", "G": "9B", "Bm": "10A",
           "D": "10B", "F#m": "11A", "Gbm": "11A", "A": "11B", "C#m": "12A", "Dbm": "12A", "E": "12B"}


def camelot(key):
    return CAMELOT.get(key, key)


def _offset(stem_f: Path, song: Path):
    """Signed beat offset of a vox/ton stem's first sound from the nearest downbeat (ADR 0061)."""
    import numpy as np
    e = {x["stem"]: x for x in _read(_aps().undo_dir(song.parent) / "warp-stems.json", [])}.get(stem_f.name)
    g = read_asd(song)
    if not e or e.get("first_sound") is None or not g or "markers" not in g:
        return ""
    bs = np.array([m[0] for m in g["markers"]]); ts = np.array([m[1] for m in g["markers"]])
    b1 = float(np.interp(e["first_sound"], ts, bs)) % 4
    b1 = round(b1 * 2) / 2 % 4
    return _fp().offset_tag(b1)


def export_plan(rels, answers):
    s = settings()
    plan, taken = [], set()
    for r in rels:
        song = rel_to_path(r)
        key, artist, title = _parse_full(song.stem)
        bpm = _bpm(song)
        items = [(stem_path(song, t), t) for t in TYPES]
        if answers.get("full") == "yes":
            items.append((song, "ful"))
        for f, tag in items:
            if not f or "_Silent" in str(f.parent):
                continue
            if tag == "fill":
                pos = load_marks(song.parent).get(song.stem, {}).get("fill_pos")
                off = _fp().offset_tag(float(pos) % 4) if pos is not None else ""
            else:
                off = _offset(f, song) if tag in ("vox", "ton") else ""
            base = format_name(key, bpm, artist, title, tag, s, off)
            n, k = base, 1
            while (f.parent / (n + f.suffix)).exists() and (f.parent / (n + f.suffix)) != f or (f.parent / (n + f.suffix)) in taken:
                k += 1
                n = format_name(key, bpm, artist, title, tag, s, off, clash={"V2": f"V{k}", "Alt 2": f"Alt {k}"}.get(s.get("nClash", "V2"), f"({k})"))
            new = f.parent / (n + f.suffix)
            taken.add(new)
            if new != f:
                plan.append({"from": str(f), "to": str(new), "song": r, "tag": tag, "key": key})
    return plan


def rename_full(song: Path, undo: Path) -> Path | None:
    """Andy 2026-12-11: once a song's stems are exported, the full song ends in " (ful)". Its .asd moves with it, and
    everything the app keeps under the old name (marks, beat cache, ledger, tray, links to renamed stems, teaching
    and group lists) follows, so the song stays linked to its stems. Logged for undo."""
    if song.stem.endswith(FUL) or not song.exists():
        return None
    new = song.with_name(song.stem + FUL + song.suffix)
    if new.exists():
        _log(f"skip (name taken): {new.name}")
        return None
    with LOCK:
        aps = _aps(); ud = aps.undo_dir(song.parent)
        song.rename(new)
        moved = [[str(song), str(new)]]
        a, b = song.with_name(song.name + ".asd"), new.with_name(new.name + ".asd")
        if a.exists():
            a.rename(b); moved.append([str(a), str(b)])
        log = _read(undo, []); log += moved; _write(undo, log)
        m = load_marks(song.parent)
        if song.stem in m:
            m[new.stem] = m.pop(song.stem); _write(marks_file(song.parent), m)
        cf, nf = ud / "beats-cache.pkl", ud / "grid-notes.json"
        if cf.exists():
            c = pickle.loads(cf.read_bytes())
            if song.name in c:
                c[new.name] = c.pop(song.name); cf.write_bytes(pickle.dumps(c))
        n = _read(nf, {})
        if song.name in n:
            n[new.name] = n.pop(song.name); _write(nf, n)
        lf, led = aps._asd_ledger(song.parent)
        if song.name in led:
            led[new.name] = led.pop(song.name); lf.write_text(json.dumps(led, indent=1))
        rn = renamed()
        if str(song) in rn:
            rn[str(new)] = rn.pop(str(song)); _write(STATE / "renamed.json", rn)
        old_rel, new_rel = path_to_rel(song), path_to_rel(new)
        t = tray()
        for x in t:
            if x["rel"] == old_rel:
                x["rel"], x["name"] = new_rel, new.name
        _write(STATE / "tray.json", t)
        st = settings()
        if str(song) in (st.get("teach") or []):
            save_settings({"teach": [str(new) if p == str(song) else p for p in st["teach"]]})
        g = _read(STATE / "groups.json", {})
        for v in g.values():
            if old_rel in v.get("songs", {}):
                v["songs"][new_rel] = v["songs"].pop(old_rel)
            for gg in (v.get("groups") or {}).values():
                gg["recommend"] = [new_rel if r == old_rel else r for r in gg.get("recommend", [])]
        _write(STATE / "groups.json", g)
    return new


def rename_done_fulls(rels=None):
    """Add " (ful)" to finished songs (default: every done song in the tray). Returns the count and the undo log."""
    undo = STATE / "exports" / f"ful-rename-{time.strftime('%Y%m%d-%H%M%S')}.json"
    rels = rels or [x["rel"] for x in tray() if x["st"] == "done"]
    n = 0
    for r in rels:
        try:
            if rename_full(rel_to_path(r), undo):
                n += 1
        except Exception as e:  # noqa: BLE001
            _log(f"(ful) rename skipped {r}: {e}")
    _log(f"(ful) added to {n} full songs (undo: {undo.name})")
    return {"renamed": n, "undo": str(undo)}


def live_running():
    return subprocess.run(["pgrep", "-x", "Live"], capture_output=True).returncode == 0


def start_export(answers: dict, rels: list | None = None):
    with LOCK:
        if JOB["running"]:
            raise RuntimeError("a run is already going")
        t = tray()
        rels = rels or [x["rel"] for x in t if x["st"] == "done" and not x.get("exported")
                        and not (answers.get("flagged") == "hold" and x.get("flags") and not x.get("reviewed"))]
        if not rels:
            raise RuntimeError("no finished songs to export")
        if answers.get("live") == "yes" and live_running():
            raise RuntimeError("Close Ableton Live first: tags can only be written with Live closed")
        JOB.update(running=True, log=[], step="Rename", song="", done=0, total=len(rels), error=None, kind="export")
    threading.Thread(target=_run_export, args=(rels, answers), daemon=True).start()


def _run_export(rels, answers):
    try:
        plan = export_plan(rels, answers)
        undo = STATE / "exports" / f"export-{time.strftime('%Y%m%d-%H%M%S')}.json"
        done = []
        for e in plan:
            a, b = Path(e["from"]), Path(e["to"])
            JOB.update(step="Rename", song=b.name)
            if b.exists():
                _log(f"skip (name taken): {b.name}")
                continue
            a.rename(b)
            moved = [[str(a), str(b)]]
            asd_a, asd_b = a.with_name(a.name + ".asd"), b.with_name(b.name + ".asd")
            if asd_a.exists():
                asd_a.rename(asd_b)
                moved.append([str(asd_a), str(asd_b)])
            done += moved
            _write(undo, done)
            with LOCK:
                rn = renamed()
                if e["tag"] != "ful":
                    rn.setdefault(str(rel_to_path(e["song"])), {})[e["tag"]] = str(b)
                _write(STATE / "renamed.json", rn)
        _log(f"renamed {len([d for d in done if not d[0].endswith('.asd')])} files (undo: {undo.name})")
        if answers.get("live") == "yes":
            JOB.update(step="Live tags", song="")
            _tags(plan, answers)
        ful_undo = undo.with_name(undo.stem + "-ful.json")
        for r in rels:
            tray_update(r, exported=True)
            tray_step(r, "name", "ok")
            if answers.get("full") != "yes":  # Andy 2026-12-11: after its stems export, the full song ends in (ful)
                rename_full(rel_to_path(r), ful_undo)
            JOB["done"] += 1
        _log("Export finished.")
    except Exception as e:  # noqa: BLE001
        JOB["error"] = f"{type(e).__name__}: {e}"
        _log("STOPPED: " + JOB["error"])
    finally:
        JOB["running"] = False


TYPE_TAG = {"drm": "Drums", "vox": "Vocals", "ton": "Tonal", "fill": "Drum Fill", "ful": "Full Song"}


def _tags(plan, answers):
    """Live browser tags (ADR 0062: one key tag like Key|A#m), written after the rename with Live closed."""
    import tempfile
    if live_running():
        raise RuntimeError("Live was opened during the export; tags not written. Close Live and export again.")
    by_folder = {}
    for e in plan:
        to = Path(e["to"])
        kw = []
        if e["key"]:
            kw.append(f"Key|{e['key']}")
        kw.append(f"Stem|{TYPE_TAG.get(e['tag'], e['tag'])}")
        by_folder.setdefault(str(to.parent), []).append({"file": to.name, "keywords": kw})
    for folder, assigns in by_folder.items():
        with tempfile.TemporaryDirectory() as td:
            jp = Path(td) / "tags.json"
            jp.write_text(json.dumps({"folder": folder, "assignments": assigns}, ensure_ascii=False))
            res = _fp().tool("tags", jp)
        _log(f"tagged {res.get('files_tagged')} files in {Path(folder).name}")


def undo_last_export():
    files = sorted((STATE / "exports").glob("export-*.json"))
    if not files:
        raise RuntimeError("nothing to undo")
    moves = _read(files[-1], [])
    back = 0
    for a, b in reversed(moves):
        if Path(b).exists() and not Path(a).exists():
            Path(b).rename(a)
            back += 1
    files[-1].rename(files[-1].with_suffix(".undone"))
    with LOCK:
        rn = renamed()
        olds = {b: a for a, b in moves}
        for song, tags in list(rn.items()):
            for t, p in list(tags.items()):
                if p in olds:
                    del tags[t]
        _write(STATE / "renamed.json", rn)
    for x in tray():
        if x.get("exported"):
            tray_update(x["rel"], exported=False)
    return back
