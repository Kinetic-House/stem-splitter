"""The stem app's engine (ADR 0067-0070): library, prep tray, the batch run, per-song edits and export.

Rules it keeps:
- The full song's warp map is only ever written when it doesn't exist yet, or when Andy edits the song (ADR 0069).
- Stems are never warped on their own: their .asd is a straight copy of the full song's markers (ADR 0069).
- A batch asks its questions first, then runs without stopping; songs it was unsure about are flagged (ADR 0070).
- Originals are never edited. App state lives on the internal disk, never in the music folder.
"""
from __future__ import annotations

import glob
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
STEM_TAG = re.compile(r" \((drm|vox|ton|loop1|loop2|tonA|tonB|ful|fill|perc|bgv)( [A-Za-z0-9 \-]+)?\)$")  # "(drm Chorus 1)" = a part loop (Push 2 design)
TYPES = ("drm", "ton", "vox", "fill")
LOCK = threading.RLock()

DEFAULT_ANSWERS = {"drm": "drop", "vt": "first", "pick": "next", "feel": "auto"}
DEFAULT_SETTINGS = {
    "nOrder": "BPM_Key Artist - Song (tag)", "nKey": "A#m", "nBpm": "Whole (118)", "nOff": "On (+1)", "nClash": "V2",
    "nArt": "Plain (no apostrophes/accents)", "keepDone": "On",
    "streamSplit": False,  # speed review (Andy 19:36): one long Modal run, each song split as it lands; off until tested on a few songs
    "parallel": 2,  # Andy 2026-12-12 11:08 (2 after the 3-at-once sort swapped on the 16 GB Mac): songs listened to at once (worker processes); 1 = one at a time
    "startDb": {"drm": -20, "fill": -20, "vox": -40, "ton": -40},
    "gainWarnDb": 20,
    "markerEvery": "Every 2 bars",  # Andy 2026-12-11: a warp marker on the 1 every 8 beats
    # Andy 2026-12-12 (ADR 0071): drift tolerance (a bar's 1 gets a marker when the band is further than this off the
    # straight line) and the only grid flag: the markers miss the drum hits by more than offDrumsMs
    "driftMs": 30, "offDrumsMs": 20,
    "loopOn": "On",
    # Andy 2026-12-12 (ADR 0073): (tonA)/(tonB) section loops from the tonal stem, this many bars long
    "sections": "On", "sectionBars": 8,
    "launch": {"ful": "Trigger", "drm": "Trigger", "ton": "Trigger", "vox": "Trigger", "fill": "Gate"},
    "quant": "Global", "velocity": 0,
    # Andy 2026-12-12: where clips start, the pickup and the felt tempo are part of a folder's preset, not batch questions
    "answers": {"drm": "drop", "vt": "first", "pick": "next", "feel": "auto"},
}
LAUNCH_MODES = ["Trigger", "Gate", "Toggle", "Repeat"]
QUANTS = ["Global", "None", "8 Bars", "4 Bars", "2 Bars", "1 Bar", "1/2", "1/2T", "1/4", "1/4T", "1/8", "1/8T", "1/16", "1/16T", "1/32"]


def clip_settings(folder: Path, base: str, typ: str) -> dict:
    """Loop on/off + launch settings for one clip's .asd: the song's own choices from the track view, else the
    folder defaults from Settings (loop on, fills off; Live's default launch; fills Gate). The loop is the clip's Start..End."""
    s = settings(folder)
    m = next((mark_of(folder / (base + x)) for x in (".flac", ".wav", ".aif", ".aiff") if (folder / (base + x)).exists()), {})
    out = {}
    # Andy 2026-12-11: a clip's loop is its own Start..End (asdtool's default when no brace is given), on or off
    # Andy 2026-12-12: loop ON by default for the full song and its stems; (fill) one-shots stay off
    out["loop_on"] = bool(m["loop_on"]) if "loop_on" in m else (typ != "fill" and s.get("loopOn", "On") == "On")
    mode = (m.get("launch") or {}).get(typ) or (s.get("launch") or {}).get(typ) or ("Gate" if typ == "fill" else "Trigger")
    if typ == "fill":  # Andy 2026-12-11: fills launch Gate, quantize None, velocity 100% unless he sets them
        quant = (m.get("quant") or {}).get("fill") or s.get("fillQuant") or "None"
    else:
        quant = (m.get("quant") or {}).get(typ) or m.get("quant_all") or s.get("quant") or "Global"
    out["launch_mode"] = LAUNCH_MODES.index(mode) if mode in LAUNCH_MODES else 0
    out["launch_quantization"] = QUANTS.index(quant) if quant in QUANTS else 0
    if typ == "fill":  # a blank setting (null) falls back to the default instead of failing the cut
        vel = next((v for v in (m.get("fill_velocity"), s.get("fillVelocity")) if v not in (None, "")), 100)
    else:
        vel = next((v for v in (m.get("velocity"), s.get("velocity")) if v not in (None, "")), 0)
    out["velocity"] = max(0.0, min(1.0, float(vel) / 100.0))
    out["time_sig"] = [4, 4]  # Andy 02:13 Dec 15: always 4/4 (a waltz is a Triplet song: one waltz bar per beat)
    return out


# ---------- small helpers ----------
def _aps():
    import app_steps
    app_steps.SILENT_DIR = silent_dir
    return app_steps


def _fp():
    import format_proof
    if format_proof.FEEL is None:  # ADR 0071: feel detection settles 70 vs 140 and 3:2, from the drum stem when there is one
        import feel
        format_proof.FEEL = lambda p, b, d, bpm: feel.decide(p, b, d, bpm, stem_path(Path(p), "drm"))
    return format_proof


# Andy 2026-12-13: "Music Stems" holds only music. Everything else the app keeps on the drive lives in a "Stem App"
# folder beside it: Reference songs (still shown in the library), Silent stems and Damaged (sorted like the library),
# Removed songs, Logs and the retired warp tool's files.
REF = "@Reference songs"  # library path prefix for the reference songs, which live outside Music Stems
SILENT = "@Silent stems"  # and for silent stems (so the player can still open them)


def app_home() -> Path:
    return Path(os.environ["STEMAPP_HOME"]) if os.environ.get("STEMAPP_HOME") else ROOT.parent / "Stem App"


def _nb():
    """The song notebooks (ADR 0086): Stem App/Notebooks on the 4TB, one per recording, found by sound."""
    import notebook
    notebook.set_home(app_home() / "Notebooks")
    return notebook


_WHO = threading.local()  # who is changing a song right now: "andy" inside a request from the page, else "app"


def who() -> str:
    return getattr(_WHO, "v", "app")


def extra_roots() -> dict:
    return {REF: app_home() / "Reference songs", SILENT: app_home() / "Silent stems"}


def rel_to_path(rel: str) -> Path:
    for pre, base in extra_roots().items():
        if rel == pre or rel.startswith(pre + "/"):
            b = base.resolve()
            p = (b / rel[len(pre) + 1:]).resolve()
            if p != b and b not in p.parents:
                raise ValueError("outside the library")
            return p
    p = (ROOT / rel).resolve()
    if p != ROOT.resolve() and ROOT.resolve() not in p.parents:
        raise ValueError("outside the library")
    return p


def path_to_rel(p: Path) -> str:
    p = p.resolve()
    for pre, base in extra_roots().items():
        b = base.resolve()
        if p == b:
            return pre
        if b in p.parents:
            return pre + "/" + p.relative_to(b).as_posix()
    return p.relative_to(ROOT.resolve()).as_posix()


def silent_dir(folder: Path) -> Path:
    """Where a song folder's silent (bleed-only) stems go: Stem App/Silent stems/<the folder's library path>."""
    try:
        rel = path_to_rel(Path(folder))
    except ValueError:
        return Path(folder) / "_Silent stems to check"  # outside the library (tests, one-off folders): old place
    return app_home() / "Silent stems" / rel.lstrip("@")


def _stem_dirs(song: Path) -> tuple:
    """Every folder a song's stems can be in. The old "_Silent stems to check" folders are still looked in."""
    return (stems_dir(song), song.parent, silent_dir(song.parent), stems_dir(song) / "_Silent stems to check",
            song.parent / "_Silent stems to check")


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


PRESET_KEYS = ("typeLearned", "answers", "markerEvery", "driftMs", "offDrumsMs", "gainWarnDb", "loopOn", "launch", "quant", "velocity", "fillQuant", "fillVelocity", "sections", "sectionBars", "export")


def settings(folder: Path | None = None):
    """App settings. With a folder: overlaid with that folder's preset (ADR 0072: a preset is the whole recipe,
    Beat finder numbers plus Grid, Stems and Clips settings; names stay app-wide)."""
    s = dict(DEFAULT_SETTINGS)
    s.update(_read(STATE / "settings.json", {}))
    if folder is not None:
        try:
            name = (s.get("folder_tuning") or {}).get(path_to_rel(Path(folder)))
        except ValueError:
            name = None
        ps = ((s.get("tunings") or {}).get(name) or {}).get("settings") or {}
        base_tl = s.get("typeLearned") or {}
        s.update(ps)
        if "typeLearned" in ps:  # app-wide lessons fill in the types the folder's own preset hasn't learned (09:01)
            pt = ps.get("typeLearned") or {}
            s["typeLearned"] = {op: {**(base_tl.get(op) or {}), **(pt.get(op) or {})} for op in set(base_tl) | set(pt)}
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
    for d in _stem_dirs(song):
        f = d / f"{base_name(song)} ({typ}).flac"
        if f.exists():
            return f
        if typ in OLD_LOOP_TAG:  # a loop file cut before the rename
            f = d / f"{base_name(song)} ({OLD_LOOP_TAG[typ]}).flac"
            if f.exists():
                return f
    return None


def pre_name(v):
    return _nb().pre_name(v)


def norm_mark(e: dict) -> dict:
    return _nb().normalize(e)


def mark_of(song: Path) -> dict:
    """One song's marks from its notebook (a copy; {} when it has none)."""
    return _nb().read(Path(song))


def load_marks(folder: Path) -> dict:
    """{song name without extension: marks} for the full songs in a folder that have a notebook."""
    nb, out = _nb(), {}
    try:
        kids = [k for k in folder.iterdir() if is_full_song(k)]
    except OSError:
        return {}
    for k in kids:
        m = nb.read(k)
        if m:
            out[k.stem] = m
    return out


def save_mark(song: Path, **kw):
    with LOCK:
        return _nb().update(song, by=who(), why=",".join(kw)[:80], **kw)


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
            # n = songs right in this folder (the Folders panel adds up the subfolders: Andy 2026-12-15 09:52)
            try:
                n = sum(1 for p in k.iterdir() if p.is_file() and is_full_song(p))
            except OSError:
                n = 0
            out.append({"rel": path_to_rel(k), "name": k.name, "depth": depth, "n": n})
            if depth + 1 < max_depth:
                walk(k, depth + 1)

    if ROOT.is_dir():
        try:
            n0 = sum(1 for p in ROOT.iterdir() if p.is_file() and is_full_song(p))
        except OSError:
            n0 = 0
        out.insert(0, {"rel": "", "name": ROOT.name, "depth": 0, "n": n0})
        walk(ROOT, 1)
    for pre, base in extra_roots().items():  # Stem App/Reference songs, listed after the library
        if pre == REF and base.is_dir():
            out.append({"rel": pre, "name": base.name, "depth": 0, "n": sum(1 for p in base.iterdir() if p.is_file() and is_full_song(p))})
            walk(base, 1)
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


_LIB_BPM = {}


def parse_song_name(stem: str):
    """Artist, title and key from the file names the library uses: 'Artist - Title - Key (ful)' (Motown),
    'Key - BPM - Artist - Song' (Mixed In Key) and '118_A#m Artist - Song (ful)' (exports)."""
    s = re.sub(r"\s*\((ful|drm|vox|ton|loop1|loop2|tonA|tonB|fill)\)$", "", stem).strip()
    m = re.match(r"^([A-G][#b]?m?) - (\d+(?:\.\d+)?) - (.+?) - (.+)$", s)
    if m:
        return {"artist": m[3], "title": m[4], "key": m[1], "bpm_name": float(m[2])}
    m = re.match(r"^(\d+(?:\.\d+)?)_([A-G][#b]?m?|x) (.+?) - (.+)$", s)
    if m:
        return {"artist": m[3], "title": m[4], "key": "" if m[2] == "x" else m[2], "bpm_name": float(m[1])}
    m = re.match(r"^x_x (.+?) - (.+)$", s)
    if m:
        return {"artist": m[1], "title": m[2], "key": ""}
    m = re.match(r"^(.+?) - (.+) - ([A-G][#b]?m?)$", s)
    if m:
        return {"artist": m[1], "title": m[2], "key": m[3]}
    a, _, t = s.partition(" - ")
    return {"artist": a if t else "", "title": t or s, "key": key_of(stem)}


def from_groove(beats, downs=None, drop=None, keep: int = 8):
    """Andy 07:34 Dec 16: beats and warp markers before the Groove never count toward the song's tempo (an intro can
    be free time). The beats (and downbeats) from the Groove on; all of them when there is no Groove or too few after it."""
    import numpy as np
    b = np.asarray(beats, float)
    if drop is None or len(b) == 0:
        return (b, downs) if downs is not None else b
    cut = float(drop) - 0.06  # the Groove's own beat stays in, give or take the tracker's frame
    nb = b[b >= cut] if int((b >= cut).sum()) >= keep else b
    if downs is None:
        return nb
    d = np.asarray(downs, float)
    return nb, (d[d >= cut] if len(nb) < len(b) else d)


def _folder_bpms(folder: Path):
    """Tempo per song from its notebook's grid (straight-line fit), cached until any notebook changes."""
    mt = _nb().stamp()
    hit = _LIB_BPM.get(str(folder))
    if hit and hit[0] == mt:
        return hit[1]
    out = {}
    try:
        cache = _nb().folder_grids(k for k in folder.iterdir() if is_full_song(k))
        fit = _fp().fit_tempo
        for name, (b, _d) in cache.items():
            try:
                out[name] = round(float(fit(from_groove(b, drop=mark_of(folder / name).get("drop")))), 2)
            except Exception:  # noqa: BLE001
                pass
    except Exception:  # noqa: BLE001
        return {}
    _LIB_BPM[str(folder)] = (mt, out)
    return out


def song_era(rel: str):
    """The decade folder a song sits in ("70s"), from its path (Andy 20:34 UTC Dec 16: Era column, no online lookup)."""
    import re
    for part in reversed(Path(rel).parts[:-1]):
        m = re.search(r"\b(?:19|20)?(\d0)'?s\b", part)
        if m:
            return m.group(1) + "s"
    return None


def list_cols(rel: str, mk: dict, cs: dict) -> dict:
    """The library's per-song columns (thread "Make the library song list easier to read", Dec 16): Era from the folder,
    Chords/family/keys from the last song_chords summary, and Vocals / Drums / Instruments once their listeners write
    them to the song's marks ("vocals": Male|Female|Group|None, "drums": groove name, "instruments": [[family, exact]..])."""
    ins = mk.get("instruments") or []
    fams = []
    for x in ins:
        f = x[0] if isinstance(x, (list, tuple)) else x
        if f and f not in fams:
            fams.append(f)
    return {"era": song_era(rel), "chords": cs.get("numbers") or None, "family": cs.get("family") or None,
            "keys": cs.get("keys") or [], "vocals": mk.get("vocals") or None, "drums": mk.get("drums") or None,
            "inst": fams, "inst_all": [x[1] if isinstance(x, (list, tuple)) and len(x) > 1 else x for x in ins]}


def library(rel: str):
    """Andy 2026-12-12: one song list per folder (subfolders included) with artist, title, key, BPM and tags."""
    import tuning
    rels = songs_under(rel)
    gdata = _read(tuning.GROUPS, {})
    gsong = {}
    for v in gdata.values():
        for r, t in (v.get("songs") or {}).items():
            if t.get("group") and t.get("group") != "Not measured":
                gsong[r] = [x.strip() for x in t["group"].split(" · ") if x.strip()]
    bpms = {}
    out = []
    try:
        import train
        T = train._read()["songs"]
    except Exception:  # noqa: BLE001
        train, T = None, {}
    for r in rels:
        p = rel_to_path(r)
        if p.parent not in bpms:
            bpms[p.parent] = _folder_bpms(p.parent)
        d = parse_song_name(p.stem)
        bpm = bpms[p.parent].get(p.name) or d.pop("bpm_name", None)
        d.pop("bpm_name", None)
        mk = mark_of(p)
        inst = ["Instrumental"] if mk.get("instrumental") else []
        cs = mk.get("chord_sum") or {}
        out.append({"rel": r, "name": p.name, **d, "bpm": bpm, "tags": gsong.get(r, []) + inst, **list_cols(r, mk, cs), "fill": bool(mk.get("fill")), "secA": bool(mk.get("secA")), "secB": bool(mk.get("secB")), "locked": bool(mk.get("locked")), "train": bool(mk.get("locked")) and mk.get("train", True) is not False, "lanes_left": train.lanes_left(r, T.get(r)) if train and mk.get("locked") else [], "relearned": mk.get("relearned") if not mk.get("confirmed") else None})
    return {"rel": rel, "songs": out, "bytes": folder_bytes(rel)}


_FOLDER_BYTES: dict = {}


def folder_bytes(rel: str):
    """The folder's size on disk, everything in it (stems, .asd) included. Remembered for 5 minutes (Andy 02:16)."""
    k = rel or ""
    hit = _FOLDER_BYTES.get(k)
    if hit and time.time() - hit[0] < 300:
        return hit[1]
    try:
        root, n = rel_to_path(rel) if rel else ROOT, 0
        for d, _, fs in os.walk(root):
            for f in fs:
                if not f.startswith("._"):
                    try:
                        n += os.stat(os.path.join(d, f)).st_size
                    except OSError:
                        pass
    except Exception:  # noqa: BLE001
        return None
    _FOLDER_BYTES[k] = (time.time(), n)
    return n


# ---------- prep tray ----------
def tray():
    return _read(STATE / "tray.json", [])


# ADR 0082 items 12-16: a second label beside the start type. Feel sets up the grid; the start type sets the markers.
NOBEAT = {"min_s": 45.0, "steady": 0.5}  # beats spanning under 45 s, or no drum stem and an unsteady beat
FEELS = {"straight": "Straight 4", "swung": "Swung", "slow128": "Triplet", "nobeat": "No beat"}  # Andy 02:13 Dec 15: In 3 + Slow 12/8 = one Triplet feel (key kept as slow128)
# Andy 05:41 Dec 16: Live tempo is its own on/off (mark "live"), on top of the feel; an old feel "live" reads as Straight + Live
# ADR 0084: more feels. Labels Andy can pick now; each gets its own finder/grid change only after an offline test.
FEELS_MORE = {"mpc": "Loose swing (MPC)", "breakbeat": "Breakbeat", "halftime": "Half-time", "twostep": "2-step",
              "dtbreaks": "Double-time breaks", "four": "Four on the floor", "onedrop": "One-drop", "latin": "Latin / clave",
              "tempochange": "Tempo change"}
FEELS.update(FEELS_MORE)
FEEL_NUM = {"swing": 0.35, "steady": 0.75}  # feel-calibration.csv (990 Motown songs): swing p99 0.43, weak on known shuffles; steady p10 0.73
_MARKS_CACHE: dict = {}


def _marks_cached(folder: Path) -> dict:
    k = _nb().stamp()
    f = folder
    hit = _MARKS_CACHE.get(str(f))
    if hit and hit[0] == k:
        return hit[1]
    m = load_marks(folder)
    _MARKS_CACHE[str(f)] = (k, m)
    return m


def song_feel(x: dict, m: dict | None = None) -> str | None:
    """Andy's own pick wins; then his count answer (12/8, 3); then what the drums do (threes, swing, how steady)."""
    m = m or {}
    if x.get("pile") == "nobeat" and m.get("feel") in (None, "nobeat"):
        return "nobeat"
    if m.get("feel") == "in3":  # old In 3 pick = Triplet now
        return "slow128"
    if m.get("feel") == "live":  # old Live tempo pick = Straight + the Live switch (song_live)
        return "straight"
    if m.get("feel") in FEELS:
        return m["feel"]
    if m.get("meter") in ("12/8", "3"):
        return "slow128"
    bc, ch = x.get("bar_count") or {}, x.get("count_health") or {}
    if not bc.get("bpm"):
        return None  # not heard yet, or no drums to judge by
    if bc.get("count") == "threes":
        return "slow128"
    if float(bc.get("swing") or 0.0) >= FEEL_NUM["swing"]:
        return "swung"
    return "straight"


def song_live(x: dict, m: dict | None = None) -> bool:
    """The Live tempo switch for the tray: his switch, an old feel "live", else a loose count with no feel picked."""
    m = m or {}
    if m.get("live") is not None:
        return bool(m["live"])
    if m.get("feel"):
        return m["feel"] == "live"
    if m.get("meter") in ("12/8", "3"):
        return False
    bc, ch = x.get("bar_count") or {}, x.get("count_health") or {}
    return bool(bc.get("bpm")) and float(ch.get("steady") or 1.0) < FEEL_NUM["steady"]


def check_songs(folder: str) -> list:
    """ADR 0082 item 13 (default first): ONE check song per start type x feel in the open folder, played with the click.
    A sure (Easy) song is picked first, so the default is tested where the app thinks it's right; a type with no Easy
    song uses its first song to answer. status: todo / ok (confirmed, Drop where the app put it) / moved (a miss: that
    type's lesson opens through To answer)."""
    pre = folder.strip("/") + "/"
    rows = [x for x in tray_view() if x["rel"].startswith(pre) and x.get("st") == "done" and x.get("opening")
            and x.get("pile") != "nobeat" and (x.get("feel") or "") != "nobeat"]  # set aside: nothing to check
    groups: dict = {}
    for x in sorted(rows, key=lambda y: y["rel"]):
        groups.setdefault((x["opening"], x.get("feel") or "straight"), []).append(x)
    out = []
    for (op, fe), xs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        def rank(y):
            easy = not y.get("reviewed") and (y.get("pile") or ("check" if y.get("flags") else "easy")) == "easy"
            return 0 if y.get("reviewed") else 1 if easy else 2  # a song he already confirmed IS the check
        x = min(xs, key=rank)
        st = "todo"
        if x.get("reviewed"):
            p = rel_to_path(x["rel"])
            d = (_marks_cached(p.parent).get(p.stem) or {}).get("drop")
            app = (x.get("choices") or [None])[0]
            st = "moved" if d is not None and app is not None and abs(float(d) - float(app)) > 0.05 else "ok"
        out.append({"start": op, "feel": fe, "rel": x["rel"], "songs": len(xs), "status": st})
    return out


def set_nobeat(rel: str) -> dict:
    """Andy 05:45: an interlude / no-beat track. Every clip starts where the first sound comes in (the Drop goes there),
    no Section, no questions; the song is confirmed and kept in the No beat pile."""
    import numpy as np
    song = rel_to_path(rel)
    e = np.asarray(_hear().env(song), float)
    e = e / (e.max() + 1e-9)
    hit = np.flatnonzero(e >= 10 ** (-30 / 20))  # first moment within 30 dB of the loudest part
    t0 = round(float(hit[0]) * 0.01 if len(hit) else 0.0, 3)
    save_mark(song, feel="nobeat")
    out = save_song(rel, {"drop": t0, "intro": "none", "section": None, "fills": [], "drums_from": "drop", "vt_from": "drop"})
    tray_update(rel, pile="nobeat", pile_why=[f"No beat: marked by Andy, starts at the first sound ({t0:.2f} s)"], reviewed=True)
    out["first_sound"] = t0
    return out


_TRAY_VIEW: dict = {"key": None, "t": None, "v": 0}
_FOLDER_OF: dict = {}  # folder rel -> (folder path, its marks file), found once (resolving paths on the 4TB is slow)


def _tray_folder(frel: str):
    hit = _FOLDER_OF.get(frel)
    if hit is None:
        d = rel_to_path(frel) if frel else ROOT
        hit = _FOLDER_OF[frel] = (d, None)
    return hit


def tray_view():
    """The tray as the page sees it: each row also carries its feel. Worked out per folder, not per song, and kept
    until the run list or a folder's marks change (Dec 13: 3,000 rows took 3.5 s, polled every 2 s)."""
    try:
        st = (STATE / "tray.json").stat()
        tkey = (st.st_mtime_ns, st.st_size)
    except OSError:
        tkey = None
    key = (tkey, _nb().stamp())  # tray.json's stamp covers its folders; any notebook saved moves the notebook stamp
    if _TRAY_VIEW["key"] == key and _TRAY_VIEW["t"] is not None:  # checked before reading the 2 MB file (Dec 15 cleanup)
        return _TRAY_VIEW["t"]
    t = tray()
    for x in t:
        if x.get("st") != "done":
            continue
        try:
            fr, _, name = x["rel"].rpartition("/")
            d, _ = _tray_folder(fr)
            mm = _marks_cached(d).get(Path(name).stem)
            x["feel"], x["live"] = song_feel(x, mm), song_live(x, mm)
            x["fills_open"], x["loops_open"] = regions_open(mm or {})
            if x["fills_open"]:  # fills that have earned it for this kind of song don't ask (spot checks still do)
                import earn
                x["fills_open"] = earn.asks(x, "fills", mm)
            x["cut_ready"] = bool(mm and mm.get("confirmed") and not (x["fills_open"] or x["loops_open"])
                                  and (mm.get("fills") or mm.get("secA") or mm.get("secB") or mm.get("loops")) and not mm.get("cut_at"))
        except Exception:  # noqa: BLE001
            x["feel"] = None
    _TRAY_VIEW.update(key=key, t=t, v=_TRAY_VIEW.get("v", 0) + 1)
    return t


def tray_version() -> int:
    """Goes up each time tray_view() works the list out again, so the page's 2-second poll can skip an unchanged list."""
    tray_view()
    return _TRAY_VIEW.get("v", 0)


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
    """Beat This beats + downbeats and the tempo note, kept in the song's notebook (tracked once)."""
    g = _nb().grid(song)
    if g is None:
        b, d, note = _fp().song_beats(song)
        store_beats(song, b, d, note)
        g = _nb().grid(song)
    return g


def _write_bytes(f: Path, data: bytes):
    tmp = f.with_suffix(f.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(f)


def _cached_beats(song: Path):
    """Read-only look at the song's grid (for worker processes; never writes). Returns (b, d, note) or None."""
    try:
        return _nb().grid(song)
    except Exception:  # noqa: BLE001
        return None


_AUDIO = {"on": False, "f": None, "data": None}


def read_audio(f):
    """Decode an audio file as float32 (half the memory of float64, so 4 songs at once fit). Inside a worker's
    listening the last file is kept, so the steps that read the same song (pre-checks, hearing, key) decode it once
    (speed review, Andy 2026-12-12 19:36)."""
    import soundfile as sf
    f = str(f)
    if _AUDIO["on"] and _AUDIO["f"] == f:
        return _AUDIO["data"]
    y, sr = sf.read(f, dtype="float32", always_2d=True)
    if _AUDIO["on"]:
        _AUDIO.update(f=f, data=(y, sr))
    return y, sr


def _pre_checks(s: Path, b, d, t, need_intro: bool) -> dict:
    """The parent's per-song checks that only listen (no writing), done in the worker: the groove-intro finder,
    the drum stem's onset envelope (grid-off-the-drums check) and the stem levels (gain check)."""
    import numpy as np
    out = {}
    aps = _aps()
    if need_intro:
        try:
            b2, d2 = np.asarray(b, float), np.asarray(d, float)
            sb = straight_before_drop(b2, t)
            if sb is not None:
                b2, d2 = sb
            y, sr = read_audio(s)
            gb, P, lv, st = aps.bar_patterns(y, sr, b2, d2)
            import tuning
            q = tuning.current(s)["intro"]
            gi, _ = aps.find_groove(gb, P, lv, st, sim_thr=q["sim"], run=int(q["run"]), loud_frac=q["loud"], max_spread=q["spread"])
            out["intro_g"] = {"t": float(t), "g": None if gi is None else float(gb[gi])}
        except Exception as e:  # noqa: BLE001
            out["intro_err"] = str(e)
    drm = stem_path(s, "drm")
    if drm and "Silent stems" not in str(drm.parent):
        try:
            y, sr = read_audio(drm)
            env, dt = aps.onset_envelope(y, sr)
            out["drm_env"] = (env, float(dt), float(512 / sr))
        except Exception:  # noqa: BLE001
            pass
    lv = {}
    for typ in ("drm", "vox", "ton"):
        f = stem_path(s, typ)
        if f and "Silent stems" not in str(f.parent):
            try:
                y, _ = read_audio(f)
                lv[f.name] = float(10 * np.log10(float(np.square(y, dtype=np.float64).mean()) + 1e-12))
            except Exception:  # noqa: BLE001
                pass
    out["levels"] = lv
    return out


class _DecodeCache:
    """Inside a listening worker, each whole-file soundfile.read of the song and its stems is decoded once and
    handed out as a fresh copy afterwards (timing test 2026-12-13: each song was decoded ~9 times and each stem ~5,
    about 15% of the time). Copies keep every caller's numbers exactly as before. Partial reads (start/stop) and
    other arguments go straight to soundfile. Bounded, oldest out first."""
    MAX_BYTES = 700e6

    def __init__(self, sf):
        self.sf, self.orig, self.keep, self.size = sf, sf.read, {}, 0

    def read(self, file, *a, **kw):
        dtype, always_2d = kw.get("dtype", "float64"), kw.get("always_2d", False)
        if a or set(kw) - {"dtype", "always_2d"} or not isinstance(file, (str, Path)):
            return self.orig(file, *a, **kw)
        try:
            st = os.stat(file)
        except OSError:
            return self.orig(file, *a, **kw)
        k = (str(file), st.st_size, st.st_mtime, str(dtype), bool(always_2d))
        hit = self.keep.get(k)
        if hit is None:
            y, sr = self.orig(file, dtype=dtype, always_2d=always_2d)
            self.keep[k] = hit = (y, sr)
            self.size += y.nbytes
            while self.size > self.MAX_BYTES and len(self.keep) > 1:
                old = self.keep.pop(next(iter(self.keep)))
                self.size -= old[0].nbytes
        return hit[0].copy(), hit[1]

    def __enter__(self):
        self.sf.read = self.read
        return self

    def __exit__(self, *exc):
        self.sf.read = self.orig
        self.keep.clear()


def _analyze_song(sp: str, need_drop: bool, keys_too: bool = True) -> dict:
    import soundfile
    _AUDIO["on"] = True
    try:
        with _DecodeCache(soundfile):
            return _analyze_song_(sp, need_drop, keys_too)
    finally:
        _AUDIO.update(on=False, f=None, data=None)


def _analyze_song_(sp: str, need_drop: bool, keys_too: bool = True) -> dict:
    """Andy 2026-12-12 11:08: the heavy listening for one song, run in a worker process so 3-4 songs go at once.
    Writes nothing: the parent stores the beats, marks and warps from what this returns."""
    import numpy as np
    s = Path(sp)
    out = {}
    sw = out["secs"] = {}  # stopwatch per step (speed review, Andy 19:36)
    lap = [time.time()]

    def tick(k):
        now = time.time()
        sw[k] = round(sw.get(k, 0.0) + now - lap[0], 2)
        lap[0] = now
    got = _cached_beats(s)
    if got is None:
        b, d, note = _fp().song_beats(s)
        out["new_beats"] = True
    else:
        b, d, note = got
    b, d = np.asarray(b, float), np.asarray(d, float)
    out.update(b=b.tolist(), d=d.tolist(), note=note)
    tick("beats")
    if len(b) < 4:  # no beat found at all (voice, ambient, spoken): set aside by _drop_and_clips, nothing to find
        return out
    if need_drop:
        t, how, flat = suggest_drop(s, b, d)
        out.update(t=t, how=how, flat=flat, seen=DROP_SEEN.pop(str(s), {}))
        tick("drop")
        try:
            v = vocal_drop(s, b, d)
            out["vocal"] = None if v is None else float(v)
        except Exception:  # noqa: BLE001
            out["vocal"] = None
        tick("singer")
        seen = dict(out["seen"])
        seen["vocal"] = out["vocal"]
        out["voted"] = vote_drop(t, seen, b)  # the three finders' vote (Andy 18:49)
        try:
            out["sec"] = find_section(s, b, d, out["voted"])
            out["sec_clues"] = SECTION_SEEN.pop(str(s), {})
        except Exception as e:  # noqa: BLE001
            out["sec"], out["sec_err"] = None, str(e)
        tick("section")
        try:  # ADR 0076: every fill the drums play, as guesses (one per type); a clear fill votes for the Drop
            import fills as FL
            out["fills"] = FL.find(s, b, d, out["voted"])
        except Exception as e:  # noqa: BLE001
            out["fills"], out["fills_err"] = [], str(e)
        tick("fills")
    if not keys_too:  # re-sorting into piles: the key check isn't used (speed review, Andy 19:3x)
        return out
    try:
        import keys
        out["ks"] = keys.analyze(s)
    except Exception:  # noqa: BLE001  no Keysh, or it failed: the parent runs the key check itself
        pass
    tick("key")
    try:
        out["pre"] = _pre_checks(s, b, d, out.get("voted"), need_drop and out.get("voted") is not None)
    except Exception as e:  # noqa: BLE001
        out["pre_err"] = str(e)
    tick("checks")
    return out


def store_beats(song: Path, b, d, note: str):
    with LOCK:
        _nb().set_grid(song, b, d, note, by=who(), why="grid")


def refit_from_marks(song: Path, mark: dict, fit_intro: bool = False):
    """Andy 2026-12-12 03:44: when his Pickup and Drop don't fit the grid, re-track it from them.
    Andy 2026-12-15 02:32: an Intro off the 1 is never fixed by itself; only his one-click Fix (fit_intro) re-tracks the
    grid with the smallest tempo change that puts both the Intro and The One on a 1 (whole bars apart)."""
    import feel
    has_intro = False  # Andy 07:36 Dec 16: the Intro is just a part; it never re-tracks or pins the grid
    if has_intro and not fit_intro:
        return None
    t0 = mark.get("intro_time") if has_intro else (mark.get("pickup_time") if PICKUP else None)
    if mark.get("drop") is None or t0 is None:
        return None
    b, d, _ = beats_for(song)
    out = feel.fit_marks(song, b, float(t0), float(mark["drop"]), is_bar=has_intro, whole_beats=False,
                         drm_path=stem_path(song, "drm"))
    if not out:
        return None
    nb, nd, note = out
    store_beats(song, nb, nd, note)
    _log(f"{song.name}: {note}")
    return note


def refit_from_anchor(song: Path, drop_t: float, anchor):
    """Andy 2026-12-12 05:09: the fix flow is the Drop plus one warp marker dragged onto a later 1 (any bar after the
    Drop; further apart = steadier tempo). The grid is rebuilt from those two: straight between, following the band
    outside them. Works with or without an Intro."""
    import feel
    kb, ta = float(anchor[0]), float(anchor[1])
    kb = round(kb / 4) * 4  # Andy 05:12: it sits on a section change, a whole number of bars from the Drop
    if kb == 0 or ta == drop_t:
        return None
    b, d, _ = beats_for(song)
    t0, t1 = (drop_t, ta) if ta > drop_t else (ta, drop_t)
    out = feel.fit_marks(song, b, t0, t1, drm_path=stem_path(song, "drm"), k_beats=abs(kb), down_at=drop_t)
    if not out:
        return None
    nb, nd, note = out
    store_beats(song, nb, nd, note)
    _log(f"{song.name}: {note}")
    return note


def forget_beats(song: Path):
    """Drop a song's grid so the next Grid step tracks it again (the old one stays in its history)."""
    with LOCK:
        _nb().forget_grid(song, by=who())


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
    if DROP_PHASE_FIX:
        ph = _entry_phase(song, beats, ph)
    bars = beats[ph::4]
    parts = []
    for tag, band in (("drm", None), ("drm", (20, 150)), ("ton", (20, 150)), ("ton", (150, 8000)), ("vox", None)):
        f = stem_path(song, tag)
        parts.append(np.clip(_hear().levels(f, bars, band), 0, 1) if f else np.zeros(len(bars) - 1))
    return bars, np.vstack(parts)


DROP_PHASE_FIX = False   # Andy 2026-12-12 05:58 (Love and Happiness, Crosscut Saw...): bars counted from the wrong beat
DROP_STEADY = True      # a steady groove with every part in, however sparse (Dr. Feelgood), is the Drop
DROP_BUILD = True       # a build-up: the Drop is where the full kit lands, not where the build starts (Can't Get Enough)


DROP_REFINE = True      # Andy 2026-12-12 05:58: the Drop is the beat where the kit and bass come in and stay (any beat)


def _refine_drop(song, beats, t, reach=4):
    """The bar finder can count bars from the wrong beat (Crosscut Saw, Love and Happiness: 2 beats off). Within
    `reach` beats either side of its bar, the Drop is the EARLIEST beat from which the kick and the bass both play
    on 3 of the next 4 beats at >= half their groove level, with a kick hit on that beat itself. A pickup before it
    (bass on the up, a drum lead-in) doesn't count, since the kick and bass aren't both in and staying yet."""
    import numpy as np
    aps = _aps()
    drm, ton = stem_path(song, "drm"), stem_path(song, "ton")
    if not drm or not ton:
        return t
    b = np.asarray(beats, float)
    i0 = int(np.argmin(abs(b - t)))
    lo, hi = max(0, i0 - reach), min(len(b) - 6, i0 + reach)
    if hi <= lo:
        return t
    kick = np.clip(_hear().levels(drm, b, (20, 150)), 0, 2)  # per beat
    bass = np.clip(_hear().levels(ton, b, (20, 150)), 0, 2)
    for k in range(lo, hi + 1):
        if kick[k] >= 0.5 and (kick[k:k + 4] >= 0.5).sum() >= 3 and (bass[k:k + 4] >= 0.5).sum() >= 3 \
                and (k == 0 or kick[k] >= 1.3 * kick[k - 1] or bass[k] >= 1.3 * bass[k - 1]):
            return float(b[k])
    return t


def _entry_phase(song, beats, ph0):
    """Which beat is the 1: parts come in and sections change on the 1, so the right phase is where the stems' level
    steps up the most (summed rises of drums, kick, bass and other from one beat to the next). Ties keep ph0."""
    import numpy as np
    aps = _aps()
    rise = np.zeros(4)
    for tag, band in (("drm", None), ("drm", (20, 150)), ("ton", (20, 150)), ("ton", (150, 8000))):
        f = stem_path(song, tag)
        if not f:
            continue
        lv = np.clip(_hear().levels(f, beats, band), 0, 2)  # per beat
        d = np.maximum(np.diff(lv), 0)  # rise into beat k+1
        for k, v in enumerate(d):
            rise[(k + 1) % 4] += v
    best = int(np.argmax(rise))
    return best if rise[best] > 1.15 * rise[ph0] else ph0


def _pick_drop(bars, P, prm):
    """Andy 2026-12-11 (Superstition 11.2 s): the Drop is the first bar where the kick, the bass and the other
    instruments are all in (3 of 4 bars). Vocals don't count; a drum intro without kick (handclaps) doesn't either."""
    import numpy as np
    dens = P[:4].sum(axis=0)
    ok = (dens >= prm["dens"] * np.median(dens)) & (P[0] >= prm["drm"]) & (P[1] >= prm["kick"]) & (P[2] >= prm["bass"]) & (P[3] >= prm["other"])
    i = next((i for i in range(len(ok) - 3) if ok[i] and ok[i:i + 4].sum() >= 3), 0)
    if DROP_STEADY:  # every part in from early on and steady for 8 bars, however sparse: that groove is the Drop
        pres = (P[0] >= 0.2) & (P[1] >= 0.25) & (P[2] >= 0.25) & (P[3] >= 0.25)
        for k in range(0, i):
            w = slice(k, k + 8)
            if k + 8 <= len(dens) and pres[w].sum() >= 7 and float(np.std(dens[w])) < 0.25 * float(np.mean(dens[w])) \
                    and float(np.mean(dens[w])) >= 0.35 * float(np.median(dens)):
                i = k
                break
    if DROP_BUILD:  # a build-up: move on to where the full kit lands (the biggest drum step within 6 bars)
        best, bj = 0.0, None
        for j in range(i + 1, min(i + 7, len(dens))):
            step = float(P[0, j] - P[0, j - 1]) + float(P[1, j] - P[1, j - 1])
            if P[0, j] >= 0.9 and P[1, j] >= 0.9 and step >= 0.5 and step > best \
                    and float(np.mean(dens[j:j + 4])) >= float(np.max(dens[i:j])):
                best, bj = step, j
        if bj is not None and float(np.mean(dens[i:bj])) < 0.85 * float(np.mean(dens[bj:bj + 4])):
            i = bj
    flat = float(np.std(dens[: max(8, len(dens) // 3)])) < 0.15 * max(1e-6, float(np.median(dens)))
    return i, bool(flat and i <= 1)


DROP_CHORD_PHASE = False  # Andy 2026-12-12 06:45/06:53 idea; off: alone it moved 2 right Drops, as a tie-breaker it fixed none and broke Sho' You Right
DROP_GROOVE = True      # Andy 2026-12-12 06:26: the Drop = the first downbeat where kick, bass and other all come in
                        # and establish the groove that lasts more than 8 bars (a build-up or a fill bar doesn't count)


def _beat_levels(song, beats):
    """Per-beat levels (beat i -> i+1), each relative to its stem's groove level: kick, snare, drums, bass, other."""
    import numpy as np
    aps = _aps()
    out = {}
    for key, tag, band in (("kick", "drm", (20, 150)), ("snare", "drm", (1500, 6000)), ("drm", "drm", None),
                           ("bass", "ton", (20, 150)), ("other", "ton", (150, 8000))):
        f = stem_path(song, tag)
        out[key] = np.clip(_hear().levels(f, beats, band), 0, 2) if f else np.zeros(len(beats) - 1)
    return out


GROOVE = {"kick_on": 0.4, "drums_on": 0.3, "p_kick": 0.5, "p_bass": 0.4, "p_other": 0.2, "p_drums": 0.2, "bars_in": 7,
          "kit_up": 1.3, "snare_up": 1.5, "dab": 0.45, "bass_late": 2.5, "backbeat": 0.45, "fill": 1.35}
GROOVE_DEFAULT = dict(GROOVE)  # the numbers a tuning round may change (Andy 2026-12-12 18:51)


def groove_params(song=None) -> dict:
    """The groove finder's numbers: the defaults, with the tuning Andy chose (Use it) on top."""
    g = dict(GROOVE_DEFAULT)
    g.update({k: float(v) for k, v in (settings().get("grooveTuning") or {}).items() if k in g})
    return g


# ---------- song types (ADR 0074): how a song opens ----------
OPENINGS = {"full": "Band from the start", "drums": "Drum intro", "band": "Band intro", "quiet": "Quiet intro",
            "nodrums": "No drums"}
OLD_OPENINGS = {"cold": "Cold start", "pickup": "Pickup start", "groove": "Grooving intro"}  # types before 2026-12-13
# ADR 0084: more starts (labels for now, same rule: a finder only after an offline test on Andy's marks)
OPENINGS_MORE = {"leadin": "Pickup / lead-in", "countin": "Count-in", "acappella": "A cappella intro", "fadein": "Fade-in / live crowd",
                 "djintro": "DJ intro", "build": "Build and drop", "spoken": "Spoken / skit intro", "freetime": "Free-time intro"}
OPENINGS.update(OPENINGS_MORE)
OPENINGS_ALL = {**OLD_OPENINGS, **OPENINGS}
OLD_TYPE_OF = {}  # old lessons don't carry over: quiet->band sent Dr. Feelgood's Drop 16 s late (RC check 04:10)


def song_opening(song: Path, beats, drop_t=None, L=None) -> str:
    """How the song opens, WITHOUT using the Drop (Andy 2026-12-13 04:00: types the app's own wrong Drops can't spoil;
    26 of his 29 marked songs right, against 23 the old Drop-based way). Andy's own pick (marks 'type') wins.
    - no drums: the drum stem is silent;
    - band from the start: drums AND band (bass or other) hold 3 of 4 beats within a bar of the first sound;
    - otherwise what plays from the first sound to that full-band entry: drums -> drum intro, band -> band intro,
      neither -> quiet intro."""
    import numpy as np
    try:
        own = mark_of(Path(song)).get("type")
        if own in OPENINGS:
            return own
    except Exception:  # noqa: BLE001
        pass
    f = stem_path(song, "drm")
    if not f or "Silent stems" in str(f.parent):
        return "nodrums"
    b = np.asarray(beats, float)
    L = L if L is not None else _beat_levels(song, b)
    dr = np.asarray(L["drm"]) >= 0.5
    bd = (np.asarray(L["bass"]) >= 0.4) | (np.asarray(L["other"]) >= 0.4)
    lv = np.maximum.reduce([np.asarray(L["drm"]), np.asarray(L["bass"]), np.asarray(L["other"])])
    on = np.flatnonzero(lv >= 0.3)
    if not len(on):
        return "quiet"
    i0, n = int(on[0]), len(dr)
    entry = next((i for i in range(i0, n - 3) if dr[i:i + 4].sum() >= 3 and bd[i:i + 4].sum() >= 3), None)
    if entry is not None and entry - i0 <= 4:
        return "full"
    sl = slice(i0, entry if entry is not None else min(n, i0 + 16))
    if float(np.mean(dr[sl])) >= 0.5:
        return "drums"
    return "band" if float(np.mean(bd[sl])) >= 0.5 else "quiet"


def learned_for(song: Path) -> dict:
    """What Andy's answers taught for each song type: {opening: {drop, section, feel}}. Since ADR 0089 one store for
    the whole library (learner.py), the same for every folder."""
    import learner
    lr = learner.kinds()
    for k, olds in OLD_TYPE_OF.items():  # lessons learned under the old type names still count
        if k not in lr:
            got = next((lr[o] for o in olds if o in lr), None)
            if got:
                lr[k] = got
    return lr


def groove_for(song: Path, beats, t, L=None) -> dict | None:
    """The groove finder's numbers Andy's Drop answers taught for this song's type, or None (use the usual ones)."""
    lr = learned_for(song)
    if not lr or t is None:
        return None
    try:
        op = song_opening(song, beats, t, L)
    except Exception:  # noqa: BLE001
        return None
    g = (lr.get(op) or {}).get("drop")
    return {**groove_params(), **g} if g else None


def bar_len(song) -> int:
    """Beats in a bar for the finders (ADR 0075 step 3): 3 when Andy said the song is in 3 (a waltz), else 4. A slow
    12/8 he answered is re-gridded at the felt beat, so it counts in 4."""
    try:
        mark_of(Path(song))
    except Exception:  # noqa: BLE001
        pass
    return 4  # Andy 02:13 Dec 15: always bars of 4 (a waltz is gridded one waltz bar per beat, like a slow 12/8)


def _groove_drop(beats, downs, L, phase=None, every=False, g=None, n=4):
    """The first downbeat (the beat finder's bar phase, or 2 beats off it: it often counts half a bar wrong) where:
    - a kick lands on the 1 and the drums play;
    - kick, bass and other instruments are all heard in each of the next 8 bars (7 of 8 allowed to dip);
    - the groove is already established: the kit (kick, snare, drums) doesn't step up 30%+, nor the snare 50%+,
      later in those 8 bars (a build-up isn't the Drop); a sparse groove counts (Dr. Feelgood);
    - its first bar isn't a fill (one beat 35%+ louder than the bar's middle, at least 1.2): the 1 after it is.
    Returns the beat index, or None."""
    import numpy as np
    g = g or groove_params()
    b = np.asarray(beats, float)
    N = n
    n = len(b) - 1
    di = sorted({int(np.argmin(abs(b - x))) for x in downs})
    bpb = int(round(float(np.median(np.diff(di))))) if len(di) > 2 else 4
    cands = set(di)
    if bpb == 4 and N == 4:
        cands |= {i + 2 for i in di} | {i - 2 for i in di if i >= 2}
        if phase is not None:  # the chords say which beat is the 1
            cands = {c for c in range(0, len(b)) if c % N == phase}
    K, S, D, B, O = L["kick"], L["snare"], L["drm"], L["bass"], L["other"]
    kit = (K + S + D) / 3
    nb = (n // N) * N
    smax = [float(S[i:i + N].max()) for i in range(0, nb, N)]
    song_bb = float(np.median(smax)) if smax else 0.0  # the song's usual backbeat (snare per bar)
    bmean = [float(B[i:i + N].mean()) for i in range(0, nb, N)]
    song_bass = float(np.median(bmean)) if bmean else 0.0  # the song's usual bass level

    def bass_on(i):
        return max(B[i], B[i + 1]) >= 0.25
    found = []
    for k in sorted(c for c in cands if 0 <= c and c + 8 * N <= n):
        if K[k] < g["kick_on"] or D[k] < g["drums_on"]:
            continue
        # the bass lands with it; if it doesn't and the hit half a bar later is the real start (kick, drums and bass),
        # this one is a drum lead-in (Sho' You Right). A sparse groove whose bass comes late in the bar counts (Dr. Feelgood)
        if B[k] < 0.15 and B[k + 1] >= 0.8 and K[k + 1] >= 0.4:
            continue  # the bass lands on the next beat: this kick is a pickup hit (Woke Up)
        if bpb == 4 and N == 4 and not bass_on(k) and k + 34 <= n and K[k + 2] >= 0.4 and D[k + 2] >= 0.3 and bass_on(k + 2):
            continue
        ch = [slice(k + N * j, k + N * j + N) for j in range(8)]
        # the bass really playing (its 4-beat mean), not a hit every other bar under a percussion intro (Car Wash)
        pres = [K[c].max() >= g["p_kick"] and B[c].max() >= g["p_bass"] and O[c].max() >= g["p_other"] and D[c].mean() >= g["p_drums"] for c in ch]
        if not pres[0] or sum(pres) < g["bars_in"]:
            continue
        first, later = float(kit[ch[0]].mean()), float(np.median([kit[c].mean() for c in ch[1:]]))
        if later >= g["kit_up"] * max(first, 1e-6):
            continue
        if float(np.median([S[c].mean() for c in ch[1:]])) >= g["snare_up"] * max(float(S[ch[0]].mean()), 1e-6):
            continue  # the backbeat isn't there yet: still building up
        # the bass is only dabbing (a hit every bar or two) next to how it plays in the rest of the song (Car Wash)
        if song_bass >= 0.5 and float(np.mean([B[c].mean() for c in ch])) < g["dab"] * song_bass:
            continue
        b0 = float(B[ch[0]].mean())  # the bass is only dabbing: it really comes in later
        if b0 < 0.5 and float(np.median([B[c].mean() for c in ch[1:]])) >= g["bass_late"] * max(b0, 1e-6):
            continue
        # the song has a backbeat but it isn't in these first bars yet: kick-and-bass intro (It's Ecstasy)
        if song_bb >= 0.6 and max(float(S[ch[0]].max()), float(S[ch[1]].max())) < g["backbeat"] * song_bb:
            continue
        d0 = D[ch[0]]  # a fill: a hit much louder than the groove's own accents in the bars after (Woke Up's accents aren't)
        if d0.max() >= 1.2 and d0.max() >= g["fill"] * float(np.median(d0)) \
                and d0.max() >= 1.2 * float(np.median([D[c].max() for c in ch[1:]])):
            continue
        if not every:
            return k
        found.append(k)
    return found if every else None


def suggest_drop(song: Path, beats, downs):
    """Density finder on the stems, with thresholds learned from Andy's marks. Returns (time, how, flat)."""
    if not stem_path(song, "drm") or len(beats) < 24:
        return float(downs[0] if len(downs) else beats[0]), "first downbeat (no stems yet)", False
    bars, P = _drop_parts(song, beats, downs)
    i, flat = _pick_drop(bars, P, drop_params(song))
    t = float(bars[i])
    dens = _refine_drop(song, beats, t) if DROP_REFINE else t
    DROP_SEEN[str(song)] = {"density": float(dens)}
    if DROP_GROOVE:
        import numpy as np
        dph = {int(np.argmin(abs(np.asarray(beats) - x))) % 4 for x in list(downs)[:3]}
        # Andy 2026-12-12 06:53: chords are one more voice; they only get a say when the bar finder disagrees with itself
        L = _beat_levels(song, beats)
        cp = _chord_phase(song, beats) if len(dph) > 1 else None
        bl = bar_len(song)
        if bl != 4:
            cp = None  # the chord phase counts in 4
        k = _groove_drop(beats, downs, L, cp, n=bl)
        g = groove_for(song, beats, beats[k] if k is not None else dens, L)  # ADR 0074: this song type's own numbers
        if g:
            k = _groove_drop(beats, downs, L, cp, g=g, n=bl)
        if k is not None:
            DROP_SEEN[str(song)]["groove"] = float(beats[k])
            return float(beats[k]), "groove finder", flat
    return dens, "density finder", flat


DROP_SEEN = {}  # song -> what the other Drop finders said (for the Easy / Check / Hard piles)


def _same(a, b, tol):
    return a is not None and b is not None and abs(float(a) - float(b)) <= tol


def _later_one(x, t, beats, tol, n=4) -> bool:
    """x lands on a 1 a whole number of bars (1 or more) after t, counting beats on the song's grid
    (Andy 2026-12-12 19:05: the singer coming in bars after the band's Drop agrees with it; that's the Section)."""
    import numpy as np
    if x is None or t is None or x < t + tol:
        return False
    b = np.asarray(beats, float)
    ix, it = int(np.argmin(abs(b - x))), int(np.argmin(abs(b - t)))
    return abs(float(b[ix]) - x) <= tol and (ix - it) >= n and (ix - it) % n == 0


def vote_drop(t: float, seen: dict, beats) -> float:
    """Andy 2026-12-12 18:49-18:51: three finders vote on the Drop (groove, band entry = density, singer entry).
    Where two or more land on the same beat (within half a beat) that spot is the Drop (the groove finder's own
    time when it is one of them); with no two agreeing the first pick stands."""
    import numpy as np
    b = np.asarray(beats, float)
    tol = 0.5 * float(np.median(np.diff(b))) if len(b) > 2 else 0.25
    votes = [seen.get(k) for k in ("groove", "density", "vocal")]
    votes = [float(v) for v in votes if v is not None]
    best = None
    for v in votes:
        n = sum(1 for w in votes if _same(v, w, tol))
        if n >= 2 and (best is None or n > best[0]):
            best = (n, v)
    return best[1] if best else t


OLD_DROP_FLAGS = ("finders disagree on the drop", "no clear drop")  # replaced by the vote


def count_health(beats, downs, note: str = "", n: int = 4) -> dict:
    """ADR 0075 item 7: is the song's count healthy? Beat This counts it in 4, puts the 1 on the same beat for 85%+
    of bars, 95%+ of beat gaps are within 12% of the median, and the tempo note is "tempo ok". Cheap (beat cache)."""
    import numpy as np
    b = np.asarray(beats, float)
    d = np.asarray(downs if downs is not None else [], float)
    out = {"bpb": 4, "one_share": 0.0, "steady": 0.0, "tempo_ok": str(note or "").startswith("tempo ok"),
           "healthy": False, "why": ""}
    if len(b) < 16 or len(d) < 4:
        out["why"] = "Count: too few beats"
        return out
    gaps = np.diff(b)
    med = float(np.median(gaps))
    out["steady"] = round(float(np.mean(np.abs(gaps - med) <= 0.12 * med)), 3)
    di = np.unique([int(np.argmin(np.abs(b - x))) for x in d])
    bpb = int(round(float(np.median(np.diff(di))))) if len(di) > 2 else 4
    out["bpb"] = bpb
    if bpb > 0:
        ph = np.bincount(di % bpb, minlength=bpb)
        out["one_share"] = round(float(ph.max() / max(1, ph.sum())), 3)
    if bpb != n:
        out["why"] = f"Count: Beat This hears {bpb} beats a bar"
    elif out["one_share"] < 0.85 and n == 4:
        out["why"] = "Count: the 1 wanders"
    elif out["steady"] < 0.95:
        out["why"] = "Count: the beat is unsteady"
    elif not out["tempo_ok"]:
        out["why"] = "Count: the grid needed fixing"
    else:
        out["healthy"] = True
    return out


def _ac(x, lag: int) -> float:
    import numpy as np
    x = np.asarray(x, float)
    if not 0 < lag < len(x) // 2:
        return 0.0
    x = x - x.mean()
    den = float((x * x).sum()) + 1e-9
    return float((x[:-lag] * x[lag:]).sum()) / den


def bar_count(song: Path, beats, downs=None, t0: float | None = None) -> dict:
    """ADR 0075 item 2: does the drum part repeat in threes (every 3 and 6 beats: a slow 12/8 tracked at the triplet)
    or in fours (every 2 and 4)? From the saved hearing (cheap). Swing (hits on the thirds of a beat) is a label only:
    a shuffle stays in 4. Prototype: tools/marker_lab/count.py (threes on 6 marked 12/8 songs, fours on all 14 in 4)."""
    import numpy as np
    b = np.asarray(beats, float)
    out = {"count": None, "three": 0.0, "four": 0.0, "swing": 0.0, "bpm": 0.0}
    drm = stem_path(song, "drm")
    if drm is None or "Silent stems" in str(drm.parent) or len(b) < 24:
        return out
    T = float(np.median(np.diff(b)))
    out["bpm"] = round(60 / T, 1)
    L = _beat_levels(song, b)
    three = float(np.mean([_ac(L[k], 3) + _ac(L[k], 6) for k in ("snare", "kick", "drm")]))
    four = float(np.mean([_ac(L[k], 2) + _ac(L[k], 4) for k in ("snare", "kick", "drm")]))
    try:
        e = _hear().env(drm)
        if t0 is not None and t0 > 0 and len(e) > int(t0 / 0.01) + 400:  # Andy 17:57 Dec 16: swing heard from the Groove on
            e = e[int(t0 / 0.01):]
        e = e / (e.max() + 1e-9)
        lag = lambda m: int(round(m * T / 0.01))  # noqa: E731
        swing = max(_ac(e, lag(1 / 3)), _ac(e, lag(2 / 3))) - _ac(e, lag(1 / 2))
    except Exception:  # noqa: BLE001
        swing = 0.0
    out.update(three=round(three, 3), four=round(four, 3), swing=round(swing, 3))
    out["count"] = "threes" if three > four + 0.1 else ("fours" if four > three + 0.1 else "unclear")
    return out


RESTART = {"before": 4, "after": 4, "agree": 0.08, "steady": 0.15}  # bars the old/new 1 must hold; how much kick+bass must favour it


def find_restart(song: Path, beats, downs, n: int = 4):
    """ADR 0078 items 4-5: where the 1 moves partway through (a beat added or dropped). Judged in TIME, not by beat
    count (gate 2026-12-13: counting Beat This's beats flagged 135 Motown songs where the tracker had only gained or
    missed a beat while the 1s stayed evenly spaced). A restart = 4+ bars whose 1s are n beats apart, then ONE bar
    n-1 or n+1 beats long, then 4+ bars n beats apart again; AND the kick + bass land harder on the new 1s after it
    than on where the old count's 1s would have fallen. Returns the time of the first new 1, or None. Never applied
    silently: it becomes the "1 moved?" question."""
    import numpy as np
    b = np.asarray(beats, float)
    if downs is None or len(b) < 8 * n:
        return None
    d = np.asarray(downs, float)
    if len(d) < 10:
        return None
    T = float(np.median(np.diff(b)))
    g = np.diff(d) / T  # each bar's length in beats, from time
    near = lambda x, k: abs(x - k) <= 0.25  # noqa: E731
    try:
        L = _beat_levels(song, b)
        lv = np.asarray(L["kick"], float) + np.asarray(L["bass"], float)
    except Exception:  # noqa: BLE001
        return None

    def at(t):  # kick+bass on the beat nearest time t
        i = int(np.argmin(abs(b - t)))
        return float(lv[i]) if i < len(lv) and abs(b[i] - t) <= 0.3 * T else 0.0
    A, B = RESTART["before"], RESTART["after"]
    for k in range(A, len(g) - B):
        odd = g[k]
        if not (near(odd, n - 1) or near(odd, n + 1)):
            continue
        if not all(near(x, n) for x in g[k - A:k]) or not all(near(x, n) for x in g[k + 1:k + 1 + B]):
            continue
        around = b[(b >= d[k - 1] - 0.1 * T) & (b <= d[k + 2] + 0.1 * T)]  # gate 2026-12-13: rubato ballads and split beats
        if len(around) < 3 or np.any(np.abs(np.diff(around) / T - 1) > RESTART["steady"]):  # tripped it; the beats around a real
            continue  # restart stay steady (all within 15% of the song's beat)
        t_new = float(d[k + 1])
        new1 = [at(t) for t in d[k + 1:k + 1 + B]]
        old1 = [at(d[k] + n * T * (j + 1)) for j in range(B)]  # where the old count's 1s would fall
        if float(np.mean(new1)) - float(np.mean(old1)) >= RESTART["agree"]:
            return t_new
    return None


def felt_grid(song: Path, beats, downs, drop_t: float):
    """A song Andy says is a slow 12/8: the felt beat is every 3rd tracked beat (Andy 2026-12-12 02:37: one steady
    grid at the felt beat, triplets on Live's 1/4T). Which of the 3 is the beat: Beat This's 1s when it counted in 3,
    else where the kick and bass land most. Bars of 4 felt beats, counted from the Drop. Returns (beats, downs, drop)."""
    import numpy as np
    b = np.asarray(beats, float)
    d = np.asarray(downs, float)
    di = np.unique([int(np.argmin(np.abs(b - x))) for x in d]) if len(d) else np.array([], int)
    bpb = int(round(float(np.median(np.diff(di))))) if len(di) > 2 else 4
    if bpb == 3:
        ph = int(np.bincount(di % 3, minlength=3).argmax())
    else:
        L = _beat_levels(song, b)
        w = np.asarray(L["kick"], float) + np.asarray(L["bass"], float)
        ph = int(np.argmax([w[p::3].mean() if len(w[p::3]) else 0 for p in range(3)]))
    f = b[ph::3]
    j = int(np.argmin(np.abs(f - drop_t)))
    return f, f[j % 4::4], float(f[j])


def _save_fill_guesses(song: Path, found):
    """ADR 0076 item 10: the batch's fill guesses go on the song (Andy's own regions stay as he set them)."""
    if found is None:
        return
    m = mark_of(song)
    if m.get("confirmed") or m.get("locked"):
        return
    mine = [f for f in (m.get("fills") or []) if f.get("by") == "andy"]
    import fills as FL
    save_mark(song, fills=FL.merge([dict(f, by="app") for f in found], mine))


def drop_pile(song: Path, beats, t: float, how: str, flags: list, section) -> dict:
    """Andy 2026-12-12 08:23-08:28: after the batch each song goes in Easy / Check / Hard by its shakiest call
    (Drop, Section, tempo, key, stems); the reason names it. Andy 18:49-18:52: the Drop's three finders (groove,
    band entry, singer entry) vote: all agree = fine, 2 of 3 = Check (the pair's spot is the Drop, the odd one is
    choice B), all different = Hard. The Section's three clues (singer, band change, chord change) vote the same
    way: disagreement = Check with Section choices."""
    import numpy as np
    b = np.asarray(beats, float)
    beat = float(np.median(np.diff(b))) if len(b) > 2 else 0.5
    tol = 0.5 * beat
    seen = DROP_SEEN.pop(str(song), {})
    clues = SECTION_SEEN.pop(str(song), {})
    level, why = 0, []
    bl = bar_len(song)

    def worse(lv, text):
        nonlocal level
        level = max(level, lv)
        why.append(text)
    voters = {k: seen.get(k) for k in ("groove", "density", "vocal")}
    if seen.get("new") is not None and voters["groove"] is None:
        voters["groove"] = seen["new"]  # an older song: today's groove pick
    got = {k: float(v) for k, v in voters.items() if v is not None}
    # the band-entry finder works bar by bar and then nudges to a beat, so a beat away still counts as agreeing
    agree = sum(1 for k, v in got.items() if _same(v, t, tol) or (k == "density" and _same(v, t, 1.1 * beat))
                or (k == "vocal" and _later_one(v, t, b, tol, bl)))
    if seen.get("fills") and 0 < agree < len(got):  # ADR 0076 item 6: a clear fill landing on this 1 is one more vote
        try:
            import fills as FL
            if FL.lands_on(seen["fills"], t, tol):
                agree += 1
        except Exception:  # noqa: BLE001
            pass
    choices = [round(float(t), 3)]
    for k, v in got.items():
        if k == "vocal" and _later_one(v, t, b, tol, bl):
            continue  # the singer's entry agrees: it's the Section, not a Drop choice
        try:  # the same one-part pickup rule on every choice (Andy 06:22)
            lp = lone_pickup(song, b, v)
            v = lp[0] if lp else v
        except Exception:  # noqa: BLE001
            pass
        if all(abs(v - c) > tol for c in choices):
            choices.append(round(v, 3))
    try:
        cb = _cached_beats(song)
        health = count_health(b, cb[1] if cb else None, cb[2] if cb else "", bar_len(song))
    except Exception:  # noqa: BLE001
        health = {"healthy": False, "why": "Count: not read"}
    groove_t = voters.get("groove")
    try:
        cnt = bar_count(song, b)
    except Exception:  # noqa: BLE001
        cnt = {"count": None}
    try:
        said = mark_of(song).get("meter")  # Andy already answered "in 4 or 12/8?"
    except Exception:  # noqa: BLE001
        said = None
    if said:
        cnt = dict(cnt, count="fours", said=said)
    if cnt.get("count") == "threes":
        health = dict(health, healthy=False)
        worse(1, "Count: straight, shuffle or triplet (12/8 / waltz)?")  # ADR 0078 item 2: one question, three answers, any speed
    restart = None
    try:  # ADR 0078 item 5: "1 moved?" is asked, never silent; a song with a restart can't be Easy until answered
        m0 = mark_of(song)
        if "restarts" not in m0 and cnt.get("count") != "threes":
            restart = find_restart(song, b, cb[1] if cb else None, bl)
            if restart is not None:
                worse(1, f"1 moved? (at {restart:.1f} s)")
    except Exception:  # noqa: BLE001
        restart = None
    if how.startswith("first downbeat"):
        worse(2, "Groove is a guess (no stems)")
    elif health["healthy"] and groove_t is not None and _same(float(groove_t), t, tol):
        pass  # ADR 0075 item 7 (Andy 20:55): a healthy count with the groove finder on this Drop is Easy
    elif len(got) >= 2 and agree == len(got):
        if not health["healthy"]:
            worse(1, health["why"])  # agreement alone can't make an unhealthy count Easy
    elif agree >= 2:
        worse(1, f"Groove: {agree} of {len(got)} finders agree")
    elif len(got) >= 2:
        worse(2, "Groove: the finders all disagree")
    else:
        worse(1, "Groove: only one finder heard it")
    sec_choices = []
    if section is None:
        worse(1, "Section not found")
    else:
        sg = [float(v) for v in clues.values() if v is not None]
        sec_choices = [round(float(section), 3)]
        for v in sg:
            if all(abs(v - c) > tol for c in sec_choices):
                sec_choices.append(round(v, 3))
        # a clue landing whole bars after the Section agrees with it (the next change in the song)
        if len(sg) >= 2 and sum(1 for v in sg if _same(v, section, tol) or _later_one(v, section, b, tol, bl)) < 2:
            worse(1, "Section: clues disagree")
    for f in flags or []:
        fl = f.lower()
        if any(o in fl for o in OLD_DROP_FLAGS):
            continue
        if "drop" in fl or fl.startswith("tempo"):
            worse(2, f)
        else:
            worse(1, f)
    try:
        opening = song_opening(song, b, t)
    except Exception:  # noqa: BLE001
        opening = None
    try:  # Andy 05:43: a short interlude or a track with no steady beat is set aside with no questions
        span = float(b[-1] - b[0]) if len(b) > 1 else 0.0
        no_drums = stem_path(song, "drm") is None or "Silent stems" in str(stem_path(song, "drm").parent)
        if span < NOBEAT["min_s"] or (no_drums and float(health.get("steady") or 0) < NOBEAT["steady"]):
            return {"pile": "nobeat", "pile_why": [f"No beat: {'only ' + format(span, '.0f') + ' s long' if span < NOBEAT['min_s'] else 'no drums and no steady beat'} (interlude?)"],
                    "choices": choices[:3], "sec_choices": [], "opening": None, "count_health": health, "bar_count": cnt, "restart": None}
    except Exception:  # noqa: BLE001
        pass
    return {"pile": ["easy", "check", "hard"][level], "pile_why": why, "choices": choices[:3],
            "sec_choices": sec_choices[:3], "opening": opening, "count_health": health,
            "bar_count": cnt, "restart": restart}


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
    mk0 = mark_of(song)
    out = {"rel": rel, "name": song.name, "key": (mk0.get("key") if mk0.get("key_by_andy") else None) or key_of(base_name(song)) or mk0.get("key"), "stems": [], "flags": [], "mark": mark_of(song),
           "lesson": str(song) in (settings().get("teach") or [])}
    import fills as FL
    out["fill_names"] = dict(FL.FILL_NAMES)  # ADR 0076: the page names regions the same way as the files
    full = read_asd(song)
    out["warp"] = full
    nb = re.match(r"^[A-G][#b]?m? - (\d+(?:\.\d+)?) - ", song.stem) or re.match(r"^(\d+(?:\.\d+)?)_", song.stem)
    out["name_bpm"] = float(nb[1]) if nb and 40 <= float(nb[1]) <= 250 else None  # an unscanned song's stand-in grid (was always 120)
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
        out["stems"].append({"tag": typ, "rel": path_to_rel(f), "silent": "Silent stems" in str(f.parent) or app_home() / "Silent stems" in f.parents,
                             "start_beat": (a or {}).get("start"), "markers": (a or {}).get("markers"), "first_sound": e.get("first_sound"),
                             "match": e.get("markers_match")})
    mk = out["mark"]
    out["sections"] = {tag: {"rel": path_to_rel(f), "span": mk.get(k)} for k, tag in SEC_TAGS.items() if (f := stem_path(song, tag))}
    for x in tray():
        if x["rel"] == rel:
            out["flags"] = x.get("flags", [])
    return out


def set_lock(rel: str, on: bool, train: bool | None = None) -> dict:
    """The padlock (Andy 23:51) IS Confirm since 2026-12-14 08:59 (ADR 0089): closed = confirmed and locked (no app
    fixes, no edits); opening it to edit un-confirms the song until he presses Confirm again.
    Andy 22:04 Dec 16: the padlock only SETS the song; it does not train the app. Training is the library's
    lightbulb (set_train); Set song in Learn turns it on. train=None keeps the song's training switch as it is,
    else off for a song never set before."""
    song = rel_to_path(rel)
    if on:
        m0 = mark_of(song)
        tr = bool(train) if train is not None else m0.get("train", False if not m0.get("confirmed") else True)
        save_mark(song, locked=True, confirmed=True, train=tr)
        tray_flags_clear(rel)
        try:
            record_answer(rel, source="padlock")
        except Exception as e:  # noqa: BLE001
            _log(f"{song.name}: answer not kept ({e})")
    else:
        save_mark(song, locked=False, confirmed=False)
        tray_update(rel, reviewed=False)
    return {"rel": rel, "locked": bool(on), "confirmed": bool(on)}


WHAT_WORDS = {"drop": "Groove", "section": "Next part", "parts": "Parts", "fills": "Fills", "secA": "Loops", "secB": "Loops",
              "loops": "Loops", "intro": "Intro", "intro_time": "Intro", "intro_beat": "Intro", "pickup_time": "Pickup",
              "pickup_beat": "Pickup", "confirmed": "Confirmed", "locked": "Confirmed", "meter": "Feel", "restarts": "1 moved",
              "notes": "Notes", "type": "Start type", "from": "Stem starts"}
QUIET_KEYS = {"relearned", "earn_scored", "app_guess", "drop_how", "sec_app", "sec_by_andy", "parts_by_andy", "fill_checked"}


def _what(e: dict) -> list:
    was = e.get("was") or {}
    keys = list(was.keys()) + list(e.get("new_keys") or [])
    out = []
    for k in keys:
        w = WHAT_WORDS.get(k)
        if k in ("confirmed", "locked"):  # the padlock is Confirm: say which way it went
            w = "Un-set" if (was.get("confirmed") or was.get("locked")) else "Set"
        if w and w not in out:
            out.append(w)
    if e.get("grid_was") is not None and "Grid" not in out:
        out.append("Grid")
    return out


def song_history(rel: str) -> dict:
    """ADR 0089 (Andy 08:50): every change to a song, newest first: when, who (Andy, the app, a lesson), what."""
    s = rel_to_path(rel)
    h = _nb().history(s)
    rows = []
    for i, e in enumerate(h):
        what = _what(e)
        if not what and set((e.get("was") or {}).keys()) | set(e.get("new_keys") or []) <= QUIET_KEYS:
            continue
        rows.append({"i": i, "at": e.get("at"), "by": e.get("by", "app"), "why": e.get("why", ""), "what": what})
    m = mark_of(s)
    return {"rel": rel, "rows": rows[::-1][:80], "now": len(h) - 1, "relearned": m.get("relearned")}


def song_version(rel: str, i: int) -> dict:
    """The song's marks as they were right after change i (to look at, locked; nothing is written)."""
    import copy
    s = rel_to_path(rel)
    nb = _nb()
    d = nb.doc(s)
    if not d:
        raise ValueError("this song has no history yet")
    h = d["history"]
    i = int(i)
    if not 0 <= i < len(h):
        raise ValueError("no such change")
    m, g = copy.deepcopy(d["marks"]), copy.deepcopy(d.get("grid"))
    for e in reversed(h[i + 1:]):
        for k in e.get("new_keys", []):
            m.pop(k, None)
        m.update(copy.deepcopy(e.get("was", {})))
        if "grid_was" in e:
            g = copy.deepcopy(e["grid_was"])
    same_grid = g == d.get("grid")
    return {"rel": rel, "i": i, "at": h[i].get("at"), "by": h[i].get("by"), "mark": norm_mark(m), "now": i == len(h) - 1,
            "grid": None if same_grid or not g else {"beats": g.get("beats"), "downs": g.get("downs")}}


def song_use_version(rel: str, i: int) -> dict:
    """Use this version (Andy 08:55): the song goes back to how it was right after change i; the changes after it
    stay in the history (so this can be undone too). A moved One rewrites the warp like any One move."""
    s = rel_to_path(rel)
    nb = _nb()
    h = nb.history(s)
    i = int(i)
    if i >= len(h) - 1:
        return {"rel": rel, "same": True}
    before = mark_of(s)
    with LOCK:
        nb.undo(s, to=i + 1, by=who())
    m = mark_of(s)
    if m.get("drop") is not None and (before.get("drop") != m.get("drop") or (h[i + 1:] and any("grid_was" in e for e in h[i + 1:]))):
        try:
            a = folder_answers(s.parent, _read(STATE / "last-answers.json", {}))
            write_full_warp(s, float(m["drop"]), a.get("feel") == "half", why="an earlier version")
            clips(s, a)
        except Exception as e:  # noqa: BLE001
            _log(f"{s.name}: warp not rewritten for the earlier version ({e})")
    tray_update(rel, reviewed=bool(m.get("confirmed")), relearned=m.get("relearned"))
    return {"rel": rel, "locked": bool(m.get("locked")), "confirmed": bool(m.get("confirmed"))}


def set_restart(rel: str, t) -> dict:
    """ADR 0078 item 5: Andy dragged the pink Restart marker (or removed it with t None)."""
    song = rel_to_path(rel)
    save_mark(song, restarts=[] if t is None else [round(float(t), 4)])
    return {"rel": rel, "restarts": [] if t is None else [round(float(t), 4)]}


_ASD_MEMO: dict = {}


def _asd_quick(f: Path):
    """read_asd, remembered until the .asd changes (the library strips ask for many songs at once)."""
    asd = f.with_name(f.name + ".asd")
    try:
        st = asd.stat()
    except OSError:
        return None
    if not _ASD_MEMO.get("_loaded"):  # kept on disk too, so a restart doesn't re-read every .asd
        _ASD_MEMO.update(_read(STATE / "asd-memo.json", {}))
        _ASD_MEMO["_loaded"] = True
    k = f"{asd}|{st.st_size}|{int(st.st_mtime)}"
    if k not in _ASD_MEMO:
        _ASD_MEMO[k] = read_asd(f)
        _ASD_MEMO["_dirty"] = True
    return _ASD_MEMO[k]


def scan_rows(rels: list) -> dict:
    """What each library row's strip needs, for many songs in one go (Andy 2026-12-12 23:26): the waveform outline,
    the full song's warp, the stems' starts and the markers. Outlines not made yet are queued and come back null."""
    import outline as OL
    out, todo, marks, pred_todo = {}, [], {}, []
    for rel in rels[:400]:
        try:
            song = rel_to_path(rel)
            if not song.exists():
                continue
            mk = mark_of(song)
            w = _asd_quick(song) or {}
            stems = {}
            for typ in ("drm", "ton", "vox"):
                f = stem_path(song, typ)
                if f:
                    a = _asd_quick(f) or {}
                    stems[typ] = {"rel": path_to_rel(f), "start": a.get("start"), "markers": a.get("markers")}
            o = OL.cached(song)
            if o is None:
                todo.append(song)
            pv, need = pred_for(song, mk)
            if need:
                pred_todo.append(rel)
            out[rel] = {"dur": o and o["dur"], "hop": o and o["hop"], "pk": o and o["pk"], "warp": w.get("markers"), "start": w.get("start"),
                        "pred": pv, "pred_pending": need,
                        "stems": stems, "mark": {k: mk.get(k) for k in ("drop", "intro", "intro_time", "pickup_time", "section", "fills", "fill", "secA", "secB", "meter", "restarts", "confirmed", "locked", "parts") if k in mk}}
        except Exception as e:  # noqa: BLE001
            out[rel] = {"error": str(e)}
    if todo:
        OL.queue(todo)
    if pred_todo:
        pred_queue(pred_todo)
    if _ASD_MEMO.pop("_dirty", None):
        try:
            f = STATE / "asd-memo.json"
            f.with_suffix(".tmp").write_text(json.dumps({k: v for k, v in list(_ASD_MEMO.items()) if not k.startswith("_") and v and "error" not in v}))
            f.with_suffix(".tmp").replace(f)
        except Exception:  # noqa: BLE001
            pass
    return {"rows": out, "pending": len(todo) + len(pred_todo)}


# ---------- the app's Fill / tonA / tonB guesses for the library strips (Andy 02:16: dashed, like the song view) ----------
PRED_FILE = STATE / "pred-cache.json"
_PRED: dict = {"mem": None, "q": [], "busy": set(), "t": None, "dirty": 0}
_PLOCK = threading.Lock()


def _pred_key(song: Path, mk: dict) -> str:
    try:
        a = int(song.with_name(song.name + ".asd").stat().st_mtime)
    except OSError:
        a = 0
    return json.dumps([mk.get("drop"), mk.get("intro_time"), a])


def pred_for(song: Path, mk: dict):
    """(guesses, still to work out). Nothing to guess when the song has no Drop or already keeps its own fills and loops."""
    if mk.get("drop") is None or (mk.get("fills") is not None and mk.get("secA") is not None and mk.get("secB") is not None):
        return None, False
    with _PLOCK:
        if _PRED["mem"] is None:
            _PRED["mem"] = _read(PRED_FILE, {})
        c = _PRED["mem"].get(path_to_rel(song))
    if c and c.get("key") == _pred_key(song, mk):
        return c.get("v"), False
    return None, True


def pred_store(rel: str, v: dict):
    song = rel_to_path(rel)
    mk = mark_of(song)
    with _PLOCK:
        if _PRED["mem"] is None:
            _PRED["mem"] = _read(PRED_FILE, {})
        _PRED["mem"][rel] = {"key": _pred_key(song, mk), "v": {k: v.get(k) for k in ("fills", "secA", "secB")}}
        _PRED["dirty"] += 1
        if _PRED["dirty"] >= 10 or not _PRED["q"]:
            _write(PRED_FILE, _PRED["mem"])
            _PRED["dirty"] = 0


def pred_queue(rels):
    with _PLOCK:
        for r in rels:
            if r not in _PRED["busy"]:
                _PRED["busy"].add(r)
                _PRED["q"].append(r)
        if _PRED["t"] is None and _PRED["q"]:
            _PRED["t"] = threading.Thread(target=_pred_worker, daemon=True)
            _PRED["t"].start()


PAGE_BUSY = {"t": 0.0}  # the server stamps this when Andy opens or plays a song; guesses hold off for a moment


def page_busy():
    PAGE_BUSY["t"] = time.time()


def _pred_pool():
    """One low-priority worker process, so working out guesses never slows the page (its own Python, nice 10)."""
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    kw = dict(mp_context=mp.get_context("spawn"), initializer=_pred_init, initargs=(str(ROOT), str(STATE)))
    try:
        return ProcessPoolExecutor(1, max_tasks_per_child=40, **kw)
    except TypeError:  # Python < 3.11
        return ProcessPoolExecutor(1, **kw)


def _pred_init(root: str, state: str):
    _worker_init(root, state)
    try:
        os.nice(10)
    except OSError:
        pass


def _pred_worker():
    ex = None
    try:
        while True:
            while JOB["running"] or time.time() - PAGE_BUSY["t"] < 2:  # a job, or Andy opening/playing a song, comes first
                if JOB["running"] and ex is not None:  # hand the memory back while a batch runs
                    ex.shutdown(wait=True)
                    ex = None
                time.sleep(1)
            with _PLOCK:
                if not _PRED["q"]:
                    _PRED["t"] = None
                    if _PRED["dirty"]:
                        _write(PRED_FILE, _PRED["mem"])
                        _PRED["dirty"] = 0
                    return
                rel = _PRED["q"].pop(0)
            try:
                if ex is None:
                    ex = _pred_pool()
                out = ex.submit(_pred_child, rel).result(timeout=300)
                pred_store(rel, out)
            except Exception as e:  # noqa: BLE001
                if ex is not None:
                    _stop_pool(ex)
                    ex = None
                pred_store(rel, {"fills": [], "secA": None, "secB": None, "error": str(e)[:80]})
            with _PLOCK:
                _PRED["busy"].discard(rel)
    finally:
        if ex is not None:
            ex.shutdown(wait=False)


def key_of(stem: str):
    m = re.match(r"^([A-G][#b]?m?) - ", stem) or re.search(r" - ([A-G][#b]?m?)$", stem) or re.match(r"^\d+(?:\.\d+)?_([A-G][#b]?m?) ", stem)
    return m[1] if m else ""


# ---------- write the warp (only when missing, or when Andy edits) ----------
def _ledger_mark(song: Path, rel_name: str, target: Path):
    aps = _aps()
    aps._ledger_put(song.parent, rel_name, aps._sha(target))


def straight_fit_learned() -> float:
    """The learner's straight-grid share (0 = off until a lesson shows it helps on his set songs)."""
    try:
        import learner
        return float(((learner.extra().get("grid") or {}).get("straight")) or 0.0)
    except Exception:  # noqa: BLE001
        return 0.0


def feel_from_groove(rel: str, drop: float | None = None, keep: bool = False) -> dict:
    """Andy 17:57 Dec 16: "when I fix the Groove, update the next feel question". The feel clues (repeats in threes,
    swing, how steady the count is) heard again from the Groove on, so an intro before it can't sway them. His own
    feel or Live pick still wins (song_feel / song_live). keep=True writes the clues to the tray (after a save)."""
    song = rel_to_path(rel)
    m = mark_of(song)
    if drop is None:
        drop = m.get("drop")
    x = next((r for r in tray() if r["rel"] == rel), None) or {}
    cb = _cached_beats(song)
    if not cb or len(cb[0]) < 16:
        return {"feel": song_feel(x, m), "live": song_live(x, m), "same": True}
    b, d = from_groove(cb[0], cb[1], drop)
    bc = bar_count(song, b, t0=float(drop) if drop is not None else None)
    try:
        ch = count_health(b, d, cb[2], bar_len(song)) if d is not None and len(d) >= 4 else (x.get("count_health") or {})
    except Exception:  # noqa: BLE001
        ch = x.get("count_health") or {}
    y = {**x, "bar_count": bc, "count_health": ch}
    out = {"feel": song_feel(y, m), "live": song_live(y, m)}
    out["same"] = out["feel"] == song_feel(x, m) and out["live"] == song_live(x, m)
    if keep:
        tray_update(rel, bar_count=bc, count_health=ch)
    return out


def song_is_live(song: Path) -> str:
    """Is the song's feel Live tempo? "pick" when Andy picked it, "auto" for a loose count (steady below
    FEEL_NUM["steady"]); the grid tests a straight fit first for "auto" (Andy 15:50: the tracker can wander). "" = no."""
    try:
        m = mark_of(song)
        if m.get("live") is not None:  # Andy 05:41 Dec 16: the Live switch, whatever the feel
            return "pick" if m["live"] else ""
        if m.get("feel"):
            return "pick" if m["feel"] == "live" else ""
        if m.get("meter") in ("12/8", "3"):
            return ""
        cb = _cached_beats(song)
        if not cb or len(cb[0]) < 16 or cb[1] is None or len(cb[1]) < 4:
            return ""  # too few beats to judge (count_health would say steady 0)
        b, d = from_groove(cb[0], cb[1], m.get("drop"))  # a free intro isn't a loose count
        ch = count_health(b, d, cb[2], bar_len(song))
        return "auto" if float(ch.get("steady") or 1.0) < FEEL_NUM["steady"] else ""
    except Exception:  # noqa: BLE001
        return ""


def write_full_warp(song: Path, drop_t: float | None, half: bool, why: str = "the app's Drop"):
    """Full-song .asd from Beat This + the Drop. Called by the batch only when no .asd exists yet (ADR 0069)."""
    aps = _aps()
    aps.CLIP_FOR = lambda typ, base: clip_settings(song.parent, song.stem, typ)
    st = settings(song.parent)
    aps.MARKER_EVERY = {"Every bar": 1, "Every 2 bars": 2, "Every 8 bars": 8}.get(st.get("markerEvery", "Every 2 bars"), 0) * bar_len(song)
    aps.DRIFT_TOL = float(st.get("driftMs", 30)) / 1000
    live = song_is_live(song)  # Andy 15:17 Dec 15: Live tempo = a marker on every bar's 1, following the drummer
    aps.LIVE_BAR, aps.LIVE_DRM = (bar_len(song) if live else 0), stem_path(song, "drm")
    aps.LIVE_AUTO = live == "auto"
    aps.STRAIGHT_FIT = 0.0 if live == "pick" else straight_fit_learned()  # Andy 23:55 Dec 15: learned from his grid fixes
    dj = None
    if drop_t is not None:
        dj = aps.undo_dir(song.parent) / f"drop-{abs(hash(song.name))}.json"
        dj.write_text(json.dumps({song.stem: drop_t}))
    fp = _fp()
    orig = fp.song_beats
    fp.song_beats = lambda p: beats_for(Path(p)) if Path(p) == song else orig(p)  # the cached grid (incl. one re-tracked from Andy's marks)
    try:
        aps.warp_full(song.parent, dj, only=[song.name], half=bool(half), why_given=why)
    finally:
        fp.song_beats = orig
        aps.LIVE_BAR, aps.LIVE_DRM, aps.LIVE_AUTO, aps.STRAIGHT_FIT = 0, None, False, 0.0
        if dj and dj.exists():
            dj.unlink()


def folder_answers(folder: Path, base: dict | None = None) -> dict:
    """The batch answers for a folder: its preset's clip starts, pickup and felt tempo (ADR 0072)."""
    a = dict(DEFAULT_ANSWERS)
    a.update(base or {})
    a.update(settings(folder).get("answers") or {})
    return a


def batch_preview(rels: list, rescan: bool = False) -> dict:
    """What the app finds before a batch (Andy 2026-12-12: one summary screen, safe choices, no extra questions)."""
    n = stems = warped = damaged = done = 0
    tr = {x["rel"]: x for x in tray()}
    for r in rels:
        p = rel_to_path(r)
        if not p.exists():
            continue
        n += 1
        x = tr.get(r) or {}
        if x.get("st") == "failed" and any("decode" in f or "damaged" in f for f in x.get("flags") or []):
            damaged += 1
            continue
        st = song_status(p)
        if st:
            stems += 1
        if has_warp(p):
            warped += 1
            if st and x.get("st") not in ("waiting", "queued", "failed") and settings().get("keepDone", "On") != "Off" and not rescan:
                done += 1  # stems and a warp already: Start leaves it alone (tray_add counts it as done)
    split = n - stems - damaged
    return {"songs": n, "stems": stems, "warped": warped, "damaged": damaged, "split": split, "cost": round(split * 0.016, 2),
            "done": done, "run": n - damaged - done, "redo": warped if settings().get("keepDone", "On") == "Off" or rescan else 0, "rescan": rescan}


def clips(song: Path, answers: dict):
    aps = _aps()
    if any(answers.get("from_" + t) for t in ("drm", "ton", "vox")) and mark_of(song).get("parts") is None:
        try:  # a stem starts at a named part: the song needs its parts first
            song_parts(path_to_rel(song))
        except Exception as e:  # noqa: BLE001
            _log(f"{song.name}: parts not found ({e})")
    files = {f: (song, t) for t in ("drm", "ton", "vox") if (f := stem_path(song, t)) and "Silent stems" not in str(f.parent)}
    import tuning
    tp = tuning.current(song)
    # ADR 0072: start levels live once, in the preset's Beat finder numbers. Passed per call, not through module
    # globals, because the batch writes several songs' clips at once on writer threads (timing test 2026-12-13).
    sdb = dict(aps.START_DB)
    sdb.update({k: float(tp["start"][k]) for k in ("drm", "ton", "vox")}); sdb["fill"] = sdb["drm"]
    aps.warp_stems(song.parent, drm_from=answers.get("drm", "drop"), vt_from=answers.get("vt", "first"),
                   pickup=answers.get("pick", "next") if PICKUP else "next", files=files,
                   from_parts={t: pre_name(answers.get("from_" + t)) for t in ("drm", "ton", "vox") if answers.get("from_" + t)},
                   clip_for=lambda typ, base: clip_settings(song.parent, song.stem, typ),
                   pickup_beats=PICKUP_FROM,  # Andy 2026-12-12 05:20: the app picks the pickup itself (no setting)
                   start_db=sdb)


ANSWERS = STATE / "answer-key.json"


def answer_key(all_songs: bool = False) -> dict:
    """Andy 2026-12-12 18:50: the songs whose markers count as correct answers for tuning: only songs he touched
    (moved a marker, tapped a choice, or opened and confirmed one by one), never bulk 'Confirm all Easy' songs,
    plus his marked test songs. rel -> {drop, section, intro_time, intro, source, at}.
    Andy 22:04 Dec 16: only songs whose lightbulb is on train the app (an answer saved with "train": False is
    left out unless all_songs)."""
    a = _nb().answers(path_to_rel)
    return a if all_songs else {r: x for r, x in a.items() if x.get("train", True) is not False}


def _train_on_set(rel: str, before: dict) -> bool:
    """Andy 22:04 Dec 16: Set song in Learn turns the song's lightbulb on (it trains the app); setting it anywhere
    else doesn't. A song set before keeps its switch (songs set before the switch existed were set in Learn: on)."""
    try:
        import train
        r = train._read()["songs"].get(rel) or {}
        if r.get("confirmed_at") and time.time() - float(r["confirmed_at"]) < 300:
            return True
    except Exception:  # noqa: BLE001
        pass
    if before.get("confirmed"):
        return before.get("train", True) is not False
    return False


def set_train(rel: str, on: bool) -> dict:
    """The library's lightbulb on a set song: it trains the app (on) or not (off)."""
    song = rel_to_path(rel)
    m = mark_of(song)
    if on and not m.get("confirmed"):
        raise ValueError("Set the song first: only a set song can train the app.")
    save_mark(song, train=bool(on))
    try:
        record_answer(rel, source="padlock")
    except Exception as e:  # noqa: BLE001
        _log(f"{song.name}: answer not kept ({e})")
    tray_update(rel, train=bool(on))
    return {"rel": rel, "train": bool(on)}


def record_answer(rel: str, source="touched"):
    song = rel_to_path(rel)
    m = mark_of(song)
    if m.get("confirmed"):
        try:
            import train
            train.confirmed(rel)
        except Exception as e:  # noqa: BLE001
            _log(f"{song.name}: training not ticked ({e})")
    if m.get("drop") is None:
        return
    sec = m.get("section")
    bpm = None
    try:  # the tempo he left the grid at, so tempo answers can be scored too
        import numpy as np
        bb = from_groove(beats_for(song)[0], drop=m.get("drop"))
        bpm = round(60 / float(np.median(np.diff(bb))), 2) if len(bb) > 2 else None
    except Exception:  # noqa: BLE001
        pass
    with LOCK:
        _nb().set_answer(song, {"drop": float(m["drop"]), "section": (sec[1] if isinstance(sec, list) else sec),
                  "intro": m.get("intro"), "intro_time": m.get("intro_time"), "source": source,
                  "pickup": m.get("pickup_time"),  # ADR 0082 item 4; own slot since ADR 0083
                  "intro_kind": m.get("intro_kind"), "intro_note": m.get("intro_note"), "notes": m.get("notes"), "note_tags": m.get("note_tags"),
                  "train": m.get("train", True) is not False,
                  "type": m.get("type"), "bpm": bpm,
                  "at": time.strftime("%Y-%m-%d %H:%M")}, by=who())


TEST_DROPS = {"Love and Happiness": 35.16, "Crosscut Saw": 0.74, "Nothing Is Everlasting": 0.90,  # v2 folder (05:58)
              "That's the Way I Like It": 1.16, "Can't Get Enough": 39.37, "Dr. Feelgood": 1.32,
              "Every Day I Have the Blues": 1.64, "Sweet Little Angel": 1.06}


_SAVE_LOCKS: dict = {}


def save_song(rel: str, edit: dict, bulk: bool = False):
    """Saves, then (unless it's the instant grid rebuild or a bulk Easy confirm) keeps the song's markers as an
    answer for tuning (Andy 2026-12-12 18:50).
    Andy 20:51 Dec 16 ("as instant as possible"): the live Groove rebuild (grid_only + stems_later) answers once the
    full-song grid is written; the stem copies and the feel clues follow in the background. One save per song at a
    time: the next save waits for that background work."""
    later = bool(edit.get("stems_later") and edit.get("grid_only"))
    lk = _SAVE_LOCKS.setdefault(rel, threading.Lock())
    lk.acquire()
    try:
        out = _save_song(rel, edit)
    except BaseException:
        lk.release()
        raise

    def after():
        try:
            if later:
                song = rel_to_path(rel)
                clips(song, folder_answers(song.parent))
            if "drop" in edit:  # Andy 17:57 Dec 16: the feel clues follow the Groove he set
                feel_from_groove(rel, keep=True)
        except Exception as e:  # noqa: BLE001
            _log(f"{Path(rel).name}: stems / feel after the Groove not redone ({e})")
        finally:
            lk.release()

    if later:
        threading.Thread(target=after, daemon=True).start()
        return out
    after()
    if not edit.get("grid_only") and not edit.get("draft") and not bulk:
        try:
            record_answer(rel)
        except Exception as e:  # noqa: BLE001
            _log(f"{Path(rel).name}: answer not kept ({e})")
    return out


def _save_song(rel: str, edit: dict):
    """Andy's edits from the track view. The only path that rewrites an existing full-song warp (ADR 0069);
    the stems then get the new copy."""
    song = rel_to_path(rel)
    asd = song.with_name(song.name + ".asd")
    fields = {k: edit[k] for k in ("intro", "intro_time", "intro_beat", "pickup_time", "pickup_beat", "starts", "ends", "drums_from", "vt_from", "pickup", "start_db", "fill",
                                   "loop", "loop_on", "launch", "quant", "quant_all", "velocity", "secA", "secB", "section", "fills", "parts", "from", "loops") if k in edit}
    if "loops" in edit:
        fields["cut_at"] = None  # new or moved part loops wait for the one-button cut again
    if "parts" in edit:  # parts that only moved with the music (a warp marker moved, Andy 02:26 Dec 15) stay the app's own
        fields["parts_by_andy"] = True if not edit.get("parts_follow") else bool(mark_of(song).get("parts_by_andy"))
    elif "drop" in edit and not mark_of(song).get("parts_by_andy"):
        fields["parts"] = None  # a new 1.1.1: the app's parts (counted from it) are guessed again
    elif "section" in edit and isinstance(edit["section"], list):  # the Section is the start of the part after 1.1.1: that part follows it
        bm = mark_of(song)
        ps, old = bm.get("parts"), bm.get("section")
        if ps and isinstance(old, list):
            ps = [dict(p) for p in ps]
            hit = next((p for p in ps if abs(float(p["b"]) - float(old[0])) < 0.5), None) or next((p for p in ps if float(p["b"]) > 0), None)
            if hit:
                hit["b"] = float(edit["section"][0])
                fields["parts"] = sorted(ps, key=lambda p: p["b"])
    if "pickup_time" in edit and edit["pickup_time"] is None:
        fields["pickup_beat"] = None
    if "intro" in edit and edit["intro"] in (None, "none"):
        fields.update(intro_time=None, intro_beat=None)
    before = mark_of(song)
    # Andy 00:07 Dec 16: no locks. A Set song ("locked" in the notebook = Set) can be edited; the page only saves on "Set song ↵".
    if edit.get("snapshot"):
        grid_snapshot(song)
    if "drop" in edit:
        fields["drop"] = edit["drop"]
    if edit.get("double"):  # Andy 08:20 ("Wait" is 176, not 88): a real ×2, every old beat stays a beat with one added between
        import numpy as np
        ob, od, onote = beats_for(song)
        ob = np.asarray(ob, float)
        fb = np.sort(np.concatenate([ob, (ob[:-1] + ob[1:]) / 2]))
        store_beats(song, fb, od, f"tempo ×2 by Andy ({60 / float(np.median(np.diff(fb))):.2f}; was {onote})")
        for k in ("intro_beat", "pickup_beat"):  # the same times, counted in the new (twice as many) beats
            v = fields.get(k, before.get(k))
            if v is not None:
                fields[k] = float(v) * 2
        sc = fields.get("section", before.get("section"))
        if isinstance(sc, list) and len(sc) == 2:  # [beats from the Drop, seconds]: same time, twice the beats
            fields["section"] = [float(sc[0]) * 2, sc[1]]
        edit["regrid"], edit["half"] = True, False
    if not edit.get("grid_only") and not edit.get("draft"):  # Andy 05:25: the instant grid rebuild after a Drop/Section move doesn't confirm; a Learn step save (Andy 07:44 Dec 15) doesn't either
        fields["confirmed"] = True
        fields["locked"] = True  # Andy 23:52: Confirm also locks
        fields["train"] = _train_on_set(rel, before)
    mark = save_mark(song, **fields)
    if asd.exists() and (edit.get("markers") or edit.get("regrid") or "drop" in edit or "half" in edit):
        backup = _aps().undo_dir(song.parent) / "asd-history"  # every warp edit keeps the old map
        backup.mkdir(exist_ok=True)
        shutil.copy2(asd, backup / f"{song.name}.{int(time.time())}.asd")
    refit = None
    if (edit.get("fit_intro") or any(k in edit for k in ("drop", "intro", "intro_time", "pickup_time", "pickup_beat"))) and not edit.get("markers"):
        try:
            refit = refit_from_marks(song, mark, fit_intro=bool(edit.get("fit_intro")))
        except Exception as e:  # noqa: BLE001
            _log(f"{song.name}: re-track from marks skipped ({e})")
        if refit:
            edit = {**edit, "regrid": True}
            if asd.exists():  # the old map is kept, as for every warp edit
                (_aps().undo_dir(song.parent) / "asd-history").mkdir(exist_ok=True)
                shutil.copy2(asd, _aps().undo_dir(song.parent) / "asd-history" / f"{song.name}.{int(time.time())}.asd")
    if edit.get("anchor") and mark.get("drop") is not None:  # Drop + one marker on a later 1 (Andy 05:09)
        try:
            refit = refit_from_anchor(song, float(mark["drop"]), edit["anchor"]) or refit
        except Exception as e:  # noqa: BLE001
            _log(f"{song.name}: re-track from your marker skipped ({e})")
        if refit:
            edit = {k: v for k, v in edit.items() if k != "markers"}
            edit["regrid"] = True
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
        write_full_warp(song, mark.get("drop"), bool(edit.get("half")), why="marked by Andy")
        if (mark.get("starts") or {}).get("ful") is not None or (mark.get("ends") or {}).get("ful") is not None:
            full_range(song)
    if any(k in edit for k in ("intro_time", "intro_beat", "pickup_time", "pickup_beat", "markers", "regrid", "drop", "half")):
        pin_marks(song, mark)
    if (edit.get("markers") or edit.get("regrid") or "drop" in edit or "half" in edit) and any(k in edit for k in ("parts", "loops", "secA_t", "secB_t")):
        try:
            parts_follow_audio(song, edit)
        except Exception as e:  # noqa: BLE001
            _log(f"{song.name}: parts didn't follow the new grid ({e})")
    if ("starts" in edit or "ends" in edit) and not (edit.get("markers") or edit.get("regrid") or "drop" in edit or "half" in edit):
        full_range(song)  # Start/End moved on the full song: same map, new clip range
    if not (edit.get("stems_later") and edit.get("grid_only")):  # the live Groove rebuild does these after answering (save_song)
        clips(song, folder_answers(song.parent))
    if not edit.get("grid_only"):  # Andy 05:42: fill and tonA/tonB come after the grid is confirmed, never before
        if "fill" in edit:
            save_mark(song, fill_checked=True)  # Andy set or removed the fill himself: the finder leaves it alone
        warp_changed = bool(edit.get("markers") or edit.get("regrid") or "drop" in edit or "half" in edit)
        find_after_confirm(song, moved="secA" in edit or "secB" in edit, recut=warp_changed or "fill" in edit or "fills" in edit)
    if "fills" in edit or "secA" in edit or "secB" in edit:  # ADR 0076 item 19: every 5 dragged regions, the app learns
        try:
            import questions
            questions.count_regions(rel, before, edit)
        except Exception as e:  # noqa: BLE001
            _log(f"{song.name}: region learning skipped ({e})")
    ent = next((x for x in tray() if x["rel"] == rel), {})
    flags_before = ent.get("flags") or []
    if not edit.get("grid_only") and not edit.get("draft"):  # an instant grid rebuild isn't a confirm: the song stays in its pile
        tray_flags_clear(rel)  # audit Dec 15: nor is a Learn draft (Enter on a step, Esc, Skip, Leave open): it marked the song reviewed, so it left Learn for Export
    # Andy 2026-12-12: Save and Confirm change only this song; the Teach button makes it a lesson (tuning.teach)
    tray_update(rel, auto=None, **({"fix_flags": flags_before} if flags_before else {}))
    out = song_info(rel, compute_beats=False)
    if refit:
        out["refit"] = refit
    return out


def _undo_file(song: Path) -> Path:
    d = _aps().undo_dir(song.parent) / "grid-undo"
    d.mkdir(exist_ok=True)
    return d / (song.name + ".pkl")


def grid_snapshot(song: Path):
    """Before an instant grid rebuild (Andy 2026-12-12 05:25), keep what Cmd+Z puts back: the full song's .asd and
    where the song's notebook stood (its marks and grid come back from the notebook's history)."""
    asd = song.with_name(song.name + ".asd")
    snap = {"asd": asd.read_bytes() if asd.exists() else None, "at": _nb().position(song), "t": time.time()}
    f = _undo_file(song)
    old = pickle.loads(f.read_bytes()) if f.exists() else []
    f.write_bytes(pickle.dumps((old + [snap])[-10:]))


def grid_undo(rel: str):
    """Cmd+Z after an instant grid rebuild: the song's grid, marks and beats go back one step; stems get that copy."""
    song = rel_to_path(rel)
    f = _undo_file(song)
    old = pickle.loads(f.read_bytes()) if f.exists() else []
    if not old:
        raise ValueError("nothing to undo")
    snap = old.pop()
    f.write_bytes(pickle.dumps(old))
    asd = song.with_name(song.name + ".asd")
    if snap["asd"] is None:
        asd.unlink(missing_ok=True)
    else:
        asd.write_bytes(snap["asd"])
    with LOCK:
        if "at" in snap and snap["at"] < _nb().position(song):
            _nb().undo(song, to=snap["at"], by=who())
        elif "mark" in snap:  # a snapshot from before the notebooks
            _nb().put(song, snap["mark"], by=who(), why="undo (old snapshot)")
            if snap.get("beats") is not None:
                _nb().set_grid(song, snap["beats"][0], snap["beats"][1], snap.get("note") or "", by=who(), why="undo (old snapshot)")
    clips(song, folder_answers(song.parent))
    out = song_info(rel, compute_beats=False)
    out["undo_left"] = len(old)
    return out


def ful_range(song: Path, mk) -> tuple[float, float]:
    """The full song's Start and End markers (beats): Andy's from the track view, else 1.1.1 to the last marker."""
    m = mark_of(song)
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
    mk = [[float(b), float(s)] for b, s in g["markers"] if abs(float(b) - beat) > 0.25 or float(b) == 0.0]  # a Pickup can sit on an & (half beat)
    mk = sorted(mk + [[beat, t]])
    i = mk.index([beat, t])
    if (i > 0 and mk[i - 1][1] >= t) or (i < len(mk) - 1 and mk[i + 1][1] <= t):
        raise ValueError("the Intro sits past a neighbouring warp marker; move it or that marker")
    _fp().write_one(song, mk, "ComplexPro", *ful_range(song, mk), clip=clip_settings(song.parent, song.stem, "ful"))
    _ledger_mark(song, song.name, song.with_name(song.name + ".asd"))
    return True


def pin_marks(song: Path, mark: dict):
    """ADR 0083: the Intro and the Pickup are both pinned warp markers (Pickup before Intro before Drop)."""
    for t, b in ((None, None),  # Andy 07:36 Dec 16: the Intro no longer pins a warp marker
                 (mark.get("pickup_time"), mark.get("pickup_beat"))):
        if t is not None and b is not None:
            try:
                pin_intro(song, float(b), float(t))
            except Exception as e:  # noqa: BLE001
                _log(f"{song.name}: pin skipped ({e})")


def parts_follow_audio(song: Path, edit: dict):
    """Andy 2026-12-15 01:27-01:29: parts and loops warp with the audio. The page sends each start's time ("t"); once the
    new grid is written, each start goes back onto the same spot in the audio, on the nearest beat (always: Andy 02:33 Dec 15)."""
    import numpy as np
    g = read_asd(song)
    if not g or not g.get("markers") or len(g["markers"]) < 2:
        return
    mk = sorted(g["markers"])
    bs = np.array([m[0] for m in mk], float); ts = np.array([m[1] for m in mk], float)

    def beat_at(t):
        if t <= ts[0]:
            return bs[0] + (t - ts[0]) * (bs[1] - bs[0]) / (ts[1] - ts[0])
        if t >= ts[-1]:
            return bs[-1] + (t - ts[-1]) * (bs[-1] - bs[-2]) / (ts[-1] - ts[-2])
        return float(np.interp(t, ts, bs))
    out = {}
    for k in ("parts", "loops"):
        items = edit.get(k)
        if not isinstance(items, list) or not any(isinstance(q, dict) and q.get("t") is not None for q in items):
            continue
        new = []
        for q in items:
            q = dict(q)
            t = q.pop("t", None)
            if t is not None:
                b = beat_at(float(t))
                q["b"] = float(round(b * 2) / 2) if q.get("name") == "Intro" else float(round(b))  # the Intro may sit on an &
            new.append(q)
        out[k] = sorted(new, key=lambda q: q["b"]) if k == "parts" else new
    for k in ("secA", "secB"):  # loop1/loop2 too (Andy 02:41 Dec 15: everything in beats stays on its music)
        tt = edit.get(k + "_t")
        if isinstance(tt, list) and len(tt) == 2:
            out[k] = [float(round(beat_at(float(tt[0])))), float(round(beat_at(float(tt[1]))))]
    if out:
        save_mark(song, **out)


def fill_span(song: Path, fill):
    """The fill clip's Start and End in beats (Andy 2026-12-11 21:13): Start on the Fill box's start (16ths), End 4
    beats after the downbeat the fill lands on (normally the Drop), so it plays into the 1 and one bar past it."""
    import numpy as np
    g = read_asd(song)
    if not g or "markers" not in g:
        return None
    mk = g["markers"]
    bs = np.array([m[0] for m in mk], float); ts = np.array([m[1] for m in mk], float)

    def beat_at(t):
        if t <= ts[0]:
            return bs[0] + (t - ts[0]) * (bs[1] - bs[0]) / (ts[1] - ts[0])
        if t >= ts[-1]:
            return bs[-1] + (t - ts[-1]) * (bs[-1] - bs[-2]) / (ts[-1] - ts[-2])
        return float(np.interp(t, ts, bs))

    def time_at(b):
        if b <= bs[0]:
            return ts[0] + (b - bs[0]) * (ts[1] - ts[0]) / (bs[1] - bs[0])
        if b >= bs[-1]:
            return ts[-1] + (b - bs[-1]) * (ts[-1] - ts[-2]) / (bs[-1] - bs[-2])
        return float(np.interp(b, bs, ts))
    start = round(beat_at(float(fill[0])) * 4) / 4
    down = round(beat_at(float(fill[1])) / 4) * 4
    if down <= start:
        down = (int(start // 4) + 1) * 4
    end = down + 4.0
    return start, end, time_at(start), time_at(end), mk


SEC_TAGS = {"secA": "loop1", "secB": "loop2"}  # Andy 05:53: (tonA)/(tonB) renamed (loop1)/(loop2), files too
OLD_LOOP_TAG = {"loop1": "tonA", "loop2": "tonB"}
# Andy 2026-12-15 05:16-05:17: loop1/loop2 aren't needed any more. Off everywhere: no finding, no checking, no cutting,
# no names. Saved secA/secB stay in the marks (training data); turn this back on to bring them back.
LOOP12 = False
# Andy 2026-12-15 05:22 (card): no Pickup marker any more, just the Intro's 1 and The One. Nothing places, asks about or
# uses a Pickup (clips start on the next 1, fills come from the fill finder alone, the grid fits from the Intro + One).
# Saved pickup_time values stay in the marks (training data).
PICKUP = False


def cut_predict(rel: str, store: bool = True) -> dict:
    """Cut mode (Andy 2026-12-12 04:27): what the app itself would pick for this song's Fill and tonA/tonB right now,
    with the current numbers. Nothing is saved; the page shows these as dashed guesses until Andy keeps or moves them."""
    import soundfile as sf
    import sections
    import tuning
    song = rel_to_path(rel)
    m = mark_of(song)
    out = {"fill": None, "fills": [], "secA": None, "secB": None, "why": []}
    if m.get("drop") is not None and stem_path(song, "drm") and m.get("fills") is None:  # ADR 0076: every fill type, as guesses
        try:
            import fills as FL
            b0, d0, _ = beats_for(song)
            out["fills"] = FL.find(song, b0, d0, float(m["drop"]), pickup_t=m.get("pickup_time") if PICKUP else None, part_starts=part_times(song))
        except Exception as e:  # noqa: BLE001
            out["why"].append(f"fills: {e}")
    drm = stem_path(song, "drm")
    if drm and m.get("drop") is not None:
        try:
            _, dd, _ = beats_for(song)
            out["fill"] = tuning.predict_fill({"fill": tuning._drum16(drm, dd), "downs": list(dd)}, tuning.current(song), float(m["drop"]))
            if not out["fill"]:
                out["why"].append("no fill: no bar ends busier than the groove (before the Groove or later)")
        except Exception as e:  # noqa: BLE001
            out["why"].append(f"fill finder: {e}")
    else:
        out["why"].append("fill finder needs the drum stem and the Groove")
    g = read_asd(song)
    if LOOP12 and stem_path(song, "ton") and g and len(g.get("markers") or []) >= 2:
        try:
            bars = max(1, int(settings(song.parent).get("sectionBars", 8) or 8))
            r = find_loops(song, g["markers"], bars)
            if r.get("sure"):
                out["secA"] = [r["a"][0], r["a"][0] + 4 * bars]
                out["secB"] = [r["b"][0], r["b"][0] + 4 * bars] if r.get("b") else None
                if r.get("how"):
                    out["why"].append("loop1/loop2: " + r["why"])
            else:
                out["why"].append("loop1/loop2: " + str(r.get("why")))
        except Exception as e:  # noqa: BLE001
            out["why"].append(f"section finder: {e}")
    if store:
        try:
            pred_store(rel, out)
        except Exception:  # noqa: BLE001
            pass
    return out


def _pred_child(rel: str) -> dict:
    """Runs in the guess worker process: works the guesses out, the server stores them."""
    return cut_predict(rel, store=False)


def _stem_levels_fn(song: Path):
    """Per-bar levels of the drum, tonal and vocal stems (each against its own groove level), for the section
    finder's fallback when the energy is the same all through (Andy 2026-12-12 05:33)."""
    fs = [f for t in ("drm", "ton", "vox") if (f := stem_path(song, t)) and "Silent stems" not in str(f.parent)]
    if not fs:
        return None
    import numpy as np
    return lambda bar_t: np.vstack([_hear().levels(f, np.asarray(bar_t, float)) for f in fs])


_CHORD_CACHE: dict = {}
_CHART: dict = {"mtime": None, "data": {}}
CHART_INFO: dict = {}  # str(ton) -> the chart's fit for the last reading (chords.chart_bonus info + "key")


def chart_of(song) -> str | None:
    """The Chordonomicon chart (chord text with section tags) for a song, or None. Only songs whose Spotify preview
    lined up with Andy's file are in STATE/chordonomicon.json (tools/chordonomicon_import.py builds it)."""
    f = STATE / "chordonomicon.json"
    try:
        mt = f.stat().st_mtime
    except OSError:
        return None
    if _CHART["mtime"] != mt:
        try:
            _CHART.update(mtime=mt, data=json.loads(f.read_text()))
        except Exception:  # noqa: BLE001
            _CHART.update(mtime=mt, data={})
    if song is None:
        return None
    try:
        rel = path_to_rel(Path(song))
    except Exception:  # noqa: BLE001
        return None
    e = _CHART["data"].get(rel)
    return (e or {}).get("chords") or None


def _song_of_ton(ton):
    """The full song next to a tonal stem ("X (ton).flac" -> "X.flac" or "X (ful).flac"), or None."""
    p = Path(ton)
    b = p.name[:-len(" (ton).flac")] if p.name.endswith(" (ton).flac") else None
    if not b:
        return None
    for d in (p.parent, p.parent.parent):
        for n in (f"{b}.flac", f"{b}.wav", f"{b} (ful).flac"):
            if (d / n).exists():
                return d / n
    return None


def _chord_frames(ton, song=None):
    """Chord labels (with 7ths, e.g. "A#m7"; "N" = none) every 2048 samples (~46 ms) of a tonal stem, and their
    times (chords.read, Andy 2026-12-16: the 7ths reader won 34 of 35 expert-checked songs). Cached per file."""
    import numpy as np
    import chords as CH
    chart = chart_of(song if song is not None else _song_of_ton(ton))
    key = (str(ton), Path(ton).stat().st_mtime if Path(ton).exists() else None, chart)
    if key in _CHORD_CACHE:
        return _CHORD_CACHE[key]
    # a song with a Chordonomicon chart is read favouring the chart's chords (chords.read_with_chart); the saved
    # reading carries the chart so a new or changed chart reads again
    name = f"chords{CH.VERSION}" + ("c" if chart else "")
    seen = _saved(ton, name)
    if seen is not None and "ch" in seen and (not chart or str(seen.get("chart", "")) == chart):
        _CHORD_CACHE.clear()
        _CHORD_CACHE[key] = ([str(c) for c in seen["ch"]], np.asarray(seen["t"], float))
        if chart and "info" in seen:
            CHART_INFO[str(ton)] = json.loads(str(seen["info"]))
        return _CHORD_CACHE[key]
    if chart:
        ch, t, info = CH.read_with_chart(ton, chart)
        CHART_INFO[str(ton)] = info
        _save_heard(ton, name, {"ch": np.array([str(c) for c in ch]), "t": np.asarray(t, float),
                                "chart": np.array(chart), "info": np.array(json.dumps(info))})
    else:
        ch, t = CH.read(ton)
        _save_heard(ton, name, {"ch": np.array([str(c) for c in ch]), "t": np.asarray(t, float)})
    _CHORD_CACHE.clear()
    _CHORD_CACHE[key] = (list(ch), np.asarray(t, float))
    return _CHORD_CACHE[key]


def _chord_phase(song: Path, beats):
    """Andy 2026-12-12 06:45: chords change on the 1. Which beat of 4 the song's chord changes land on (a change =
    the beat's chord differs from the beat before and holds on the next beat), when one phase clearly beats the one
    2 beats away (the beat finder's usual half-bar mistake). None without Essentia, a tonal stem or a clear answer."""
    import numpy as np
    ton = stem_path(song, "ton")
    if not ton or not DROP_CHORD_PHASE:
        return None
    try:
        ch, t = _chord_frames(ton)
    except Exception:  # noqa: BLE001
        return None
    import chords as CH
    b = np.asarray(beats, float)
    lab = [CH.triad(CH.chord_at(ch, t, b[i], b[i + 1])) for i in range(len(b) - 1)]  # 7ths count as their triad
    votes = np.zeros(4)
    for i in range(1, len(lab) - 1):
        if lab[i] and lab[i - 1] and lab[i] != lab[i - 1] and lab[i + 1] == lab[i]:
            votes[i % 4] += 1
    p = int(np.argmax(votes))
    return p if votes[p] >= 8 and votes[p] >= 1.4 * votes[(p + 2) % 4] else None


def _chords_fn(song: Path):
    """The chord reader on the tonal stem (Andy 2026-12-12 06:37; 7ths reader 2026-12-16): returns bar_t -> (n, 24)
    one-hot of each bar's majority chord (root from A * 2 + minor; 7ths count as their major/minor triad). None when Essentia isn't installed or there's no tonal stem."""
    ton = stem_path(song, "ton")
    if not ton:
        return None
    try:
        import essentia.standard as es
    except Exception:  # noqa: BLE001
        return None
    import numpy as np

    def fn(bar_t):
        import chords as CH
        ch, t = _chord_frames(ton)
        bt = np.asarray(bar_t, float)
        out = np.zeros((len(bt) - 1, 24))
        for j in range(len(bt) - 1):
            tr = CH.triad(CH.chord_at(ch, t, bt[j], bt[j + 1]))
            if tr:  # same layout as before: (root counted from A) * 2 + minor
                out[j, ((tr[0] - 9) % 12) * 2 + (tr[1] == "min")] = 1
        return out
    return fn


def find_after_confirm(song: Path, moved: bool = False, recut: bool = True) -> list:
    """On Confirm (ADR 0076 items 8-11): re-check the fills on the final grid (Andy's own regions win), find or keep
    tonA/tonB, pin each kept fill's first hit and both ends of each loop on the full song's warp (stems inherit it),
    then cut every region showing: one file per fill type, named by fills.fill_tag, and the two loops. Returns flags."""
    import fills as FL
    m = mark_of(song)
    if not m.get("confirmed"):
        return []
    flags = []
    try:  # the loops first: their ends are pins too
        if LOOP12:
            flags = cut_sections(song, moved=moved, find_only=True)
    except Exception as e:  # noqa: BLE001
        _log(f"{song.name}: loop1/loop2 skipped ({e})")
    m = mark_of(song)
    found = []
    try:
        if m.get("drop") is not None and stem_path(song, "drm"):
            if m.get("parts") is None:
                try:
                    song_parts(path_to_rel(song))
                except Exception as e:  # noqa: BLE001
                    _log(f"{song.name}: parts not found ({e})")
            b, d, _ = beats_for(song)
            found = FL.find(song, b, d, float(m["drop"]), pickup_t=m.get("pickup_time") if PICKUP else None, part_starts=part_times(song))
    except Exception as e:  # noqa: BLE001
        _log(f"{song.name}: fill finder skipped ({e})")
    mine = [f for f in (m.get("fills") or []) if f.get("by") == "andy"]
    keep = FL.merge([dict(f, by="app") for f in found], mine)
    save_mark(song, fills=keep + [f for f in mine if f.get("removed")], fill_checked=True)
    try:
        n = FL.add_pins(song, FL.pins(song, keep, {k: m.get(k) for k in SEC_TAGS}))
        if n:
            _log(f"{song.name}: {n} warp marker{'s' if n != 1 else ''} pinned on fills/loops")
            clips(song, folder_answers(song.parent))  # the stems take the full song's new map
    except Exception as e:  # noqa: BLE001
        _log(f"{song.name}: fill/loop pins skipped ({e})")
    if CUT_ON_CONFIRM:
        cut_regions(song)
    return flags


# Andy 2026-12-13 18:19 (auto-markers.md): NO fill or loop files are cut on Confirm any more. Confirmed songs with the
# app's fills or loops go in "Fills to check" / "Loops to check"; once they're checked ONE button cuts them all.
CUT_ON_CONFIRM = False


def dedupe_parts(parts) -> list:
    """Parts in beat order, one per beat: where two share a beat (a blank left on a named part's start, Dec 15),
    a named one wins over a blank, then his over the app's, then the later one."""
    out = []
    for p in sorted([p for p in (parts or []) if p.get("b") is not None], key=lambda p: float(p["b"])):
        if out and abs(float(out[-1]["b"]) - float(p["b"])) < 0.01:
            q = out[-1]
            rank = lambda r: (bool(r.get("name")), r.get("by") == "andy")  # noqa: E731
            if rank(p) >= rank(q):
                out[-1] = p
            continue
        out.append(p)
    return out


def parts_marked(parts) -> tuple:
    """Andy 06:55 Dec 15: in Learn, only the parts he marks matter. Returns (his parts, spans that don't count).
    His = named parts he set (by "andy"; old answers saved before parts carried "by" count whole). Blank spaces,
    the app's parts he left alone, and anything before his first part are "not important": a finder's guess
    there is neither right nor wrong."""
    ps = dedupe_parts(parts)
    old = not any("by" in p for p in ps)
    mine = lambda p: bool(p.get("name")) and (old or p.get("by") == "andy")  # noqa: E731
    his = [{"b": float(p["b"]), "name": p["name"]} for p in ps if mine(p)]
    skip = [(-1e9, float(his[0]["b"]) if his else 1e9)]
    for i, p in enumerate(ps):
        if not mine(p):
            skip.append((float(p["b"]), float(ps[i + 1]["b"]) if i + 1 < len(ps) else 1e9))
    return his, skip


def in_skip(b: float, skip) -> bool:
    return any(a - 0.01 <= float(b) < z - 0.01 for a, z in skip)


def parts_match(guess, answer) -> bool:
    """The app's parts are right when they match every part he marked, ignoring what it put where he marked nothing."""
    his, skip = parts_marked(answer)
    g = sorted([{"b": float(p["b"]), "name": p.get("name")} for p in (guess or []) if p.get("b") is not None and not in_skip(p["b"], skip)], key=lambda p: p["b"])
    return len(g) == len(his) and all(abs(p["b"] - q["b"]) <= 0.25 and p["name"] == q["name"] for p, q in zip(g, his))


def intro_part_t(song: Path, m: dict | None = None):
    """Andy 07:36 Dec 16: the Intro is just a part. Its start in seconds (before or after the Groove), from his parts
    and the full song's warp; None when the song has no Intro part."""
    import numpy as np
    m = mark_of(song) if m is None else m
    ip = next((p for p in (m.get("parts") or []) if p.get("name") == "Intro"), None)
    mk = (read_asd(song) or {}).get("markers") or []
    if ip is None or len(mk) < 2:
        return None
    mb, ms = np.array([x[0] for x in mk], float), np.array([x[1] for x in mk], float)
    b = float(ip["b"])
    if b < mb[0]:
        return float(ms[0] + (b - mb[0]) * (ms[1] - ms[0]) / (mb[1] - mb[0]))
    return float(np.interp(b, mb, ms))


def part_times(song: Path) -> list | None:
    """The song's part starts in seconds (from its parts and the full song's warp), or None when it has no parts."""
    import numpy as np
    ps = mark_of(song).get("parts")
    g = read_asd(song) or {}
    mk = g.get("markers") or []
    if not ps or len(mk) < 2:
        return None
    mb, ms = np.array([x[0] for x in mk], float), np.array([x[1] for x in mk], float)
    return [float(np.interp(float(p["b"]), mb, ms)) for p in ps if float(p["b"]) > 0]


def _rename_outros(s: Path, m: dict) -> list:
    """Andy 2026-12-14 00:21 local: no Outro part type any more; an old Outro becomes Chorus when it's sung, else
    Instrumental (vocal level per bar from parts.bar_features; no vocal stem = Instrumental). Saved once, history kept."""
    import parts as PT
    ps = [dict(p) for p in m["parts"]]
    N = bar_len(s)
    B = None
    try:
        b, _, _ = beats_for(s)
        B = PT.bar_features(s, b, float(m["drop"])) if m.get("drop") is not None else None
    except Exception:  # noqa: BLE001
        B = None
    vox = B.get("vox") if B else None
    for i, p in enumerate(ps):
        if p.get("name") != "Outro":
            continue
        a = int(B["drop"] + round(float(p["b"]) / N)) if B else 0
        z = int(B["drop"] + round(float(ps[i + 1]["b"]) / N)) if B and i + 1 < len(ps) else (len(vox) if vox is not None else 0)
        sung = vox is not None and z > a and float((vox[max(0, a):z] >= PT.SUNG).mean()) >= 0.5
        p["name"] = "Chorus" if sung else "Instrumental"
    with LOCK:
        _nb().update(s, by="app", why="parts: old Outro renamed", parts=ps)
    return ps


def song_parts(rel: str, again: bool = False) -> dict:
    """The song's parts (Andy 18:23-18:58): his own when he set them, else the app's guess (worked out once, kept in
    marks "parts" as [{b: beats from the 1.1.1, name}], and kept as the app's guess for scoring)."""
    s = rel_to_path(rel)
    m = mark_of(s)
    if m.get("parts") is not None and not again:
        if any(p.get("name") == "Outro" for p in m["parts"]):
            m["parts"] = _rename_outros(s, m)
        return {"parts": m["parts"], "by": "andy" if m.get("parts_by_andy") else "app"}
    if m.get("drop") is None or not has_warp(s):
        return {"parts": [], "by": None}
    import parts as PT
    b, _, _ = beats_for(s)
    sec = m.get("section")
    sec_t = sec[1] if isinstance(sec, list) else sec
    it = m.get("intro_time") if m.get("intro") not in (None, "none", "pickup") else None
    P = PT.find(s, b, float(m["drop"]), section_t=sec_t, intro_t=it)
    N = bar_len(s)
    out = [{"b": float(p["rel_bar"] * N), "name": p["name"]} for p in P]
    if isinstance(sec, list):  # the part after 1.1.1 sits exactly on his Section
        nxt = next((p for p in out if p["b"] > 0), None)
        if nxt and abs(nxt["b"] - float(sec[0])) <= N:
            nxt["b"] = float(sec[0])
    g = dict(m.get("app_guess") or {})
    g["parts"] = out
    with LOCK:  # the app's own guess, even when opening the song in the page asked for it (history said "andy")
        _nb().update(s, by="app", why="parts: app guess on open", parts=out, parts_by_andy=False, app_guess=g)
    return {"parts": out, "by": "app"}


def cut_regions(song: Path) -> None:
    """Cut the song's fill files and loop1/loop2 files from its kept regions (what Confirm used to do)."""
    m = mark_of(song)
    keep = [f for f in (m.get("fills") or []) if not f.get("removed")]
    try:
        cut_fills(song, keep)
    except Exception as e:  # noqa: BLE001
        _log(f"{song.name}: fill cuts skipped ({e})")
    try:
        if LOOP12:
            cut_sections(song, keep_spans=True)
    except Exception as e:  # noqa: BLE001
        _log(f"{song.name}: loop1/loop2 cut skipped ({e})")
    try:
        cut_part_loops(song)
    except Exception as e:  # noqa: BLE001
        _log(f"{song.name}: part loop cuts skipped ({e})")
    save_mark(song, cut_at=time.strftime("%Y-%m-%d %H:%M"))


LOOP_STEMS = ("ful", "drm", "ton", "vox")


def _safe_part(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9 \-]", "", str(name or "")).strip() or "Part"


def cut_part_loops(song: Path) -> list:
    """Push 2 design (Andy 2026-12-13 22:40): a loop per part per stem (marks.loops [{b, bars, stem, part}], beats
    from the 1.1.1). Each is cut from ITS row's stem, e.g. "<name> (drm Chorus 1).flac", with the full song's warp
    map cut to the piece and that stem's clip settings, looping its bars. Files of loops that were removed go."""
    import soundfile as sf
    import numpy as np
    g = read_asd(song)
    m = mark_of(song)
    if not g or len(g.get("markers") or []) < 2 or not m.get("confirmed"):
        return []
    mk_full = g["markers"]
    bs = np.array([x[0] for x in mk_full], float); ts = np.array([x[1] for x in mk_full], float)

    def time_at(b):
        if b <= bs[0]:
            return ts[0] + (b - bs[0]) * (ts[1] - ts[0]) / (bs[1] - bs[0])
        if b >= bs[-1]:
            return ts[-1] + (b - bs[-1]) * (ts[-1] - ts[-2]) / (bs[-1] - bs[-2])
        return float(np.interp(b, bs, ts))
    made, keep = [], set()
    for lp in m.get("loops") or []:
        typ = lp.get("stem")
        src = song if typ == "ful" else stem_path(song, typ)
        if typ not in LOOP_STEMS or not src or lp.get("b") is None:
            continue
        b0 = float(lp["b"]); b1 = b0 + 4 * max(1, int(round(float(lp.get("bars") or 8))))
        a, b = time_at(b0), time_at(b1)
        info = sf.info(str(src))
        if a < 0 or b > info.duration + 0.05:
            continue
        y, sr = sf.read(str(src), start=int(a * info.samplerate), stop=int(b * info.samplerate), always_2d=True)
        out_dir = (stem_path(song, "ton") or stem_path(song, "drm") or src).parent  # beside the stems, never among the songs
        dest = out_dir / f"{base_name(song)} ({typ} {_safe_part(lp.get('part'))}).flac"
        keep.add(dest.name)
        sf.write(str(dest), y, sr, subtype="PCM_24", format="FLAC")
        asd = dest.with_name(dest.name + ".asd")
        if asd.exists():
            asd.unlink()
        mk, _ = _fp().derive_markers(mk_full, a, b, a)
        clip = {**clip_settings(song.parent, song.stem, typ), "loop_on": True, "loop_start_beat": mk[0][0], "loop_end_beat": mk[-1][0]}
        _fp().write_one(dest, mk, "Beats" if typ == "drm" else "ComplexPro", mk[0][0], mk[-1][0], clip=clip)
        _ledger_mark(song, str(dest.relative_to(song.parent)), asd)
        made.append(dest.name)
    for old in m.get("loops_cut") or []:  # loops Andy removed since the last cut: their files go
        if old not in keep:
            for d in {song.parent, *(p.parent for p in [stem_path(song, t) for t in ("drm", "ton", "vox")] if p)}:
                for f in (d / old, d / (old + ".asd")):
                    if f.exists():
                        f.unlink()
    save_mark(song, loops_cut=sorted(keep))
    return made


def regions_open(m: dict) -> tuple:
    """(fills still to check, loops still to check) for a confirmed song."""
    if not m or not m.get("confirmed"):
        return False, False
    fo = any(f.get("by") != "andy" and not f.get("removed") for f in (m.get("fills") or [])) and not m.get("fills_ok")
    lo = LOOP12 and bool(m.get("secA") or m.get("secB")) and not m.get("loops_ok") and not m.get("sec_by_andy")
    return fo, lo


def set_checked(rel: str, what: str, on: bool = True) -> dict:
    """Andy checked a confirmed song's fills or loops ("Fills to check" / "Loops to check")."""
    if what not in ("fills", "loops"):
        raise ValueError("what must be fills or loops")
    s = rel_to_path(rel)
    save_mark(s, **{f"{what}_ok": bool(on)})
    if what == "fills" and on:
        try:
            import earn
            import numpy as np
            x = next((y for y in tray() if y["rel"] == rel), {"rel": rel})
            b, _, _ = beats_for(s)
            earn.score_fills(x, s, float(np.median(np.diff(b))) if len(b) > 2 else 0.5)
        except Exception as e:  # noqa: BLE001
            _log(f"{s.name}: fill score not kept ({e})")
    return {"ok": True}


def cut_start(prefix: str = "") -> dict:
    """The one button: cut fill and loop files for every confirmed song in the folder whose fills and loops are
    checked (or it has none). Background job like the key check."""
    if JOB["running"]:
        raise RuntimeError("a run is already going")
    rels = []
    for x in tray_view():
        if x.get("st") != "done" or (prefix and not x["rel"].startswith(prefix)):
            continue
        s = rel_to_path(x["rel"])
        m = mark_of(s)
        if m.get("confirmed") and not x.get("fills_open") and not x.get("loops_open") and (m.get("fills") or m.get("loops") or (LOOP12 and (m.get("secA") or m.get("secB")))):
            rels.append(x["rel"])

    def run():
        JOB.update(running=True, log=[], step="Cutting fills and loops", song="", done=0, total=len(rels), error=None, kind="cut", stop=False)
        try:
            for r in rels:
                if JOB.get("stop"):
                    _log("Cutting stopped by you")
                    break
                s = rel_to_path(r)
                JOB.update(song=s.name)
                try:
                    cut_regions(s)
                except Exception as e:  # noqa: BLE001
                    _log(f"{s.name}: not cut ({e})")
                JOB["done"] += 1
            _log(f"Cut fills and loops for {JOB['done']} songs")
        finally:
            JOB.update(running=False, stop=False)
    threading.Thread(target=run, daemon=True).start()
    return {"songs": len(rels)}


def cut_fills(song: Path, fills: list) -> list:
    """One short drum-stem file per fill type (ADR 0076): Start on the region's start (16ths), End one beat-bar past
    the 1 it lands on, with the full song's map cut to the piece. A type no longer showing loses its file. Old plain
    (fill) files are left alone (Andy 21:55)."""
    import soundfile as sf
    import fills as FL
    drm = stem_path(song, "drm")
    want = dict(FL.tags_for(fills))  # Andy 08:05 Dec 15: several fills of one type each get a file ("fill3", "fill3 2")
    olds = [t for t in FL.FILL_NAMES.values() if t not in want]
    for d in _stem_dirs(song):  # the extra ones ("fill3 2") of a type that has fewer fills now
        for f in d.glob(f"{glob.escape(base_name(song))} (fill* *).flac"):
            t = f.name[len(base_name(song)) + 2:-6]
            if t.split(" ")[0] in FL.FILL_NAMES.values() and t not in want:
                olds.append(t)
    for tag in olds:
        old = stem_path(song, tag)
        for f in ([old, old.with_name(old.name + ".asd")] if old else []):
            if f.exists():
                f.unlink()
    if not drm:
        return []
    info = sf.info(str(drm))
    out = []
    for tag, f in want.items():
        sp = fill_span(song, f["t"])
        if not sp:
            continue
        _, _, a, b, mk_full = sp
        y, sr = sf.read(str(drm), start=max(0, int(a * info.samplerate)), stop=int(b * info.samplerate), always_2d=True)
        dest = stems_dir(song) / f"{base_name(song)} ({tag}).flac"
        dest.parent.mkdir(exist_ok=True)
        sf.write(str(dest), y, sr, subtype="PCM_24", format="FLAC")
        asd = dest.with_name(dest.name + ".asd")
        if asd.exists():
            asd.unlink()
        mk, _ = _fp().derive_markers(mk_full, a, b, a)
        if len(mk) < 2:
            continue
        _fp().write_one(dest, mk, "Beats", mk[0][0], mk[-1][0], detect={"delta": 0.005, "gap_ms": 20.0, "k": 4},
                        clip={**clip_settings(song.parent, song.stem, "fill"), "loop_start_beat": mk[0][0], "loop_end_beat": mk[-1][0]})
        _ledger_mark(song, "Stems/" + dest.name, asd)
        out.append(dest)
    tray_update(path_to_rel(song), fill_pending=False)
    return out


def find_loops(song: Path, markers, bars: int) -> dict:
    """loop1/loop2 starts: the learned finder (loops.py) once Andy has used a loop lesson, else the old one."""
    import loops
    m = mark_of(song)
    if m.get("parts") and m.get("drop") is not None:  # Andy 18:57: loops from two different parts
        try:
            import parts as PT
            b, _, _ = beats_for(song)
            ka, kb = PT.loops_from_parts(song, b, float(m["drop"]), m["parts"], bars)
            if ka is not None:
                return {"sure": True, "gap": 0.0, "a": (ka, ka + 4.0 * bars), "b": (kb, kb + 4.0 * bars) if kb is not None else None,
                        "how": "parts", "why": "from two different parts"}
        except Exception as e:  # noqa: BLE001
            _log(f"{song.name}: loops from parts skipped ({e})")
    w = loops.current(song)
    if w.get("on"):
        try:
            r = loops.find(song, markers, bars, w)
            if r.get("sure"):
                return r
        except Exception as e:  # noqa: BLE001
            _log(f"{song.name}: learned loop finder skipped ({e})")
    import soundfile as sf
    import sections
    y, sr = sf.read(str(song), always_2d=True)
    return sections.find(y, sr, markers, bars, stem_levels=_stem_levels_fn(song), chords=_chords_fn(song))


def cut_sections(song: Path, moved: bool = False, find_only: bool = False, keep_spans: bool = False) -> list:
    """(tonA)/(tonB) loop files (ADR 0073, Andy 2026-12-12): N bars (setting sectionBars, default 8) of the tonal stem
    from the song's calmer and busiest sections, found from the full song (sections.find) on its warp map. Each
    file gets the full song's map cut to the piece and the (ton) clip settings, looping its N bars. Boxes Andy moved
    (marks secA/secB, in beats from the 1.1.1, sec_by_andy) are kept. Too-alike parts: no cut, one flag."""
    import soundfile as sf
    import sections
    s = settings(song.parent)
    ton = stem_path(song, "ton")
    g = read_asd(song)
    if s.get("sections", "On") != "On" or not ton or not g or len(g.get("markers") or []) < 2:
        return []
    bars = max(1, int(s.get("sectionBars", 8) or 8))
    m = mark_of(song)
    mk_full = g["markers"]
    if moved or keep_spans or m.get("sec_by_andy"):
        spans = {k: m.get(k) for k in SEC_TAGS}
        if moved:
            save_mark(song, sec_by_andy=True)
        flag = []
    else:
        r = find_loops(song, mk_full, bars)
        if not r.get("sure"):
            for k, tag in SEC_TAGS.items():  # an earlier cut would now disagree with the flag: take it away
                old = stem_path(song, tag)
                for f in ([old, old.with_name(old.name + ".asd")] if old else []):
                    if f.exists():
                        f.unlink()
            save_mark(song, secA=None, secB=None, sec_gap=r.get("gap"))
            return [f"loop1/loop2: {r['why']}"] if r.get("gap") is not None else []  # flag only too-alike parts, not short songs
        spans = {"secA": [r["a"][0], r["a"][0] + 4 * bars], "secB": [r["b"][0], r["b"][0] + 4 * bars] if r.get("b") else None}
        save_mark(song, **spans, sec_gap=r["gap"])
        flag = []
    if find_only or not mark_of(song).get("confirmed"):
        return flag  # Andy 2026-12-12 03:17: files are cut only once the song's grid is confirmed (Save/Confirm)
    import numpy as np
    bs = np.array([x[0] for x in mk_full], float); ts = np.array([x[1] for x in mk_full], float)

    def time_at(b):
        if b <= bs[0]:
            return ts[0] + (b - bs[0]) * (ts[1] - ts[0]) / (bs[1] - bs[0])
        if b >= bs[-1]:
            return ts[-1] + (b - bs[-1]) * (ts[-1] - ts[-2]) / (bs[-1] - bs[-2])
        return float(np.interp(b, bs, ts))
    info = sf.info(str(ton))
    for k, tag in SEC_TAGS.items():
        sp = spans.get(k)
        if not sp:
            old = stem_path(song, tag)  # Andy removed the box in teach mode: take the old cut away
            for f in ([old, old.with_name(old.name + ".asd")] if old else []):
                if f.exists():
                    f.unlink()
            continue
        b0 = float(sp[0])  # always whole bars, so it loops; a box Andy stretched keeps its own length (teach mode)
        b1 = b0 + (max(4.0, round((float(sp[1]) - b0) / 4) * 4) if len(sp) > 1 and sp[1] is not None else 4 * bars)
        a, b = time_at(b0), time_at(b1)
        if a < 0 or b > info.duration + 0.05:
            continue
        y, sr = sf.read(str(ton), start=int(a * info.samplerate), stop=int(b * info.samplerate), always_2d=True)
        dest = ton.parent / f"{base_name(song)} ({tag}).flac"  # next to the (ton) it's cut from
        sf.write(str(dest), y, sr, subtype="PCM_24", format="FLAC")
        asd = dest.with_name(dest.name + ".asd")
        if asd.exists():
            asd.unlink()
        mk, _ = _fp().derive_markers(mk_full, a, b, a)
        clip = {**clip_settings(song.parent, song.stem, "ton"), "loop_on": True,
                "loop_start_beat": mk[0][0], "loop_end_beat": mk[-1][0]}
        _fp().write_one(dest, mk, "ComplexPro", mk[0][0], mk[-1][0], clip=clip)
        _ledger_mark(song, str(dest.relative_to(song.parent)), asd)
        oldf = ton.parent / f"{base_name(song)} ({OLD_LOOP_TAG[tag]}).flac"  # the same loop cut before the rename
        for f in (oldf, oldf.with_name(oldf.name + ".asd")):
            if f.exists():
                f.unlink()
    return flag


def easy_score(prefix: str = "") -> dict:
    """Andy 2026-12-12 19:31-19:38 (speed review): how often Easy was right, against the songs he marked himself:
    an Easy song counts as right when the app's Drop (its first choice) is within a third of a beat of his answer."""
    import numpy as np
    ans = answer_key()
    n = m = 0
    for x in tray():
        a = ans.get(x["rel"])
        if x.get("pile") != "easy" or not a or a.get("drop") is None or not x.get("choices") \
                or (prefix and not x["rel"].startswith(prefix)):
            continue
        tol = 0.15
        try:
            c = _cached_beats(rel_to_path(x["rel"]))
            if c is not None and len(c[0]) > 2:
                tol = min(0.15, 0.33 * float(np.median(np.diff(c[0]))))
        except Exception:  # noqa: BLE001
            pass
        m += 1
        n += abs(float(x["choices"][0]) - float(a["drop"])) <= tol
    return {"right": n, "of": m}


def confirm_easy(rels):
    """Andy 2026-12-12 08:27: one button confirms every Easy song he has skimmed (fills and tonA/tonB get cut)."""
    def run():
        n = 0
        for r in rels:
            try:
                save_song(r, {}, bulk=True)
                tray_update(r, bulk=True)  # remembered so these can be sent back to Skim easy (Andy 2026-12-14)
                n += 1
            except Exception as e:  # noqa: BLE001
                _log(f"Confirm all Easy: {Path(r).name} skipped ({e})")
        _log(f"Confirmed {n} Easy song{'s' if n != 1 else ''}")
    threading.Thread(target=run, daemon=True).start()
    return {"n": len(rels)}


def easy_redo(prefix: str = "", dry: bool = False, undo: str | None = None) -> dict:
    """Andy 2026-12-14 02:10: songs passed with Confirm all go back into Skim easy (not reviewed, unlocked), so he can
    check them one by one and teach with them. Nothing on the songs changes. Bulk = flagged by confirm_easy, or (older
    ones) an Easy song that's reviewed but not in the answer key. Undo puts the same songs back as they were."""
    udir = STATE / "undo" / "easy-redo"
    if undo:
        rels = _read(udir / f"{undo}.json", [])
        for r in rels:
            tray_update(r, reviewed=True, bulk=True)
            try:
                set_lock(r, True)
            except Exception:  # noqa: BLE001
                pass
        return {"n": len(rels), "undone": undo}
    ans = answer_key()
    rels = [x["rel"] for x in tray() if x["rel"].startswith(prefix) and x.get("st") == "done" and x.get("reviewed")
            and x.get("pile") in (None, "easy") and not x.get("flags")
            and (x.get("bulk") or x["rel"] not in ans)]
    if dry:
        return {"n": len(rels), "rels": rels}  # the Learn panel's Confirm tab lists them (Andy 06:32 Dec 15)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    udir.mkdir(parents=True, exist_ok=True)
    _write(udir / f"{stamp}.json", rels)
    for r in rels:
        tray_update(r, reviewed=False, bulk=None)
        try:
            set_lock(r, False)
        except Exception as e:  # noqa: BLE001
            _log(f"{Path(r).name}: not unlocked ({e})")
    _log(f"Sent {len(rels)} Confirm-all song{'s' if len(rels) != 1 else ''} back to Skim easy (undo {stamp})")
    return {"n": len(rels), "stamp": stamp}


def _judge_listen(sp: str) -> dict:
    """Worker: what today's finders hear on a song that's already done (beats from the cache, nothing written)."""
    out = _analyze_song(sp, True, keys_too=False)
    return out


def judge_piles(rels=None, par=None, prefix=None, force=False):
    """Andy 2026-12-12 11:30: put songs finished before the piles existed into Easy / Check / Hard without
    touching their warps, Drops or Sections. Today's finders listen again; where they'd pick another Drop
    it becomes a choice to tap. Runs in the background, `parallel` songs at once."""
    if JOB["running"]:
        return {"error": "a job is running"}
    todo = []
    for x in tray():
        if x.get("st") != "done" or x.get("reviewed") or (x.get("pile") and not force):
            continue
        if rels and x["rel"] not in rels:
            continue
        if prefix and not x["rel"].startswith(prefix):
            continue
        p = rel_to_path(x["rel"])
        m = mark_of(p)
        if m.get("confirmed") or m.get("locked") or m.get("drop") is None or not p.is_file():
            continue
        todo.append((x, p, m))
    if not todo:
        return {"n": 0}
    par = par or max(1, min(6, int(settings().get("parallel", 2))))
    JOB.update(running=True, kind="judge", step="Sorting into piles", song="", done=0, total=len(todo), error=None, stop=False)

    def finish(x, p, m, pre):
        import numpy as np
        b = pre["b"] if pre else beats_for(p)[0]
        sec = m.get("section")
        sec = sec[1] if isinstance(sec, list) else sec
        seen = {}
        # songs from before the piles were found by older finders, so judge them by what TODAY's finders hear:
        # no groove today -> Hard; today's groove pick elsewhere -> Check with it as choice B
        how = "groove finder"
        if pre:
            seen = dict(pre.get("seen") or {})
            seen["vocal"] = pre.get("vocal")
            seen["fills"] = pre.get("fills")
            _save_fill_guesses(p, pre.get("fills"))
            how = pre.get("how") or how
            if how == "groove finder":
                seen["new"] = float(pre["t"])
            if sec is None:
                sec = pre.get("sec")  # older songs never got a Section; judge by whether today's finder hears one
                SECTION_SEEN[str(p)] = dict(pre.get("sec_clues") or {})
        DROP_SEEN[str(p)] = seen
        # Drop flags from the older finders ("no clear 1.1.1", "finders disagree on the 1.1.1") are replaced by today's
        # finders' verdict above; tempo, key and stem flags still count
        old = [f for f in (x.get("flags") or []) if "drop" not in f.lower() and "1.1.1" not in f and "the one" not in f.lower() and "groove" not in f.lower()]
        # Andy 2026-12-12 13:20: judge with TODAY's finders only. The vote's pick is choice A; the saved warp's Drop
        # (from an older finder) is not a vote. When it sits elsewhere it's shown as a choice and noted.
        saved = float(m["drop"])
        t = float(pre.get("voted", pre.get("t", saved))) if pre else saved
        if pre and pre.get("sec") is not None and m.get("section") is None:
            sec = pre["sec"]
        pile = drop_pile(p, np.asarray(b, float), t, how if how != "groove finder" else "groove finder", old, sec)
        bb = np.asarray(b, float)
        beat = float(np.median(np.diff(bb))) if len(bb) > 2 else 0.5
        if abs(saved - t) > 0.5 * beat:
            if all(abs(saved - c) > 0.5 * beat for c in pile["choices"]):
                pile["choices"] = (pile["choices"][:2] + [round(saved, 3)])[:3]
            nb = max(1, round(abs(saved - t) / beat))
            pile["pile_why"] = list(pile["pile_why"]) + [f"saved warp's Groove is {nb} beat{'s' if nb != 1 else ''} from today's pick"]
            pile["saved_off"] = round(saved - t, 3)
            if pile["pile"] == "easy":
                pile["pile"] = "check"
        else:
            pile["saved_off"] = 0.0
        tray_update(x["rel"], **pile)
        JOB["done"] += 1

    def run():
        from concurrent.futures import wait, FIRST_COMPLETED
        n = {"easy": 0, "check": 0, "hard": 0}
        try:
            with _pool(par) as ex:
                queue_, futs = list(todo), {}
                while (queue_ and not JOB.get("stop")) or futs:
                    if JOB.get("stop"):  # stop right away: songs not judged yet keep their old pile
                        _stop_pool(ex)
                        futs.clear()
                        break
                    while queue_ and not JOB.get("stop") and len(futs) < par and _room_for(len(futs)):
                        x, p, m = queue_.pop(0)
                        futs[ex.submit(_judge_listen, str(p))] = (x, p, m)
                    done, _ = wait(list(futs), timeout=5, return_when=FIRST_COMPLETED)
                    for fu in done:
                        x, p, m = futs.pop(fu)
                        JOB.update(song=p.stem)
                        try:
                            pre = fu.result()
                        except Exception as e:  # noqa: BLE001
                            _log(f"{p.name}: sort listened badly ({str(e)[:100]}); judged from its flags")
                            pre = None
                        try:
                            finish(x, p, m, pre)
                        except Exception as e:  # noqa: BLE001
                            _log(f"{p.name}: not sorted ({e})")
            for x in tray():
                if x.get("pile") and any(x["rel"] == t[0]["rel"] for t in todo):
                    n[x["pile"]] = n.get(x["pile"], 0) + 1
            _log(f"Sorted {sum(n.values())} earlier songs: {n['easy']} Easy, {n['check']} Check, {n['hard']} Hard")
        except Exception as e:  # noqa: BLE001
            JOB["error"] = str(e)
            _log(f"sorting stopped: {e}")
        finally:
            JOB.update(running=False, step="", song="", stop=False)
    threading.Thread(target=run, daemon=True).start()
    return {"n": len(todo)}


def tray_flags_clear(rel):
    # reviewed_at: when it was confirmed, so the Export step lists the oldest first (Andy 2026-12-15 04:37)
    tray_update(rel, flags=[], reviewed=True, reviewed_at=time.time())


# ---------- the batch ----------
JOB = {"running": False, "log": [], "step": "", "song": "", "done": 0, "total": 0, "error": None, "kind": "", "stop": False}


def stop_job():
    """Andy 2026-12-13 02:07: the ✕ on a running job stops RIGHT AWAY. Listening in progress is thrown away (it has
    written nothing yet) and those songs go back to Waiting; a file being written is finished first, so nothing is
    left half written; Start picks the rest up. Export can't be
    stopped halfway (a half-renamed batch is worse than waiting a minute)."""
    if not JOB["running"]:
        return {"ok": False, "why": "nothing running"}
    JOB["step"] = "Stopping"
    if JOB.get("kind") == "export":
        return {"ok": False, "why": "an export finishes on its own (renaming halfway would mix old and new names)"}
    JOB["stop"] = True
    _log("Stopping: songs not finished go back to Waiting")
    return {"ok": True}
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


RESUME = STATE / "job-resume.json"
_AWAKE = {"p": None}
TEACH_MIN = 20  # groups smaller than this run on the folder's numbers without waiting to be taught
SPLIT_CHUNK = 20  # songs per Modal run, so splitting starts as soon as the first songs pass Check
WATCHDOG_S = 6 * 60  # no new stem and no Modal output for this long -> restart the split (old runner's rule)


def _keep_awake(on: bool):
    """Fix 1 (Andy 2026-12-11, pipeline map): the Mac stays awake while a run goes. caffeinate also ends with this
    server, so a crash never leaves the Mac awake forever."""
    p = _AWAKE["p"]
    if on and (p is None or p.poll() is not None) and shutil.which("caffeinate"):
        try:
            _AWAKE["p"] = subprocess.Popen(["caffeinate", "-dims", "-w", str(os.getpid())])
        except OSError:
            pass
    if not on and p is not None and p.poll() is None:
        p.terminate()
        _AWAKE["p"] = None


def on_battery() -> bool:
    try:
        return "Battery Power" in subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return False


def _battery_watch():
    warned = False
    while JOB["running"]:
        b = on_battery()
        JOB["battery"] = b
        if b and not warned:
            _log("WARNING: the Mac is on battery. Plug it in: the run stops if the battery dies (it picks up again on restart).")
        warned = b
        time.sleep(60)


WATCH = {"waiting_key": [], "at": 0}
WATCH_EVERY = 60


def watching() -> list:
    return settings().get("watch") or []


def set_watch(rel: str, on: bool):
    """ADR 0063 (Andy 2026-12-11): songs dropped into a watched folder (subfolders too) are added to the tray and
    the batch starts by itself when the app is idle. Songs already in the folder when watching starts are left
    alone (drag them in if wanted); songs Andy removes from the tray are never added back."""
    with LOCK:
        w = [x for x in watching() if x != rel]
        if on:
            w.append(rel)
            seen = set(_read(STATE / "watch-seen.json", []))
            seen.update(songs_under(rel))
            _write(STATE / "watch-seen.json", sorted(seen))
        save_settings({"watch": w})
    return watch_state()


def watch_state():
    return {"folders": watching(), "home": settings().get("home", ""), "waiting_key": WATCH["waiting_key"], "at": WATCH["at"]}


def export_batch(rels=None):
    """The Export tab's batch (Andy 2026-12-15 18:45): kept here, not in one browser, so it's the same in any window.
    rels=None reads it; a list replaces it."""
    f = STATE / "export-batch.json"
    if rels is not None:
        rels = [str(r) for r in rels if isinstance(r, str)]
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(rels))
        tmp.replace(f)
        return {"rels": rels}
    try:
        return {"rels": [r for r in json.loads(f.read_text()) if isinstance(r, str)]}
    except (OSError, ValueError):
        return {"rels": []}


def pick_home():
    """Andy 2026-12-15 17:42 (thread "Make the bottom panel follow the left bar"): one button sets the folder the app
    watches, with the Mac's own folder picker. The song list's path starts there. It must sit inside the library root,
    because every song, answer and notebook is keyed by its path under the root."""
    if sys.platform != "darwin":
        raise RuntimeError("The folder picker only works on the Mac.")
    script = f'POSIX path of (choose folder with prompt "Pick the folder the app watches" default location POSIX file "{ROOT}")'
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        return {"cancelled": True, **watch_state()}
    p = Path(r.stdout.strip()).resolve()
    try:
        rel = "" if p == ROOT.resolve() else str(p.relative_to(ROOT.resolve()))
    except ValueError:
        raise RuntimeError(f"Pick a folder inside {ROOT.name}: {p.name} is outside it.")
    for w in watching():
        if w != rel:
            set_watch(w, False)
    set_watch(rel, True)
    save_settings({"home": rel})
    return watch_state()


def reveal(rel: str):
    """Show a song in Finder (Problems: Damaged files)."""
    p = rel_to_path(rel)
    if sys.platform != "darwin":
        raise RuntimeError("Show in Finder only works on the Mac.")
    subprocess.run(["open", "-R", str(p)], timeout=20)
    return {"ok": True}


def watch_scan(sizes: dict):
    """One look at the watched folders. A new song is added once its size holds still for a scan (still copying
    otherwise) and its name has the Mixed In Key key; until then it waits, listed as waiting for a key."""
    folders = watching()
    if not folders:
        WATCH["waiting_key"] = []
        return []
    seen = set(_read(STATE / "watch-seen.json", []))
    have = {x["rel"] for x in tray()}
    add, nokey = [], []
    for w in folders:
        if not rel_to_path(w).is_dir():
            continue
        for r in songs_under(w):
            if r in seen or r in have:
                continue
            p = rel_to_path(r)
            try:
                sz = p.stat().st_size
            except OSError:
                continue
            if sizes.get(r) != sz:
                sizes[r] = sz
                continue
            if not key_of(base_name(p)):
                nokey.append(r)
                continue
            add.append(r)
    WATCH.update(waiting_key=nokey, at=time.time())
    if add:
        tray_add(add)
        with LOCK:
            seen.update(add)
            _write(STATE / "watch-seen.json", sorted(seen))
        _log(f"Watch: {len(add)} new song{'s' if len(add) > 1 else ''} added to the tray")
        if settings().get("watchStart", "On") != "Off" and not JOB["running"]:
            try:
                start_batch(_read(STATE / "last-answers.json", DEFAULT_ANSWERS))
                _log(f"Watch: started extracting {len(add)} new songs")
            except RuntimeError as e:
                _log(f"Watch: {e}")
    return add


def start_watch():
    def loop():
        sizes: dict = {}
        while True:
            try:
                watch_scan(sizes)
            except Exception as e:  # noqa: BLE001
                _log(f"Watch: scan failed ({e})")
            time.sleep(WATCH_EVERY)
    threading.Thread(target=loop, daemon=True).start()


def recover():
    """Fix 1: on server start, songs a crash or sleep left 'running'/'queued' go back to waiting, and a run that
    didn't finish starts again by itself (same answers) once the drive is back. Setting autoResume = Off stops that."""
    with LOCK:
        t = tray()
        stuck = [x for x in t if x["st"] in ("running", "queued")]
        for x in stuck:
            x["st"] = "waiting"
        if stuck:
            _save_tray(t)
    if not RESUME.exists() or settings().get("autoResume") == "Off":
        return
    a = _read(RESUME, {}).get("answers") or {}

    def later():
        for _ in range(60):  # wait up to 10 min for the 4TB to mount after a reboot
            if ROOT.exists():
                break
            time.sleep(10)
        try:
            start_batch(a)
            _log(f"Picked up the run that stopped ({len(stuck)} songs were mid-run).")
        except RuntimeError as e:
            _log(f"auto-resume: {e}")
            if "nothing waiting" in str(e):
                RESUME.unlink(missing_ok=True)
    threading.Thread(target=later, daemon=True).start()


def start_batch(answers: dict, only=None, rescan=False):
    """only: the songs to run (Andy 2026-12-12: Start runs the open folder's waiting songs, or the ticked ones).
    rescan: 'Rescan this folder' (Andy 2026-12-16): finished songs that aren't his are reset first (with an undo)."""
    if only and rescan and not JOB["running"]:
        rescan_start(only, his_too=rescan == "all")
    if only and settings().get("keepDone", "On") == "Off" and not JOB["running"]:
        redo_done(only)  # Andy 2026-12-12: setting to re-run songs that are already done
    if only:
        tray_add(only)
    with LOCK:
        if JOB["running"]:
            raise RuntimeError("a run is already going")
        todo = [x["rel"] for x in tray() if x["st"] in ("waiting", "queued", "failed") and (not only or x["rel"] in set(only))]
        if not todo:
            raise RuntimeError("nothing waiting in the tray")
        a = dict(DEFAULT_ANSWERS)
        a.update(answers or {})
        _write(STATE / "last-answers.json", a)
    if a.get("from"):  # ADR 0071: each folder in the run starts from its own copy of the chosen preset
        import tuning
        for fr in sorted({r.rsplit("/", 1)[0] for r in todo if "/" in r}):
            tuning.start_from(fr, a["from"])
    with LOCK:
        _write(RESUME, {"answers": a, "at": time.time()})
        for r in todo:
            tray_update(r, st="queued")
        fos = sorted({r.rsplit("/", 1)[0] for r in todo if "/" in r})
        JOB.update(running=True, log=[], step="", song="", done=0, total=len(todo), error=None, kind="batch", stop=False,
                   teach=None, teach_go=False, battery=on_battery(), folder=fos[0] if len(fos) == 1 else "")
    _keep_awake(True)
    threading.Thread(target=_run_batch, args=(todo, a), daemon=True).start()
    threading.Thread(target=_battery_watch, daemon=True).start()


def redo_done(rels):
    """'Keep finished songs: Off': picked songs that already have stems and a warp run again from Grid. Andy
    2026-12-12: the old warp is simply removed (no backup); the stems' .asd are rewritten from the new one. Its
    Drop/Intro marks are cleared so the finders place them again."""
    tr = {x["rel"]: x for x in tray()}
    for r in rels:
        p = rel_to_path(r)
        x = tr.get(r) or {}
        if x.get("st") in ("waiting", "queued", "failed", "running") or not (song_status(p) and has_warp(p)):
            continue
        asd = p.with_name(p.name + ".asd")
        if asd.exists():
            asd.unlink()
        save_mark(p, drop=None, intro=None, intro_time=None, intro_beat=None, pickup_time=None, pickup_beat=None, confirmed=False)
        forget_beats(p)  # the grid is tracked again with the current rules
        if r in tr:
            tray_update(r, st="waiting", steps={}, flags=[], reviewed=False, auto=None)
        _log(f"Re-running {p.name} (old warp removed)")


RESCAN_UNDO = "rescan"


def _his_work(rel: str, m: dict, x: dict, ans: dict) -> bool:
    """Andy 2026-12-16 08:07: 'Rescan this folder' never touches a song he set or answered."""
    return bool(m.get("locked") or m.get("confirmed") or m.get("parts_by_andy") or m.get("sec_by_andy")
                or m.get("fill_checked") or x.get("reviewed") or rel in ans)


def rescan_plan(prefix: str) -> dict:
    """The songs under a folder (and its subfolders) that 'Rescan this folder' would run again, and the ones it keeps."""
    pre = prefix.strip("/") + "/" if prefix.strip("/") else ""
    ans, redo, new, kept = answer_key(), [], [], []
    for x in tray():
        r = x["rel"]
        if not r.startswith(pre) or x.get("st") in ("running", "queued"):
            continue
        if x.get("st") in ("waiting", "failed"):
            new.append(r)
            continue
        p = rel_to_path(r)
        if not p.exists():
            continue
        (kept if _his_work(r, mark_of(p), x, ans) else redo).append(r)
    return {"redo": redo, "new": new, "kept": len(kept)}


def rescan_start(rels, his_too: bool = False) -> str | None:
    """Andy 2026-12-16 08:07: 'Rescan this folder' (right-click a folder). Each picked finished song that isn't his
    (see _his_work) loses its grid, warp and the app's markers so the scan does it from scratch. Everything is
    backed up first (marks, grid, the song's and stems' .asd, its tray row): undo_rescan puts it all back."""
    plan_redo = set()
    tr = {x["rel"]: x for x in tray()}
    ans = answer_key()
    for r in rels:
        x = tr.get(r) or {}
        p = rel_to_path(r)
        if x.get("st") in ("waiting", "queued", "failed", "running") or not p.exists() or (not his_too and _his_work(r, mark_of(p), x, ans)):
            continue  # his_too: songs he picked by hand in the list (Andy 08:09) are redone even if set
        plan_redo.add(r)
    if not plan_redo:
        return None
    stamp = time.strftime("%Y%m%d-%H%M%S")
    udir = STATE / "undo" / RESCAN_UNDO / stamp
    udir.mkdir(parents=True, exist_ok=True)
    back = []
    for i, r in enumerate(sorted(plan_redo)):
        p = rel_to_path(r)
        g = _nb().grid(p)
        files = []
        for f in [p] + [stem_path(p, t) for t in ("drm", "ton", "vox")]:
            a = f.with_name(f.name + ".asd") if f else None
            if a and a.exists():
                c = udir / f"{i}-{len(files)}.asd"
                shutil.copy2(a, c)
                files.append([str(a), c.name])
        back.append({"rel": r, "marks": mark_of(p), "grid": [list(map(float, g[0])), list(map(float, g[1])), g[2]] if g else None,
                     "files": files, "tray": tr.get(r)})
        main = p.with_name(p.name + ".asd")
        if main.exists():
            main.unlink()
        _nb().put(p, {k: v for k, v in mark_of(p).items() if k in ("notes", "note_tags")}, by=who(), why="rescan this folder")
        forget_beats(p)
        tray_update(r, st="waiting", steps={}, flags=[], reviewed=False, auto=None, pile=None)
    _write(udir / "songs.json", back)
    _write(STATE / "undo" / RESCAN_UNDO / "last.json", {"stamp": stamp, "n": len(back), "at": time.time()})
    _log(f"Rescan: {len(back)} song{'s' if len(back) != 1 else ''} reset for a fresh scan (undo {stamp})")
    return stamp


def rescan_last() -> dict:
    return _read(STATE / "undo" / RESCAN_UNDO / "last.json", {}) or {}


def undo_rescan(stamp: str) -> dict:
    """Puts every song of one 'Rescan this folder' back exactly as it was (marks, grid, .asd files, tray row)."""
    if JOB["running"]:
        raise RuntimeError("Pause the scan first, then undo the rescan")
    if not re.fullmatch(r"[0-9-]+", stamp or ""):
        raise ValueError("bad undo stamp")
    udir = STATE / "undo" / RESCAN_UNDO / stamp
    back = _read(udir / "songs.json", None)
    if back is None:
        raise ValueError("nothing to undo for " + stamp)
    for b in back:
        p = rel_to_path(b["rel"])
        if not p.exists():
            continue
        _nb().put(p, b["marks"] or {}, by=who(), why="undo rescan")
        if b.get("grid"):
            store_beats(p, b["grid"][0], b["grid"][1], b["grid"][2] or "")
        for dst, name in b.get("files") or []:
            if (udir / name).exists():
                shutil.copy2(udir / name, dst)
        if b.get("tray"):
            row = {k: v for k, v in b["tray"].items() if k != "rel"}
            tray_update(b["rel"], **row)
    last = rescan_last()
    if last.get("stamp") == stamp:
        (STATE / "undo" / RESCAN_UNDO / "last.json").unlink(missing_ok=True)
    _log(f"Undid rescan {stamp}: {len(back)} song{'s' if len(back) != 1 else ''} put back")
    return {"n": len(back), "undone": stamp}


def _run_batch(rels, answers):
    try:
        by_folder = {}
        for r in rels:
            by_folder.setdefault(rel_to_path(r).parent, []).append(rel_to_path(r))
        for folder, songs in by_folder.items():
            if JOB.get("stop"):
                break
            _batch_folder(folder, songs, answers)
        if JOB.get("stop"):
            left = sum(1 for x in tray() if x["rel"] in set(rels) and x["st"] in ("queued", "running", "waiting"))
            _log(f"Stopped. {left} song{'s' if left != 1 else ''} left waiting; Start picks them up.")
        else:
            mine, rows = set(rels), tray()
            done = sum(1 for x in rows if x["rel"] in mine and x.get("st") == "done")
            bad = sum(1 for x in rows if x["rel"] in mine and x.get("st") == "failed")
            _log(f"Scan finished: {done} done" + (f", {bad} failed (they are in the Problems tab)." if bad else "."))
        RESUME.unlink(missing_ok=True)
    except Exception as e:  # noqa: BLE001
        JOB["error"] = f"{type(e).__name__}: {e}"
        _log("STOPPED: " + JOB["error"])
        _log(traceback.format_exc()[-1500:])
        RESUME.unlink(missing_ok=True)  # a real error is not resumed by itself; Start again after looking at it
    finally:
        for r in rels:  # songs not reached go back to waiting, so Start picks them up again
            if next((x for x in tray() if x["rel"] == r and x["st"] in ("queued", "running")), None):
                tray_update(r, st="waiting")
        JOB["running"] = False
        JOB["teach"] = None
        JOB["stop"] = False
        _keep_awake(False)


def decode_check(s: Path):
    """Fix 3: decode the WHOLE file in Check, so a damaged file is refused before anything is spent on it. Andy's
    rule: refuse it, never read past a decoder error (even though Modal/ffmpeg would split it)."""
    import soundfile as sf
    info = sf.info(str(s))
    if info.frames < info.samplerate * 5:
        raise ValueError("shorter than 5 s")
    if not key_of(base_name(s)):
        raise ValueError("no Mixed In Key key in the name; scan it with Mixed In Key first")
    n = 0
    try:
        with sf.SoundFile(str(s)) as f:
            for blk in f.blocks(blocksize=1 << 18, dtype="float32", always_2d=True):
                n += len(blk)
    except Exception as e:  # noqa: BLE001
        raise ValueError(f"damaged: can't decode at {n / info.samplerate:.1f}s of {info.duration:.1f}s ({str(e)[:80]})") from e
    if n < info.frames - info.samplerate:  # the file says it's longer than what decodes
        raise ValueError(f"damaged: decodes {n / info.samplerate:.1f}s of {info.duration:.1f}s")


def damaged_csv() -> str:
    """The songs Check (or Grid) refused as damaged, for replacing them."""
    import csv
    import io
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["file", "folder", "problem"])
    for x in tray():
        if x["st"] == "failed" and any("damaged" in f or "can't decode" in f or "can't read" in f for f in x.get("flags") or []):
            p = rel_to_path(x["rel"])
            w.writerow([p.name, str(p.parent), "; ".join(x["flags"])])
    return out.getvalue()


def teach_continue():
    """Andy's 'Continue without teaching' while the batch waits on the Teach step."""
    JOB["teach_go"] = True
    _log("Teach: continuing with the current numbers for the groups not taught yet.")
    return job()


def _needs_teach(folder: Path, answers: dict) -> bool:
    """ADR 0089 (Andy 2026-12-14 09:04): the old "teach 5 songs per group first" step is gone; the one learner learns
    from the songs he confirms, so a batch never waits to be taught."""
    return False


def _batch_folder(folder: Path, songs: list[Path], answers: dict):
    """Fix 2: songs stream through the steps. Check (full decode, 3 at a time) feeds Modal in chunks as songs pass,
    so uploading starts at once; Grid runs while Modal works; each song's Drop and Clips run as soon as its grid
    and stems are ready (after the Teach step on untuned folders, fix 4)."""
    answers = folder_answers(folder, answers)
    import queue
    from concurrent.futures import ThreadPoolExecutor, as_completed
    _log(f"{folder.name}: {len(songs)} songs")
    split_q: queue.Queue = queue.Queue()
    split_done: set[str] = set()
    splitting = {"on": True}

    stream = settings(folder).get("streamSplit") in (True, "On")

    def split_worker():
        if stream:
            try:
                _split_stream(folder, split_q, split_done)
            except Exception as e:  # noqa: BLE001
                _log(f"split failed: {e}")
            splitting["on"] = False
            return
        while True:
            chunk = split_q.get()
            if chunk is None:
                splitting["on"] = False
                return
            try:
                _split(folder, chunk)
            except Exception as e:  # noqa: BLE001
                _log(f"split failed: {e}")
            for s in chunk:
                split_done.add(str(s))
                tray_step(path_to_rel(s), "split", "ok" if song_status(s) else "failed")

    threading.Thread(target=split_worker, daemon=True).start()
    ok, buf = [], []
    JOB.update(step="Check", song=f"decoding {len(songs)} songs")
    for s in songs:
        tray_update(path_to_rel(s), st="running")
    with ThreadPoolExecutor(3) as ex:
        futs = {ex.submit(decode_check, s): s for s in songs}
        for fu in as_completed(futs):
            if JOB.get("stop"):
                ex.shutdown(wait=False, cancel_futures=True)
                break
            s = futs[fu]
            r = path_to_rel(s)
            JOB.update(song=s.name)
            e = fu.exception()
            if e:
                msg = str(e) if isinstance(e, ValueError) else f"can't read: {e}"
                tray_update(r, st="failed", flags=[msg])
                tray_step(r, "check", "failed")
                _log(f"skip {s.name}: {msg}")
                continue
            tray_step(r, "check", "ok")
            ok.append(s)
            if song_status(s):
                split_done.add(str(s))
                tray_step(r, "split", "ok")
            elif stream:
                split_q.put([s])  # each song goes up as soon as it passes Check
            else:
                buf.append(s)
                if len(buf) >= SPLIT_CHUNK:
                    split_q.put(buf)
                    buf = []
    if buf and not JOB.get("stop"):
        split_q.put(buf)
    split_q.put(None)
    ok.sort(key=lambda p: p.name.lower())
    gridded = set()
    free = None if _needs_teach(folder, answers) else (lambda s: True)
    pending = list(ok)
    try:
        par = max(1, min(6, int(settings(folder).get("parallel", 2))))
    except Exception:  # noqa: BLE001
        par = 1
    if par > 1 and free is not None and pending:
        pending = _parallel_listen(folder, pending, answers, par, split_done)
    while pending and not JOB.get("stop"):
        go = [s for s in pending if str(s) in gridded and str(s) in split_done and free and free(s)]
        if go:
            s = go[0]
            pending.remove(s)
            r = path_to_rel(s)
            if not song_status(s):
                tray_update(r, st="failed", flags=[SPLIT_BUSY.get(str(folder)) or "split failed (see Log)"])
                continue
            try:
                _drop_and_clips(s, r, {s.stem: mark_of(s)}, answers)
            except Exception as e:  # noqa: BLE001
                tray_update(r, st="failed", flags=[f"warp failed: {str(e)[:120]}"])
                _log(f"{s.name}: warp failed ({e})")
            continue
        todo_grid = [s for s in pending if str(s) not in gridded]
        if todo_grid:
            s = todo_grid[0]
            JOB.update(step="Grid", song=s.name)
            try:
                beats_for(s)
                tray_step(path_to_rel(s), "grid", "ok")
                gridded.add(str(s))
            except Exception as e:  # noqa: BLE001  one bad file never stops the batch
                pending.remove(s)
                tray_update(path_to_rel(s), st="failed", flags=[f"can't decode the audio (damaged file?): {str(e)[:120]}"])
                tray_step(path_to_rel(s), "grid", "failed")
                _log(f"skip {s.name}: grid failed ({e})")
            continue
        JOB.update(step="Split", song="waiting for stems from Modal")
        time.sleep(3)


SPLIT_BUSY = {}


def _parallel_listen(folder: Path, pending: list, answers: dict, par: int, split_done: set) -> list:
    """Andy 2026-12-12 11:08: listen to `par` songs at once. Worker processes find the beats, Drop, Section,
    vocal entry and key; this process writes everything (marks, warps, tray) one song at a time, so no two
    songs ever write the same file together. A song whose worker fails is done the old way, one at a time.
    Returns the songs left for the one-at-a-time loop (none, unless the workers broke)."""
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
    from concurrent.futures.process import BrokenProcessPool
    from concurrent.futures import ThreadPoolExecutor
    pending = list(pending)
    # Each song's stem clips are written on a writer thread while this thread goes on with the next song's warp
    # (timing test 2026-12-13: writing one song at a time set the pace). Everything else stays on this thread.
    writer = ThreadPoolExecutor(max(1, min(3, par - 1)), thread_name_prefix="clips")
    writing: dict = {}

    def finish_written(block=False):
        if not writing:
            return
        done_w, _ = wait(list(writing), timeout=None if block else 0, return_when=FIRST_COMPLETED)
        for fw in done_w:
            ws, wr, fin = writing.pop(fw)
            try:
                fin(fw.result())
            except Exception as e:  # noqa: BLE001
                tray_update(wr, st="failed", flags=[f"warp failed: {str(e)[:120]}"])
                _log(f"{ws.name}: warp failed ({e})")
    left: list = []
    inflight: dict = {}
    names: dict = {}
    try:
        ex = _pool(par)
    except Exception as e:  # noqa: BLE001
        _log(f"{folder.name}: can't start {par} listeners ({e}); one song at a time")
        return pending
    _log(f"{folder.name}: listening to {par} songs at once")
    broken = False
    try:
        while (pending and not JOB.get("stop")) or inflight or writing:
            if JOB.get("stop") and inflight:  # Andy 02:07: stop right away. Listening writes nothing, so drop it; those
                _stop_pool(ex)                # songs go back to Waiting. Clips already being written finish (never half written).
                inflight.clear()
            finish_written()
            while not broken and not JOB.get("stop") and len(inflight) < par and _room_for(len(inflight)):
                ready = [s for s in pending if str(s) in split_done]
                if not ready:
                    break
                s = ready[0]
                pending.remove(s)
                r = path_to_rel(s)
                if not song_status(s):
                    tray_update(r, st="failed", flags=[SPLIT_BUSY.get(str(folder)) or "split failed (see Log)"])
                    continue
                need = not has_warp(s) and not mark_of(s).get("confirmed")
                try:
                    inflight[ex.submit(_analyze_song, str(s), need)] = s
                    names[str(s)] = s.stem
                except (BrokenProcessPool, RuntimeError) as e:
                    _log(f"listeners stopped ({e}); the rest go one at a time")
                    broken = True
                    pending.insert(0, s)
            if not inflight:
                if writing:
                    finish_written(block=True)
                    continue
                if broken or not pending or JOB.get("stop"):
                    break
                JOB.update(step="Split", song="waiting for stems from Modal")
                time.sleep(3)
                continue
            JOB.update(step="Listening", song=f"{len(inflight)} at once: " + ", ".join(names[str(x)] for x in inflight.values()))
            done, _ = wait(list(inflight), timeout=3, return_when=FIRST_COMPLETED)
            for fu in done:
                s = inflight.pop(fu)
                r = path_to_rel(s)
                try:
                    pre = fu.result()
                except BrokenProcessPool as e:
                    broken = True
                    _log(f"{s.name}: listener crashed ({e}); doing it here")
                    pre = None
                except Exception as e:  # noqa: BLE001  e.g. a damaged file: the one-at-a-time path reports it
                    _log(f"{s.name}: listener failed ({str(e)[:120]}); doing it here")
                    pre = None
                try:
                    if pre is None:
                        beats_for(s)
                    tray_step(r, "grid", "ok")
                except Exception as e:  # noqa: BLE001
                    tray_update(r, st="failed", flags=[f"can't decode the audio (damaged file?): {str(e)[:120]}"])
                    tray_step(r, "grid", "failed")
                    _log(f"skip {s.name}: grid failed ({e})")
                    continue
                try:
                    while len(writing) >= writer._max_workers:  # never queue more clips than there are writers
                        finish_written(block=True)
                    got = _drop_and_clips(s, r, {s.stem: mark_of(s)}, answers, pre=pre, writer=writer)
                    if got:
                        writing[got[0]] = (s, r, got[1])
                except Exception as e:  # noqa: BLE001
                    tray_update(r, st="failed", flags=[f"warp failed: {str(e)[:120]}"])
                    _log(f"{s.name}: warp failed ({e})")
        while writing:
            finish_written(block=True)
        left = pending + list(inflight.values())
    finally:
        ex.shutdown(wait=False, cancel_futures=True)
        while writing:  # a stop or crash above: let the started clips finish, so no song is left half written
            try:
                finish_written(block=True)
            except Exception:  # noqa: BLE001
                writing.clear()
        writer.shutdown(wait=True)
    return left


def _stop_pool(ex):
    """End the listening workers now (their results are thrown away)."""
    try:
        ex.shutdown(wait=False, cancel_futures=True)
        for pr in list((getattr(ex, "_processes", None) or {}).values()):
            pr.terminate()
    except Exception as e:  # noqa: BLE001
        _log(f"stopping listeners: {e}")


def _pool(par: int):
    """Worker processes for listening. Each worker is replaced after a few songs so memory (Beat This, audio)
    is handed back instead of piling up."""
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    kw = dict(mp_context=mp.get_context("spawn"), initializer=_worker_init, initargs=(str(ROOT), str(STATE)))
    try:
        return ProcessPoolExecutor(par, max_tasks_per_child=6, **kw)
    except TypeError:  # Python < 3.11
        return ProcessPoolExecutor(par, **kw)


def _mem_free_gb() -> float | None:
    """Free + inactive memory in GB on the Mac (None where vm_stat isn't there)."""
    try:
        out = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=5).stdout
        size = int(re.search(r"page size of (\d+)", out).group(1))
        pages = sum(int(re.search(rf"{k}:\s+(\d+)", out).group(1)) for k in ("Pages free", "Pages inactive", "Pages speculative"))
        return pages * size / 1e9
    except Exception:  # noqa: BLE001
        return None


MEM_PER_SONG_GB = 1.5


def _room_for(inflight: int) -> bool:
    """Start another song only while the Mac has room for it; one is always allowed."""
    if inflight == 0:
        return True
    free = _mem_free_gb()
    return free is None or free >= MEM_PER_SONG_GB


def _worker_init(root: str, state: str):
    """Worker processes see the same library and state folders as the server."""
    global ROOT, STATE
    ROOT, STATE = Path(root), Path(state)
    _nb()


def _drop_and_clips(s, r, marks, answers, pre=None, writer=None):
    """pre: what _analyze_song heard on this song in a worker process (None = listen here).
    writer: a thread pool. With it the stems' clips are written on a writer thread and this returns
    (future, finish): call finish() on this thread once the future is done (timing test 2026-12-13: writing one
    song at a time set the pace at 4 songs at once). Without it everything happens here, as before."""
    import numpy as np
    pre = pre or {}
    t0 = time.time()
    if True:
        JOB.update(step="Groove + warp", song=s.name)
        asd = s.with_name(s.name + ".asd")
        flags = []
        if pre.get("new_beats"):
            store_beats(s, np.asarray(pre["b"], float), np.asarray(pre["d"], float), pre["note"])
        b, d, note = beats_for(s)
        if len(b) < 4:  # overnight scan 2026-12-13: 4 songs with no beat at all crashed here ("warp failed")
            save_mark(s, feel="nobeat")
            tray_update(r, st="done", flags=[], pile="nobeat", reviewed=True, done_at=time.time(),
                        pile_why=["No beat: the beat finder found no beat (voice, ambient or spoken track?). No warp written."])
            _log(f"{s.name}: no beat found; set aside as No beat (no warp written)")
            return None
        if not has_warp(s):
            if asd.exists():  # Live's own analysis file (no saved warp): keep a copy, then write ours
                bk = _aps().undo_dir(s.parent) / "asd-history"; bk.mkdir(exist_ok=True)
                shutil.copy2(asd, bk / f"{s.name}.{int(time.time())}.analysis.asd")
                asd.unlink()
            m = marks.get(s.stem, {})
            band_bar1, sec = False, None
            if m.get("confirmed") and m.get("drop") is not None:
                t, how, flat = float(m["drop"]), "marked by Andy", False
            else:
                one = place_one(s, b, d, pre)
                t, how, flat = one["t"], one["how"], one["flat"]
                DROP_SEEN[str(s)] = one["seen"]
                if one.get("verse1") is not None:
                    _log(f"{s.name}: verse 1 holds steady from {one['verse1']:.2f}s -> Drop (pick was {one['voted']:.2f}s)")
                for w in one["skipped"]:
                    _log(f"{s.name}: {w}")
                band_bar1 = False
                flat = False  # Andy 2026-12-12 06:00: the band grooving from the start IS the Drop; no "no clear 1.1.1" flag
                if "t" in pre:
                    sec = pre.get("sec")
                    SECTION_SEEN[str(s)] = dict(pre.get("sec_clues") or {})
                    if pre.get("sec_err"):
                        _log(f"{s.name}: section finder skipped ({pre['sec_err']})")
                else:
                    try:  # Andy 2026-12-12 07:47: the Section = the first 1 after the Drop where the singing comes in OR the band's part changes
                        sec = find_section(s, b, d, t)
                    except Exception as e:  # noqa: BLE001
                        sec = None
                        _log(f"{s.name}: section finder skipped ({e})")
                save_mark(s, drop=round(t, 4), drop_how=how, confirmed=False)
                _save_fill_guesses(s, pre.get("fills"))
            try:  # Andy 2026-12-12 05:38: a sparse intro that throws the beat finder is gridded straight back from the Drop
                sb = straight_before_drop(b, t)
                if sb is not None:
                    b, d = sb
                    import feel
                    if "TEMPO JUMP" in note and feel.level_jump(b) is None:
                        note = "tempo ok (intro gridded straight back from the Groove)"
                    else:
                        note = note + "; intro gridded straight back from the Groove"
                    store_beats(s, b, d, note)
                    _log(f"{s.name}: intro gridded straight back from the 1.1.1 (the beat finder wandered there)")
            except Exception as e:  # noqa: BLE001
                _log(f"{s.name}: straight intro skipped ({e})")
            half = answers.get("feel") == "half"
            write_full_warp(s, t, half)
            if not (m.get("confirmed") and m.get("drop") is not None) and sec is not None:
                _auto_section(s, b, t, sec)
            flags += _drop_flags(s, b, d, t, how, flat, pre.get("pre"))
            pile_in = (t, how, sec, bool(m.get("confirmed") and m.get("drop") is not None))
        else:
            _log(f"keep existing warp: {s.name}")
            pile_in = None
        if "MISMATCH" in note or "TEMPO OFF" in note or "TEMPO JUMP" in note:  # folds aren't flags (ADR 0071): feel decides 70 vs 140
            flags.append("tempo: " + note.split(" (")[0].lower())
        tray_step(r, "drop", "ok")
        t1 = time.time()
        JOB.update(step="Clips", song=s.name)
        if writer is not None:
            def timed():
                a = time.time()
                clips(s, answers)
                return time.time() - a
            return writer.submit(timed), lambda took: _after_clips(s, r, answers, pre, flags, b, pile_in, note, t0, t1, took)
        clips(s, answers)
        _after_clips(s, r, answers, pre, flags, b, pile_in, note, t0, t1, time.time() - t1)


def place_one(s, b, d, pre=None) -> dict:
    """Where the app puts The One today, and what each Drop finder said on the way. Writes nothing (the batch saves
    it; the scoreboard only reads it). pre: what a worker already heard on this song.
    Returns {t, how, flat, voted, verse1, seen: {density, groove, vocal, fills}, skipped}."""
    pre = pre or {}
    skipped = []
    if "t" in pre:  # heard in a worker process
        t, how, flat = float(pre["t"]), pre["how"], pre["flat"]
        seen = dict(pre.get("seen") or {}, vocal=pre.get("vocal"), fills=pre.get("fills"))
        t = float(pre.get("voted", t))
    else:
        t, how, flat = suggest_drop(s, b, d)
        seen = dict(DROP_SEEN.pop(str(s), {}))
        try:  # the singer's entry is the third vote
            v = vocal_drop(s, b, d)
        except Exception:  # noqa: BLE001
            v = None
        seen["vocal"] = None if v is None else float(v)
        t = vote_drop(t, seen, b)
    if how == "groove finder" and not _same(t, seen.get("groove"), 0.05):
        how = "finders' vote"
    out = {"voted": float(t), "verse1": None, "seen": seen, "skipped": skipped}
    try:  # Andy 07:43: a soft verse 1 with a steady groove (or a pulsing instrument) is the Drop
        v1 = verse1_drop(s, b, d, t)
        if v1 is not None:
            out["verse1"] = float(v1)
            t, how = v1, "verse 1"
    except Exception as e:  # noqa: BLE001
        skipped.append(f"verse-1 check skipped ({e})")
    # The one-part pickup step (lone_pickup moving The One onto where the band lands) is gone from here (scoreboard
    # 2026-12-14: The One scores the same 23/44 without it, and the upbeat Pickup finder alone gets 3/6 right with 13
    # added vs 2/6 with 24). The Pickup is placed only by pickup_spot in _drop_flags.
    out.update(t=float(t), how=how, flat=flat)
    return out


def _after_clips(s, r, answers, pre, flags, b, pile_in, note, t0, t1, took):
    """The rest of a song's batch work once its clips are written: stem and key checks, pile, tray."""
    if True:
        t2 = time.time()
        mk = mark_of(s) or {}
        # Andy 2026-12-12 05:42: the fill and tonA/tonB are found only AFTER the grid is confirmed (they rely on a
        # correct grid), so the batch doesn't guess them. A song confirmed earlier still gets its files here.
        if mk.get("confirmed"):
            find_after_confirm(s)
        flags += _stem_flags(s, (pre.get("pre") or {}).get("levels"))
        try:  # key check (Andy 2026-12-11): Keysh as a second opinion to MIK, majority of the song
            import keys
            JOB.update(step="Key check", song=s.name)
            flags += keys.flag(keys.check(s, pre.get("ks")))
        except Exception as e:  # noqa: BLE001
            _log(f"{s.name}: key check skipped ({e})")
        tray_step(r, "clips", "ok")
        pile = {}
        try:
            if pile_in and not pile_in[3]:
                pile = drop_pile(s, b, pile_in[0], pile_in[1], flags, pile_in[2])
            else:
                pile = {"pile": "hard" if any("drop" in f.lower() or "1.1.1" in f or "the one" in f.lower() or "groove" in f.lower() or f.lower().startswith("tempo") for f in flags)
                        else "check" if flags else "easy", "pile_why": list(flags), "choices": []}
        except Exception as e:  # noqa: BLE001
            _log(f"{s.name}: pile skipped ({e})")
        try:  # the app's own markers, so his Confirm can score them (earn it by score, Andy 18:14)
            import earn
            earn.keep_guess(s)
        except Exception as e:  # noqa: BLE001
            _log(f"{s.name}: guesses not kept ({e})")
        tray_update(r, st="done", flags=flags, reviewed=False, done_at=time.time(), **pile)
        JOB["done"] += 1
        heard = " · ".join(f"{k} {v:.1f}" for k, v in (pre.get("secs") or {}).items())
        _log(f"stopwatch {s.name}: " + (f"listening {heard} · " if heard else "")
             + f"warp+flags {t1 - t0:.1f} · clips {took:.1f} · checks+pile {time.time() - t2:.1f} s")
        _log(f"{s.name}: done{' (unsure: ' + '; '.join(flags) + ')' if flags else ''}")


def _drop_flags(s, beats, downs, t, how, flat, pc=None):
    """pc: what the worker already heard (_pre_checks); used when it heard the same Drop."""
    import numpy as np
    aps = _aps()
    pc = pc or {}
    flags = []
    if flat:
        flags.append("no clear Groove")
    if how.startswith("first downbeat"):
        flags.append("Groove is a guess")
    try:
        ig = pc.get("intro_g")
        if ig is not None and abs(ig["t"] - float(t)) < 1e-6:
            g = ig["g"]
        else:
            y, sr = read_audio(s)
            gb, P, lv, st = aps.bar_patterns(y, sr, beats, downs)
            import tuning
            q = tuning.current(s)["intro"]
            gi, _ = aps.find_groove(gb, P, lv, st, sim_thr=q["sim"], run=int(q["run"]), loud_frac=q["loud"], max_spread=q["spread"])
            g = None if gi is None else float(gb[gi])
        if g is not None:
            bar_s = 4 * float(np.median(np.diff(beats)))
            # Andy 2026-12-11: an intro that already grooves (groove finder earlier than the band entry) becomes the
            # Intro marker and is not a problem; only a groove point AFTER the Drop is a real disagreement.
            if g > t + bar_s * 1.1:  # an earlier groove is an intro: the Intro finder below places it (ADR 0083)
                flags.append("finders disagree on the Groove")
    except Exception:
        pass
    try:
        _auto_intro(s, beats, t, downs)
    except Exception as e:  # noqa: BLE001
        _log(f"{s.name}: intro finder skipped ({e})")
    mk = mark_of(s)
    if PICKUP and mk.get("pickup_how") == "one part leads in" and mk.get("pickup_time") is not None:
        if mk.get("intro") not in (None, "none") and mk.get("intro_time") is not None:
            save_mark(s, pickup_time=None, pickup_beat=None, pickup_how=None)  # inside an intro: that part IS the intro
        else:
            try:
                pin_intro(s, float(mk["pickup_beat"]), float(mk["pickup_time"]))
            except Exception as e:  # noqa: BLE001
                _log(f"{s.name}: pickup pin skipped ({e})")
    try:
        _auto_pickup(s, beats, t)
    except Exception as e:  # noqa: BLE001
        _log(f"{s.name}: pickup finder skipped ({e})")
    # Andy 2026-12-12 (ADR 0071): drift and a tempo change at the Drop aren't flags: the warp markers follow the band
    # (1.1.1 always has its own marker on the hit). The grid is flagged only when its markers miss the drum hits.
    off = grid_off_drums_ms(s, pc.get("drm_env"))
    lim = float(settings(s.parent).get("offDrumsMs", 20))
    if off is not None and off > lim:
        try:
            nudge_grid_to_drums(s)
            off = grid_off_drums_ms(s)
        except Exception as e:  # noqa: BLE001
            _log(f"{s.name}: nudge skipped ({e})")
        if off is not None and off > lim:  # still off after the nudge: a real grid problem
            flags.append(f"grid off the drums by {off:.0f} ms")
    return flags


def grid_off_drums_ms(s, pre_env=None):
    """Median distance (ms) from the full song's warp markers (from the Drop on) to the nearest clear drum hit
    within 80 ms, from the drum stem. None when there's no drum stem or too few markers with a hit near them."""
    import numpy as np
    import soundfile as sf
    g, drm = read_asd(s), stem_path(s, "drm")
    if not g or "markers" not in g or not drm or "Silent stems" in str(drm.parent):
        return None
    if pre_env is not None:  # heard in the worker
        env, dt, lead = pre_env
    else:
        y, sr = read_audio(drm)
        env, dt = _aps().onset_envelope(y, sr)
        lead = 512 / sr
    offs = []
    for b, t in g["markers"]:
        if b < 0:
            continue
        i0, i1 = max(0, int((t - 0.08) / dt)), min(len(env), int((t + 0.08) / dt) + 1)
        lo, hi = max(0, int((t - 0.4) / dt)), min(len(env), int((t + 0.4) / dt))
        seg = env[i0:i1]
        if len(seg) > 2 and seg.max() >= 2.0 * (np.median(env[lo:hi]) + 1e-9):
            offs.append(abs((i0 + int(np.argmax(seg))) * dt + lead - t))
    return float(np.median(offs) * 1000) if len(offs) >= 4 else None


VOX_TALK_CHECK = True   # Andy 2026-12-12: a spoken intro over the band isn't the vocal coming in (Essentia pitch)


def _hear():
    import hear
    return hear


def _saved(f, kind: str):
    """A saved listening result for this audio file (chords, held notes), or None when the file changed."""
    import numpy as np
    cf = _hear()._cache_file(Path(f)).with_suffix(f".{kind}.npz")
    try:
        with np.load(cf, allow_pickle=False) as z:
            d = {k: z[k] for k in z.files}
        sig = (int(d.pop("size")), int(d.pop("mtime")))
        try:
            st = Path(f).stat()
        except FileNotFoundError:  # the file is gone (a trashed test copy): what was heard still counts (scoreboard.ghosts)
            return d
        if sig == (st.st_size, int(st.st_mtime)):
            return d
    except Exception:  # noqa: BLE001
        pass
    return None


def _save_heard(f, kind: str, d: dict):
    import numpy as np
    cf = _hear()._cache_file(Path(f)).with_suffix(f".{kind}.npz")
    st = Path(f).stat()
    tmp = cf.with_name(cf.stem + f".{os.getpid()}.tmp.npz")
    try:
        np.savez(tmp, size=np.int64(st.st_size), mtime=np.int64(int(st.st_mtime)), **d)
        tmp.replace(cf)
    except Exception:  # noqa: BLE001
        tmp.unlink(missing_ok=True)


def _held_share(f, dn, k0, k1):
    """Per bar (dn = bar starts), the share of the bar the vocal stem spends in held notes (>= 150 ms within
    +-50 cents): singing holds notes, talking doesn't. Only bars k0..k1 are measured (pitch tracking is slow);
    others are NaN. None when Essentia isn't installed."""
    try:
        import essentia.standard as es
    except Exception:  # noqa: BLE001
        return None
    import numpy as np
    sr, hop = 44100, 128
    k1 = min(k1, len(dn) - 1)
    out = np.full(len(dn) - 1, np.nan)
    if k1 <= k0:
        return out
    a, b = int(dn[k0] * sr), int(dn[k1] * sr)
    seen = _saved(f, "pitch") or {}
    pk = f"p{a}_{b}"
    if pk in seen:  # heard before (same bars): no pitch tracking again
        pitch = np.asarray(seen[pk], float)
    else:
        if not Path(f).exists():  # a trashed test copy: these bars were never measured and can't be now
            raise _hear().NotHeard(f"{Path(f).name}: not on disk, singing in these bars never measured")
        y = es.MonoLoader(filename=str(f), sampleRate=sr)()
        seg = es.EqualLoudness()(y[a:b])
        pitch, _ = es.PitchMelodia(frameSize=2048, hopSize=hop, sampleRate=sr)(seg)
        pitch = np.asarray(pitch, float)
        seen[pk] = pitch.astype(np.float32)
        _save_heard(f, "pitch", dict(list(seen.items())[-6:]))
    t = a / sr + np.arange(len(pitch)) * hop / sr
    held = np.zeros(len(pitch), bool)
    i, need = 0, int(0.15 * sr / hop)
    while i < len(pitch):
        if pitch[i] <= 0:
            i += 1
            continue
        j, ref = i, pitch[i]
        while j < len(pitch) and pitch[j] > 0 and abs(1200 * np.log2(pitch[j] / ref)) <= 50:
            ref = 0.9 * ref + 0.1 * pitch[j]
            j += 1
        if j - i >= need:
            held[i:j] = True
        i = max(j, i + 1)
    for k in range(k0, k1):
        m = (t >= dn[k]) & (t < dn[k + 1])
        out[k] = float(held[m].mean()) if m.any() else np.nan
    return out


def _talking(lv, held, k):
    """The vocal that comes in at bar k is talk, not singing: in at least half of its first 4 bars where the stem is
    up, it holds notes less than 12% of the bar (Can't Get Enough's spoken intro: 3 of 4; Every Day: 1 of 4)."""
    import numpy as np
    sel = [held[j] for j in range(k, min(k + 4, len(held))) if lv[j] >= 0.3 and not np.isnan(held[j])]
    return len(sel) >= 2 and sum(1 for h in sel if h < 0.12) >= 0.5 * len(sel)  # one held word doesn't make it singing


def vocal_drop(s, beats, downs, lead_beats=2.0, after=None):
    """The 1 the first SUNG vocal line lands on (Andy 2026-12-12 05:30-06:03). Only real singing counts, not ad-libs,
    shouts, sound effects or chatter: the vocal stem has to stay up (>= 0.4 of its groove level) for two bars running.
    A line that starts on beat 3 or later of the bar before lands on the next 1. None when nobody sings."""
    import numpy as np
    f = stem_path(s, "vox")
    if not f or "Silent stems" in str(f.parent) or len(downs) < 3:
        return None
    aps = _aps()
    dn = np.asarray(downs, float)
    lv = np.clip(_hear().levels(f, dn), 0, 2)  # per bar
    k0 = 0 if after is None else int(np.searchsorted(dn, after - 0.05))
    # after the Drop: a NEW entry (the bar before it quiet), not a line that was already going
    k = next((k for k in range(k0, len(lv) - 1) if lv[k] >= 0.4 and lv[k + 1] >= 0.4
              and (after is None or k == 0 or lv[k - 1] < 0.25)), None)
    if k is None:
        return None
    held = _held_share(f, dn, k, k + 24) if VOX_TALK_CHECK else None
    if held is not None and _talking(lv, held, k):  # spoken intro (Barry White): wait for the first sung bars
        k2 = next((j for j in range(k + 1, len(lv) - 1) if lv[j] >= 0.4 and lv[j + 1] >= 0.4
                   and sum(1 for i in range(j, min(j + 3, len(held))) if lv[i] >= 0.3 and held[i] >= 0.20) >= 2), None)
        # no clearly held singing later either: a gliding singer (Al Green), not talk; keep the first entry
        k = k2 if k2 is not None else k
    # where the line starts: its first sound from the bar before on (a lead-in), else the bar itself
    pk = _hear().peak50(f)
    thr = 10 ** (aps.START_DB.get("vox", -40.0) / 20)
    a0 = dn[k - 1] if k > 0 else dn[k]
    i0 = int(a0 / 0.05)
    on = np.flatnonzero(pk[i0:int(dn[k + 1] / 0.05)] >= thr)
    t0 = (i0 + int(on[0])) * 0.05 + 0.03 if len(on) else float(dn[k])
    bt = np.asarray(beats, float)
    idx = np.arange(len(bt))
    j = int(np.searchsorted(dn, t0, side="right")) - 1
    if j < 0:
        return float(dn[0])
    if float(np.interp(t0, bt, idx)) - float(np.interp(dn[j], bt, idx)) >= lead_beats and j + 1 < len(dn):
        j += 1
    return float(dn[j])


SECTION_BAND = "stems+chords"   # Andy 2026-12-12 07:47: band change = drum/tonal stem level change ("stems"), plus a NEW
                        # chord pattern not heard in the 12 bars before ("stems+chords"), or vocal only ("off")


def find_section(s, beats, downs, drop_t, max_bars=40):
    """The Section: the learned finder (section_learn.py, Andy 2026-12-13: learns from where he puts it), else the
    earliest of its three clues (see section_clues)."""
    try:
        import section_learn as SL
        w = SL.current(s)
        if w.get("on"):
            t = SL.find(s, beats, drop_t, w["w"])
            if t is not None:
                return t
    except Exception as e:  # noqa: BLE001
        _log(f"{Path(s).name}: learned Section finder skipped ({e})")
    cl = section_clues(s, beats, downs, drop_t, max_bars)
    c = [v for v in cl.values() if v is not None]
    try:  # ADR 0074: Andy's Section answers taught which clue to trust for this song type
        pref = (learned_for(s).get(song_opening(s, beats, drop_t)) or {}).get("section")
    except Exception:  # noqa: BLE001
        pref = None
    if pref and cl.get(pref) is not None:
        return cl[pref]
    return min(c) if c else None


SECTION_SEEN = {}  # song -> the three Section clues (singer, band, chords), for the vote


def section_clues(s, beats, downs, drop_t, max_bars=40):
    """Andy 2026-12-12 07:47: the Section marker goes on the first 1 after the Drop (bar 5 or later) where the singing
    comes in (a new sung line after the Drop, not talk) OR the band's part changes: the drum or tonal stem 6 dB up/down
    over 4 bars (the vocal has its own rule), or (stems+chords) a 4-bar chord pattern not heard in the 12 bars before
    (an ordinary progression like a blues going to the IV repeats, so it doesn't count).
    Andy 2026-12-12 18:52: the three clues vote, so each is returned on its own: {singer, band, chords} (time or None)."""
    import numpy as np
    bt = np.asarray(beats, float)
    i0 = int(np.argmin(abs(bt - drop_t)))
    N = bar_len(s)
    bars = [float(bt[i0 + N * j]) for j in range(max_bars + 1) if i0 + N * j < len(bt)]
    out = {"singer": None, "band": None, "chords": None}
    if len(bars) >= 6:
        vt = vocal_drop(s, beats, bars, after=bars[4] if len(bars) > 4 else drop_t)  # on the Drop's own bar lines, bar 5 on
        if vt is not None and vt > drop_t + 1.0:
            out["singer"] = float(vt)
    if len(bars) >= 9 and SECTION_BAND != "off":
        bt_ = np.asarray(bars)
        fs = [f for t in ("drm", "ton") if (f := stem_path(s, t)) and "Silent stems" not in str(f.parent)]
        L = 20 * np.log10(np.clip(np.vstack([_hear().levels(f, bt_) for f in fs]), 1e-3, None)) if fs else None
        C = None
        if SECTION_BAND == "stems+chords":
            cf = _chords_fn(s)
            try:
                C = np.asarray(cf(bt_), float) if cf else None
            except Exception:  # noqa: BLE001
                C = None
        n = len(bars) - 1
        for j in range(4, n - 3):  # bar j+1 (1-based); the earliest is bar 5
            parts = float(np.max(np.abs(L[:, j - 4:j].mean(axis=1) - L[:, j:j + 4].mean(axis=1)))) / 6 if L is not None else 0.0
            chord = 0.0
            if C is not None and j >= 8:
                cb = C[j:j + 4]
                if cb.sum():  # new pattern: differs from every 4-bar window in the 12 bars before
                    best = max((float(np.minimum(C[i:i + 4].sum(axis=0), cb.sum(axis=0)).sum()) for i in range(max(0, j - 12), j - 3)), default=0.0)
                    chord = (4 - best) / 4 / 0.5  # 1.0 = half of the new 4 bars' chords not in any earlier 4 bars
            if parts >= 1.0 and out["band"] is None:
                out["band"] = float(bars[j])
            if chord >= 1.0 and out["chords"] is None:
                out["chords"] = float(bars[j])
            if out["band"] is not None and (out["chords"] is not None or C is None):
                break
    SECTION_SEEN[str(s)] = dict(out)
    return out


def _auto_section(s, beats, drop_t, sec_t):
    """Andy 2026-12-12 06:00: where the singing lands (a whole number of bars after the Drop) is the Section marker."""
    import numpy as np
    bt = np.asarray(beats, float)
    kb = int(np.argmin(abs(bt - sec_t))) - int(np.argmin(abs(bt - drop_t)))
    N = bar_len(s)
    kb = int(round(kb / N) * N)
    if kb >= N:
        save_mark(s, section=[float(kb), round(float(sec_t), 4)])
        _log(f"{s.name}: Section at the first vocal line ({kb // N} bars after the Drop)")


def straight_before_drop(beats, drop_t, tol=0.2):
    """When the beats before the Drop wander (a gap more than tol off the groove's beat, e.g. Love and Happiness at
    11 s), the intro gets a straight grid at the groove's tempo counted back from the Drop. Returns (beats, downs) or
    None when the intro already sits on a steady beat."""
    import numpy as np
    b = np.asarray(beats, float)
    i0 = int(np.argmin(abs(b - drop_t)))
    if i0 < 2 or len(b) - i0 < 9:
        return None
    P = float(np.median(np.diff(b[i0:i0 + 17])))
    g = np.diff(b[:i0 + 1])
    if not len(g) or float(np.max(np.abs(g / P - 1))) <= tol:
        return None
    n = int((b[i0] - max(0.0, b[0] - P)) / P)
    n = min(n, int(b[i0] / P))
    pre = b[i0] - P * np.arange(n, 0, -1)
    nb = np.r_[pre[pre >= 0], b[i0:]]
    k = int(np.argmin(abs(nb - drop_t)))
    return nb, nb[k % 4::4]


def nudge_grid_to_drums(s, min_ms=8.0):
    """Andy 2026-12-12 05:39: when the grid sits a little off the drums, the app moves each warp marker (from the Drop
    on) onto the clear drum hit within 80 ms itself, with no flag. Markers with no clear hit near them stay. Returns
    how many markers moved."""
    import numpy as np
    import soundfile as sf
    g, drm = read_asd(s), stem_path(s, "drm")
    if not g or len(g.get("markers") or []) < 2 or not drm or "Silent stems" in str(drm.parent):
        return 0
    y, sr = sf.read(str(drm), always_2d=True)
    env, dt = _aps().onset_envelope(y, sr)
    lead = 512 / sr
    mk = [[float(b), float(t)] for b, t in g["markers"]]
    n = 0
    for i, (b, t) in enumerate(mk):
        if b < 0:
            continue
        i0, i1 = max(0, int((t - 0.08) / dt)), min(len(env), int((t + 0.08) / dt) + 1)
        lo, hi = max(0, int((t - 0.4) / dt)), min(len(env), int((t + 0.4) / dt))
        seg = env[i0:i1]
        if len(seg) > 2 and seg.max() >= 2.0 * (np.median(env[lo:hi]) + 1e-9):
            h = (i0 + int(np.argmax(seg))) * dt + lead
            prev = mk[i - 1][1] if i > 0 else -1e9
            nxt = mk[i + 1][1] if i < len(mk) - 1 else 1e9
            if abs(h - t) * 1000 >= min_ms and prev + 0.05 < h < nxt - 0.05:
                mk[i][1] = round(h, 4)
                n += 1
    if n:
        _fp().write_one(s, mk, "ComplexPro", *ful_range(s, mk), clip=clip_settings(s.parent, s.stem, "ful"))
        _ledger_mark(s, s.name, s.with_name(s.name + ".asd"))
        d0 = next((t for b, t in mk if b == 0), None)
        if d0 is not None and mark_of(s).get("drop") is not None:
            save_mark(s, drop=d0)
        _log(f"{s.name}: {n} warp markers nudged onto the drum hits")
    return n


INTRO_KINDS = {"musical": "Musical", "loose": "Loose (no beat)", "odd": "Odd timing", "pickup": "Just a pickup", "none": "No intro"}  # Andy's note per song (06:37)
LONE = {"kick": 0.4, "bass": 0.4, "other": 0.3, "vox": 0.4, "land": 3, "within": 3}  # marker-lab round 5: 34/41 vs 31/39


def _parts_on(s, beats):
    """Which parts play on each beat (kick, bass, other, vox), each against its stem's own groove level."""
    import numpy as np
    bt = np.asarray(beats, float)
    edges = np.r_[bt, bt[-1] + float(np.median(np.diff(bt)))]
    out = np.zeros((len(bt), 4), bool)
    for c, (typ, band, key) in enumerate((("drm", (20, 150), "kick"), ("ton", (20, 150), "bass"), ("ton", (150, 8000), "other"), ("vox", None, "vox"))):
        f = stem_path(s, typ)
        if not f or "Silent stems" in str(f.parent):
            continue
        lv = _hear().levels(f, edges, band)
        out[:len(lv), c] = np.asarray(lv) >= LONE[key]
    return out


VERSE1 = {"vox_on": 0.4, "vox_hits": 3, "part_on": 0.4, "steady": 0.75, "bars": 8, "pulse_rise": 1.3, "pulse_share": 0.5}
VERSE1_IN = None  # every folder (Andy 07:45 card "Every folder"); a tuple of path words would limit it, e.g. ("New R&B", "Hip Hop")


def _pulse_share(f, beats, k, n, band):
    """Share of beats k..k+n where the stem attacks on the beat (level jumps >= pulse_rise over the half-beat before),
    i.e. strummed / pumping chords, not held chords or a pad (Andy 07:43)."""
    e = _hear().env(f, band)  # 10 ms frames
    hits = 0
    for i in range(k, min(k + n, len(beats) - 1)):
        f0 = int(round(beats[i] / 0.01)); half = max(2, int(round((beats[i + 1] - beats[i]) / 0.02)))
        if f0 - half < 0 or f0 + 6 >= len(e):
            continue
        before = float(e[f0 - half:f0 - 1].mean()) or 1e-9
        hits += float(e[f0 - 2:f0 + 6].max()) / before >= VERSE1["pulse_rise"]
    return hits / max(1, min(n, len(beats) - 1 - k))


def verse1_drop(song, beats, downs, t):
    """Andy 07:43: a soft verse 1 is the Drop when it holds a steady beat/chord pattern for 8+ bars; with no drums the
    instrument must have a clear pulse. Every folder (Andy 07:45), and only when the pick t is 8+ bars after
    verse 1's first 1. Returns the new Drop time or None. Lab: 37 -> 39 exact on 67 answered Drops, 0 broken."""
    import numpy as np
    if VERSE1_IN and not any(k in str(song) for k in VERSE1_IN):
        return None
    vp = stem_path(song, "vox")
    if not vp:
        return None
    b = np.asarray(beats, float); n = len(b) - 1; V = VERSE1; N = 4 * V["bars"]
    vox = np.clip(_hear().levels(vp, b), 0, 3) >= V["vox_on"]
    vs = next((k for k in range(n - 4) if vox[k:k + 4].sum() >= V["vox_hits"]), None)  # first sustained sung line
    if vs is None:
        return None
    D = sorted({int(np.argmin(abs(b - x))) for x in downs})
    v1 = next((j for j in D if j >= vs - 1), None)  # the 1 it lands on (or the next 1)
    kf = int(np.argmin(abs(b - t)))
    if v1 is None or kf - v1 < N or v1 + N > n:
        return None
    L = _beat_levels(song, b)
    if (L["kick"][v1:v1 + N] >= V["part_on"]).mean() >= V["steady"]:
        return float(b[v1])  # steady drums under verse 1
    for key, tag, band in (("bass", "ton", (20, 150)), ("other", "ton", (150, 8000))):
        f = stem_path(song, tag)
        if f and (L[key][v1:v1 + N] >= V["part_on"]).mean() >= V["steady"] and _pulse_share(f, b, v1, N, band) >= V["pulse_share"]:
            return float(b[v1])  # no drums, but a pulsing instrument holds it
    return None


def lone_pickup(s, beats, t):
    """Andy 06:22: a pickup is usually ONE part alone (just the drums, the bass or the singer); the Drop is where the
    band comes in. If only one part plays on the Drop's beat and 3+ parts are in within the next 1-3 beats, returns
    (the beat where they land, beats moved); else None."""
    import numpy as np
    bt = np.asarray(beats, float)
    i = int(np.argmin(abs(bt - t)))
    if abs(bt[i] - t) > 0.1 or i + 1 >= len(bt):
        return None
    on = _parts_on(s, bt)
    if int(on[i].sum()) != 1:
        return None
    for k in range(1, LONE["within"] + 1):
        if i + k < len(bt) and int(on[i + k].sum()) >= LONE["land"]:
            return float(bt[i + k]), k
    return None


INTRO = {"auto": True, "min_bars": 2, "keep": 6, "of": 8, "hit": 1.6, "steady": 0.15, "snap_s": 0.06}  # ADR 0083 finder numbers


def _noisy(f, t, secs=1.0, thr=0.35):
    """A noisy, non-musical sound (crowd, crackle, hiss, a wash of noise): high spectral flatness in the first second."""
    import numpy as np
    import soundfile as sf
    try:
        sr = sf.info(str(f)).samplerate
        y, _ = sf.read(str(f), start=int(t * sr), frames=int(secs * sr), always_2d=True)
    except Exception:  # noqa: BLE001
        return False
    y = y.mean(axis=1)
    if len(y) < 2048:
        return False
    fr = np.lib.stride_tricks.sliding_window_view(y, 2048)[::1024] * np.hanning(2048)
    P = np.abs(np.fft.rfft(fr, axis=1)) ** 2 + 1e-12
    flat = np.exp(np.mean(np.log(P), axis=1)) / np.mean(P, axis=1)
    loud = P.sum(axis=1) > 0.1 * P.sum(axis=1).max()
    return bool(loud.any() and float(np.median(flat[loud])) >= thr)


def intro_numbers() -> dict:
    """INTRO with the learner's numbers on top (min_bars, db = level offset for "an instrument has come in")."""
    try:
        import learner
        return {**INTRO, "db": 0.0, **((learner.extra().get("intro")) or {})}
    except Exception:  # noqa: BLE001
        return {**INTRO, "db": 0.0}


def _intro_spot(s, beats, drop_t, downs=None):
    """ADR 0083 as Andy refined it (06:54-06:55): the Intro goes where the first INSTRUMENT comes in, any instrument
    (a pad counts); a voice alone (a cappella) or noisy, non-musical sound (crowd, crackle, noise) doesn't. On its
    real first hit, snapped to a beat when one is near (not rounded to whole bars). 2+ bars before the Drop, else none.
    Returns (time, beat from the Drop, how) or None."""
    import numpy as np
    bt = np.asarray(beats, float)
    if len(bt) < 9:
        return None
    i0 = int(np.argmin(abs(bt - drop_t)))
    P = float(np.median(np.diff(bt[i0:i0 + 9]))) if len(bt) > i0 + 2 else float(np.median(np.diff(bt)))
    aps = _aps()
    IN = intro_numbers()  # Andy 23:55 Dec 15: learned from the Intros he marks
    starts = []
    for typ in ("drm", "ton"):  # instruments only: the vocal stem alone never starts an Intro
        f = stem_path(s, typ)
        if not f or "Silent stems" in str(f.parent):
            continue
        on = _hear().peak50(f) >= 10 ** ((aps.START_DB.get(typ, -40.0) + float(IN.get("db", 0.0))) / 20)
        k, z = 0, min(len(on), int(drop_t / 0.05) + 1)
        while k < z:
            if on[k] and on[k:k + 10].sum() >= 3:
                if not _noisy(f, k * 0.05):
                    starts.append(k * 0.05 + 0.03)  # 50 ms frames: the hit sits just after the frame start
                    break
                k += 20  # noise: look again a second later
                while k < z and on[k]:
                    k += 1
                continue
            k += 1
    if not starts:
        return None
    t0 = min(starts)
    if drop_t - t0 < IN["min_bars"] * 4 * P - 0.5 * P:
        return None
    j = int(np.argmin(abs(bt - t0)))
    if abs(bt[j] - t0) <= 0.12 and j < i0:  # on a beat: its real hit, counted in whole beats from the Drop
        return float(bt[j]), float(j - i0), "first instrument"  # the beat finder sits on the hit (50 ms frames are coarser)
    b = float(np.interp(t0, bt, np.arange(len(bt)) - i0)) if t0 >= bt[0] else float((t0 - bt[i0]) / P)
    return float(t0), float(round(b)), "first sound"


def _auto_intro(s, beats, drop_t, downs=None):
    """ADR 0083: place the Intro (a pinned warp marker) unless the song has one already. OFF for now: the offline
    gate (6e2efbd) put it within half a beat of Andy's Intro on 5 of 25 songs and added one to 15 of 30 he left without."""
    if not INTRO["auto"]:
        return
    m = mark_of(s)
    if m.get("intro") not in (None, "none") or m.get("intro_time") is not None:
        return
    spot = _intro_spot(s, beats, drop_t, downs)
    if not spot:
        return
    t, ib, how = spot
    if ib >= 0:
        return
    save_mark(s, intro="downbeat", intro_time=round(t, 4), intro_beat=ib, intro_how=how)
    if how != "first sound":  # a loose start isn't pulled onto the grid
        try:
            pin_intro(s, float(ib), t)
        except Exception as e:  # noqa: BLE001
            _log(f"{s.name}: intro pin skipped ({e})")
    _log(f"{s.name}: Intro at {t:.2f}s ({ib:+g} beats), {how}")


PICKUP_FROM = 2.5  # a first sound from the & of 3 on is a pickup (Andy 2026-12-12 05:20)


def _auto_pickup(s, beats, drop_t):
    """Andy 2026-12-12 05:17-05:21: a pickup can sit on an upbeat; the app picks where (the & of 3, beat 4 or the & of
    4) and he drags it when it's wrong. Skipped when the song already has a Pickup. See pickup_spot. It always leads
    into The One, even when the song has an Intro (scoreboard 2026-12-14: 5 of his 6 Pickups right, was 3 when it
    led into the Intro's 1; 11 added where he has none, was 13)."""
    # Andy 05:23 Dec 15: no Pickup marker, but the app still remembers that a song comes in with a pickup (a lead-in
    # before The One): it is found and saved quietly, shown as "· pickup" in the library's Start column, never pinned
    m = mark_of(s)
    if m.get("pickup_time") is not None:
        return
    spot = pickup_spot(s, beats, drop_t)  # scoreboard 2026-12-14: his Pickups lead into The One, also after an Intro (5/6 vs 3/6)
    if not spot:
        return
    t, beat, hb, off = spot
    save_mark(s, pickup_time=round(t, 4), pickup_beat=beat, pickup_how="pickup finder")
    if not PICKUP:
        return
    try:
        pin_intro(s, beat, t)
    except Exception as e:  # noqa: BLE001
        _log(f"{s.name}: pickup pin skipped ({e})")
    where = {-1.5: "the & of 3", -1.0: "beat 4", -0.5: "the & of 4"}.get(hb, f"{hb} beats")
    _log(f"{s.name}: Pickup on {where} before the {'Intro' if off else 'Groove'}")


def pickup_spot(s, beats, drop_t, m=None):
    """The upbeat Pickup finder, writing nothing. Only the bar before the Drop is heard, so a loose, off-grid intro
    earlier on doesn't count: a part that is quiet in that bar and comes in from the & of 3 on is a pickup. The
    earliest such entry (drums, tonal or vocal), snapped to the nearest half beat. ADR 0083: the Pickup leads into the
    Intro's 1 when there is one (m = the song's marks), else the Drop. Returns (time, beat, half-beats before, intro
    offset) or None."""
    import numpy as np
    m = m or {}
    aps = _aps()
    bt = np.asarray(beats, float)
    off = 0.0
    if m.get("intro") not in (None, "none") and m.get("intro_time") is not None and m.get("intro_beat") is not None:
        if m.get("intro_how") == "first sound":
            return None  # nothing plays before a loose intro's first sound
        off, drop_t = float(m["intro_beat"]), float(m["intro_time"])
    i0 = int(np.argmin(abs(bt - drop_t)))
    idx = np.arange(len(bt)) - i0
    P = float(np.median(np.diff(bt[i0:i0 + 9]))) if len(bt) > i0 + 2 else 0.5
    # the bar before the Drop, extrapolated at the groove's beat when the song starts less than a bar before it
    tb = lambda b: float(np.interp(b, idx, bt)) if i0 + b >= 0 else float(bt[i0] + b * P)  # noqa: E731
    beat_s = P
    bar0, lo, hi = tb(-4), tb(-(4 - PICKUP_FROM)) - 0.25 * beat_s, tb(-0.25)
    ent = []
    for typ in ("drm", "ton", "vox"):
        f = stem_path(s, typ)
        if not f or "Silent stems" in str(f.parent):
            continue
        pk = _hear().peak50(f)
        thr = 10 ** (aps.START_DB.get(typ, -40.0) / 20)
        on = pk >= thr
        a, z = int(max(0.0, bar0) / 0.05), int(hi / 0.05)
        for k in range(max(a, int(lo / 0.05)), min(z + 1, len(on))):
            if on[k]:
                if not on[a:k].any() and on[k:k + 10].sum() >= 2:  # quiet in the bar until here, then really in
                    ent.append(k * 0.05 + 0.03)  # 50 ms frames: the hit sits just after the frame start
                break
    if not ent:
        return None
    te = min(ent)
    b = float(np.interp(te, bt, idx)) if te >= bt[0] else float((te - bt[i0]) / P)
    hb = min(-0.5, max(-(4 - PICKUP_FROM), round(b * 2) / 2))
    t = tb(hb)
    if t < 0.02 or te < 0.1:  # before the file starts, or just the song's own first sound
        return None
    return t, hb + off, hb, off


def _stem_flags(s, levels=None):
    flags = []
    for typ in ("drm", "vox", "ton"):
        f = stem_path(s, typ)
        if f and "Silent stems" in str(f.parent):
            if typ == "vox":  # Andy 2026-12-12: a silent vox means an instrumental: tag it, no flag
                save_mark(s, instrumental=True)
            else:
                flags.append(f"silent {typ}")
    flags += gain_flags(s, levels)
    flags += stem_length_flags(s)
    return flags


def stem_length_flags(s):
    """Stems made elsewhere (Andy 2026-12-12: songs uploaded already stemmed) must be the full song's length, or the
    grid copied from the full song won't line up (ADR 0069). Old library stems were trimmed at the start."""
    import soundfile as sf
    try:
        full = sf.info(str(s)).duration
    except Exception:  # noqa: BLE001
        return []
    out = []
    for typ in ("drm", "ton", "vox"):
        f = stem_path(s, typ)
        if not f:
            continue
        try:
            d = sf.info(str(f)).duration - full
        except Exception:  # noqa: BLE001
            out.append(f"{typ} stem can't be read")
            continue
        if abs(d) > 0.05:
            out.append(f"{typ} stem is {abs(d):.2f} s {'shorter' if d < 0 else 'longer'} than the song (trimmed?): its grid won't line up")
    return out


def stem_level_db(f: Path) -> float:
    import numpy as np
    import soundfile as sf
    acc, n = 0.0, 0
    for blk in sf.blocks(str(f), blocksize=1 << 18, always_2d=True):
        acc += float((blk.astype("float64") ** 2).sum()); n += blk.size
    return 10 * np.log10(acc / max(1, n) + 1e-12)


def gain_flags(s: Path, levels=None):
    """Gain warning: a stem more than N dB under the folder's median for its type (Preset 1)."""
    import numpy as np
    # Andy 2026-12-12 05:41: flag only when it's really noticeable: 20 dB under the folder's usual level at least
    thr = max(20.0, float(settings(s.parent).get("gainWarnDb", 20)))
    cache_f = _aps().undo_dir(s.parent) / "levels.json"
    with LOCK:
        lv = _read(cache_f, {})
    out = []
    for typ in ("drm", "vox", "ton"):
        f = stem_path(s, typ)
        if not f or "Silent stems" in str(f.parent):
            continue
        if f.name not in lv:
            lv[f.name] = (levels or {}).get(f.name) if (levels or {}).get(f.name) is not None else stem_level_db(f)
        same = [v for k, v in lv.items() if k.endswith(f"({typ}).flac")]
        if len(same) >= 4 and lv[f.name] < float(np.median(same)) - thr:
            out.append(f"{typ} low")
    with LOCK:
        _write(cache_f, lv)
    return out


def _other_split_running(folder: Path) -> bool:
    out = subprocess.run(["pgrep", "-af", "modal_app.py"], capture_output=True, text=True).stdout
    return any(str(folder) in line and str(STATE) not in line for line in out.splitlines())


def _split(folder: Path, songs: list[Path], tries: int = 3):
    """Modal split (warp-first: whole song, untrimmed, FLAC) of just these songs, through a folder of links on the
    internal disk. Stems land in FOLDER/Stems as 'Song (drm).flac' (the song's name without " (ful)").
    Watchdog (fix 1): if Modal prints nothing and no new stem lands for 6 minutes, it is stopped and started again
    on the songs still missing stems (up to 3 tries). Modal hangs about once per long run."""
    if _other_split_running(folder):
        SPLIT_BUSY[str(folder)] = "another split is already running on this folder; Start again when it finishes"
        _log(f"split skipped: another modal run is working on {folder}")
        return
    SPLIT_BUSY.pop(str(folder), None)
    link = STATE / "split" / (folder.name + "-" + str(abs(hash(str(folder))))[:8])
    dest = stems_dir(songs[0])
    for attempt in range(1, tries + 1):
        todo = [s for s in songs if not song_status(s)]
        if not todo:
            return
        if link.exists():
            shutil.rmtree(link)
        link.mkdir(parents=True)
        for s in todo:
            (link / (base_name(s) + s.suffix)).symlink_to(s)
        cmd = [MODAL, "run", str(REPO / "modal_app.py"), "--folder", str(link), "--warp-first", "--fmt", "flac", "--cap", "100000"]
        _log(f"split ({len(todo)} songs{', try ' + str(attempt) if attempt > 1 else ''}): " + " ".join(cmd[1:]))
        env = dict(os.environ, PYTHONUNBUFFERED="1")
        p = subprocess.Popen(cmd, cwd=str(REPO), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        last = {"t": time.time()}

        def reader():
            for line in p.stdout:
                line = line.rstrip()
                if line:
                    last["t"] = time.time()
                    _log("  " + line[:300])
        threading.Thread(target=reader, daemon=True).start()
        hung, done_n = False, 0
        while p.poll() is None:
            time.sleep(15)
            n = len(_split_state(link))  # songs Modal has finished (stems stay put until the run ends: it re-checks them)
            if n > done_n:
                done_n = n
                last["t"] = time.time()
            if time.time() - last["t"] > WATCHDOG_S:
                _log(f"split: nothing from Modal for {WATCHDOG_S // 60} min; restarting it")
                p.terminate()
                try:
                    p.wait(30)
                except subprocess.TimeoutExpired:
                    p.kill()
                hung = True
                break
        seen = _move_stems(link, dest)
        _log(f"split: {seen} stem files moved to {dest}")
        if p.returncode not in (0, None) and not hung:
            _log(f"split: modal exited with {p.returncode}")
        if not hung:
            return
    _log("split: gave up after 3 tries; the songs without stems are marked failed")


def _split_stream(folder: Path, feed, split_done: set):
    """Speed review (Andy 2026-12-12 19:36): ONE Modal run for the whole batch. Songs are linked in as they pass
    Check (the run uploads and starts each at once), and each song's stems move into Stems/ the moment they're back,
    so its listening starts while the rest split. Songs the run didn't finish get the usual chunked split after."""
    if _other_split_running(folder):
        SPLIT_BUSY[str(folder)] = "another split is already running on this folder; Start again when it finishes"
        _log(f"split skipped: another modal run is working on {folder}")
        while feed.get() is not None:
            pass
        return
    SPLIT_BUSY.pop(str(folder), None)
    link = STATE / "split" / (folder.name + "-" + str(abs(hash(str(folder))))[:8])
    if link.exists():
        shutil.rmtree(link)
    link.mkdir(parents=True)
    cmd = [MODAL, "run", str(REPO / "modal_app.py"), "--folder", str(link), "--warp-first", "--fmt", "flac",
           "--cap", "100000", "--stream", "--checked"]
    _log("split (streaming): " + " ".join(cmd[1:]))
    p = subprocess.Popen(cmd, cwd=str(REPO), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         env=dict(os.environ, PYTHONUNBUFFERED="1"))
    last = {"t": time.time()}
    songs: list = []
    fed = {"end": False}

    def reader():
        for line in p.stdout:
            line = line.rstrip()
            if line:
                last["t"] = time.time()
                _log("  " + line[:300])

    def feeder():
        while True:
            chunk = feed.get()
            if chunk is None:
                (link / ".end").touch()
                fed["end"] = True
                return
            for s in chunk:
                songs.append(s)
                (link / (base_name(s) + s.suffix)).symlink_to(s)
                last["t"] = time.time()
    threading.Thread(target=reader, daemon=True).start()
    threading.Thread(target=feeder, daemon=True).start()
    dest = None

    def land():
        nonlocal dest
        if songs and dest is None:
            dest = stems_dir(songs[0])
        if dest is not None and _move_stems(link, dest):
            last["t"] = time.time()
        for s in songs:
            if str(s) not in split_done and song_status(s):
                split_done.add(str(s))
                tray_step(path_to_rel(s), "split", "ok")
    while p.poll() is None:
        time.sleep(3)
        land()
        waiting = [s for s in songs if str(s) not in split_done]
        if waiting and time.time() - last["t"] > WATCHDOG_S:
            _log(f"split: nothing from Modal for {WATCHDOG_S // 60} min; stopping the streaming run")
            p.terminate()
            try:
                p.wait(30)
            except subprocess.TimeoutExpired:
                p.kill()
            break
    land()
    while not fed["end"]:  # the app may still be checking songs: wait for the last ones
        time.sleep(2)
    land()
    rest = [s for s in songs if not song_status(s)]
    if rest:
        _log(f"split: {len(rest)} song(s) not back from the streaming run; splitting them the usual way")
        _split(folder, rest)
    for s in songs:
        if str(s) not in split_done:
            split_done.add(str(s))
            tray_step(path_to_rel(s), "split", "ok" if song_status(s) else "failed")


def _split_state(link: Path) -> dict:
    try:
        return json.loads((link / ".stemsplit-state.json").read_text()).get("done", {})
    except (OSError, ValueError):
        return {}


def _move_stems(link: Path, dest: Path) -> int:
    """Move the stems of songs Modal finished (its state file lists them) into Stems/. A stopped run can leave a
    half-written file; those songs are not in the state file, so they are split again on the next try."""
    moved = 0
    for entry in _split_state(link).values():
        for rel in entry.get("files", []):
            f = link / rel
            if not f.is_file() or not STEM_TAG.search(f.stem):
                continue
            sub = silent_dir(dest.parent) if "_Silent" in rel else dest
            sub.mkdir(parents=True, exist_ok=True)
            if not (sub / f.name).exists():
                shutil.move(str(f), sub / f.name)
                moved += 1
    return moved


def _song_files(song: Path) -> list:
    """The full song and everything the app made from it: its .asd, its stems (any tag) with their .asd, ._ sidecars."""
    import glob
    out = [song, song.with_name(song.name + ".asd")]
    base = glob.escape(base_name(song))
    for d in _stem_dirs(song):
        for f in sorted(d.glob(f"{base} (*).*")) if d.exists() else []:
            if f != song and f.suffix.lower() in (".flac", ".wav", ".asd") and re.fullmatch(r"\(([A-Za-z0-9]+)\)", f.stem[len(base_name(song)) + 1:].split(".")[0]):
                out.append(f)
    out = [f for f in dict.fromkeys(out) if f.exists()]
    return out + [f.with_name("._" + f.name) for f in out if f.with_name("._" + f.name).exists()]


def remove_songs(rels: list) -> dict:
    """Andy 07:12: remove a song and its stems from the library, after he confirms. Nothing is erased: the files move to
    "Stem App/Removed songs/<same folders>", and the song's marks and run-list row are kept in a log for Undo."""
    if JOB.get("running") and any(x.get("st") == "running" and x["rel"] in set(rels) for x in tray()):
        raise ValueError("A song you picked is being worked on right now. Stop the run first.")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dest_root = app_home() / "Removed songs"
    log = {"stamp": stamp, "songs": []}
    t = {x["rel"]: x for x in tray()}
    for rel in rels:
        song = rel_to_path(rel)
        if not song.exists():
            continue
        moved = []
        for f in _song_files(song):
            if not f.exists():  # a ._ sidecar that moved with its file (exFAT 4TB)
                continue
            to = dest_root / path_to_rel(f.parent).lstrip("@") / f.name
            to.parent.mkdir(parents=True, exist_ok=True)
            if to.exists():
                to = to.with_name(f"{to.stem} {stamp}{to.suffix}")
            try:
                shutil.move(str(f), str(to))
                moved.append([str(f), str(to)])
                if f == song:
                    _nb().moved(f, to)  # its notebook stays; Undo brings the song back to it
            except OSError as e:  # keep going so the log (and Undo) still covers what did move
                _log(f"remove: couldn't move {f.name} ({e})")
        mark = None  # the notebook is found by sound, so nothing to take out or put back
        log["songs"].append({"rel": rel, "moved": moved, "mark": mark, "tray": t.get(rel)})
    tray_remove([x["rel"] for x in log["songs"]])
    d = STATE / "removed"; d.mkdir(exist_ok=True)
    _write(d / f"removed-{stamp}.json", log)
    _log(f"Removed {len(log['songs'])} song(s) and their stems to {dest_root} (undo: removed-{stamp}.json)")
    return {"ok": True, "stamp": stamp, "songs": len(log["songs"]), "files": sum(len(x["moved"]) for x in log["songs"]), "to": str(dest_root)}


def undo_remove(stamp: str) -> dict:
    f = STATE / "removed" / f"removed-{stamp}.json"
    log = _read(f, None)
    if not log:
        raise ValueError("Nothing to undo for that removal")
    back = 0
    for x in log["songs"]:
        for a, b in reversed(x["moved"]):
            if Path(b).exists() and not Path(a).exists():
                Path(a).parent.mkdir(parents=True, exist_ok=True)
                shutil.move(b, a); back += 1
                _nb().moved(Path(b), Path(a))
        song = rel_to_path(x["rel"])
        if x.get("mark") is not None:
            save_mark(song, **x["mark"])
        if x.get("tray"):
            with LOCK:
                tt = tray()
                if not any(y["rel"] == x["rel"] for y in tt):
                    tt.append(x["tray"]); _save_tray(tt)
    f.rename(f.with_name(f.name + ".undone"))
    return {"ok": True, "files": back, "songs": len(log["songs"])}


_SONG_CHORDS: dict = {}


def song_chords(rel: str) -> dict:
    """Chords of each part (Andy 19:34-19:38 UTC Dec 16): letters for the app (Am F C G), the number loop and family
    for Live tags (6-4-1-5, "Pop four"), and the part's own key when it leaves the song's key. Andy's typed chords for
    a part (marks "part_chords", by the part's beat) win over what the app hears.
    Returns {"key", "keys": every key the song uses, "parts": [{b, name, letters, numbers, family, key, by}]}."""
    import numpy as np
    import chords as CH
    s = rel_to_path(rel)
    m = mark_of(s)
    key = m.get("key") if m.get("key_by_andy") else key_of(base_name(s))
    fixed = m.get("part_chords") or {}
    ps = song_parts(rel).get("parts") or []
    ton = stem_path(s, "ton")
    out = {"key": key, "keys": [key] if key else [], "parts": []}
    if not ps:
        return out
    g = read_asd(s) or {}
    mk = g.get("markers") or []
    heard = None
    if ton and len(mk) >= 2:
        ck = (str(ton), Path(ton).stat().st_mtime, json.dumps(ps), json.dumps(mk))
        if _SONG_CHORDS.get("k") == ck:
            heard = _SONG_CHORDS["v"]
        else:
            try:
                ch, t = _chord_frames(ton)
                mb, ms = np.array([x[0] for x in mk], float), np.array([x[1] for x in mk], float)
                spb = (ms[-1] - ms[0]) / max(1e-9, mb[-1] - mb[0])

                def sec(b):  # beat -> seconds through the warp, straight on past the first/last marker
                    if b < mb[0]:
                        return float(ms[0] + (b - mb[0]) * spb)
                    if b > mb[-1]:
                        return float(ms[-1] + (b - mb[-1]) * spb)
                    return float(np.interp(b, mb, ms))
                N = bar_len(s)
                end_b = mb[-1] + (float(t[-1]) - ms[-1]) / spb if len(t) else mb[-1]
                heard = []
                for i, p in enumerate(ps):
                    b0 = float(p["b"])
                    b1 = float(ps[i + 1]["b"]) if i + 1 < len(ps) else end_b
                    edges = [sec(x) for x in np.arange(b0, b1 + 0.01, N)]
                    heard.append(CH.bar_chords(ch, t, edges) if len(edges) > 1 else [])
                _SONG_CHORDS.update(k=ck, v=heard)
            except Exception as e:  # noqa: BLE001
                _log(f"chords: {s.name}: {type(e).__name__}: {e}")
                heard = None
    for i, p in enumerate(ps):
        mine = fixed.get(f"{float(p['b']):g}")
        bars = mine.split() if mine else (heard[i] if heard else [])
        pr = CH.part_progression(bars, key) if bars else {"letters": [], "loop": [], "numbers": "", "family": None}
        pk = CH.part_key(bars, key)
        if pk:  # numbers count from the part's own key
            pr = CH.part_progression(bars, pk)
            if pk not in out["keys"]:
                out["keys"].append(pk)
        out["parts"].append({"b": p["b"], "name": p.get("name"), "letters": pr["loop"], "heard": pr["letters"], "numbers": pr["numbers"],
                             "family": pr["family"], "key": pk, "by": "andy" if mine else ("app" if heard else None)})
    _save_chord_sum(s, m, out)
    return out


def _chord_sum(sc: dict) -> dict:
    """One line per song for the library: the loop most parts play (ties: the earlier part), its family, every key."""
    from collections import Counter
    nums = [p["numbers"] for p in sc.get("parts") or [] if p.get("numbers")]
    if not nums:
        return {"keys": sc.get("keys") or []} if len(sc.get("keys") or []) > 1 else {}
    c = Counter(nums)
    top = max(nums, key=lambda n: (c[n], -nums.index(n)))
    fam = next((p["family"] for p in sc["parts"] if p.get("numbers") == top and p.get("family")), None)
    out = {"numbers": top, "keys": sc.get("keys") or []}
    if fam:
        out["family"] = fam
    return out


def _save_chord_sum(s: Path, m: dict, sc: dict) -> None:
    try:
        cs = _chord_sum(sc)
        if cs != (m.get("chord_sum") or {}):
            save_mark(s, chord_sum=cs or None)
    except Exception as e:  # noqa: BLE001
        _log(f"chord_sum: {s.name}: {type(e).__name__}: {e}")


def set_part_chords(rel: str, b: float, text: str) -> dict:
    """Andy types a part's chords (right-click a part, 19:38 UTC Dec 16), e.g. "Am F C G". Empty = back to the app's.
    Kept in marks "part_chords" by the part's beat; also the answer key for scoring the chord reader."""
    import chords as CH
    s = rel_to_path(rel)
    cur = dict(mark_of(s).get("part_chords") or {})
    words = [w for w in str(text or "").replace(",", " ").replace("|", " ").split() if w]
    bad = [w for w in words if not CH.parse(w)]
    if bad:
        raise ValueError(f"not a chord: {' '.join(bad)}")
    k = f"{float(b):g}"
    if words:
        cur[k] = " ".join(CH.pretty(w) for w in words)
    else:
        cur.pop(k, None)
    save_mark(s, part_chords=cur or None)
    return song_chords(rel)


def chord_tags(rel: str) -> list:
    """Live tags for a song's chords (Andy 19:35-19:36 UTC Dec 16): Chords|6-4-1-5 per distinct loop, Chord family|Pop
    four, and Key|X for every other key the song uses (the main key tag is written already)."""
    try:
        sc = song_chords(rel)
    except Exception:  # noqa: BLE001
        return []
    out = []
    for p in sc["parts"]:
        if p["numbers"] and 2 <= p["numbers"].count("-") + 1 <= 8 and f"Chords|{p['numbers']}" not in out:
            out.append(f"Chords|{p['numbers']}")
        if p["family"] and f"Chord family|{p['family']}" not in out:
            out.append(f"Chord family|{p['family']}")
    out += [f"Key|{k}" for k in sc["keys"][1:]]
    return out


def _beat_map(s: Path):
    """(seconds -> beats, beats -> seconds) through the full song's warp, straight on past the ends; None without."""
    import numpy as np
    mk = (read_asd(s) or {}).get("markers") or []
    if len(mk) < 2:
        return None
    mb, ms = np.array([x[0] for x in mk], float), np.array([x[1] for x in mk], float)
    spb = (ms[-1] - ms[0]) / max(1e-9, mb[-1] - mb[0])

    def to_b(t):
        t = np.asarray(t, float)
        return np.where(t < ms[0], mb[0] + (t - ms[0]) / spb, np.where(t > ms[-1], mb[-1] + (t - ms[-1]) / spb, np.interp(t, ms, mb)))

    def to_s(b):
        b = np.asarray(b, float)
        return np.where(b < mb[0], ms[0] + (b - mb[0]) * spb, np.where(b > mb[-1], ms[-1] + (b - mb[-1]) * spb, np.interp(b, mb, ms)))
    return to_b, to_s


def chord_blocks(rel: str) -> dict:
    """Every chord as a block where it changes (the Tonal Lane): see lanes.chord_lane."""
    import lanes
    return lanes.lane(rel, "ton")


def set_chord_block(rel: str, b0: float, chord: str | None, b1: float | None = None, draft: bool = False) -> dict:
    """Andy picks a chord block's chord (right-click, best guesses first). None/"" = back to the app's."""
    import lanes
    return lanes.set_chord(rel, b0, chord, b1, draft)
