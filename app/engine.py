"""The stem app's engine (ADR 0067-0070): library, prep tray, the batch run, per-song edits and export.

Rules it keeps:
- The full song's warp map is only ever written when it doesn't exist yet, or when Andy edits the song (ADR 0069).
- Stems are never warped on their own: their .asd is a straight copy of the full song's markers (ADR 0069).
- A batch asks its questions first, then runs without stopping; songs it was unsure about are flagged (ADR 0070).
- Originals are never edited. App state lives on the internal disk, never in the music folder.
"""
from __future__ import annotations

import contextlib
import copy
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
STEM_TAG = re.compile(r" \((drm|vox|ton|loop1|loop2|tonA|tonB|ful|fill\d*|perc|bgv)( [A-Za-z0-9 \-]+)?\)$")  # "(drm Chorus 1)" = a part loop (Push 2 design)
TYPES = ("drm", "ton", "vox", "fill")
LOCK = threading.RLock()

DEFAULT_ANSWERS = {"feel": "auto"}  # clip starts and the pickup went (every clip starts on Bar 1, Andy 06:26 Dec 18)


def last_answers() -> dict:
    """The last run's batch answers (what Rescan, new downloads and test runs start with). "from" (start from a
    folder preset) is never asked any more: settings are the same for every song, so an old saved one is left out."""
    a = {k: v for k, v in _read(STATE / "last-answers.json", {}).items() if k != "from"}
    return {**DEFAULT_ANSWERS, **a}


DEFAULT_SETTINGS = {
    "nOrder": "Artist - Song (tag)", "nKey": "A#m", "nBpm": "Whole (118)", "nOff": "On (+1)", "nClash": "V2",
    "nArt": "Plain (no apostrophes/accents)",
    "streamSplit": False,  # speed review (Andy 19:36): one long Modal run, each song split as it lands; off until tested on a few songs
    "parallel": 2,  # Andy 2026-12-12 11:08 (2 after the 3-at-once sort swapped on the 16 GB Mac): songs listened to at once (worker processes); 1 = one at a time
    "startDb": {"drm": -20, "fill": -20, "vox": -40, "ton": -40},
    "gainWarnDb": 20,
    "markerEvery": "Every 2 bars",  # Andy 2026-12-11: a warp marker on the 1 every 8 beats
    # Andy 2026-12-12 (ADR 0071): drift tolerance (a bar's 1 gets a marker when the band is further than this off the
    # straight line) and the only grid flag: the markers miss the drum hits by more than offDrumsMs
    "driftMs": 30, "offDrumsMs": 20,
    # Andy 2026-12-12 (ADR 0073): (tonA)/(tonB) section loops from the tonal stem, this many bars long
    "sections": "On", "sectionBars": 8,
    "launch": {"ful": "Trigger", "drm": "Trigger", "ton": "Trigger", "vox": "Trigger", "fill": "Gate"},
    "quant": "Global", "velocity": 0,
    # Andy 2026-12-12: the felt tempo is part of a folder's preset, not a batch question
    "answers": {"feel": "auto"},
}
LAUNCH_MODES = ["Trigger", "Gate", "Toggle", "Repeat"]
QUANTS = ["Global", "None", "8 Bars", "4 Bars", "2 Bars", "1 Bar", "1/2", "1/2T", "1/4", "1/4T", "1/8", "1/8T", "1/16", "1/16T", "1/32"]


def clip_settings(folder: Path, base: str, typ: str) -> dict:
    """Launch settings for one clip's .asd: the song's own choices from the track view, else the folder defaults
    from Settings (Live's default launch; fills Gate). The clip itself never loops: only the rack pads loop a section."""
    s = settings(folder)
    m = next((mark_of(folder / (base + x)) for x in (".flac", ".wav", ".aif", ".aiff") if (folder / (base + x)).exists()), {})
    out = {}
    # Andy 06:51 Dec 18: no start, end or loop on the whole song or a stem; only the rack pads loop their section
    out["loop_on"] = False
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
    if format_proof.CACHE_DIR is None:
        format_proof.CACHE_DIR = str(STATE / "cache" / "transients")
    if format_proof.FEEL is None:  # ADR 0071: feel detection settles 70 vs 140 and 3:2, from the drum stem when there is one
        import feel
        format_proof.FEEL = lambda p, b, d, bpm: feel.decide(p, b, d, bpm, stem_path(Path(p), "drm"))
        format_proof.TAPPED = lambda p: andy_tempo((_nb().grid(Path(p)) or (0, 0, ""))[2])  # his tempo outranks the name's
    if format_proof.CLOUD_BEATS is None:  # Andy Dec 23: beats heard on a Lightning GPU stand in for the Mac's (app/cloud.py)
        import cloud
        format_proof.CLOUD_BEATS = cloud.beats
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


PRESET_KEYS = ("typeLearned", "answers", "markerEvery", "driftMs", "offDrumsMs", "gainWarnDb", "launch", "quant", "velocity", "fillQuant", "fillVelocity", "sections", "sectionBars", "export")


# Andy 01:41 Dec 25 ("cache data that rarely changes ... and invalidate it when it's edited"): settings.json is 2.3 MB
# (mostly the old folder presets) and took ~13 ms to parse, and one page request asked for it up to 8 times (Downloads,
# health, Tags words, questions). The settings are now worked out once per settings.json stamp (and folder preset) and
# kept until the file changes: a save here, or any other program writing it, gives it a new stamp.
_SETTINGS_BUILT: dict = {}
BIG_SETTINGS = ("folder_tuning", "tunings")  # the old presets: big, never drawn by the page (settings_for_page)


def _settings_copy(s: dict) -> dict:
    """A copy callers may change freely: everything deep-copied except the two big preset maps, which are copied one
    level down (their entries are only read; tuning.save_preset replaces a whole entry). ~0.2 ms instead of 25."""
    return {k: (dict(v) if k in BIG_SETTINGS and isinstance(v, dict) else copy.deepcopy(v)) for k, v in s.items()}


def settings(folder: Path | None = None):
    """App settings. With a folder: overlaid with that folder's preset (ADR 0072: a preset is the whole recipe,
    Beat finder numbers plus Grid, Stems and Clips settings; names stay app-wide). Kept until settings.json changes."""
    raw = _settings_raw()
    stamp = _SETTINGS_RAW["k"]
    name = None
    if folder is not None:
        try:
            name = (raw.get("folder_tuning") or {}).get(path_to_rel(Path(folder)))
        except ValueError:
            name = None
    key = (stamp, folder is not None, name)
    hit = _SETTINGS_BUILT.get(key) if stamp is not None else None
    if hit is None:
        hit = _settings_build(raw, name if folder is not None else False)
        if stamp is not None:
            if len(_SETTINGS_BUILT) > 50 or any(k[0] != stamp for k in _SETTINGS_BUILT):
                _SETTINGS_BUILT.clear()  # an older stamp's answers are never asked for again
            _SETTINGS_BUILT[key] = hit
    return _settings_copy(hit)


def settings_for_page() -> dict:
    """/api/settings: the settings without the old folder presets (1.9 of its 2 MB; no screen draws them)."""
    return {k: v for k, v in settings().items() if k not in BIG_SETTINGS}


def _settings_build(raw: dict, name) -> dict:
    """settings() worked out from settings.json as read (raw is shared: copied here, never changed). name False = the
    app-wide settings; otherwise the folder's preset name (None when it has none)."""
    import stepset  # every pipeline step's switch and dial, with the default the step itself uses (stepset.TABLE)
    s = {**stepset.defaults(), **copy.deepcopy(DEFAULT_SETTINGS)}
    s.update(raw)
    if name is not False:
        ps = ((s.get("tunings") or {}).get(name) or {}).get("settings") or {}
        base_tl = s.get("typeLearned") or {}
        # Andy's grill Dec 24 ("Same for every song"): a folder's preset no longer changes any setting; only the
        # lessons it learned (typeLearned) still count. The old presets were copied to Stem App/Old presets.
        ps = {k: v for k, v in ps.items() if k == "typeLearned"}
        s.update(ps)
        if "typeLearned" in ps:  # app-wide lessons fill in the types the folder's own preset hasn't learned (09:01)
            pt = ps.get("typeLearned") or {}
            s["typeLearned"] = {op: {**(base_tl.get(op) or {}), **(pt.get(op) or {})} for op in set(base_tl) | set(pt)}
    return s


def forget_settings():
    """Drop the kept settings (save_settings calls it; the stamp check would catch the change anyway)."""
    _SETTINGS_BUILT.clear()
    _SETTINGS_RAW.update(k=None, v={})
    _SCAN_SIG.clear()


def save_settings(new: dict):
    """Write only Andy's own choices: settings.json keeps what he changed, never a copy of the defaults (a default
    changed later in stepset.TABLE or DEFAULT_SETTINGS then reaches him). Read and written under one lock."""
    with _SETTINGS_LOCK:
        s = _read(STATE / "settings.json", {})
        s.update(new or {})
        _write(STATE / "settings.json", s)
        forget_settings()
    try:
        import stepset
        stepset.forget()
    except Exception:  # noqa: BLE001
        pass
    return settings()


_SETTINGS_LOCK = threading.RLock()


def copy_old_presets() -> Path | None:
    """Andy's grill Dec 24: settings are the same for every song. The old folder presets (tunings + which folder used
    which) are copied once to Stem App/Old presets, so nothing he made is lost. They stay in settings.json too."""
    s = _read(STATE / "settings.json", {})
    if s.get("presetsCopied") or not (s.get("tunings") or s.get("folder_tuning")):
        return None
    d = app_home() / "Old presets"
    d.mkdir(parents=True, exist_ok=True)
    f = d / ("presets-" + time.strftime("%Y%m%d-%H%M%S") + ".json")
    f.write_text(json.dumps({"tunings": s.get("tunings") or {}, "folder_tuning": s.get("folder_tuning") or {}}, indent=1))
    save_settings({"presetsCopied": str(f)})
    return f


def is_full_song(p: Path) -> bool:
    if p.suffix.lower() not in AUDIO or p.name.startswith("."):
        return False
    return not STEM_TAG.search(p.stem) or p.stem.endswith(" (ful)")


def stems_dir(song: Path) -> Path:
    """Where a song's new stems go: beside it in the new layout (Era/Genre/Artist/Album/Song/, Andy Dec 23: one
    folder per song holding ful/drm/ton/vox), else the old Stems/ folder."""
    return song.parent if in_song_folder(song) else song.parent / "Stems"


# Andy Dec 23 20:36: set-aside songs (damaged, spare copies) live in Music Stems/"Music Stems (set aside)" in the
# library's own Era/Genre/... layout; the app never lists, scans or splits them
from layout import SET_ASIDE  # noqa: E402  (app/layout.py reads the library's layout)


def set_aside_dir() -> Path:
    """Music Stems/"Music Stems (set aside)": damaged songs, spare copies, old stems and stems with no full song, each
    at its library path below it (Andy Dec 23 20:36 + 20:40)."""
    return ROOT / SET_ASIDE


def skip_dir(name: str) -> bool:
    """Folders the library walk never enters: app/helper folders, old Stems/ and the set-aside songs."""
    return name.startswith(("_", ".")) or name in ("Stems", SET_ASIDE)


def in_song_folder(song: Path) -> bool:
    """Era/Genre/Artist/Album (year)/Song/file, Era/Garage/Song/file (app/layout.py)."""
    import layout
    try:
        return layout.in_song_folder(Path(song).relative_to(ROOT))
    except ValueError:
        return False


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
    return None


def norm_mark(e: dict) -> dict:
    return _nb().normalize(e)


def mark_of(song: Path) -> dict:
    """One song's marks from its notebook (a copy; {} when it has none). His old parts, saved before parts said who
    made them, come with "by": "andy" (partowner.stamped)."""
    import partowner
    return partowner.stamped(_nb().read(Path(song)))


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
            import partowner
            out[k.stem] = partowner.stamped(m)
    return out


def save_mark(song: Path, **kw):
    with LOCK:
        return _nb().update(song, by=who(), why=",".join(kw)[:80], **kw)


# ---------- library ----------
_is_full_song = is_full_song
_SET_RELS: dict = {"at": 0.0, "rels": set(), "busy": False}


def set_rels() -> set:
    """The songs Andy set (or checked), for the Library's folder counts. Read in the background (every notebook), kept
    a minute; the first call answers with an empty set rather than wait."""
    if time.time() - _SET_RELS["at"] > 60 and not _SET_RELS["busy"]:
        _SET_RELS["busy"] = True

        def walk():
            try:
                out = set()
                for r in songs_under(""):
                    m = mark_of(rel_to_path(r))
                    if m.get("locked") or m.get("confirmed"):
                        out.add(r)
                _SET_RELS.update(rels=out, at=time.time())
            finally:
                _SET_RELS["busy"] = False
        threading.Thread(target=walk, daemon=True).start()
    return _SET_RELS["rels"]


def tree(max_depth: int = 3, fresh: bool = False):
    if fresh:
        forget_folders()
    out = []
    # the Library's folder counts are the songs it lists: every song but a new download still on its way
    # (Andy's card 05:25 Dec 24; downloads.on_its_way)
    import downloads as D
    sets, new = set_rels(), D.new_rels()

    def count(rels) -> int:
        return sum(1 for r in rels if r in sets or not D.on_its_way(r, new))

    def walk(d: str, r: str, depth: int):  # the folder walk remembers each folder until it changes (_listing)
        for name in sorted(_listing(d)[1], key=str.lower):
            k, kr = os.path.join(d, name), f"{r}/{name}" if r else name
            songs, _ = _listing(k)
            if depth + 1 < max_depth:  # n = songs right in this folder (the Folders panel adds up the subfolders)
                n = count(f"{kr}/{x}" for x in songs)
            else:  # the deepest folder listed counts everything under it (catalog: Era/Genre/Artist/Album/Song)
                n = count(songs_under(kr))
            out.append({"rel": kr, "name": name, "depth": depth, "n": n})
            if depth + 1 < max_depth:
                walk(k, kr, depth + 1)

    if ROOT.is_dir():
        n0 = count(_listing(str(ROOT))[0])
        out.insert(0, {"rel": "", "name": ROOT.name, "depth": 0, "n": n0})
        walk(str(ROOT), "", 1)
    for pre, base in extra_roots().items():  # Stem App/Reference songs, listed after the library
        if pre == REF and base.is_dir():
            out.append({"rel": pre, "name": base.name, "depth": 0, "n": count(f"{pre}/{x}" for x in _listing(str(base))[0])})
            walk(str(base), pre, 1)
    return {"root": str(ROOT), "folders": out, "online": ROOT.is_dir()}


def song_status(p: Path) -> str:
    if stem_path(p, "drm") or stem_path(p, "vox") or stem_path(p, "ton"):
        return "stems ready"
    return ""


_DIRS: dict = {}  # folder -> (its mtime_ns, [song file names], [sub folders], read at): the library walk's memory
DIRS_FRESH_S = 1800  # a folder is read again after this anyway (a drive whose folder times don't move); Refresh folders now


def _listing(d: str):
    """A folder's songs and sub folders, read again only when the folder changed (its mtime moves whenever a file
    or folder in it is added, removed or renamed). Andy 03:41 UTC Dec 24, "why is library just stuck loading?":
    the walk of 7,015 folders took 7-11 s on every Library load, even when nothing had changed."""
    try:
        mt = os.stat(d).st_mtime_ns
    except OSError:
        _DIRS.pop(d, None)
        return [], []
    h = _DIRS.get(d)
    if h and h[0] == mt and time.time() - h[3] < DIRS_FRESH_S:
        return h[1], h[2]
    songs, subs = [], []
    try:
        with os.scandir(d) as it:
            for e in it:
                try:
                    if e.is_dir(follow_symlinks=False):
                        if not skip_dir(e.name):
                            subs.append(e.name)
                    elif is_full_song(Path(e.name)):
                        songs.append(e.name)
                except OSError:
                    continue
    except OSError:
        return [], []
    songs.sort()
    subs.sort()
    _DIRS[d] = (mt, songs, subs, time.time())
    return songs, subs


def forget_folders():
    """Refresh folders: the next walk reads every folder again."""
    _DIRS.clear()


def songs_under(rel: str):
    d = rel_to_path(rel)
    base = path_to_rel(d) if rel else ""
    out = []

    def walk(dp: str, r: str):
        songs, subs = _listing(dp)
        out.extend(f"{r}/{n}" if r else n for n in songs)
        for n in subs:
            walk(os.path.join(dp, n), f"{r}/{n}" if r else n)
    walk(str(d), base)
    return out


_LIB_BPM = {}


def parse_song_name(stem: str):
    """Artist, title and key from a file name, in every style the library has used (app/songname.py)."""
    import songname
    return songname.parse(stem)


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


def _folder_bpms(folder: Path, only=None):
    """Tempo per song from its notebook's grid (straight-line fit), cached until any notebook changes.
    only: just these file names (a test run), so one check doesn't refit every song in their folders."""
    mt = _nb().stamp()
    hit = _LIB_BPM.get(str(folder))
    if hit and hit[0] == mt:
        return hit[1]
    out = {}
    try:
        cache = _nb().folder_grids((folder / n for n in only) if only else (k for k in folder.iterdir() if is_full_song(k)))
        fit = _fp().fit_tempo
        from warpmap import main_tempo
        for name, (b, _d) in cache.items():
            try:
                bb = from_groove(b, drop=mark_of(folder / name).get("drop"))
                # Andy 05:56 Dec 18: a song that changes tempo shows the tempo most of it is played at
                m = None
                if len(bb) > 8:  # on the same walked beats the warp markers sit on (a tracker slip can't fake a change)
                    rb, _k = _fp().regular_beats(bb, float(bb[0]))
                    m = main_tempo([[float(i), float(t)] for i, t in enumerate(rb) if i % 4 == 0])
                t = float(m if m is not None else fit(bb))
                out[name] = float(round(t)) or round(t, 2)  # Andy 06:48 Dec 18: songs play at a whole-number tempo
            except Exception:  # noqa: BLE001
                pass
    except Exception:  # noqa: BLE001
        return {}
    if not only:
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
    import songtags  # vocals: one word (old) or his list from the Tags pop-up (Dec 24)
    voc = ", ".join(songtags.as_list(mk.get("vocals"))) or None
    return {"era": song_era(rel), "chords": cs.get("numbers") or None, "family": cs.get("family") or None,
            "cparts": cs.get("parts") or [], "keys": cs.get("keys") or [], "vocals": voc, "mood": songtags.as_list(mk.get("mood")), "drums": mk.get("drums") or None,
            "inst": fams, "inst_all": [x[1] if isinstance(x, (list, tuple)) and len(x) > 1 else x for x in ins]}


_LIB_ROWS: dict = {}  # song rel -> (what it was built from, its row): the song list rebuilds only songs that changed
_LIB_ALL: dict = {}  # (folder, run) -> (what it was built from, the whole answer)


def _mtime(f: Path):
    try:
        return f.stat().st_mtime_ns
    except OSError:
        return None


def _row_sig(p: Path, extra) -> tuple:
    """What one song's list row is built from: its notebook file and its audio file (a scan, Set or edit moves one)."""
    nb = _nb()
    try:
        sid = nb.id_of(p)
    except Exception:  # noqa: BLE001
        sid = None
    import relfiles
    heard = relfiles.find("partsai", path_to_rel(p))  # new sections bring a new "sure"
    return (sid, _mtime(nb._doc_file(sid)) if sid else None, _mtime(p), _mtime(heard) if heard else None, extra)


_LIB_LOCKS: dict = {}
_LIB_LOCKS_GUARD = threading.Lock()


def library(rel: str, run: int | None = None):
    """One song list (_library). Andy 17:40 Dec 24 ("its still taking long"): the server's start-up warm-up and a
    reloaded page asked for the same whole-library list at once and both built it from scratch; now the second one
    waits for the first and gets the kept answer. Only the SAME list waits: one lock for all lists (PR 550) made a
    reloaded page's Library list wait 3 minutes behind the warm-up building every era's list."""
    with _LIB_LOCKS_GUARD:
        lk = _LIB_LOCKS.setdefault((rel, run), threading.Lock())
    with lk:
        return _library(rel, run)


def _library(rel: str, run: int | None = None):
    """Andy 2026-12-12: one song list per folder (subfolders included) with artist, title, key, BPM and tags.
    run: only that test run's songs (Andy 15:42 Dec 18, "load the 48": Check read all 4,068 to show them).
    Andy 17:54 Dec 20 ("make switching library lists feel faster"): the answer is kept. Nothing written since -> the
    same answer at once; otherwise only the songs whose notebook or file changed are rebuilt (4,067 songs took 3-28 s)."""
    import tuning
    if run is None:
        rels = songs_under(rel)
    else:
        import testruns
        want = testruns.rels_of(run)  # the merged Check test holds every beat run's songs (Andy's card Dec 26)
        rels = [r for r in want if (not rel or r.startswith(rel + "/")) and rel_to_path(r).is_file()]
    try:
        import train
        tfile = train.FILE
    except Exception:  # noqa: BLE001
        train, tfile = None, None
    sig = (_nb().stamp(), _mtime(tuning.GROUPS), _mtime(tfile) if tfile else None, tuple(rels), _mtime(STATE / "tray.json"),
           _mtime(STATE / "downloads.json") if run is None else None, _mtime(STATE / "cuts.json"),
           _settings_stamp(), _mtime(STATE / "partsai"))  # a Scan setting change turns songs Old scan (or back): bug scan Dec 24 evening #1
    hit = _LIB_ALL.get((rel, run))
    if hit and hit[0] == sig:
        out = hit[1]
        return {**out, "bytes": folder_bytes(rel) if run is None else None}
    gdata = _read(tuning.GROUPS, {})
    gsong = {}
    for v in gdata.values():
        for r, t in (v.get("songs") or {}).items():
            if t.get("group") and t.get("group") != "Not measured":
                gsong[r] = [x.strip() for x in t["group"].split(" · ") if x.strip()]
    try:
        T = train._read()["songs"] if train else {}
    except Exception:  # noqa: BLE001
        train, T = None, {}
    import partsai
    rows, todo = {}, []
    for r in rels:
        p = rel_to_path(r)
        rs = _row_sig(p, (json.dumps(T.get(r), sort_keys=True, default=str), tuple(gsong.get(r, []))))
        h = _LIB_ROWS.get(r)
        if h and h[0] == rs:
            rows[r] = h[1]
        else:
            todo.append((r, p, rs))
    names = {}
    for r, p, _rs in todo:
        names.setdefault(p.parent, []).append(p.name)
    bpms = {}
    for folder, ns in names.items():  # one fit per changed song (a whole folder only when all of it changed)
        bpms[folder] = _folder_bpms(folder, None if len(ns) > 200 and run is None else ns)
    for r, p, rs in todo:
        d = parse_song_name(p.stem)
        mk = mark_of(p)
        d["key"] = mk.get("key") or d.get("key") or song_key(p)  # key_used: Andy's pick, else Keysh's (Dec 23)
        bpm = bpms.get(p.parent, {}).get(p.name) or d.pop("bpm_name", None) or name_bpm(p)
        d.pop("bpm_name", None)
        inst = ["Instrumental"] if mk.get("instrumental") else []
        cs = mk.get("chord_sum") or {}
        mt, mwhy = last_change(p)
        row = {"rel": r, "name": p.name, **d, "bpm": bpm, "mtime": mt, "mwhy": mwhy, "tags": gsong.get(r, []) + inst, **list_cols(r, mk, cs), "fill": bool(mk.get("fill")), "locked": bool(mk.get("locked")), "set": bool(mk.get("locked") or mk.get("confirmed")), "train": bool(mk.get("locked")), "lanes_left": train.lanes_left(r, T.get(r)) if train and mk.get("locked") else [], "relearned": mk.get("relearned") if not mk.get("confirmed") else None, "unsure": unsure_word(mk), "sure": sureness(mk, partsai.saved_sure(r))}
        _LIB_ROWS[r] = (rs, row)
        rows[r] = row
    import cuts
    marked = cuts.any_marks()
    for r in rels:  # Live / Alt cut: worked out here because it changes without the song's notebook
        rows[r]["cut"] = cuts.mark(rel_to_path(r)) if marked else None
    keep = rels
    tm = tray_map()
    takes, old = scan_takes(rels, with_redo=True)  # Andy's card 05:25 Dec 24: songs Scan would still take say "Not scanned" (one rule with scan_songs)
    for r in rels:
        rows[r]["unscanned"] = r in takes or (tm.get(r) or {}).get("st") == "running"
        rows[r]["oldscan"] = r in old and (tm.get(r) or {}).get("st") != "running"  # Andy's card Dec 24 17:15: "Old scan", not "Not scanned"
    if run is None:  # every song but a new download still on its way, which shows in the Downloads tab (downloads.py)
        import downloads as D
        new = D.new_rels()
        keep = [r for r in rels if rows[r].get("set") or not D.on_its_way(r, new)]
    out = {"rel": rel, "songs": [rows[r] for r in keep], "waiting": len(rels) - len(keep)}
    _LIB_ALL[(rel, run)] = (sig, out)
    return {**out, "bytes": folder_bytes(rel) if run is None else None}  # sizing walks the whole folder


_FOLDER_BYTES: dict = {}


def _walk_bytes(rel: str):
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
        n = None
    _FOLDER_BYTES[rel or ""] = (time.time(), n)


def folder_bytes(rel: str):
    """The folder's size on disk, everything in it (stems, .asd) included. Remembered for 5 minutes (Andy 02:16).
    Walking every stem on the 4TB took seconds, so the song list never waits for it (Andy 17:54 Dec 20): the last size
    is given at once and a fresh walk runs behind it (None the very first time)."""
    k = rel or ""
    hit = _FOLDER_BYTES.get(k)
    if not hit or (time.time() - hit[0] >= 300 and not hit[2:]):
        _FOLDER_BYTES[k] = (hit[0], hit[1], "walking") if hit else (0.0, None, "walking")
        threading.Thread(target=_walk_bytes, args=(rel,), daemon=True).start()
        hit = _FOLDER_BYTES[k]
    return hit[1]


# ---------- prep tray ----------
def tray():
    # Andy Dec 23 20:36: songs in "Music Stems (set aside)" are never listed, scanned or split, so the run list skips
    # them (the next write drops their rows)
    return [_notes_apart(x) for x in _read(STATE / "tray.json", []) if not _set_aside_rel(x.get("rel"))]


# Andy 23:24 UTC Dec 23 (pipeline grill): Problem marks only for must-fix (damaged, trimmed or missing stem, no beat,
# key still unsure). Tempo changes, beats off the drums and a quiet stem are NOTES: shown as flags on the warp % line
# under the waveform, never a Problem mark. Old rows are read the same way (nothing to rewrite).
SCAN_NOTE = re.compile(r"^(tempo\b|beats off the drums|(drm|ton|vox) low\b)", re.I)


# Settings › Problem marks (Andy's grill Dec 24): each kind of mark has a switch; a kind he turns off becomes a note
MARK_KINDS = {"markDamaged": re.compile(r"damaged|decode|can't read", re.I), "markTrimmed": re.compile(r"trimm|shorter than", re.I),
              "markMissing": re.compile(r"stem missing|silent", re.I), "markNoBeat": re.compile(r"no beat", re.I),
              "markKey": re.compile(r"\bkey\b", re.I)}


def _is_note(f) -> bool:
    if not isinstance(f, str):
        return False
    if SCAN_NOTE.match(f):
        return True
    try:
        import stepset
        return any(rx.search(f) for k, rx in MARK_KINDS.items() if not stepset.on(k))
    except Exception:  # noqa: BLE001
        return False


def split_flags(flags) -> tuple:
    """(must-fix flags, notes) from a list of Scan's flags."""
    flags = list(flags or [])
    return [f for f in flags if not _is_note(f)], [f for f in flags if _is_note(f)]


MISSING = re.compile(r"^(drm|ton|vox) stem missing$")


def _missing_again(x: dict) -> dict:
    """Rows scanned before Andy's 04:21 Dec 24 rule still carry "vox stem missing" on instrumentals and "drm stem missing"
    on ballads: those flags are checked again when the list is read (only rows that have one, so the list stays quick)."""
    old = [f for f in x.get("flags") or [] if isinstance(f, str) and MISSING.match(f)]
    if not old or not missing_only_if_sound():
        return x
    try:
        now = {f"{t} stem missing" for t in missing_stems(rel_to_path(x["rel"]))}
    except Exception:  # noqa: BLE001
        return x
    flags = [f for f in x["flags"] if not (isinstance(f, str) and MISSING.match(f)) or f in now]
    if len(flags) == len(x["flags"]):
        return x
    x = dict(x, flags=flags)
    if x.get("pile") == "hard":
        x["pile_why"] = [w for w in x.get("pile_why") or [] if not (isinstance(w, str) and MISSING.match(w)) or w in now]
        if not any(not _is_note(f) for f in flags if isinstance(f, str)):
            x["pile"] = "easy"
    return x


def _notes_apart(x: dict) -> dict:
    x = _missing_again(x)
    if not any(_is_note(f) for f in x.get("flags") or [] if isinstance(f, str)):
        return x
    probs, notes = split_flags(x["flags"])
    x = dict(x, flags=probs, notes=list(dict.fromkeys(list(x.get("notes") or []) + notes)))
    if x.get("pile") == "hard":
        x["pile_why"] = [w for w in x.get("pile_why") or [] if not _is_note(w)]
        if not probs:
            x["pile"] = "easy"
    return x


def _set_aside_path(p) -> bool:
    import layout
    return layout.is_set_aside(Path(p))


def _set_aside_rel(rel) -> bool:
    import layout
    return isinstance(rel, str) and layout.is_set_aside(rel)


_TRAY_KEPT: dict = {"k": None, "t": None, "m": None}


def tray_kept() -> list:
    """tray() kept until tray.json (or settings.json, which says how missing stems are read) changes. READ ONLY: the
    rows are shared, so callers that change a row and save it use tray(). Andy 01:41 Dec 25: the 3.4 MB run list was
    parsed again by every list that looks songs up in it (health button, Library, Downloads)."""
    try:
        st = (STATE / "tray.json").stat()
        k = (st.st_mtime_ns, st.st_size, _settings_stamp())
    except OSError:
        k = None
    if k is None or _TRAY_KEPT["k"] != k:
        t = tray()
        _TRAY_KEPT.update(k=k, t=t, m=None)
    return _TRAY_KEPT["t"]


def tray_map() -> dict:
    """The run list read once, keyed by song rel (for loops that look up many songs). READ ONLY (see tray_kept)."""
    t = tray_kept()
    if _TRAY_KEPT["m"] is None or _TRAY_KEPT["t"] is not t:
        _TRAY_KEPT["m"] = {x["rel"]: x for x in t}
    return _TRAY_KEPT["m"]


_TRAY_ROWS: dict = {"sig": None, "by": {}}


def tray_row(rel: str, default=None):
    """One song's run-list row (a fresh copy each call), or default when the song isn't on the list. The list (2.8 MB)
    is read once until it changes: Check's song list asked for 47 rows and parsed it 47 times (Andy 18:14 Dec 21)."""
    f = STATE / "tray.json"
    try:
        st = f.stat()
        sig = (st.st_size, st.st_mtime_ns)
    except OSError:
        sig = None
    if sig is None or sig != _TRAY_ROWS["sig"] or time.time() - st.st_mtime < 2:  # just written: its clock step may hide a rewrite
        by: dict = {}
        for x in tray():
            if x.get("rel"):
                by.setdefault(x["rel"], x)  # the first row, as before
        _TRAY_ROWS.update(sig=sig, by=by)
    x = _TRAY_ROWS["by"].get(rel)
    return copy.deepcopy(x) if x is not None else default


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
    if m.get("time") in ("12/8", "6/8") or (not m.get("time") and m.get("time_scan") in ("12/8", "6/8")):
        return "slow128"  # Dec 23: a ballad counted at the big beat sits on the triplet grid
    if m.get("time") == "3/4" or (not m.get("time") and m.get("time_scan") == "3/4"):
        return "straight"  # a waltz keeps its real tempo, straight beats
    bc = x.get("bar_count") or {}
    if not bc.get("bpm"):
        return None  # not heard yet, or no drums to judge by
    if bc.get("count") == "threes":
        return "slow128"
    if float(bc.get("swing") or 0.0) >= FEEL_NUM["swing"]:
        return "swung"
    return "straight"


LIVE_TEMPO = False  # Andy 08:27 Dec 18: "Drop Live tempo, Feel a tag"


def song_live(x: dict, m: dict | None = None) -> bool:
    """The Live tempo switch for the tray: his switch, an old feel "live", else a loose count with no feel picked.
    Always False since Live tempo was dropped (Andy 08:27 Dec 18)."""
    if not LIVE_TEMPO:
        return False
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
    out = save_song(rel, {"drop": t0, "intro": "none", "section": None, "fills": []})
    try:  # Andy's card 23:56 Dec 19: a No beat answer teaches Scan (Beats: the feel; Bar 1: the first sound)
        import train
        train.mark_checked(rel, {0, 7})
    except Exception as e:  # noqa: BLE001
        _log(f"{song.name}: No beat not counted for Scan ({e})")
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
            import grooves
            x["time"] = grooves.time_sig(mm or {}, x["feel"]) if x["feel"] != "nobeat" else None  # Dec 23: the library's Time column
            x["set"] = bool(mm and (mm.get("locked") or mm.get("confirmed")))  # audit Dec 17b: the Set button is what makes a song set
            x["fills_open"] = regions_open(mm or {})
            if x["fills_open"]:  # fills that have earned it for this kind of song don't ask (spot checks still do)
                import earn
                x["fills_open"] = earn.asks(x, "fills", mm)
            x["cut_ready"] = bool(mm and mm.get("confirmed") and not x["fills_open"]
                                  and (mm.get("fills") or mm.get("loops")) and not mm.get("cut_at"))
        except Exception:  # noqa: BLE001
            x["feel"] = None
    _TRAY_VIEW.update(key=key, t=t, v=_TRAY_VIEW.get("v", 0) + 1)
    return t


def tray_view_row(rel: str) -> dict:
    """One song's row as the page sees it (tray_view: feel, set, fills_open, cut_ready), {} when it isn't on the list.
    The stored row (tray_row) has none of those: reading fills_open there always said "no fills open"."""
    t = tray_view()
    if _TRAY_VIEW.get("by_for") is not t:
        _TRAY_VIEW.update(by={x.get("rel"): x for x in t}, by_for=t)
    return dict(_TRAY_VIEW["by"].get(rel) or {})


def tray_version() -> int:
    """Goes up each time tray_view() works the list out again, so the page's 2-second poll can skip an unchanged list."""
    tray_view()
    return _TRAY_VIEW.get("v", 0)


def _save_tray(t):
    _write(STATE / "tray.json", t)
    _TRAY_KEPT.update(k=None, t=None, m=None)


def tray_add(rels):
    with LOCK:
        t = tray()
        have = {x["rel"] for x in t}
        for r in rels:
            p = rel_to_path(r)
            if r in have or _set_aside_rel(r) or not p.is_file():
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
    if not _tray_defer(rel, "u", kw):
        tray_apply([(rel, "u", kw)])


def tray_step(rel, step, val):
    if not _tray_defer(rel, "s", (step, val)):
        tray_apply([(rel, "s", (step, val))])


_TRAY_BATCH = threading.local()


@contextlib.contextmanager
def tray_batch(every: float = 1.0):
    """Run-list changes made inside (tray_update / tray_step, also from functions it calls) are written together.
    tray.json is ~2.8 MB, and each change read and wrote all of it again, so a loop over 1,000 songs read and wrote it
    1,000 times. Inside a batch the changes wait and go in one write, at the end and then at most once every `every`
    seconds, so the page still sees a long job move along. Per thread: other threads keep writing straight away."""
    if getattr(_TRAY_BATCH, "q", None) is not None:  # already in a batch: the outer one writes
        yield
        return
    _TRAY_BATCH.q, _TRAY_BATCH.at, _TRAY_BATCH.every = [], time.time(), every
    try:
        yield
    finally:
        q, _TRAY_BATCH.q = _TRAY_BATCH.q, None
        tray_apply(q)


def _tray_defer(rel, kind, arg) -> bool:
    q = getattr(_TRAY_BATCH, "q", None)
    if q is None:
        return False
    q.append((rel, kind, arg))
    if time.time() - _TRAY_BATCH.at >= _TRAY_BATCH.every:
        _TRAY_BATCH.q, _TRAY_BATCH.at = [], time.time()
        tray_apply(q)
    return True


def tray_apply(changes: list):
    """Apply run-list changes in order with one read and one write. Every row of a song changes, as before."""
    if not changes:
        return
    with LOCK:
        t = tray()
        by: dict = {}
        for x in t:
            by.setdefault(x["rel"], []).append(x)
        for rel, kind, arg in changes:
            for x in by.get(rel, ()):
                if kind == "u":
                    x.update(arg)
                else:
                    x.setdefault("steps", {})[arg[0]] = arg[1]
        _save_tray(t)


# ---------- beats ----------
def stem_hits(song: Path, tag: str = "drm", band=None):
    """Hit times (s) heard in one stem (spectral flux, so a hihat over a steady bed of hats still shows). Found once per
    stem file and saved in STATE/hits/ (rebuilt when the file changes); None when the song has no such stem."""
    f = stem_path(song, tag)
    if not f or "Silent stems" in str(f.parent) or not Path(f).exists():
        return None
    import hashlib
    import json
    st = Path(f).stat()
    d = _hear()._dir().parent / "hits"
    d.mkdir(parents=True, exist_ok=True)
    key = f"{f}|{st.st_size}|{int(st.st_mtime)}|v2" + ("" if band is None else f"|band{tuple(band)}")
    cf = d / (hashlib.sha1(key.encode()).hexdigest()[:20] + ".json")
    try:
        return json.loads(cf.read_text())
    except Exception:  # noqa: BLE001
        pass
    from drums import flux_hits
    hits = flux_hits(f) if band is None else flux_hits(f, band=band)
    _write_bytes(cf, json.dumps(hits).encode())
    return hits


def drum_hits(song: Path):
    """The Drums stem's hits, for the warp strip's hit marks and snapping (Andy 17:23 Dec 18)."""
    return stem_hits(song, "drm")


LOW_TONAL = (40, 300, 8)  # the low end of the Tonal stem: bass notes, the bottom of guitar and piano chords


def fill_half(song: Path, b, d, note):
    """Beat This's beats with any stretch it tracked at half speed filled in (warpmap.fill_half_stretches), checked
    against the Tonal stem's low end. Andy 21:3x Dec 20, Behind Blue Eyes: the acoustic intro came out at 66 BPM in a
    132 BPM song. The song's beat is the name's BPM, else the median beat. Returns (b, d, note)."""
    import numpy as np
    import warpmap as WM
    try:
        bpm = song_bpm(song)  # his tapped tempo, else the median beat
        bb = np.asarray(b, float)
        period = 60 / bpm if bpm else float(np.median(np.diff(bb))) if len(bb) > 2 else None
        # A whole song tracked at half the name's BPM (Behind Blue Eyes: 63 vs 132.54, "TEMPO MISMATCH") is filled too:
        # the name's BPM is the one he wants (slow songs are named at half time), and the Tonal check keeps a song
        # that really is slow as it is.
        try:
            low = stem_hits(song, "ton", band=LOW_TONAL)
        except Exception:  # noqa: BLE001
            low = None
        nb_, nd, runs = WM.fill_half_stretches(b, d, period, low)
        if runs:
            _log(f"{song.name}: half-speed stretch filled {runs}")
            return nb_, nd, f"{note}; filled half speed {', '.join(f'{a:.0f}-{z:.0f}s' for a, z in runs)}"
    except Exception as e:  # noqa: BLE001
        _log(f"{song.name}: half-speed check skipped ({e})")
    return b, d, note


def meter_guess(song: Path, b, d):
    """A grid the tracker just heard: Scan's guess for a song heard in 3s (meter.py; Andy's grill Dec 23). A ballad's
    grid goes to its big beat; the guess is kept as mark time_scan. Never on a set song."""
    try:
        m = mark_of(song)
        if m.get("confirmed") or m.get("locked") or m.get("time"):
            return None
        import meter
        r = meter.apply(song, b, d)
        if r:
            _log(f"{song.name}: heard in 3s, Scan guesses {r['time']} ({r['bpm_was']:g} -> {r['bpm']:g} BPM)")
        return r
    except Exception as e:  # noqa: BLE001
        _log(f"{song.name}: 3s check skipped ({e})")
        return None


def track_beats(song: Path):
    """The tracker's (beats, downs, note, model) for one song: run in the server's helper process (apart.py)."""
    b, d, note = _fp().song_beats(song)
    return b, d, note, _fp().BEAT_MODEL


def beats_for(song: Path):
    """Beat This beats + downbeats and the tempo note, kept in the song's notebook (tracked once)."""
    g = _nb().grid(song)
    if g is None:
        import apart
        b, d, note, model = apart.call("engine.track_beats", song)
        b, d, note = fill_half(song, b, d, note)
        store_beats(song, b, d, note, model=model)
        meter_guess(song, b, d)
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


def _pre_checks(s: Path) -> dict:
    """The parent's per-song checks that only listen (no writing), done in the worker: the drum stem's onset
    envelope (grid-off-the-drums check) and the stem levels (gain check)."""
    import numpy as np
    out = {}
    aps = _aps()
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


def _analyze_song(sp: str, keys_too: bool = True) -> dict:
    import soundfile
    _AUDIO["on"] = True
    try:
        with _DecodeCache(soundfile):
            return _analyze_song_(sp, keys_too)
    finally:
        _AUDIO.update(on=False, f=None, data=None)


def _analyze_song_(sp: str, keys_too: bool = True) -> dict:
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
        out["beat_model"] = _fp().BEAT_MODEL
    else:
        b, d, note = got
    b, d = np.asarray(b, float), np.asarray(d, float)
    out.update(b=b.tolist(), d=d.tolist(), note=note)
    tick("beats")
    if len(b) < 4:  # no beat found at all (voice, ambient, spoken): set aside by _drop_and_clips, nothing to find
        return out
    if not keys_too:  # re-sorting into piles: the key check isn't used (speed review, Andy 19:3x)
        return out
    try:
        import keys
        out["ks"] = keys.analyze(s)
    except Exception:  # noqa: BLE001  no Keysh, or it failed: the parent runs the key check itself
        pass
    tick("key")
    try:  # Andy 09:39 Dec 22: chords are read here, 4 songs at once, and saved for the parent to find
        ton = stem_path(s, "ton")
        if ton:
            _chord_frames(ton, s, fresh=True, downs=out["d"])
    except Exception as e:  # noqa: BLE001  the parent reads them itself
        out["chords_err"] = str(e)[:200]
    tick("chords")
    try:
        out["pre"] = _pre_checks(s)
    except Exception as e:  # noqa: BLE001
        out["pre_err"] = str(e)
    tick("checks")
    try:  # the pipeline map's suggestion 1 (build order step 3, Andy 23:47 UTC Dec 23): the workers finish their own songs
        _finish_heard(s, out)
    except Exception as e:  # noqa: BLE001  the parent hears what's missing itself, as before
        out["finish_err"] = str(e)[:200]
    tick("finish")
    return out


def _finish_heard(s: Path, out: dict):
    """The listening that used to run one song at a time in the parent ("warp+flags", ~14 s a song on Dec 23, the
    bottleneck once 4 workers listen), heard here in the worker instead. Writes nothing the parent writes: the
    half-speed fill comes back in out["filled"], each stem's first sound in out["firsts"], and the hits go into
    their own per-song cache file (hits.song_hits), where the parent finds them."""
    import numpy as np
    b, d, note = np.asarray(out["b"], float), np.asarray(out["d"], float), out["note"]
    if out.get("new_beats"):
        b, d, note = fill_half(s, b, d, note)
        import sure as SU
        b, d, fw = SU.fence_grid(b, d)  # Andy Dec 28: Scan's tempo stays between 60 and 190
        note = f"{note}; {fw}" if fw else note
        out["filled"] = {"b": np.asarray(b, float).tolist(), "d": np.asarray(d, float).tolist(), "note": note}
    aps = _aps()
    import tuning
    tp = tuning.current(s)
    sdb = dict(aps.START_DB)
    sdb.update({k: float(tp["start"][k]) for k in ("drm", "ton", "vox")})
    firsts = {}
    for typ in ("drm", "ton", "vox"):
        f = stem_path(s, typ)
        if f:
            st = f.stat()
            t0 = aps.stem_first_sound(f, s, float(sdb[typ]))
            firsts[typ] = {"stem": str(f), "size": int(st.st_size), "mtime": int(st.st_mtime), "db": float(sdb[typ]),
                           "t": None if t0 is None else float(t0)}
    out["firsts"] = firsts
    if all(v["t"] is not None for v in firsts.values()):  # a silent stem is deleted first, which changes the hits
        import hits as H
        H.band_hits(s, b, d)
    if out.get("new_beats") and settings(s.parent).get("sureCheck", True):
        out["sure_in"] = sure_listen(s, b, firsts)


BEAT_RIGHT = 0.94  # where both listens agree, the 1 was on his beat on 94 of 100 checked songs (Dec 28, 121 sure songs)


def bar1_adrift(mk: dict) -> bool:
    """Is Scan's Bar 1 somewhere it counted no beats? Andy Jan 2 2027 (Romeo, Basement Jaxx: "sure 100% for bar 1 ... very
    wrong", the 1 is at 23 s): Bar 1 sat at 17.3 s, the first beat Scan counted is at 23.0, and the warp stretched one beat
    over 4.5 s to join them. The two listens only compare bar lines further into the song, so they still agreed."""
    sw, t = mk.get("scan_warp") or {}, mk.get("drop")
    try:
        beat = 60.0 / float(sw["bpm"])
        if t is not None and float(sw["beats"][1]) - float(t) > 1.5 * beat:
            return True
        m = sorted([float(b), float(s)] for b, s in sw.get("markers") or [] if float(b) >= 0)
        return len(m) > 1 and m[0][0] == 0 and (m[1][1] - m[0][1]) / ((m[1][0] - m[0][0]) * beat) > 1.8
    except (KeyError, IndexError, TypeError, ValueError, ZeroDivisionError):
        return False


def bar1_quiet(mk: dict) -> bool:
    """Did Scan hear almost nothing where its Bar 1 sits (sure.quiet_at)? Kept with the spot it was heard at, so it no
    longer counts once Bar 1 has moved."""
    at, t = (mk.get("scan_sure") or {}).get("quiet_at"), mk.get("drop")
    return isinstance(at, (int, float)) and isinstance(t, (int, float)) and abs(at - t) < 0.02


def quiet_bar1(s: Path, t: float | None) -> bool:
    """sure.quiet_at on the song's Drums and Tonal stems, for a new scan. False when it can't be heard."""
    import sure as SU
    if t is None:
        return False
    try:
        out = silent_stems(s)
        fs = [stem_path(s, k) for k in ("drm", "ton") if k not in out]
        return SU.quiet_at([f for f in fs if f and Path(f).exists()], float(t))
    except Exception as e:  # noqa: BLE001
        _log(f"{s.name}: level at Bar 1 skipped ({type(e).__name__}: {e})")
        return False


def unsure_word(mk: dict):
    """Why Scan wasn't sure of this song's tempo and Bar 1, for the quiet mark in the Status column (Andy's card Dec 27);
    None when it was sure, never listened twice, or Andy has set or checked the song (his answer stands, not Scan's)."""
    sv = mk.get("scan_sure")
    if not isinstance(sv, dict) or mk.get("locked") or mk.get("confirmed"):
        return None
    if bar1_adrift(mk):
        return "Bar 1 sits before the first beat Scan counted"
    if bar1_quiet(mk):
        return "almost nothing plays where Bar 1 sits"
    if sv.get("sure"):
        return None
    return str(sv.get("why") or "the two listens differ")


def sureness(mk: dict, parts: int | None = None) -> dict:
    """How sure Scan is of each thing it guessed, in percent, for the Library's Sure column (Andy's cards Jan 1 2027):
    beat = tempo and Bar 1 (how much of the second listen agrees, times how often that is right), warp = beats with a drum hit under them, key = the key
    listener's own confidence, parts = partsai.saved_sure. A part Scan kept no number for is left out. {} once Andy has set or checked the song, and
    no key or sections where he picked them: his answer isn't a guess."""
    if mk.get("locked") or mk.get("confirmed"):
        return {}
    kc = mk.get("key_check") or {}
    agree = (mk.get("scan_sure") or {}).get("agree")
    if isinstance(agree, (int, float)):  # how often that much agreement was right; near nothing when Bar 1 is adrift or on near silence
        agree = min(agree, 1.0) * (0.1 if bar1_adrift(mk) or bar1_quiet(mk) else BEAT_RIGHT)
    got = {"beat": agree, "warp": (mk.get("scan_warp") or {}).get("trust"),
           "key": None if mk.get("key_by_andy") else kc.get("conf", kc.get("confidence")),
           "parts": None if mk.get("parts_by_andy") or parts is None else parts / 100}
    return {k: round(100 * min(1.0, max(0.0, float(v)))) for k, v in got.items() if isinstance(v, (int, float))}


def sure_listen(s: Path, b, firsts: dict | None = None) -> dict:
    """What "is Scan sure?" needs to hear (sure.py; Andy's plan Dec 27-28: Scan sets every song and puts a quiet unsure
    mark on the ones it wasn't sure of): the beat listener's answer for the song from 40% in, and how hard the kick and
    the snare's crack hit on each beat of the Drums stem. About 8 s a song. Each part that fails is left out with its
    error, and the song then simply counts as unsure."""
    import sure as SU
    out: dict = {}
    try:
        out["second"] = SU.second_listen(s, _fp()._beat_this())
    except Exception as e:  # noqa: BLE001
        out["second_error"] = f"{type(e).__name__}: {e}"[:200]
    try:
        fd = drum_stem(s)
        if fd and Path(fd).exists() and ((firsts or {}).get("drm") or {}).get("t") is not None:
            k, c, lv = SU.drum_levels_of(fd, b)
            out["kick"], out["crack"], out["level"] = ([round(float(x), 3) for x in v] for v in (k, c, lv))
            out["first_hit"] = next(iter(stem_hits(s, "drm") or []), None)
    except Exception as e:  # noqa: BLE001
        out["drums_error"] = f"{type(e).__name__}: {e}"[:200]
    return out


def sure_of(b, bar1, heard: dict | None, downs=None) -> tuple[float | None, dict]:
    """Scan's Bar 1 after the snare-beat fix, and whether Scan is sure of the song: (bar1, {"sure", "agree", "why",
    "moved"}). On a song it isn't sure of, Bar 1 goes to the first drum hit when the drums play from there and it is a 1
    by the listener's bar lines (downs); the song stays marked unsure. Arithmetic only (sure.py), so the parent does it
    from what the worker heard."""
    import numpy as np
    import sure as SU
    heard = heard or {}
    b = np.asarray(b, float)
    moved = 0
    if bar1 is not None and len(b):
        moved = SU.snare_shift(b, bar1, heard.get("kick"), heard.get("crack"))
        i = int(np.argmin(np.abs(b - float(bar1)))) + moved
        if moved and 0 <= i < len(b):
            bar1 = float(b[i])
        else:
            moved = 0
    sec = heard.get("second") or {}
    b2 = [x for x in sec.get("beats") or [] if x >= (sec.get("cut") or 0)]
    v = SU.sure(b, bar1, b2, sec.get("downs") or []) if sec else {"sure": False, "agree": 0.0, "why": "no second listen"}
    if bar1 is not None and not v["sure"]:
        j = SU.first_hit_one(b, downs, heard.get("first_hit"), heard.get("level"))
        if j is not None and float(b[j]) != float(bar1):
            bar1, moved = float(b[j]), 0
            v = {**v, "first_hit": True}
    return bar1, {**v, "agree": round(float(v["agree"]), 2), "moved": int(moved)}


def ratio_beats(beats, r: float, bar1=None):
    """Beats at r times the tempo (2/3, 3/2, 4/3 ...) that follow the old beats' timing, one of them on Bar 1 (or the
    first old beat). Old beat k sits at index k; new beat j sits at index i0 + j / r."""
    import numpy as np
    ob = np.asarray(beats, float)
    idx = np.arange(len(ob), dtype=float)
    i0 = float(np.interp(float(bar1), ob, idx)) if bar1 is not None and ob[0] <= float(bar1) <= ob[-1] else 0.0
    step = 1.0 / r
    k0, k1 = -int(np.floor(i0 / step)), int(np.floor((len(ob) - 1 - i0) / step))
    at = i0 + np.arange(k0, k1 + 1) * step
    return np.interp(at, idx, ob)


def tempo_beats(beats, bpm: float, bar1=None):
    """Andy 21:51 Dec 19 (Stop Doggin' Me): an even grid at the tempo he set, following the tracked beats. Beat This
    there counts 195 for a while, then 65 (the same music three times slower), then 195 again; one ratio of its median
    gave 67 and 22 BPM. Walks out from Bar 1 one beat at a time (the last 8 gaps' median, kept within 10% of his
    tempo) and takes a tracked beat within 15% of a beat of where the next one should be, so every switch stays in step."""
    import numpy as np
    ob = np.sort(np.asarray(beats, float))
    P0 = 60.0 / float(bpm)
    start = float(bar1) if bar1 is not None else float(ob[0])
    lo, hi = max(0.0, float(ob[0]) - P0), float(ob[-1]) + 0.15 * P0

    def walk(d):
        out, gaps, t = [], [P0] * 8, start
        while True:
            spb = min(max(float(np.median(gaps[-8:])), P0 * 0.9), P0 * 1.1)
            want = t + d * spb
            if (d > 0 and want > hi) or (d < 0 and want < lo):
                return out
            j = int(np.argmin(abs(ob - want)))
            got = float(ob[j]) if abs(ob[j] - want) <= 0.15 * spb else want
            gaps.append(abs(got - t))
            out.append(got)
            t = got
    return np.array(walk(-1)[::-1] + [start] + walk(1))


def warp_beats(markers, end: float):
    """The whole beats of his warp, in seconds, and its bar lines (every 4, one on Bar 1). Before the first marker and
    after the last one the grid runs straight on at its speed there, as in Live."""
    import numpy as np
    mk = sorted((float(b), float(t)) for b, t in markers)
    far = lambda m, ms: next((n for n in ms if abs(n[0] - m[0]) >= 1), ms[-1])  # Live's last two markers sit 1/32 beat apart
    head, tail = far(mk[0], mk[1:]), far(mk[-1], mk[-2::-1])
    s0, s1 = ((m[1] - n[1]) / (m[0] - n[0]) for m, n in ((mk[0], head), (mk[-1], tail)))
    if mk[0][1] > 0 and s0 > 0:
        mk.insert(0, (mk[0][0] - mk[0][1] / s0, 0.0))
    if mk[-1][1] < end and s1 > 0:
        mk.append((mk[-1][0] + (end - mk[-1][1]) / s1, end))
    x, y = [m[0] for m in mk], [m[1] for m in mk]
    k = np.arange(int(np.ceil(x[0] - 1e-6)), int(np.floor(x[-1] + 1e-6)) + 1)
    t = np.interp(k, x, y)
    ok = (t >= 0) & (t <= end)
    return t[ok], t[ok & (k % 4 == 0)]


def lost_count(beats, markers, slack=2.5) -> bool:
    """True when the beats count another number than his warp over the stretch both cover: the listener went to half or
    double speed somewhere (Stand Still and It's Over, Jan 1 2027). A silent intro the listener left out is no slip."""
    import numpy as np
    mk = sorted((float(b), float(t)) for b, t in markers)
    b = np.sort(np.asarray(beats, float))
    b = b[(b >= mk[0][1]) & (b <= mk[-1][1])]
    if len(b) < 9:
        return False
    k = np.interp(b[[0, -1]], [m[1] for m in mk], [m[0] for m in mk])
    return abs((len(b) - 1) - float(k[1] - k[0])) > slack


def beats_from_his_warp(song: Path, markers, fields: dict, before: dict, end: float):
    """Set saves his warp: a beat list that lost count of it is replaced by the warp's own beats."""
    import numpy as np
    b, _, note = beats_for(song)
    b = np.asarray(b, float)
    if len(markers) < 2 or len(b) < 9 or not lost_count(b, markers):
        return False
    wb, wd = warp_beats(markers, end)
    if len(wb) < 9:
        return False
    store_beats(song, wb, wd, note if andy_tempo(note) else f"beats from his warp (was {note})")
    recount_beats(fields, before, b, wb, fields.get("drop", before.get("drop")))
    return True


def his_tempo_grid(song: Path, bpm: float, fields: dict, before: dict, sb, b1, markers=None):
    """The beat grid at the tempo Andy set (tapped or picked): the tracker's own beats split or merged to his BPM,
    noted "tempo x… by Andy (N; was …)" so later regrids keep it and Scan's octave pick uses it (song_bpm).
    markers: his saved warp. When the tracker's beats can't be brought to his BPM (it heard the tempo jump: The Beach,
    Jan 1 2027, 120 in the warp and 180 in the beats), the beats are his warp's."""
    import numpy as np
    ob, od, onote = fill_half(song, *(_nb().first_grid(song) or beats_for(song)))  # the tracker's own beats (half-speed stretches filled, Dec 20), not a grid re-tracked from old marks (He's Mine)
    ob_ = np.asarray(ob, float)
    q = faster_ratio(ob_, bpm, b1)
    fb = ratio_beats(ob_, q, b1) if q else tempo_beats(ob, bpm, b1)  # ×2 etc: split every tracked beat (the walk's window is too narrow at 250)
    k0 = int(np.argmin(abs(ob_ - float(b1)))) if b1 is not None else 0
    r = float(np.median(np.diff(ob_[k0:k0 + 17]))) / (60 / bpm)  # beats here: tracker's count -> new count
    k1 = int(np.argmin(abs(fb - float(b1)))) if b1 is not None else 0
    od = fb[k1 % 4::4]  # bar lines every 4 new beats, one on Bar 1 (the old ones fall between beats at 2/3, 3/4 ...)
    if markers and len(markers) > 1:
        wb, wd = warp_beats(markers, float(ob_[-1]) + 60 / bpm)
        near = lambda b: abs(float(np.median(np.diff(b))) * bpm / 60 - 1)
        if len(wb) > 8 and near(wb) < 0.05 and (near(fb) >= 0.05 or lost_count(fb, markers)):
            fb, od = wb, wd
    store_beats(song, fb, od, f"tempo x{r:.3g} by Andy ({bpm:.2f}; was {onote})")  # the BPM he chose, kept by a later Regrid
    recount_beats(fields, before, sb, fb, b1)  # the same times, counted in the new beats (the saved grid may not be the tracker's)


def song_bpm(song: Path):
    """The song's tempo for picking Beat This's octave (half/double) and filling half-speed stretches: the tempo Andy
    set by hand (Andy 23:24 Dec 20: "instead of the bpm in the filename can we tap in the tempo"), else None."""
    try:
        g = _nb().grid(song)
        t = andy_tempo(g[2]) if g is not None else None
        if t:
            return t
    except Exception:  # noqa: BLE001
        pass
    return None  # Andy's card 23:50 Dec 20 ("Drop it everywhere"): the file name's BPM is not used


def andy_tempo(note: str):
    """The BPM Andy set by hand, from a grid note "tempo x… by Andy (133.00; was …)", else None."""
    import re
    m = re.match(r"tempo \S+ by Andy \(([\d.]+);", note or "")  # "tempo x0.333 …" and "tempo ×2 …"
    return float(m.group(1)) if m else None


def kept_ratio_tempo(saved, first, b1, tol=0.03):
    """The saved grid's BPM around Bar 1 when it is a simple multiple of the first listen's (×2, ÷2, ×3, 3:2 … within
    3%): a tempo chosen on purpose that a plain regrid keeps (3 O'Clock Blues 71 -> 143). Else None (a re-tracked grid
    that drifted, like He's Mine 134 vs 126, is not kept)."""
    import numpy as np
    sv, fs = np.asarray(saved, float), np.asarray(first, float)
    if len(sv) < 9 or len(fs) < 9 or b1 is None:
        return None
    gap = lambda b: float(np.median(np.diff(b[int(np.argmin(abs(b - float(b1)))):][:17])))
    r = gap(fs) / gap(sv)
    if abs(r - 1) <= tol:
        return None
    if any(abs(r / q - 1) <= tol for q in (2, 0.5, 3, 1 / 3, 1.5, 2 / 3, 4 / 3, 0.75, 4, 0.25)):
        return 60 / gap(sv)
    return None


def faster_ratio(first, bpm, b1, tol=0.03):
    """bpm as a simple multiple above the first listen's tempo at Bar 1 (2, 3, 4, 3:2, 4:3, within 3%), else None."""
    import numpy as np
    fs = np.asarray(first, float)
    if len(fs) < 9 or b1 is None:
        return None
    q = float(bpm) * float(np.median(np.diff(fs[int(np.argmin(abs(fs - float(b1)))):][:17]))) / 60
    return next((r for r in (2, 3, 4, 1.5, 4 / 3) if abs(q / r - 1) <= tol), None)


def recount_beats(fields, before, old, new, b1):
    """Intro, Pickup and the Section are counted in beats from Bar 1: when the beats change, count the same moments
    in the new ones (Dec 19: one ratio slipped the Section closer to Bar 1 on every regrid)."""
    import numpy as np
    old, new = np.asarray(old, float), np.asarray(new, float)
    if b1 is None or len(old) < 2 or len(new) < 2:
        return

    def t_of(k):  # seconds at beat index k of the old beats (straight on past either end)
        if k <= 0:
            return float(old[0] + k * (old[1] - old[0]))
        if k >= len(old) - 1:
            return float(old[-1] + (k - len(old) + 1) * (old[-1] - old[-2]))
        return float(np.interp(k, np.arange(len(old)), old))

    def k_of(t):  # beat index of time t in the new beats
        if t <= new[0]:
            return float((t - new[0]) / (new[1] - new[0]))
        if t >= new[-1]:
            return float(len(new) - 1 + (t - new[-1]) / (new[-1] - new[-2]))
        return float(np.interp(t, new, np.arange(len(new))))
    ko, kn = float(np.interp(float(b1), old, np.arange(len(old)))), k_of(float(b1))
    move = lambda v: round(k_of(t_of(ko + float(v))) - kn, 4)
    at = lambda t: round(k_of(float(t)) - kn, 4)  # a moment saved in seconds is counted straight from its time
    for k, tk in (("intro_beat", "intro_time"), ("pickup_beat", "pickup_time")):
        v, t = fields.get(k, before.get(k)), fields.get(tk, before.get(tk))
        if v is not None:
            fields[k] = at(t) if t is not None else move(v)
    sc = fields.get("section", before.get("section"))
    if isinstance(sc, list) and len(sc) == 2:
        fields["section"] = [at(sc[1]) if sc[1] is not None else move(sc[0]), sc[1]]


def store_beats(song: Path, b, d, note: str, model: str | None = None):
    with LOCK:
        _nb().set_grid(song, b, d, note, by=who(), why="grid", model=model)


def refit_from_anchor(song: Path, drop_t: float, anchor):
    """Andy 2026-12-12 05:09: the fix flow is the Drop plus one warp marker dragged onto a later 1 (any bar after the
    Drop; further apart = steadier tempo). The grid is rebuilt from those two: straight between, following the band
    outside them. Works with or without an Intro."""
    import numpy as np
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
    was, now = float(np.median(np.diff(b))), float(np.median(np.diff(nb)))
    if not 0.4 < now / was < 2.5:  # Love and Happiness (Set, Dec 30): a mark counted in other bars made 100 BPM into 21.8; half and double stay possible
        _log(f"{song.name}: not re-tracked from your marker ({60 / now:.1f} BPM, the song is at {60 / was:.1f})")
        return None
    store_beats(song, nb, nd, note)
    _log(f"{song.name}: {note}")
    return note


def forget_beats(song: Path):
    """Drop a song's grid so the next Grid step tracks it again (the old one stays in its history)."""
    with LOCK:
        _nb().forget_grid(song, by=who())


def _beat_levels(song, beats):
    """Per-beat levels (beat i -> i+1), each relative to its stem's groove level: kick, snare, drums, bass, other."""
    import numpy as np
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
OPENINGS_MORE = {"leadin": "Pickup", "countin": "Count-in", "acappella": "A cappella intro", "fadein": "Fade-in / live crowd",
                 "djintro": "DJ intro", "build": "Build and drop", "spoken": "Spoken / skit intro", "freetime": "Free-time intro"}
OPENINGS.update(OPENINGS_MORE)
OPENINGS_ALL = {**OLD_OPENINGS, **OPENINGS}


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
        # this one is a drum pickup (Sho' You Right). A sparse groove whose bass comes late in the bar counts (Dr. Feelgood)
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
    a shuffle stays in 4. (Tried on 6 marked 12/8 songs and 14 in 4.)"""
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


# ---------- song view ----------
def has_warp(audio: Path) -> bool:
    """An .asd counts as a warp only with 2+ markers; Live also writes analysis-only .asd files when it opens a song."""
    g = read_asd(audio)
    return bool(g) and "markers" in g and len(g["markers"] or []) >= 2


_ASD_READ: dict = {}  # .asd path -> ((size, mtime_ns), answer): each read starts asdtool (~0.09 s)


def read_asd(audio: Path):
    """The clip's warp as Live saved it. Remembered until the .asd file changes (Andy 18:14 Dec 21, "make it feel more
    zippy": Check's song list read ~96 .asd files one by one, 8.4 s on every load, and each song open ~0.3 s)."""
    asd = audio.with_name(audio.name + ".asd")
    try:
        st = asd.stat()
    except OSError:
        _ASD_READ.pop(str(asd), None)
        return None
    sig, kept = (st.st_size, st.st_mtime_ns), _ASD_READ.get(str(asd))
    if kept and kept[0] == sig:
        return copy.deepcopy(kept[1])  # callers may change what they get
    try:
        g = _fp().tool("read", asd)
    except BaseException as e:  # noqa: BLE001  (tool raises SystemExit on a bad file)
        return {"error": str(e)}  # not kept: a half-written file reads again next time
    out = {"markers": g["markers"], "mode": g["warp"]["Mode"], "start": g["clip"]["LoopStart"],
           "end": g["clip"]["LoopEnd"], "loop_on": g["clip"]["LoopOn"], "saved": g["default_clip_saved"]}
    if len(_ASD_READ) > 20000:
        _ASD_READ.clear()
    if time.time() - st.st_mtime > 2:  # a file changed just now may change again within the drive's clock step: read it fresh
        _ASD_READ[str(asd)] = (sig, copy.deepcopy(out))
    return out


GRID_NAMES = {"beatnet": "BeatNet+", "plpdp": "PLPDP"}  # other beat finders Check can show beside Scan's


def grids_file(rel: str) -> Path:
    """Where the other beat finders' beats for a song are kept: STATE/alt-grids/<hash>.json, {"rel", "<name>": {beats,
    downs}}. Worked out ahead of time on the Mac (their own Python: BeatNet+ needs madmom), never by the app itself."""
    import hashlib
    return STATE / "alt-grids" / (hashlib.sha1(rel.encode()).hexdigest()[:20] + ".json")


def alt_grids(song: Path, rel: str, hits=None) -> dict:
    """Andy 19:32 UTC Dec 27 ("a check where i can see all checks and choose which one is closest", card: all three on
    the waveform): each other finder's beats and downbeats with the tempo and Bar 1 Scan would guess from them, the same
    way it does from its own (scan_bar1). Empty when none were worked out for this song."""
    import numpy as np
    d = _read(grids_file(rel), {})
    out = {}
    for k, name in GRID_NAMES.items():
        g = d.get(k) or {}
        bb = sorted(float(x) for x in g.get("beats") or [])
        if len(bb) < 8:
            continue
        dd = sorted(float(x) for x in g.get("downs") or []) or bb[::4]
        bpm = 60.0 / float(np.median(np.diff(bb)))
        try:
            b1 = scan_bar1(song, np.asarray(bb), np.asarray(dd), hits=hits)
        except Exception:  # noqa: BLE001
            b1 = None
        out[k] = {"name": name, "beats": [round(x, 4) for x in bb], "downs": [round(x, 4) for x in dd],
                  "bpm": round(bpm, 2), "bar1": round(float(b1 if b1 is not None else dd[0]), 4)}
    return out


def heard(rel: str) -> dict:
    """Everything Scan heard in a song, for the page: beats, downs, tempo_note, hits, drum_hits, drm_all, snares,
    fills_all, unsure, suggested (Scan's Bar 1 when the song has no warp yet), and an <name>_error for each part that
    failed. Slow (finds beats when they aren't kept); the page asks for it after the quick song details and adds every
    key to the song it opened (/api/song/heard), so a new heard fact needs no change on the page."""
    song = rel_to_path(rel)
    mk0 = mark_of(song)
    full = read_asd(song)
    import fills as FL
    out: dict = {}
    try:
        b, d, note = beats_for(song)
        out["beats"] = [round(float(x), 4) for x in b]
        out["downs"] = [round(float(x), 4) for x in d]
        out["tempo_note"] = note
        try:
            out["loose"] = loose_song(song, b)
        except Exception as e:  # noqa: BLE001
            out["loose_error"] = f"{type(e).__name__}: {e}"
        clear = None
        try:  # Andy's grill Dec 21: the hits each stem shows (hits.py); drum_hits = the band's, for snapping and Q
            import hits as H
            sh = H.song_hits(song, b, d)
            clear = sh.get("clear", sh["ful"]) or None  # what Scan's own Bar 1 guess lands on (hits.band_hits)
            out["hits"] = {k: sh[k] for k in ("ful", "drm", "ton", "vox")}
            try:  # Andy 20:23 Dec 21 (Barry White): every drum onset, fills included, for lining up a pickup before Bar 1
                # (hits["drm"] keeps only the main pattern, which dropped the fill into Bar 1)
                sh, ra = H.for_warp(song, sh)  # each drum hit where its sound starts (Andy Dec 31: warp to the Drums stem's hits)
                out["hits"] = {k: sh[k] for k in ("ful", "drm", "ton", "vox")}
                if ra is not None:
                    out["drm_all"] = [round(float(t), 4) for t in ra]
            except Exception as e:  # noqa: BLE001
                out["drm_all_error"] = f"{type(e).__name__}: {e}"
            if sh["ful"]:
                out["drum_hits"] = sh["ful"]
            try:
                out["soft_hits"] = H.soft_hits(song, sh)
            except Exception as e:  # noqa: BLE001
                out["soft_hits_error"] = f"{type(e).__name__}: {e}"
            dk = H.drum_kinds(song)  # Andy 19:01 Dec 21: where the snare sits tells half-time / double time
            if dk and dk.get("snare"):
                out["snares"] = [round(float(t), 3) for t in dk["snare"]]
        except Exception as e:  # noqa: BLE001
            out["drum_hits_error"] = f"{type(e).__name__}: {e}"
        try:  # Andy 05:20 Dec 21: every fill the drums play (not one per kind), so Q leaves each one unwarped
            out["fills_all"] = FL.find(song, b, d, float(d[0]) if len(d) else None, one_per_kind=False)
        except Exception as e:  # noqa: BLE001
            out["fills_all_error"] = f"{type(e).__name__}: {e}"
        try:  # Andy's grill Dec 21 09:27: Check flags the bars where Scan is unsure (orange, Enter jumps to each)
            lg = {e["stem"]: e for e in _read(_aps().undo_dir(song.parent) / "warp-stems.json", [])}
            fd = stem_path(song, "drm")
            dfs = (lg.get(fd.name) or {}).get("first_sound") if fd else None
            st = drums_settle((out.get("hits") or {}).get("drm"), d)  # Andy 19:52 Dec 21: where they play every bar
            if st is not None:
                dfs = st
            out["unsure"] = unsure_spots(b, d, out.get("fills_all"), dfs, mk0.get("drop"))
        except Exception as e:  # noqa: BLE001
            out["unsure_error"] = f"{type(e).__name__}: {e}"
        # No drift_markers any more (Andy's card 02:31 Dec 21): songs open unwarped and Q warps on demand.
        if full is None or "markers" not in (full or {}):
            g1 = mk0.get("drop") if mk0.get("confirmed") else None
            if g1 is None:  # Scan's guess under today's rule, worked out now (nothing saved)
                g1 = scan_bar1(song, b, d, hits=clear)
            if g1 is not None:
                out["suggested"] = {"t": round(float(g1), 4), "how": "md_beat_this's first 1 with music"}
        try:
            ag = alt_grids(song, rel, hits=clear)
            if ag:
                out["grids"] = ag
        except Exception as e:  # noqa: BLE001
            out["grids_error"] = f"{type(e).__name__}: {e}"
    except Exception as e:  # shown in the page
        out["beats_error"] = f"{type(e).__name__}: {e}"
    return out


def song_info(rel: str, compute_beats: bool = True):
    song = rel_to_path(rel)
    mk0 = mark_of(song)
    out = {"rel": rel, "name": song.name, "key": key_used(song, mk0), "stems": [], "flags": [], "mark": mark_of(song),
           "lesson": str(song) in (settings().get("teach") or [])}
    import fills as FL
    out["fill_names"] = dict(FL.FILL_NAMES)  # ADR 0076: the page names regions the same way as the files
    import sources as SRC
    out["sources"] = {"words": SRC.WORDS, "default": SRC.DEFAULT}  # what found each guess, shown on hover (Andy 05:24 Dec 18)
    full = read_asd(song)
    out["warp"] = full
    nb = name_bpm(song)
    out["name_bpm"] = nb if nb and 40 <= nb <= 250 else None  # an unscanned song's stand-in grid (was always 120)
    try:  # the page loads the next Check song's beats ahead only once they are found (no second md_beat_this run)
        out["has_grid"] = _nb().grid(song) is not None
    except Exception:  # noqa: BLE001
        out["has_grid"] = False
    if compute_beats:
        out.update(heard(rel))
    log = {e["stem"]: e for e in _read(_aps().undo_dir(song.parent) / "warp-stems.json", [])}
    quiet = set(silent_stems(song))
    for typ in TYPES:
        f = stem_path(song, typ)
        if not f:
            continue
        e = log.get(f.name, {})
        a = read_asd(f)
        out["stems"].append({"tag": typ, "rel": path_to_rel(f), "silent": "Silent stems" in str(f.parent) or app_home() / "Silent stems" in f.parents,
                             "start_beat": (a or {}).get("start"), "markers": (a or {}).get("markers"), "first_sound": e.get("first_sound"),
                             "match": e.get("markers_match")})
    have = {x["tag"] for x in out["stems"]}
    out["silent_stems"] = [t for t in ("drm", "ton", "vox") if t in quiet and t not in have]  # deleted for no sound: greyed header (Andy 22:41 Dec 23)
    x = tray_row(rel)  # kept until tray.json changes: opening a song no longer parses the whole 2.8 MB run list
    if x is not None:
        out["flags"] = x.get("flags", [])
        out["notes"] = [note_at(n) for n in x.get("notes") or []]
    out["andy_flags"] = list((out.get("mark") or mark_of(song)).get("andy_flags") or [])
    return out


def note_at(n: str) -> dict:
    """A Scan note for the warp % line: {"what": short words, "t": where in the song (s) or None for the whole song}."""
    m = re.search(r"\bat (\d+(?:\.\d+)?) s\b", n)
    low = n.lower()
    what = ("Tempo change" if "jump" in low or "change" in low else "Tempo?" if low.startswith("tempo") else
            "Beats off drums" + (" " + re.search(r"\d+ ms", n).group(0) if re.search(r"\d+ ms", n) else "") if low.startswith("beats off") else
            {"drm": "Drums", "ton": "Tonal", "vox": "Vocals"}.get(low[:3], low[:3]) + " quiet" if low[4:7] == "low" else n)
    return {"what": what, "t": float(m.group(1)) if m else None, "why": n}


def set_lock(rel: str, on: bool, train: bool | None = None) -> dict:
    """The padlock (Andy 23:51) IS Confirm since 2026-12-14 08:59 (ADR 0089): closed = confirmed and locked (no app
    fixes, no edits); opening it to edit un-confirms the song until he presses Confirm again.
    Andy 03:01 Dec 18: every set song teaches Scan (train is kept for old callers and ignored)."""
    song = rel_to_path(rel)
    if on:
        save_mark(song, locked=True, confirmed=True, train=True)  # Andy 03:01 Dec 18: every set song teaches Scan
        tray_flags_clear(rel)
        try:
            record_answer(rel, source="padlock")
        except Exception as e:  # noqa: BLE001
            _log(f"{song.name}: answer not kept ({e})")
    else:
        save_mark(song, locked=False, confirmed=False)
        tray_update(rel, reviewed=False)
    return {"rel": rel, "locked": bool(on), "confirmed": bool(on)}


WHAT_WORDS = {"drop": "Bar 1", "section": "Next part", "parts": "Parts", "fills": "Fills", "secA": "Loops", "secB": "Loops",
              "loops": "Loops", "intro": "Intro", "intro_time": "Intro", "intro_beat": "Intro", "pickup_time": "Pickup",
              "pickup_beat": "Pickup", "confirmed": "Confirmed", "locked": "Confirmed", "meter": "Feel", "restarts": "1 moved",
              "notes": "Notes", "type": "Start type", "from": "Stem starts",
              "exported_at": "Exported to Live", "rack_exported": "Exported to Live"}  # Andy card 21:50 Dec 19: exports move Date Modified
QUIET_KEYS = {"scan_sure", "scan_warp", "relearned", "earn_scored", "app_guess", "drop_how", "sec_app", "sec_by_andy", "parts_by_andy", "parts_kept", "fill_checked"}


QUIET_WHYS = {"parts: app guess on open"}  # the app tidying a song just because he opened it


def _quiet(e: dict) -> bool:
    """A change that shouldn't move Date Modified: only bookkeeping keys, or the app's own tidy-up on open."""
    if e.get("why") in QUIET_WHYS:
        return True
    keys = set((e.get("was") or {}).keys()) | set(e.get("new_keys") or [])
    return "grid_was" not in e and "answer_was" not in e and keys <= QUIET_KEYS


def last_change(song: Path) -> tuple:
    """Andy 21:35 Dec 19: Date Modified = the last time the song was scanned, set, changed or exported to Live (the
    newest change in its notebook, card 21:50; opening a song never moves it). A song with no changes yet keeps the file's own date.
    Returns (unix seconds, what changed in a few words) or (None, "")."""
    try:
        e = _nb().last_change(song, skip=_quiet)
    except Exception:  # noqa: BLE001
        e = None
    if e and e.get("at"):
        try:
            t = int(time.mktime(time.strptime(e["at"], "%Y-%m-%d %H:%M:%S")))
            what = ", ".join(_what(e)) or "Changes"
            if what == "Exported to Live":
                return t, what
            return t, f"{what} by {'you' if e.get('by') == 'andy' else 'Scan'}"
        except ValueError:
            pass
    try:
        return int(song.stat().st_mtime), "Added"
    except OSError:
        return None, ""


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
            a = folder_answers(s.parent, last_answers())
            write_full_warp(s, float(m["drop"]), a.get("feel") == "half", why="an earlier version")
            clips(s, a)
        except Exception as e:  # noqa: BLE001
            _log(f"{s.name}: warp not rewritten for the earlier version ({e})")
    tray_update(rel, reviewed=bool(m.get("confirmed")), relearned=m.get("relearned"))
    return {"rel": rel, "locked": bool(m.get("locked")), "confirmed": bool(m.get("confirmed"))}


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
    out, todo, pred_todo = {}, [], []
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
                        "stems": stems, "mark": {k: mk.get(k) for k in ("drop", "intro", "intro_time", "pickup_time", "section", "fills", "fill", "secA", "secB", "meter", "time", "time_scan", "confirmed", "locked", "parts") if k in mk}}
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
    """(guesses, still to work out). Nothing to guess when the song has no Drop or already keeps its own fills."""
    if mk.get("drop") is None or mk.get("fills") is not None:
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
        _PRED["mem"][rel] = {"key": _pred_key(song, mk), "v": {k: v.get(k) for k in ("fills",)}}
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
                pred_store(rel, {"fills": [], "error": str(e)[:80]})
            with _PLOCK:
                _PRED["busy"].discard(rel)
    finally:
        if ex is not None:
            ex.shutdown(wait=False)


# ---------- test songs' beat grids, found ahead (Andy 18:14 Dec 21: a test song with no grid yet took ~20 s to open in
# Check, because md_beat_this ran right then). One low-priority worker goes down the open test's songs, oldest first,
# and finds each missing grid (and the hits that come with it) while he works on another song. Only listening is
# saved (the same grid opening the song would save); no marks, no warp.
_AHEAD: dict = {"q": [], "busy": set(), "t": None, "have": set()}  # have: songs already looked at (asked no more)
_ALOCK = threading.Lock()


def _grid_child(rel: str) -> bool:
    song = rel_to_path(rel)
    found = _nb().grid(song) is None
    if found:
        b, d, _note = beats_for(song)
        try:
            import hits as H
            H.song_hits(song, b, d)
        except Exception:  # noqa: BLE001  (the page finds them again on open)
            pass
    _warm_child(rel)
    return found


def _warm_child(rel: str):
    """Andy 16:32 + 16:54 Dec 27 ("why it works so slow"; "build 1-4"): everything Check works out from the audio alone is
    worked out ahead and kept on disk: what Scan heard (hits, drum kinds, fills; 1-6 s the first time a song opened) and
    each file's attacks for its Live file (2.7 s of a 4-6 s save). Nothing about the song itself is saved."""
    song = rel_to_path(rel)
    try:
        heard(rel)
    except Exception:  # noqa: BLE001
        pass
    fp = _fp()
    for f, t in [(song, "ful")] + [(stem_path(song, t), t) for t in ("drm", "ton", "vox")]:
        if f is not None and Path(f).exists():
            try:  # the same settings the Live files use (app_steps.warp_stems: the Drums stem finds closer hits)
                fp.transients(str(f), **({"delta": 0.005, "gap_ms": 20.0, "k": 4} if t == "drm" else {}))
            except Exception:  # noqa: BLE001  (a damaged file: the save says so when it gets there)
                pass


def _ahead_worker():
    ex = None
    try:
        while True:
            while JOB["running"] or time.time() - PAGE_BUSY["t"] < 2:  # a Scan, or Andy opening/playing a song, comes first
                if JOB["running"] and ex is not None:
                    ex.shutdown(wait=True)
                    ex = None
                time.sleep(1)
            with _ALOCK:
                if not _AHEAD["q"]:
                    _AHEAD["t"] = None
                    return
                rel = _AHEAD["q"].pop(0)
            try:
                if ex is None:
                    ex = _pred_pool()
                if ex.submit(_grid_child, rel).result(timeout=600):  # also warms what Check opens and saves with (Dec 27)
                    _log(f"{Path(rel).name}: beat grid found ahead for Check")
            except Exception as e:  # noqa: BLE001
                if ex is not None:
                    _stop_pool(ex)
                    ex = None
                _log(f"{Path(rel).name}: beat grid ahead failed ({type(e).__name__}: {str(e)[:80]})")
            finally:
                with _ALOCK:
                    _AHEAD["busy"].discard(rel)
                    _AHEAD["have"].add(rel)  # tried once per run of the app (a damaged song isn't retried every poll)
    finally:
        if ex is not None:
            ex.shutdown(wait=False)


def grids_ahead(rels, first: bool = False):
    """Queue songs for a beat grid in the background. first: these go to the front (the next song in Check)."""
    with _ALOCK:
        new = [r for r in rels if r not in _AHEAD["busy"] and r not in _AHEAD["have"]]
        for r in new:
            _AHEAD["busy"].add(r)
        if first:
            front = [r for r in rels if r in _AHEAD["q"]]
            _AHEAD["q"] = [r for r in rels if r in front or r in new] + [r for r in _AHEAD["q"] if r not in rels]
        else:
            _AHEAD["q"].extend(new)
        if _AHEAD["t"] is None and _AHEAD["q"]:
            _AHEAD["t"] = threading.Thread(target=_ahead_worker, daemon=True)
            _AHEAD["t"].start()
    return {"queued": len(_AHEAD["q"])}


def key_of(stem: str):
    import songname
    return songname.key_in(stem)


def song_key(song: Path) -> str:
    """Mixed In Key's key for a song: from its name (the old names), else from its file info (the catalog's plain
    "Artist - Song" names keep tempo and key in the FLAC's INITIALKEY/BPM fields: Andy, Dec 23 2026)."""
    import catalog
    return key_of(base_name(song)) or catalog.key_tag(song)


def key_used(song: Path, mk: dict | None = None) -> str:
    """The key the app uses for a song (names, tags, racks, export, the song view): Andy's pick, else Keysh's
    (Andy Dec 23: Keysh is the only key finder; both are kept in the mark's "key"), else the old Mixed In Key key
    from the name or file info until Keysh has read the song."""
    mk = mark_of(song) if mk is None else mk
    return mk.get("key") or song_key(song) or ""


def name_bpm(song: Path):
    """The tempo the song was named or tagged with (Mixed In Key's), or None."""
    nb = re.match(r"^[A-G][#b]?m? - (\d+(?:\.\d+)?) - ", song.stem) or re.match(r"^(\d+(?:\.\d+)?)_", song.stem)
    if nb:
        return float(nb[1])
    import catalog
    return catalog.bpm_tag(song)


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
    """Live tempo (a marker on every bar's 1) is gone (Andy 08:27 Dec 18 card): the warp markers already go wherever
    the music drifts, timed from the drums (app_steps.anchor_markers). Always "" now; the old rule is kept below."""
    if not LIVE_TEMPO:
        return ""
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


def write_full_warp(song: Path, drop_t: float | None, half: bool, why: str = "the app's Drop", by_hand: bool = False):
    """Full-song .asd from Beat This + the Drop. Called by the batch only when no .asd exists yet (ADR 0069).
    by_hand: drop_t is where Andy put Bar 1, so it isn't snapped to a hit (bar1.place)."""
    aps = _aps()
    aps.CLIP_FOR = lambda typ, base: clip_settings(song.parent, song.stem, typ)
    st = settings(song.parent)
    aps.MARKER_EVERY = {"Every bar": 1, "Every 2 bars": 2, "Every 8 bars": 8}.get(st.get("markerEvery", "Every 2 bars"), 0) * bar_len(song)
    aps.DRIFT_TOL = float(st.get("driftMs", 30)) / 1000
    live = song_is_live(song)  # Andy 15:17 Dec 15: Live tempo = a marker on every bar's 1, following the drummer
    aps.LIVE_BAR, aps.LIVE_DRM = (bar_len(song) if live else 0), stem_path(song, "drm")
    aps.ANCHOR_TON = stem_path(song, "ton")  # Andy 08:03 Dec 18: no drums -> the Tonal stem's low end times the markers
    aps.LIVE_AUTO = live == "auto"
    aps.STRAIGHT_FIT = 0.0 if live == "pick" else straight_fit_learned()  # Andy 23:55 Dec 15: learned from his grid fixes
    aps.INTRO_MUSIC = lambda p, t: intro_has_music(Path(p), t)  # Andy 06:30 Dec 18: non-musical intro = no music, no pattern
    import bar1
    aps.BAR1_PLACE = lambda p, mk, checks: bar1.place(mk, bar1.files(Path(p)), by_hand=by_hand and drop_t is not None,
                                                      hits_for=lambda kind: stem_hits(Path(p), kind), checks=checks)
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
        aps.LIVE_BAR, aps.LIVE_DRM, aps.LIVE_AUTO, aps.STRAIGHT_FIT, aps.INTRO_MUSIC = 0, None, False, 0.0, None
        aps.BAR1_PLACE = None
        aps.ANCHOR_TON = None
        if dj and dj.exists():
            dj.unlink()


def folder_answers(folder: Path, base: dict | None = None) -> dict:
    """The batch answers for a folder: its preset's felt tempo (ADR 0072)."""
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
            if st and x.get("st") not in ("waiting", "queued", "failed") and not rescan:
                done += 1  # stems and a warp already: Start leaves it alone (tray_add counts it as done)
    split = n - stems - damaged
    return {"songs": n, "stems": stems, "warped": warped, "damaged": damaged, "split": split, "cost": round(split * 0.016, 2),
            "done": done, "run": n - damaged - done, "redo": warped if rescan else 0, "rescan": rescan}


def clips(song: Path, answers: dict):
    """Write the stems' .asd: each takes the full song's warp and starts on Bar 1 (no clip starts, Andy 06:26 Dec 18)."""
    aps = _aps()
    files = {f: (song, t) for t in ("drm", "ton", "vox") if (f := stem_path(song, t)) and "Silent stems" not in str(f.parent)}
    import tuning
    tp = tuning.current(song)
    # The first-sound levels (silent-stem check) live once, in the preset's Beat finder numbers. Passed per call, not
    # through module globals, because the batch writes several songs' clips at once on writer threads (2026-12-13).
    sdb = dict(aps.START_DB)
    sdb.update({k: float(tp["start"][k]) for k in ("drm", "ton", "vox")}); sdb["fill"] = sdb["drm"]
    aps.warp_stems(song.parent, files=files, clip_for=lambda typ, base: clip_settings(song.parent, song.stem, typ), start_db=sdb)


def answer_key(all_songs: bool = False) -> dict:
    """Andy 2026-12-12 18:50: the songs whose markers count as correct answers for tuning: only songs he touched
    (moved a marker, tapped a choice, or opened and confirmed one by one), never bulk 'Confirm all Easy' songs,
    plus his marked test songs. rel -> {drop, section, intro_time, intro, source, at}.
    Andy 22:04 Dec 16 gave each song a lightbulb switch; Andy 03:01 Dec 18 took it away again: every set song
    teaches Scan, so all_songs no longer changes anything."""
    a = _nb().answers(path_to_rel)
    return a  # Andy 2026-12-18 03:01: every set song teaches Scan (the per-song lightbulb switch is gone)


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
                  "intro_kind": m.get("intro_kind"), "intro_note": m.get("intro_note"), "notes": m.get("notes"), "note_tags": m.get("note_tags"),
                  "train": True,
                  "type": m.get("type"), "bpm": bpm,
                  "at": time.strftime("%Y-%m-%d %H:%M")}, by=who())


_SAVE_LOCKS: dict = {}


def _stems_later(edit: dict) -> bool:
    """The stems' Live files (clips) are made after the answer: the live Bar 1 rebuild (grid_only) and, since Andy's
    Dec 27 "why it works so slow", every draft save (Check's Enter, Keep my moves). Those re-read and re-analyse all
    4 files (4-6 s on his Mac) while the next song waited."""
    return bool(edit.get("stems_later") and (edit.get("grid_only") or edit.get("draft")))


def save_song(rel: str, edit: dict, bulk: bool = False):
    """Saves, then (unless it's the instant grid rebuild or a bulk Easy confirm) keeps the song's markers as an
    answer for tuning (Andy 2026-12-12 18:50).
    Andy 20:51 Dec 16 ("as instant as possible"): the live Groove rebuild (grid_only + stems_later) answers once the
    full-song grid is written; the stem copies and the feel clues follow in the background. One save per song at a
    time: the next save waits for that background work."""
    later = _stems_later(edit)
    lk = _SAVE_LOCKS.setdefault(rel, threading.Lock())
    lk.acquire()
    try:
        m0 = None if edit.get("draft") or bulk else mark_of(rel_to_path(rel))
        out = _save_song(rel, edit)
        if m0 is not None:
            _fixed_steps(rel, edit, m0)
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


def _fixed_steps(rel: str, edit: dict, m0: dict):
    """Andy's card 23:51 Dec 19: a fix he makes outside Check teaches Scan too, only for the step it changed:
    tempo, feel or his own warp markers = Beats (0); Bar 1 = Bar 1 (7). (Check's drafts are counted by Check.)"""
    try:
        steps = set()
        if any(edit.get(k) for k in ("tempo", "double", "meter", "hand_bpm")) or "half" in edit:
            steps.add(0)
        m1 = mark_of(rel_to_path(rel))
        if sorted(m1.get("my_markers") or []) != sorted(m0.get("my_markers") or []):  # a hint marker he placed or moved
            steps.add(0)
        if "drop" in edit and m1.get("drop") is not None and (m0.get("drop") is None or abs(float(m1["drop"]) - float(m0["drop"])) > 0.01):
            steps.add(7)
        if steps:
            import train
            train.mark_checked(rel, steps)
    except Exception as e:  # noqa: BLE001
        _log(f"{Path(rel).name}: fix not counted for Scan ({e})")


def bar1_move_only(edit: dict, refit=None) -> bool:
    """True when the save is only a new Bar 1. The page always adds regrid=True to a dragged 1 (edit.js autoGrid), so
    regrid alone doesn't mean a rebuild; a tempo change (half/double), the Fix button, an anchor, his own markers or
    "Regrid from this 1" (right-click the ruler's 1, rebuild=True) do."""
    return ("drop" in edit and edit.get("drop") is not None and not refit
            and not any(edit.get(k) for k in ("markers", "half", "double", "tempo", "anchor", "fit_intro", "rebuild")))


def scan_times(mark: dict) -> list:
    """Times of the markers Scan itself put on the song: its warp in the notebook, and Bar 1 while that was still a guess. Andy
    Dec 31 (Neighborhood #1): he moved Bar 1, and Scan's old 1, half a beat off the kick, was pinned as a marker of his."""
    sw = (mark.get("scan_warp") or {}).get("markers") or []
    drop = mark.get("drop")
    return [float(t) for _, t in sw] + ([float(drop)] if drop is not None and (sw or mark.get("drop_how") == BAR1_GUESS_HOW) else [])


def his_marks(old, new, before, auto=None) -> list:
    """Times of the warp markers Andy placed or moved himself: those this save brings that weren't there, plus the
    earlier ones still there. Renumbering keeps a marker's time, so it doesn't count; Bar 1 has its own field. auto:
    times of the app's own drift markers (page autoMarkers) still where the app put them: not his (Andy 21:04 Dec 20:
    his hand warp is what teaches Scan, so the app's markers must not count as his)."""
    had = lambda t, ts: any(abs(t - x) < 0.001 for x in ts)
    was = [float(t) for _, t in old or []] + [float(t) for t in auto or []]
    return sorted(round(float(t), 4) for b, t in new if float(b) != 0 and (not had(float(t), was) or had(float(t), before or [])))


def keep_marks(mk, times):
    """A rebuilt grid with Andy's own markers put back (Andy Dec 18: regrid replaces the scan's markers, not his).
    Each keeps its time on the nearest whole beat; the app's markers within a bar of it, or out of order with it, go."""
    from warpmap import WarpMap
    wm, t0 = WarpMap(mk), next((t for b, t in mk if b == 0), None)
    mine = []
    for t in sorted(times or []):
        b = float(round(wm.beat(t)))
        if b and (t0 is None or b * (t - t0) > 0) and (not mine or b > mine[-1][0]):
            mine.append([b, float(t)])
    rest = [m for m in mk if m[0] == 0 or all(abs(m[0] - b) >= 4 and (m[0] - b) * (m[1] - t) > 0 for b, t in mine)]
    return sorted(rest + mine)


def _save_song(rel: str, edit: dict):
    """Andy's edits from the track view. The only path that rewrites an existing full-song warp (ADR 0069);
    the stems then get the new copy."""
    song = rel_to_path(rel)
    asd = song.with_name(song.name + ".asd")
    from warpmap import WarpMap
    old_map = WarpMap.of(song)  # the grid before this save: whatever he placed is counted on it (onaudio.follow below)
    import parttypes as PT
    if isinstance(edit.get("parts"), list):  # Intro first, Outro last: the page refuses these, and so does a save
        bad = PT.why_misplaced([p.get("name") for p in sorted(edit["parts"], key=lambda p: float(p["b"]))])
        if bad:
            raise ValueError(bad)
    lane_cuts = edit.pop("lane_cuts", None)
    if lane_cuts:  # his stem bar starts, counted on the old grid like the rest, so they are saved first and follow too
        import lanes
        lanes.check_cuts(lane_cuts)
        for k, v in lane_cuts.items():
            lanes.set_cuts(rel, k, v, bool(edit.get("draft")))
    fields = {k: edit[k] for k in ("intro", "intro_time", "intro_beat", "pickup_time", "pickup_beat", "fill",
                                   "launch", "quant", "quant_all", "velocity", "secA", "secB", "section", "fills", "parts", "loops") if k in edit}
    if "loops" in edit:
        fields["cut_at"] = None  # new or moved part loops wait for the one-button cut again
    if "parts" in edit:  # whose each part is comes with the part (app/partowner.py); the song flag is made from them
        import partowner
        fields.update(partowner.save_fields(fields["parts"], mark_of(song), bool(edit.get("parts_mine"))))
        fields["parts_kept"] = True  # Andy 2026-12-22 04:48: parts that followed their audio stay put (SongFormer's aren't re-snapped)
    elif "drop" in edit and not mark_of(song).get("parts_by_andy"):
        fields["parts"] = None  # a new 1.1.1: the app's parts (counted from it) are guessed again
    elif "section" in edit and isinstance(edit["section"], list):  # the Section is the start of the part after 1.1.1: that part follows it
        bm = mark_of(song)
        ps, old = bm.get("parts"), bm.get("section")
        if ps and isinstance(old, list):
            ps = [dict(p) for p in ps]
            hit = next((p for p in ps if abs(float(p["b"]) - float(old[0])) < 0.5), None) or next((p for p in ps if float(p["b"]) > 0), None)
            if hit and hit.get("by") != "andy":  # a part he placed never moves with a marker (Dec 29)
                hit["b"] = float(edit["section"][0])
                ps = sorted(ps, key=lambda p: p["b"])
                if not PT.misplaced([p.get("name") for p in ps]):  # a Section moved past the Outro leaves the parts as they were
                    fields["parts"] = ps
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
    import numpy as np
    if edit.get("rebuild") or edit.get("tempo"):
        sb = np.asarray(beats_for(song)[0], float)  # the saved beats: Section/Intro/Pickup beat counts are in these
        b1 = fields.get("drop", before.get("drop"))
    if edit.get("rebuild") and not edit.get("tempo"):  # Andy Dec 19 (He's Mine): "Regrid from this 1" starts from the
        fg = _nb().first_grid(song)  # tracker's first listen, keeping a tempo he (or the app's ×2 / ÷3 …) set before
        set_bpm = andy_tempo(beats_for(song)[2]) or (kept_ratio_tempo(sb, fg[0], b1) if fg is not None else None)
        if set_bpm:
            edit["tempo"] = set_bpm
        elif fg is not None:
            fg = fill_half(song, *fg)  # a stretch the tracker heard at half speed is filled in (Behind Blue Eyes, Dec 20)
            store_beats(song, fg[0], fg[1], fg[2])
            recount_beats(fields, before, sb, fg[0], b1)
    if edit.get("tempo"):  # Andy 14:00 Dec 19: a tapped tempo like 65 for a 97.5 song: the BPM he hears, made from the beats
        his_tempo_grid(song, float(edit["tempo"]), fields, before, sb, b1)
        edit["regrid"], edit["half"] = True, False
    if edit.get("flag_answers"):  # Andy's card 18:12 Dec 21: his answers on Check's orange flags (who was right), kept
        # with the song for retraining md_beat_this; one per flag spot, the latest answer wins
        keep = {(round(float(a["t"]), 2), a.get("why")): a for a in (before.get("flag_answers") or []) if isinstance(a, dict) and "t" in a}
        for a in edit["flag_answers"]:
            if isinstance(a, dict) and "t" in a and a.get("pick") in ("mine", "scan"):
                keep[(round(float(a["t"]), 2), a.get("why"))] = {"t": round(float(a["t"]), 3), "why": str(a.get("why") or ""), "pick": a["pick"]}
        fields["flag_answers"] = sorted(keep.values(), key=lambda a: a["t"])
    if edit.get("hand_bpm") and not edit.get("tempo"):  # Andy 23:24 Dec 20: checking by hand, his TAPPED tempo is the song's beat grid (not the
        # file name's BPM): later regrids, Scan's half/double pick and Teach Scan use it. His markers stay the warp.
        hb = float(edit["hand_bpm"])
        g = beats_for(song)
        if 40 <= hb <= 250 and andy_tempo(g[2]) != round(hb, 2):
            b1h = fields.get("drop", before.get("drop"))
            his_tempo_grid(song, hb, fields, before, np.asarray(g[0], float), b1h, edit.get("markers"))
    if edit.get("markers") and not any(edit.get(k) for k in ("grid_only", "draft", "rebuild", "regrid", "half", "anchor")):
        try:
            old_b = beats_for(song)[0]
            beats_from_his_warp(song, edit["markers"], fields, before, max(float(old_b[-1]), max(float(t) for _, t in edit["markers"])) + 0.01)
        except Exception as e:  # noqa: BLE001
            _log(f"{song.name}: beats not taken from his warp ({e})")
    if not edit.get("grid_only") and not edit.get("draft"):  # Andy 05:25: the instant grid rebuild after a Drop/Section move doesn't confirm; a Learn step save (Andy 07:44 Dec 15) doesn't either
        fields["confirmed"] = True
        fields["locked"] = True  # Andy 23:52: Confirm also locks
        fields["train"] = True  # Andy 03:01 Dec 18: every set song teaches Scan
    if edit.get("drop_mine"):  # Andy 22:13 Dec 19: "Regrid and drop my markers" starts clean on the new grid
        fields["my_markers"] = []
    elif edit.get("markers") or edit.get("rebuild"):  # which markers are his: a regrid puts those back
        was = (read_asd(song) or {}).get("markers") or []
        fields["my_markers"] = his_marks(was, edit.get("markers") or was, before.get("my_markers"), [*(edit.get("auto_mk") or []), *scan_times(before)])
    if edit.get("rebuild"):  # "Regrid from this 1": markers he had moved but not saved are recorded above, then rebuilt around
        edit = {k: v for k, v in edit.items() if k != "markers"}
    mark = save_mark(song, **fields)
    if asd.exists() and (edit.get("markers") or edit.get("regrid") or "drop" in edit or "half" in edit):
        backup = _aps().undo_dir(song.parent) / "asd-history"  # every warp edit keeps the old map
        backup.mkdir(exist_ok=True)
        shutil.copy2(asd, backup / f"{song.name}.{int(time.time())}.asd")
    refit = None
    if edit.get("anchor") and mark.get("drop") is not None:  # Drop + one marker on a later 1 (Andy 05:09)
        try:
            refit = refit_from_anchor(song, float(mark["drop"]), edit["anchor"]) or refit
        except Exception as e:  # noqa: BLE001
            _log(f"{song.name}: re-track from your marker skipped ({e})")
        if refit:
            edit = {k: v for k, v in edit.items() if k != "markers"}
            edit["regrid"] = True
    if bar1_move_only(edit, refit) and asd.exists() and mark.get("drop") is not None:
        try:  # Andy 21:16 Dec 18: moving the 1 moves only the Bar 1 marker; the warp markers already on the music stay
            import bar1
            mk1, n = bar1.move((read_asd(song) or {}).get("markers"), float(mark["drop"]))
            if mk1:
                try:  # Andy's card 22:52 Dec 18: his 1 stays where he put it; only the zero-line nudge (no hit snap)
                    mk1 = bar1.place(mk1, bar1.files(song), by_hand=True)
                except Exception as e:  # noqa: BLE001
                    _log(f"{song.name}: Bar 1 not nudged to the zero line ({e})")
                edit = dict(edit, markers=mk1)
                sc = mark.get("section")
                if isinstance(sc, list) and len(sc) == 2 and "section" not in edit and n:  # the Section is counted from Bar 1
                    save_mark(song, section=[float(sc[0]) - n, sc[1]])
                _log(f"{song.name}: Bar 1 moved to {float(mark['drop']):.3f}s; its warp markers kept")
        except Exception as e:  # noqa: BLE001
            _log(f"{song.name}: Bar 1 marker move skipped ({e})")
    clip_only = any(k in edit for k in ("launch", "quant", "quant_all", "velocity"))
    if edit.get("markers") or (clip_only and asd.exists() and not (edit.get("regrid") or "drop" in edit or "half" in edit)):
        if edit.get("markers"):
            mk = sorted([[float(b), float(t)] for b, t in edit["markers"]])
        else:  # same map, new launch settings
            mk = (read_asd(song) or {}).get("markers") or []
        if len(mk) < 2:
            raise ValueError("a warp needs at least two markers")
        _fp().write_one(song, mk, "ComplexPro", *ful_range(song, mk), clip=clip_settings(song.parent, song.stem, "ful"))
        _ledger_mark(song, song.name, asd)
    elif edit.get("regrid") or "drop" in edit or "half" in edit:
        if asd.exists():
            asd.unlink()  # Andy asked for a new grid: drop the old map (a copy is kept in the history folder)
        if "drop" in edit and not refit and mark.get("drop") is not None:
            try:
                grid_for_drop(song, float(mark["drop"]))
            except Exception as e:  # noqa: BLE001
                _log(f"{song.name}: grid not re-tracked for the new Bar 1 ({e})")
        write_full_warp(song, mark.get("drop"), bool(edit.get("half")), why="marked by Andy", by_hand=True)
        if edit.get("rebuild") and mark.get("my_markers"):
            mk = (read_asd(song) or {}).get("markers") or []
            if len(mk) >= 2:
                mk = keep_marks(mk, mark["my_markers"])
                _fp().write_one(song, mk, "ComplexPro", *ful_range(song, mk), clip=clip_settings(song.parent, song.stem, "ful"))
                _ledger_mark(song, song.name, asd)
        # The rebuild puts the 1 on the nearest beat Scan heard, up to half a beat away (Like a Tattoo, Dec 28: 0.46 -> 0.24 s
        # at his new tempo). The notebook follows the saved warp, which is the 1 he sees and hears.
        one = next((float(t) for b, t in (read_asd(song) or {}).get("markers") or [] if abs(float(b)) < 1e-6), None)
        if one is not None and mark.get("drop") is not None and abs(one - float(mark["drop"])) > 0.002:
            mark = save_mark(song, drop=round(one, 4))
    if any(k in edit for k in ("intro_time", "intro_beat", "pickup_time", "pickup_beat", "markers", "regrid", "drop", "half")):
        pin_marks(song, mark)
    if edit.get("markers") or edit.get("regrid") or "drop" in edit or "half" in edit:
        try:  # Andy's card 20:32 Dec 22: everything he placed stays on its audio on every grid change (app/onaudio.py)
            import onaudio
            from warpmap import WarpMap
            moved = onaudio.follow(old_map, WarpMap.of(song), mark_of(song), edit)
            if moved:
                save_mark(song, **moved)
        except Exception as e:  # noqa: BLE001
            _log(f"{song.name}: parts, chords and stem bars didn't follow the new grid ({e})")
    if not _stems_later(edit):  # the live Groove rebuild and drafts do these after answering (save_song)
        clips(song, folder_answers(song.parent))
    if not edit.get("grid_only"):  # Andy 05:42: fill and tonA/tonB come after the grid is confirmed, never before
        if "fill" in edit:
            save_mark(song, fill_checked=True)  # Andy set or removed the fill himself: the finder leaves it alone
        find_after_confirm(song)
    if "fills" in edit:  # ADR 0076 item 19: every 5 dragged regions, the app learns
        try:
            import questions
            questions.count_regions(rel, before, edit)
        except Exception as e:  # noqa: BLE001
            _log(f"{song.name}: region learning skipped ({e})")
    ent = tray_row(rel, {})
    flags_before = (ent.get("flags") or []) + (ent.get("notes") or [])
    if not edit.get("grid_only") and not edit.get("draft"):  # an instant grid rebuild isn't a confirm: the song stays in its pile
        tray_flags_clear(rel)  # audit Dec 15: nor is a Learn draft (Enter on a step, Esc, Skip, Leave open): it marked the song reviewed, so it left Learn for Export
    # Andy 2026-12-12: Save and Confirm change only this song; the Teach button makes it a lesson (tuning.teach)
    tray_update(rel, auto=None, **({"fix_flags": flags_before} if flags_before else {}))
    # Andy 2026-12-18 20:20: Set never sends to Live; only the Export tab does
    out = song_info(rel, compute_beats=False)
    if refit:
        out["refit"] = refit
    return out


def save_parts(rel: str, parts: list) -> dict:
    """Only the song's parts, from a review round that asks nothing else (Andy 07:25 UTC Dec 29: check the parts he set
    again). Bar 1, tempo, warp, clips, fills and Set stay exactly as they are: save_song would re-check the fills, pin
    warp markers and fit the grid to the part after Bar 1."""
    import partowner
    import parttypes as PT
    parts = sorted(({k: v for k, v in p.items()} for p in parts), key=lambda p: float(p["b"]))
    if not parts:
        raise ValueError("no parts to save")
    bad = PT.why_misplaced([p.get("name") for p in parts])
    if bad:
        raise ValueError(bad)
    song = rel_to_path(rel)
    with _SAVE_LOCKS.setdefault(rel, threading.Lock()):
        m = save_mark(song, parts_kept=True, **partowner.save_fields(parts, mark_of(song), True))
    return {"parts": m["parts"], "by": "andy"}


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


def grid_undo(rel: str, n: int = 1):
    """Cmd+Z after an instant grid rebuild: the song's grid, marks and beats go back n steps (one drag can rebuild the
    grid twice; Throw away undoes every rebuild of the draft); stems get that copy. n steps in one go: the page used to
    ask n times, and each time rewrote every stem's clip and read the whole song back."""
    song = rel_to_path(rel)
    f = _undo_file(song)
    old = pickle.loads(f.read_bytes()) if f.exists() else []
    if not old:
        raise ValueError("nothing to undo")
    snaps = [old.pop() for _ in range(max(1, min(int(n or 1), len(old))))]  # newest first, as n single steps
    f.write_bytes(pickle.dumps(old))
    snap = snaps[-1]  # the oldest: where the song goes back to
    asd = song.with_name(song.name + ".asd")
    if snap["asd"] is None:
        asd.unlink(missing_ok=True)
    else:
        asd.write_bytes(snap["asd"])
    with LOCK:
        for snap in snaps:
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
    """The full song's clip range (beats): the whole song from Bar 1 to the last marker. No clip start or end of its
    own (Andy 06:26 + 06:51 Dec 18): only the rack pads cut and loop sections."""
    return 0.0, max(float(mk[-1][0]), 1.0)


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


def fill_span(song: Path, fill):
    """The fill clip's Start and End in beats (Andy 2026-12-11 21:13): Start on the Fill box's start (16ths), End 4
    beats after the downbeat the fill lands on (normally the Drop), so it plays into the 1 and one bar past it."""
    from warpmap import WarpMap
    g = read_asd(song)
    if not g or len(g.get("markers") or []) < 2:
        return None
    mk = g["markers"]
    wm = WarpMap(mk)
    beat_at, time_at = wm.beat, wm.time
    start = round(beat_at(float(fill[0])) * 4) / 4
    down = round(beat_at(float(fill[1])) / 4) * 4
    if down <= start:
        down = (int(start // 4) + 1) * 4
    end = down + 4.0
    return start, end, time_at(start), time_at(end), mk


def cut_predict(rel: str, store: bool = True) -> dict:
    """Cut mode (Andy 2026-12-12 04:27): what the app itself would pick for this song's Fill right now,
    with the current numbers. Nothing is saved; the page shows these as dashed guesses until Andy keeps or moves them."""
    import tuning
    song = rel_to_path(rel)
    m = mark_of(song)
    out = {"fill": None, "fills": [], "why": []}
    if m.get("drop") is not None and stem_path(song, "drm") and m.get("fills") is None:  # ADR 0076: every fill type, as guesses
        try:
            import fills as FL
            b0, d0, _ = beats_for(song)
            out["fills"] = FL.find(song, b0, d0, float(m["drop"]), part_starts=part_times(song))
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
    if store:
        try:
            pred_store(rel, out)
        except Exception:  # noqa: BLE001
            pass
    return out


def _pred_child(rel: str) -> dict:
    """Runs in the guess worker process: works the guesses out, the server stores them."""
    return cut_predict(rel, store=False)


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


def _chord_frames(ton, song=None, fresh=False, downs=None):
    """Chord labels (with 7ths, e.g. "A#m7"; "N" = none) every 2048 samples (~46 ms) of a tonal stem, and their
    times (chords.read, Andy 2026-12-16: the 7ths reader won 34 of 35 expert-checked songs). Cached per file.
    fresh (Scan): listen again when the saved reading was made an older way; anywhere else (opening a song) the
    older reading is used, so nothing has to listen while Andy waits. downs: the song's downbeats, else its grid's."""
    import numpy as np
    import apart
    import chords as CH
    song = song if song is not None else _song_of_ton(ton)
    chart = chart_of(song)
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
    old = _kept_reading(ton, song) or (None if fresh else _older_reading(ton))
    if old is not None:  # Andy 08:58 UTC Dec 22: a set or checked song keeps the chords it was read with
        _CHORD_CACHE.clear()
        _CHORD_CACHE[key] = old
        return old
    if downs is None and song is not None:
        got = _cached_beats(Path(song))
        downs = got[1] if got is not None else None
    downs = [float(x) for x in downs] if downs is not None else None
    if chart:
        ch, t, info = apart.call("chords.read_with_chart", ton, chart, downs)
        CHART_INFO[str(ton)] = info
        _save_heard(ton, name, {"ch": np.array([str(c) for c in ch]), "t": np.asarray(t, float),
                                "chart": np.array(chart), "info": np.array(json.dumps(info))})
    else:
        ch, t = apart.call("chords.read", ton, downs)
        _save_heard(ton, name, {"ch": np.array([str(c) for c in ch]), "t": np.asarray(t, float)})
    _CHORD_CACHE.clear()
    _CHORD_CACHE[key] = (list(ch), np.asarray(t, float))
    return _CHORD_CACHE[key]


def _kept_reading(ton, song=None):
    """The older chord reading of a song Andy set, answered or checked: a new way of reading chords never re-reads
    his songs (Andy 08:58 UTC Dec 22). None when the song isn't his or has no older reading."""
    try:
        s = song if song is not None else _song_of_ton(ton)
        if s is None:
            return None
        rel = path_to_rel(Path(s))
        if not keeps(rel, mark_of(Path(s)), tray_row(rel, {}) or {}, answer_key(), _checked()):
            return None
    except Exception:  # noqa: BLE001
        return None
    return _older_reading(ton)


def _older_reading(ton):
    """The newest saved chord reading made an older way (chords4 = lv-chordia's own decoder, chords3 = Essentia)."""
    import numpy as np
    for name in ("chords4c", "chords4", "chords3c", "chords3"):
        seen = _saved(ton, name)
        if seen is not None and "ch" in seen:
            return [str(c) for c in seen["ch"]], np.asarray(seen["t"], float)
    return None


def _chords_fn(song: Path):
    """The chord reader on the tonal stem (Andy 2026-12-12 06:37; 7ths reader 2026-12-16): returns bar_t -> (n, 24)
    one-hot of each bar's majority chord (root from A * 2 + minor; 7ths count as their major/minor triad). None when Essentia isn't installed or there's no tonal stem."""
    ton = stem_path(song, "ton")
    if not ton:
        return None
    try:
        import essentia.standard as es  # noqa: F401  (no Essentia = no chords)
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


def find_after_confirm(song: Path) -> None:
    """On Confirm (ADR 0076 items 8-11): re-check the fills on the final grid (Andy's own regions win) and pin each
    kept fill's first hit on the full song's warp (stems inherit it)."""
    import fills as FL
    m = mark_of(song)
    if not m.get("confirmed"):
        return
    found = []
    try:
        if m.get("drop") is not None and stem_path(song, "drm"):
            if m.get("parts") is None:
                try:
                    song_parts(path_to_rel(song), save=True)  # Set is his say-so: Scan's parts guess is kept
                except Exception as e:  # noqa: BLE001
                    _log(f"{song.name}: parts not found ({e})")
            b, d, _ = beats_for(song)
            found = FL.find(song, b, d, float(m["drop"]), part_starts=part_times(song))
    except Exception as e:  # noqa: BLE001
        _log(f"{song.name}: fill finder skipped ({e})")
    mine = [f for f in (m.get("fills") or []) if f.get("by") == "andy"]
    keep = FL.merge([dict(f, by="app", src="fills") for f in found], mine)
    save_mark(song, fills=keep + [f for f in mine if f.get("removed")], fill_checked=True)
    try:
        n = FL.add_pins(song, FL.pins(song, keep))
        if n:
            _log(f"{song.name}: {n} warp marker{'s' if n != 1 else ''} pinned on fills")
            clips(song, folder_answers(song.parent))  # the stems take the full song's new map
    except Exception as e:  # noqa: BLE001
        _log(f"{song.name}: fill pins skipped ({e})")
    if CUT_ON_CONFIRM:
        cut_regions(song)


# Andy 2026-12-13 18:19 (auto-markers.md): NO fill or loop files are cut on Confirm any more. Confirmed songs with the
# app's fills or loops go in "Fills to check" / "Loops to check"; once they're checked ONE button cuts them all.
CUT_ON_CONFIRM = False


from partscore import dedupe_parts, in_skip, parts_marked  # noqa: E402,F401  (part rules live in partscore.py)


def intro_part_t(song: Path, m: dict | None = None):
    """Andy 07:36 Dec 16: the Intro is just a part. Its start in seconds (before or after the Groove), from his parts
    and the full song's warp; None when the song has no Intro part."""
    from warpmap import WarpMap
    m = mark_of(song) if m is None else m
    ip = next((p for p in (m.get("parts") or []) if p.get("name") == "Intro"), None)
    wm = WarpMap.of(song) if ip is not None else None
    return wm.time(float(ip["b"])) if wm else None


def part_times(song: Path) -> list | None:
    """The song's part starts in seconds (from its parts and the full song's warp), or None when it has no parts."""
    from warpmap import WarpMap
    ps = mark_of(song).get("parts")
    wm = WarpMap.of(song) if ps else None
    if wm is None:
        return None
    return [wm.time(float(p["b"])) for p in ps if float(p["b"]) > 0]


_PART_GUESS: dict = {}  # rel -> (what the guess was worked out from, parts): Scan's parts guess, not saved


def song_parts(rel: str, again: bool = False, save: bool = False, markers: list | None = None) -> dict:
    """The song's parts (Andy 18:23-18:58): his own when he set them, else the app's guess
    ([{b: beats from the 1.1.1, name}]).
    Andy 21:45 Dec 19 "ask me first before the app changes anything": just opening or showing a song never saves the
    guess; it is kept in memory and only saved (marks "parts" + the app's guess for scoring) when save=True: he asked
    for a new guess, or he Set the song. Saving the song with his own parts saves those as usual.
    markers: the page's straight grid on a song with no saved warp (Scan writes none): its parts are shown on that grid
    and never saved from it."""
    s = rel_to_path(rel)
    markers = None if save or again else markers
    m = mark_of(s)
    # a Set song keeps the parts it was set with: a later change to Scan's rules must not change it
    kept = m.get("parts") and (m.get("parts_kept") or m.get("confirmed"))
    if not m.get("parts_by_andy") and not (kept and not again):
        # Andy 2026-12-22: songs SongFormer was run on (his test songs first) take its parts, on his bars, until saved
        # parts exist (a Bar 1 move keeps Scan's parts on their audio: they are not snapped to the new bars again)
        import songformer as SF
        import stepset
        sf = SF.parts_for(s, rel, markers=markers) if stepset.on("partsOn") else None  # Settings › Parts On/Off
        if sf is not None:
            if save or again:
                keep_part_guess(rel, sf, also_parts=True)
            return {"parts": sf, "by": "app", "guess": not (save or again), "src": "songformer"}
    if m.get("parts") is not None and not again:
        return {"parts": m["parts"], "by": "andy" if m.get("parts_by_andy") else "app"}
    if m.get("drop") is None or not has_warp(s):
        return {"parts": [], "by": None}
    sig = json.dumps([m.get(k) for k in ("drop", "section", "intro", "intro_time", "groove_at")], default=str)
    try:
        sig += str(s.with_name(s.name + ".asd").stat().st_mtime_ns)
    except OSError:
        pass
    hit = _PART_GUESS.get(rel)
    if hit and hit[0] == sig and not again:
        out = hit[1]
    else:
        out = _guess_parts(s, m)
        _PART_GUESS[rel] = (sig, out)
    if save or again:
        g = dict(m.get("app_guess") or {})
        g["parts"] = out
        with LOCK:  # the app's own guess (history says "app" even when his press asked for it)
            _nb().update(s, by="app", why="parts: app guess", parts=out, parts_by_andy=False, app_guess=g)
    return {"parts": out, "by": "app", "guess": not (save or again)}


def keep_part_guess(rel: str, parts: list | None = None, also_parts: bool = False) -> list:
    """Keep Scan's parts guess on the song for scoring (marks app_guess.parts; quiet, not one of his changes).
    parts None = SongFormer's (or nothing when it has none). also_parts: the song's parts become the guess too (Set
    with no parts of his)."""
    s = rel_to_path(rel)
    if parts is None:
        import songformer as SF
        parts = SF.parts_for(s, rel)
    if parts is None:
        return []
    guess = [{k: p[k] for k in ("b", "name", "src", "unsure", "at") if k in p} for p in parts]
    m = mark_of(s)
    g = dict(m.get("app_guess") or {})
    g["parts"] = guess
    with LOCK:
        if also_parts:
            _nb().update(s, by="app", why="parts: app guess", parts=guess, parts_by_andy=False, app_guess=g)
        else:
            _nb().update(s, by="app", why="parts: Scan's guess kept for the score", app_guess=g)
    return guess


def parts_on_warp(found: list, wm, N: int, base: float = 0.0) -> list:
    """The old part finder's parts (parts.find) as beats on the song's warp. It counts its bars on Scan's beats, which can
    hold more or fewer beats than the warp (heard at double time, extra short beats), so each start goes by its time.
    Counted straight across, parts ran past the end of the song (Have It All, Share: Dec 26). Two on one bar: the first stays.
    base: the beat its bar 0 sits on (0 = Bar 1, or where the groove kicks in)."""
    out = []
    for p in found:
        rb = p["rel_bar"]
        b = base + float(rb * N) if wm is None or rb == 0 or p.get("t") is None else float(round(wm.beat(float(p["t"])) / N) * N)
        if not out or b > out[-1]["b"]:
            out.append({"b": b, "name": p["name"]})
    return out


def _guess_parts(s: Path, m: dict) -> list:
    """Scan's parts for a song with a Bar 1 and a warp (nothing saved)."""
    import parts as PT
    b, _, _ = beats_for(s)
    sec = m.get("section")
    sec_t = sec[1] if isinstance(sec, list) else sec
    it = m.get("intro_time") if m.get("intro") not in (None, "none", "pickup") else None
    N = bar_len(s)
    from warpmap import WarpMap
    wm = WarpMap.of(s)
    ga, gb = m.get("groove_at"), 0.0
    if ga is not None and float(ga) > float(m["drop"]) + 1.0:
        # Andy 08:03 Dec 18: "Intro - always at the Bar 1, never numbered, always first": Bar 1 is the first bar of
        # music, so the parts are found from where the groove kicks in and the Intro runs from Bar 1 to it
        gb = float(round(wm.beat(float(ga)) / N) * N) if wm else 0.0
    if gb >= 2 * N:
        P = PT.find(s, b, float(ga), section_t=sec_t, intro_t=float(m["drop"]))
        out = [{**p, "b": max(0.0, p["b"])} for p in parts_on_warp(P, wm, N, gb)]
        if not out or out[0]["name"] != "Intro":
            out.insert(0, {"b": 0.0, "name": "Intro"})
        out[0]["b"] = 0.0
    else:
        P = PT.find(s, b, float(m["drop"]), section_t=sec_t, intro_t=it)
        out = parts_on_warp(P, wm, N)
    if isinstance(sec, list):  # the part after 1.1.1 sits exactly on his Section
        nxt = next((p for p in out if p["b"] > 0), None)
        if nxt and abs(nxt["b"] - float(sec[0])) <= N:
            nxt["b"] = float(sec[0])
    import sources as SRC
    for p in out:  # what found it, for the hover (Andy 05:24 Dec 18)
        p["src"] = SRC.part_src(p["b"])
    import parttypes
    return parttypes.join_verses(out)


def cut_regions(song: Path) -> None:
    """Cut the song's fill files and part loops from its kept regions (what Confirm used to do)."""
    m = mark_of(song)
    keep = [f for f in (m.get("fills") or []) if not f.get("removed")]
    try:
        cut_fills(song, keep)
    except Exception as e:  # noqa: BLE001
        _log(f"{song.name}: fill cuts skipped ({e})")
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
    g = read_asd(song)
    m = mark_of(song)
    if not g or len(g.get("markers") or []) < 2 or not m.get("confirmed"):
        return []
    mk_full = g["markers"]
    from warpmap import WarpMap
    time_at = WarpMap(mk_full).time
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


def regions_open(m: dict) -> bool:
    """Fills still to check on a confirmed song."""
    if not m or not m.get("confirmed"):
        return False
    return any(f.get("by") != "andy" and not f.get("removed") for f in (m.get("fills") or [])) and not m.get("fills_ok")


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
            x = tray_row(rel, {"rel": rel})
            b, _, _ = beats_for(s)
            earn.score_fills(x, s, float(np.median(np.diff(b))) if len(b) > 2 else 0.5)
        except Exception as e:  # noqa: BLE001
            _log(f"{s.name}: fill score not kept ({e})")
    return {"ok": True}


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
        with tray_batch():  # one run-list write a second, not two per song
            for r in rels:
                try:
                    save_song(r, {}, bulk=True)
                    tray_update(r, bulk=True)  # remembered so these can be sent back to Skim easy (Andy 2026-12-14)
                    n += 1
                except Exception as e:  # noqa: BLE001
                    _log(f"Set all Easy: {Path(r).name} skipped ({e})")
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
        with tray_batch():  # one run-list write, not two per song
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
    with tray_batch():  # one run-list write, not two per song
        for r in rels:
            tray_update(r, reviewed=False, bulk=None)
            try:
                set_lock(r, False)
            except Exception as e:  # noqa: BLE001
                _log(f"{Path(r).name}: not unlocked ({e})")
    _log(f"Sent {len(rels)} Set-all song{'s' if len(rels) != 1 else ''} back to Skim easy (undo {stamp})")
    return {"n": len(rels), "stamp": stamp}


def tray_flags_clear(rel):
    # reviewed_at: when it was confirmed, so the Export step lists the oldest first (Andy 2026-12-15 04:37)
    tray_update(rel, flags=[], reviewed=True, reviewed_at=time.time())


# ---------- the batch ----------
JOB = {"running": False, "log": [], "step": "", "song": "", "done": 0, "total": 0, "error": None, "kind": "", "stop": False}


def claim_job(kind: str, total: int = 0, **more) -> None:
    """The one way a background job starts (Dec 24 review): checks and claims the job slot in one step under LOCK, so
    two quick presses can't start two jobs. RuntimeError when one is already going. The job sets running=False when
    it ends (or release_job if it can't start after all)."""
    with LOCK:
        if JOB["running"]:
            raise RuntimeError("a run is already going")
        JOB.update({"running": True, "log": [], "step": "", "song": "", "done": 0, "total": total, "error": None, "kind": kind,
                    "stop": False, **more})


def release_job() -> None:
    with LOCK:
        JOB.update(running=False, stop=False)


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
    # Andy Dec 23: an empty path means "no watched folder", never the whole library (Downloads filing has its own loop)
    return [w for w in (settings().get("watch") or []) if w]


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
            add.append(r)  # no key needed: Scan's Keysh finds it (Andy Dec 23)
    WATCH.update(waiting_key=nokey, at=time.time())
    if add:
        tray_add(add)
        with LOCK:
            seen.update(add)
            _write(STATE / "watch-seen.json", sorted(seen))
        _log(f"Watch: {len(add)} new song{'s' if len(add) > 1 else ''} added to the tray")
        if settings().get("watchStart", "On") != "Off" and not JOB["running"]:
            try:
                start_batch(last_answers(), only=add)  # only the new songs, never old Waiting ones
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
    """Fix 1: on server start, songs a crash or sleep left 'running'/'queued' go back to waiting. Nothing starts by itself
    (Andy Dec 23): they wait until he presses Scan."""
    with LOCK:
        t = tray()
        stuck = [x for x in t if x["st"] in ("running", "queued")]
        for x in stuck:
            x["st"] = "waiting"
        if stuck:
            _save_tray(t)
    RESUME.unlink(missing_ok=True)  # Andy Dec 23: a stopped or unfinished scan never restarts by itself; he says "scan"


def start_batch(answers: dict, only=None, rescan=False):
    """only: the songs to run (Andy 2026-12-12: Start runs the open folder's waiting songs, or the ticked ones).
    rescan: 'Rescan this folder' (Andy 2026-12-16): finished songs that aren't his are reset first (with an undo)."""
    if only and rescan and not JOB["running"]:
        rescan_start(only, his_too=rescan == "all")
    if only:
        tray_add(only)
    with LOCK:
        todo = [x["rel"] for x in tray() if x["st"] in ("waiting", "queued", "failed") and (not only or x["rel"] in set(only))]
        if not todo:
            raise RuntimeError("nothing waiting in the tray")
        claim_job("batch", len(todo))  # checked and claimed in one step: a second press is refused here
        a = dict(DEFAULT_ANSWERS)
        a.update(answers or {})
        _write(STATE / "last-answers.json", a)
    try:
        if a.get("from"):  # ADR 0071: each folder in the run starts from its own copy of the chosen preset
            import tuning
            for fr in sorted({r.rsplit("/", 1)[0] for r in todo if "/" in r}):
                tuning.start_from(fr, a["from"])
        with LOCK:
            _write(RESUME, {"answers": a, "at": time.time()})
            with tray_batch():  # one run-list write for the whole run, not one per song
                for r in todo:
                    tray_update(r, st="queued")
            fos = sorted({r.rsplit("/", 1)[0] for r in todo if "/" in r})
            JOB.update(teach=None, teach_go=False, battery=on_battery(), folder=fos[0] if len(fos) == 1 else "")
    except Exception:
        release_job()
        raise
    _keep_awake(True)
    threading.Thread(target=_run_batch, args=(todo, a), daemon=True).start()
    threading.Thread(target=_battery_watch, daemon=True).start()


RESCAN_UNDO = "rescan"


def _his_work(rel: str, m: dict, x: dict, ans: dict) -> bool:
    """Andy 2026-12-16 08:07: 'Rescan this folder' never touches a song he set or answered (hiswork.Work)."""
    import hiswork
    return hiswork.Work(m, None, x, rel in ans).his_work


# Andy 2026-12-20 (card: one smart Rescan): bump when Scan's own rules change, so Rescan counts every song scanned
# before as "scanned by an older Scan". 2 = Scan keeps its tempo/feel/marker guesses (PR 321, Dec 20).
SCAN_VERSION = 2
SIG_KEYS = ("markerEvery", "driftMs", "offDrumsMs")  # the Preferences > Scan settings that change a scan's result


_SCAN_SIG: dict = {}
_SETTINGS_RAW: dict = {"k": None, "v": {}}


def _settings_stamp():
    try:
        st = (STATE / "settings.json").stat()
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _settings_raw() -> dict:
    """settings.json as read, kept until the file changes. READ ONLY: callers must not change what it returns."""
    k = _settings_stamp()
    if _SETTINGS_RAW["k"] != k or k is None:
        v = _read(STATE / "settings.json", None)
        # a file that didn't read (half-written by another program) isn't kept: the next ask reads it again
        _SETTINGS_RAW.update(k=k if isinstance(v, dict) else None, v=v if isinstance(v, dict) else {})
    return _SETTINGS_RAW["v"]


def scan_sig(p: Path) -> str:
    """The Scan settings a song was scanned with (its folder's preset numbers and Preferences > Scan values).
    Andy 17:40 Dec 24 (Library list took 2-3 min): the Library asks this for every finished song, and each answer
    read and parsed the 2.3 MB settings.json twice (77 of 145 s). The answer only changes with settings.json and the
    folder's preset name, so it is worked out once per preset until the file changes."""
    import hashlib
    try:
        name = (_settings_raw().get("folder_tuning") or {}).get(path_to_rel(p.parent))
    except ValueError:
        name = None
    key = (_settings_stamp(), name)
    hit = _SCAN_SIG.get(key)
    if hit is not None and key[0] is not None:
        return hit
    s = settings(p.parent)
    tun = {k: v for k, v in (((s.get("tunings") or {}).get(name) or {}) if name else (s.get("tuning") or {})).items() if k != "settings"}
    blob = json.dumps([groove_params(), tun, {k: s.get(k) for k in SIG_KEYS}], sort_keys=True, default=str)
    out = hashlib.sha1(blob.encode()).hexdigest()[:12]
    if len(_SCAN_SIG) > 200:
        _SCAN_SIG.clear()
    _SCAN_SIG[key] = out
    return out


def keeps(rel: str, m: dict, x: dict, ans: dict, ck: dict) -> bool:
    """Andy 2026-12-20: the one keep-rule for every redo of Scan. A song he set, answered, or whose Beats or Bar 1 he
    checked never changes (hiswork.Work.keeps; ck = train.checked_steps())."""
    import hiswork
    return hiswork.Work(m, {"checked": ck.get(rel) or ()}, x, rel in ans).keeps


def _checked() -> dict:
    try:
        import train
        return train.checked_steps()
    except Exception:  # noqa: BLE001
        return {}


def stale_why(x: dict, m: dict, sigs: dict | None = None) -> str | None:
    """Why a finished song is out of date: 'older' (scanned by an older Scan) or 'settings' (scanned with other Scan
    settings than its folder has now). None = up to date."""
    v = x.get("scan_v")
    if v is None:
        g = m.get("app_guess") or {}
        if "tempo" not in g and "feel" not in g:  # scanned before Scan kept its beat guesses
            return "older"
    elif int(v) < SCAN_VERSION:
        return "older"
    if x.get("saved_off"):  # Sort into piles found its saved Bar 1 off from today's pick
        return "older"
    sg = x.get("scan_sig")
    if sg:
        p = rel_to_path(x["rel"])
        key = str(p.parent)
        if sigs is not None and key not in sigs:
            sigs[key] = scan_sig(p)
        if sg != (sigs[key] if sigs is not None else scan_sig(p)):
            return "settings"
    return None


def rescan_plan(prefix: str) -> dict:
    """Andy 2026-12-20 (one smart Rescan): the songs under a folder (and its subfolders) by what Rescan does to them.
    new = not scanned yet, older = scanned by an older Scan, settings = scanned with other Scan settings,
    fresh = up to date (redone only when he ticks the box), kept = his (set, answered, Beats/Bar 1 checked)."""
    pre = prefix.strip("/") + "/" if prefix.strip("/") else ""
    ans, ck, sigs = answer_key(), _checked(), {}
    out = {"new": [], "older": [], "settings": [], "fresh": [], "kept": 0}
    for x in tray():
        r = x["rel"]
        if not r.startswith(pre) or x.get("st") in ("running", "queued"):
            continue
        if x.get("st") in ("waiting", "failed"):
            out["new"].append(r)
            continue
        p = rel_to_path(r)
        if not p.exists():
            continue
        m = mark_of(p)
        if keeps(r, m, x, ans, ck):
            out["kept"] += 1
            continue
        out[stale_why(x, m, sigs) or "fresh"].append(r)
    out["redo"] = out["older"] + out["settings"]
    return out


MD_REDO_UNDO = "md-redo"


def md_redo_rels() -> list:
    """The overnight redo (Andy's cards 02:06 + 02:32 Dec 21): every finished song md_beat_this hasn't heard yet that
    isn't his work (keeps): it is re-tracked with md_beat_this and heard again under the Dec 21 rules."""
    ans, ck = answer_key(), _checked()
    out = []
    for r, x in tray_map().items():  # the run list read once, like scan_takes
        r = r or ""
        if x.get("st") != "done" or str(x.get("beats_by") or "").startswith("md") or "/Stems/" in r or r.startswith("@"):
            continue
        p = rel_to_path(r)
        if p.exists() and not keeps(r, mark_of(p), x, ans, ck):
            out.append(r)
    return out


def md_redo_start(answers: dict | None = None) -> dict:
    """Starts the overnight redo. Not run by itself: only when Andy says go."""
    rels = md_redo_rels()
    if not rels:
        return {"n": 0}
    stamp = rescan_start(rels, md_redo=True)
    a = answers if answers is not None else last_answers()
    start_batch(a, rels)
    return {"n": len(rels), "undo": stamp}


def stale_rels(rels=None, tr: dict | None = None) -> set:
    """Finished songs md_beat_this heard whose scan is out of date (stale_why: an older Scan, or other Scan settings than
    the folder has now) and that aren't his work. Andy's card Dec 24 17:15 (unify idea 2): with the folder list gone, the
    one smart Rescan lives on the orange Scan button; these say "Old scan" and Scan redoes them."""
    tr = tray_map() if tr is None else tr
    ans = ck = None
    sigs, out = {}, set()
    for r in (tr if rels is None else rels):
        x = tr.get(r)
        r = r or ""
        if not x or x.get("st") != "done" or "/Stems/" in r or r.startswith("@") or not str(x.get("beats_by") or "").startswith("md"):
            continue  # not finished, or the old Beat This heard it (md_redo_rels takes those)
        p = rel_to_path(r)
        if x.get("scan_v") is None and not p.exists():
            continue
        try:
            why = stale_why(x, mark_of(p) if x.get("scan_v") is None else {}, sigs)
        except Exception:  # noqa: BLE001  (a folder that went away while reading)
            continue
        if not why or not p.exists():
            continue
        if ans is None:
            ans, ck = answer_key(), _checked()
        if not keeps(r, mark_of(p), x, ans, ck):
            out.add(r)
    return out


def scan_takes(rels, with_redo: bool = False):
    """The one rule for "can Scan still take this song?" (Dec 24 architecture review idea 1). A song is taken when it was
    never scanned (not in the run list, or waiting / queued / failed) or when its scan is old and it isn't his work: the
    old Beat This heard it (md_redo_rels), or an older Scan or other Scan settings did (stale_rels; Andy's card Dec 24
    17:15). Answered, checked or set songs, Stems folders and @ test songs are never redone. The Library's "Not scanned"
    and "Old scan" statuses and the main button's "Scan N songs" read this, and scan_songs scans exactly these songs, so
    the button can never offer songs Scan then refuses. with_redo also returns the old ones (they are backed up first)."""
    tr = tray_map()
    rels = list(rels)
    redo_ok = set(md_redo_rels()) | stale_rels(rels, tr)
    out = {r for r in rels if r in redo_ok or r not in tr or tr[r].get("st") in ("waiting", "queued", "failed")}
    return (out, redo_ok) if with_redo else out


def scan_songs(rels: list) -> dict:
    """The main button's "Split and scan N songs" (Downloads) and "Scan N songs" (Library), Andy's grill Dec 24 2026:
    one press, no questions. Songs never scanned are split (if they have no stems) and scanned; songs with an old scan
    (stale_rels, Andy's card Dec 24 17:15) and songs the old Beat This
    heard are redone with md_beat_this like the overnight redo (his work is never touched; undo in History)."""
    if JOB["running"]:
        raise RuntimeError("a run is already going")
    want = [r for r in dict.fromkeys(rels or []) if isinstance(r, str) and r and rel_to_path(r).is_file()]
    takes, redo_ok = scan_takes(want, with_redo=True)
    fresh = [r for r in want if r in takes and r not in redo_ok]
    redo = [r for r in want if r in redo_ok]
    todo = fresh + redo
    if not todo:
        return {"n": 0}
    stamp = rescan_start(redo, md_redo=True) if redo else None
    a = last_answers()
    start_batch(a, todo)
    return {"n": len(todo), "undo": stamp}


def _scan_made(song: Path, asd: Path) -> bool:
    """An .asd the app wrote and nobody re-saved in Live (its hash is still in the app's ledger)."""
    try:
        _, led = _aps()._asd_ledger(song.parent)
        key = str(asd.with_name(asd.name[:-4]).relative_to(song.parent))
        return led.get(key) == _aps()._sha(asd)
    except Exception:  # noqa: BLE001
        return False


def rescan_start(rels, his_too: bool = False, md_redo: bool = False) -> str | None:
    """Andy 2026-12-16 08:07: 'Rescan this folder' (right-click a folder). Each picked finished song that isn't his
    (see _his_work) loses its grid, warp and the app's markers so the scan does it from scratch. Everything is
    backed up first (marks, grid, the song's and stems' .asd, its tray row): undo_rescan puts it all back."""
    plan_redo = set()
    tr = {x["rel"]: x for x in tray()}
    ans, ck = answer_key(), _checked()
    for r in rels:
        x = tr.get(r) or {}
        p = rel_to_path(r)
        if x.get("st") in ("waiting", "queued", "failed", "running") or not p.exists() or (not his_too and keeps(r, mark_of(p), x, ans, ck)):
            continue  # his_too: songs he picked by hand in the list (Andy 08:09) are redone even if set
        plan_redo.add(r)
    if not plan_redo:
        return None
    stamp = time.strftime("%Y%m%d-%H%M%S")
    # md_redo: the undo folder lives in Stem App (Andy's card 02:32 Dec 21)
    udir = (app_home() / "Undo" / MD_REDO_UNDO if md_redo else STATE / "undo" / RESCAN_UNDO) / stamp
    udir.mkdir(parents=True, exist_ok=True)
    back = []
    with tray_batch():  # each song's row goes back to waiting; written together, not one 2.8 MB write per song
        _rescan_reset(sorted(plan_redo), tr, udir, back, md_redo)
    _write(udir / "songs.json", back)
    _log(f"Rescan: {len(back)} song{'s' if len(back) != 1 else ''} reset for a fresh scan (undo {stamp})")
    return stamp


def _rescan_reset(rels: list, tr: dict, udir: Path, back: list, md_redo: bool):
    """rescan_start's per-song step: back up, then clear the song's warp and the app's marks."""
    for i, r in enumerate(rels):
        p = rel_to_path(r)
        g = _nb().grid(p)
        files = []
        for f in [p] + [stem_path(p, t) for t in ("drm", "ton", "vox")]:
            a = f.with_name(f.name + ".asd") if f else None
            if a and a.exists() and (not md_redo or _scan_made(p, a)):  # md_redo: only Scan-made .asd, never Live-saved
                c = udir / f"{i}-{len(files)}.asd"
                shutil.copy2(a, c)
                files.append([str(a), c.name])
        back.append({"rel": r, "marks": mark_of(p), "grid": [list(map(float, g[0])), list(map(float, g[1])), g[2]] if g else None,
                     "files": files, "tray": tr.get(r)})
        main = p.with_name(p.name + ".asd")
        if md_redo:  # the song's and stems' Scan-made warps move to the undo folder (copied above)
            for a, _ in files:
                Path(a).unlink(missing_ok=True)
        else:
            if main.exists():
                main.unlink()
            # Andy 23:56 Dec 22 (What the World Needs Now): Scan writes no warps since Dec 21, so the stems' old Scan-made warps
            # stayed behind with the old grid after a Rescan. They go too (copied to the undo folder above); Live-saved ones stay.
            for a, _ in files:
                if Path(a) != main and _scan_made(p, Path(a)):
                    Path(a).unlink(missing_ok=True)
        _nb().put(p, {k: v for k, v in mark_of(p).items() if k in ("notes", "note_tags")}, by=who(), why="rescan this folder")
        forget_beats(p)
        tray_update(r, st="waiting", steps={}, flags=[], reviewed=False, auto=None, pile=None)


def undo_rescan(stamp: str) -> dict:
    """Puts every song of one 'Rescan this folder' back exactly as it was (marks, grid, .asd files, tray row)."""
    if JOB["running"]:
        raise RuntimeError("Pause the scan first, then undo the rescan")
    if not re.fullmatch(r"[0-9-]+", stamp or ""):
        raise ValueError("bad undo stamp")
    udir = STATE / "undo" / RESCAN_UNDO / stamp
    if not udir.exists():  # the overnight redo keeps its undo in Stem App
        udir = app_home() / "Undo" / MD_REDO_UNDO / stamp
    back = _read(udir / "songs.json", None)
    if back is None:
        raise ValueError("nothing to undo for " + stamp)
    rows_back: list = []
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
            rows_back.append((b["rel"], "u", {k: v for k, v in b["tray"].items() if k != "rel"}))
    tray_apply(rows_back)  # every song's run-list row in one write
    _log(f"Undid rescan {stamp}: {len(back)} song{'s' if len(back) != 1 else ''} put back")
    return {"n": len(back), "undone": stamp}


BATCH_MAX = 40  # songs per batch when they come from song folders (one folder per song)


def _batches(rels) -> list:
    """[(folder, songs)] for a run. Songs in the old layout go by their folder. In the new layout (Era/Genre/.../Song/,
    one folder per song, Andy Dec 23) that made every batch ONE song, so 4 listeners never had more than one song to
    hear (Dec 24 overnight Scan: ~10 songs an hour). Those are grouped by Era/Genre instead, up to BATCH_MAX a batch,
    and two songs with the same name never share one (their split links would clash)."""
    out, open_ = [], {}
    for r in rels:
        p = rel_to_path(r)
        if not in_song_folder(p):
            key = p.parent
        else:
            parts = r.split("/")
            key = rel_to_path("/".join(parts[:2])) if len(parts) > 3 else p.parent.parent
        for b in open_.get(key, []):
            if len(b[1]) < BATCH_MAX and base_name(p) not in b[2]:
                break
        else:
            b = (key, [], set())
            open_.setdefault(key, []).append(b)
            out.append(b)
        b[1].append(p)
        b[2].add(base_name(p))
    return [(k, songs) for k, songs, _ in out]


def _run_batch(rels, answers):
    try:
        for folder, songs in _batches(rels):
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
        tm = tray_map()  # read once for every song, not once per song
        tray_apply([(r, "u", {"st": "waiting"}) for r in rels  # songs not reached go back to waiting, so Start picks them up again
                     if (tm.get(r) or {}).get("st") in ("queued", "running")])
        JOB["running"] = False
        JOB.update(step="", song="")  # the footer must not keep saying "waiting for stems from Modal"
        JOB["teach"] = None
        JOB["stop"] = False
        _keep_awake(False)


def _cut_then_decode(s: Path):
    """Andy Dec 27 ("do this before file check"): live version or alternate cut first (cuts.py, only marks the song),
    then the file check."""
    import cuts
    cuts.step(s)
    decode_check(s)


def decode_check(s: Path):
    """Fix 3: decode the WHOLE file in Check, so a damaged file is refused before anything is spent on it. Andy's
    rule: refuse it, never read past a decoder error (even though Modal/ffmpeg would split it)."""
    import soundfile as sf
    info = sf.info(str(s))
    if info.frames < info.samplerate * 5:
        raise ValueError("shorter than 5 s")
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
        futs = {ex.submit(_cut_then_decode, s): s for s in songs}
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
    from concurrent.futures import wait, FIRST_COMPLETED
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
                try:  # Andy Dec 21: Scan no longer runs the Bar 1 finders, section or fill guesses
                    inflight[ex.submit(_analyze_song, str(s))] = s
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
    _end_with_parent()


def _end_with_parent(every: float = 5):
    """A worker ends when the server that started it is gone. A server that was killed (a restart, a freeze) left its
    workers waiting forever, each holding its models in memory (Dec 28)."""
    import multiprocessing as mp
    if mp.parent_process() is None:
        return
    pid = os.getppid()

    def loop():
        while os.getppid() == pid:
            time.sleep(every)
        os._exit(0)
    threading.Thread(target=loop, daemon=True, name="end-with-parent").start()


def _drop_and_clips(s, r, marks, answers, pre=None, writer=None):
    """One song's Scan once its beats and stems are in (Andy's grill, Dec 21 01:53-02:32 UTC: "Scan listens, you set
    timing"). Scan hears the song and keeps what it heard; it writes no Bar 1 marker into a warp, no warp markers and
    no .asd (song or stems): the song opens unwarped and he sets tempo, Bar 1 and warp when he checks it.
    Kept: md_beat_this's beats (its tempo as it hears it, half-speed stretches filled), the hits, Scan's Bar 1 guess
    (md_beat_this's first 1 where Drums or Tonal plays; parked there on open, only scored in the Lab), silent stems set
    aside, key check and every flag (the Problem mark). A set song is never touched.
    writer is accepted for the old call shape and not used (there are no clips to write)."""
    import numpy as np
    pre = pre or {}
    t0 = time.time()
    m = marks.get(s.stem) or mark_of(s) or {}
    if m.get("confirmed") or m.get("locked"):  # Andy's rule: Scan never changes a set song
        _log(f"{s.name}: set song, Scan leaves it alone")
        tray_update(r, st="done", done_at=time.time())
        JOB["done"] = JOB.get("done", 0) + 1
        return None
    JOB.update(step="Listening", song=s.name)
    if pre.get("new_beats"):
        fl = pre.get("filled")  # heard in the worker (_finish_heard)
        b, d, note = ((np.asarray(fl["b"], float), np.asarray(fl["d"], float), fl["note"]) if fl
                      else fill_half(s, np.asarray(pre["b"], float), np.asarray(pre["d"], float), pre["note"]))
        store_beats(s, b, d, note, model=pre.get("beat_model"))
        meter_guess(s, b, d)
    b, d, note = beats_for(s)
    try:
        tray_update(r, beats_by=_nb().grid_model(s))  # tests and Check use only songs md_beat_this heard (Andy 02:06 Dec 21)
    except Exception:  # noqa: BLE001
        pass
    if len(b) < 4:  # overnight scan 2026-12-13: songs with no beat at all
        save_mark(s, feel="nobeat")
        tray_update(r, st="done", flags=["no beat found"], pile="nobeat", reviewed=True, done_at=time.time(),
                    pile_why=["No beat: Scan found no beat (voice, ambient or spoken track?)."])
        _log(f"{s.name}: no beat found; set aside as No beat")
        return None
    tray_step(r, "grid", "ok")
    firsts = set_aside_silent(s, pre.get("firsts"))
    flags = []
    try:
        import hits as H
        band = H.band_hits(s, b, d)
    except Exception as e:  # noqa: BLE001
        band = []
        _log(f"{s.name}: hits skipped ({e})")
    t = scan_bar1(s, b, d, firsts, band)
    if pre.get("sure_in") is not None:  # heard in the worker on a first listen (sure_listen); old scans keep no answer
        t, sv = sure_of(b, t, pre["sure_in"], d)
        if quiet_bar1(s, t):
            sv["quiet_at"] = round(t, 4)
        save_mark(s, scan_sure=sv)
        tray_update(r, scan_unsure=unsure_word({"scan_sure": sv, "drop": t}))
        if sv["moved"]:
            _log(f"{s.name}: Bar 1 was on a snare beat, moved {sv['moved']:+d} beat")
        if sv.get("first_hit"):
            _log(f"{s.name}: not sure of Bar 1, so it goes on the first drum hit ({t:.2f}s)")
    if t is not None:
        save_mark(s, drop=round(t, 4), drop_how=BAR1_GUESS_HOW, confirmed=False)
    if "MISMATCH" in note or "TEMPO OFF" in note or "TEMPO JUMP" in note:
        flags.append("tempo: " + note.split(" (")[0].lower())
    off = beats_off_hits_ms(b, band, t)
    lim = float(settings(s.parent).get("offDrumsMs", 20))
    if off is not None and off > lim:
        flags.append(f"beats off the drums by {off:.0f} ms")
    tray_step(r, "drop", "ok")
    t1 = time.time()
    _after_clips(s, r, answers, pre, flags, b, note, t0, t1, 0.0)
    return None


BAR1_GUESS_HOW = "md_beat_this's first 1 with music"


def set_aside_silent(song: Path, heard: dict | None = None) -> dict:
    """Each stem's first sound over its level (drums -20 dB, Tonal/Vocals -40 dB); a stem with nothing but bleed is
    DELETED for good (Andy 23:21 UTC Dec 23: no Trash, no Silent stems folder) and its tag saved in the song's
    "silent_stems" mark, so the stem column greys that header. Kept in the folder's warp-stems log (song_info reads
    first_sound from it). Returns {tag: first sound s}."""
    aps = _aps()
    import tuning
    tp = tuning.current(song)
    sdb = dict(aps.START_DB)
    sdb.update({k: float(tp["start"][k]) for k in ("drm", "ton", "vox")})
    out, log = {}, []
    gone = set(silent_stems(song))
    heard = heard or {}
    for typ in ("drm", "ton", "vox"):
        f = stem_path(song, typ)
        if not f:
            continue
        h = heard.get(typ) or {}
        try:  # heard in a worker (_finish_heard): used only for the very same file at the same level
            same = h.get("stem") == str(f) and h.get("db") == float(sdb[typ]) and \
                (h.get("size"), h.get("mtime")) == (int(f.stat().st_size), int(f.stat().st_mtime))
        except OSError:
            same = False
        t0 = h["t"] if same else aps.stem_first_sound(f, song, float(sdb[typ]))
        if t0 is not None and "Silent stems" in str(f.parent):  # set aside by the splitter (one -20 dB line) or an old Scan, but it plays
            home = stems_dir(song)
            home.mkdir(parents=True, exist_ok=True)
            f = f.rename(home / f.name)
            gone.discard(typ)
            _log(f"{f.name}: has sound after all -> back in {home}")
        if t0 is None:
            f.unlink()
            gone.add(typ)
            _log(f"{f.name}: no sound over {sdb[typ]:g} dB -> deleted")
            log.append({"stem": f.name, "silent": True, "deleted": True})
            continue
        out[typ] = float(t0)
        log.append({"stem": f.name, "first_sound": float(t0)})
    lf = aps.undo_dir(song.parent) / "warp-stems.json"
    with aps.LEDGER_LOCK:
        old = {e["stem"]: e for e in (json.loads(lf.read_text()) if lf.exists() else [])}
        old.update({e["stem"]: e for e in log})
        tmp = lf.with_name(lf.name + f".{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(list(old.values()), indent=1))
        os.replace(tmp, lf)
    if gone != set(mark_of(song).get("silent_stems") or []):
        save_mark(song, silent_stems=sorted(gone))
    return out


def silent_stems(song: Path) -> list:
    """The song's stems that had no sound: deleted by Scan (the "silent_stems" mark), or an old one still waiting in
    Stem App/Silent stems."""
    tags = set(mark_of(song).get("silent_stems") or [])
    have = {typ: stem_path(song, typ) for typ in ("drm", "ton", "vox")}
    split = any(f and "Silent stems" not in str(f.parent) for f in have.values())
    for typ, f in have.items():
        if f and "Silent stems" in str(f.parent):
            tags.add(typ)
        elif f:
            tags.discard(typ)  # a new split brought it back
        elif split:  # the splitter writes only the stems over its level (Dec 24 split: "2 stems (no vocals above
            tags.add(typ)  # threshold)"), so a song with stems and none of this kind has a silent one
    return sorted(tags)


def scan_bar1(song: Path, b, d, firsts: dict | None = None, hits=None, early: float = 0.12, snap: float = 0.07,
              skip=()):
    """Scan's Bar 1 guess (Andy 01:58 Dec 21, "can we just use md beat this for this?"): md_beat_this's first 1 (its
    downbeat) where the Drums or Tonal stem plays (his Dec 18 Bar 1 rule; any drum sound counts, a hats-only intro
    too, Andy 02:23). A downbeat up to `early` s before the first sound still counts (the hit lands just after the
    line). Downbeats are carried back in whole bars when the music starts before the tracker's first one. The guess
    lands on a band hit within `snap` s. None when neither stem plays. `skip` leaves named rules out ("strum",
    "soft_drums", "drums_in", "snap", "swell"): only tools/rule_score.py passes it, to score each rule alone (Andy's
    card Dec 27: each rule earns its place)."""
    import numpy as np
    if firsts is None:
        log = {e["stem"]: e for e in _read(_aps().undo_dir(song.parent) / "warp-stems.json", [])}
        firsts = {}
        for typ in ("drm", "ton", "vox"):
            f = stem_path(song, typ)
            if typ == "vox":  # only what was already heard (no listening for vocals on open)
                if f and log.get(f.name, {}).get("first_sound") is not None:
                    firsts[typ] = float(log[f.name]["first_sound"])
                continue
            if f and "Silent stems" not in str(f.parent) and log.get(f.name, {}).get("first_sound") is not None:
                firsts[typ] = float(log[f.name]["first_sound"])
            elif f and "Silent stems" not in str(f.parent) and not log.get(f.name, {}).get("silent"):
                try:  # not heard yet (scanned before Dec 21): listen for it now, nothing saved
                    import tuning
                    sdb = dict(_aps().START_DB)
                    sdb.update({k: float(tuning.current(song)["start"][k]) for k in ("drm", "ton", "vox")})
                    t0 = _aps().stem_first_sound(f, song, float(sdb[typ]))
                    if t0 is not None:
                        firsts[typ] = float(t0)
                except Exception:  # noqa: BLE001
                    pass
    ts = [firsts[k] for k in ("drm", "ton") if firsts.get(k) is not None]
    if not ts:
        return None
    t0 = min(ts)
    bb = np.asarray(b, float)
    # (Removed Dec 28: the "band is in the vocal stem" rule for It Won't Be Very Long. Left out, it changed no Bar 1
    # and no bar line on Andy's 200 checked songs, so by his Dec 27 card it doesn't earn its place.)
    dd = np.asarray(d, float)
    bar = 4 * float(np.median(np.diff(bb))) if len(bb) > 2 else 2.0
    if len(dd) >= 2:
        bar = float(np.median(np.diff(dd)))
    elif len(dd) == 0:
        dd = bb[::4]
    while len(dd) and dd[0] - bar >= t0 - early and dd[0] - bar > -0.05:  # carry back to the music's start
        dd = np.r_[dd[0] - bar, dd]
    td, tt = firsts.get("drm"), firsts.get("ton")
    if "strum" not in skip and td is None and tt is not None and not drum_stem(song):
        # Andy 17:14 UTC Dec 27 ("first strong strum that's the downbeat"): no drum part at all -> Bar 1 on the first
        # strong strum of the Tonal stem (Mac test: 9 of 18 drumless/soft-drum songs vs 7; soft drums keep the drums rule)
        ts_ = strum_start(song)
        if ts_ is not None and ts_ >= t0:
            t0 = float(ts_)
    if "soft_drums" not in skip and td is not None and tt is not None and td > tt + early and drums_spill(song, td):
        # All Right Now / Another Fool (Dec 27): drums so soft next to the band that the mix test misses them (Andy
        # 06:34: "the drums are just really soft for these type of songs"). Judge them against their own level.
        td = drums_soft_start(song, bb)
        if td is not None:
            firsts = dict(firsts, drm=td)
    import stepset  # Settings › Bar 1 guess › "Skip a short lead-in before the drums" / "Land on a hit"
    if "drums_in" not in skip and stepset.on("bar1SkipPickup") and tt is not None and td is not None and td > tt + early:
        # Andy 04:50 + 05:35 UTC Dec 27 ("build it"): Bar 1 = where the drums' steady beat comes in, whatever plays
        # before it (pickup, free-time or steady intro). Scored on his re-set answers: 75 of 116 exact vs 68 for the
        # old "skip up to 2 bars / free-time intro only" rule. No drums: Bar 1 stays on the first Tonal 1.
        t0 = float(td)
    # Bar 1 = the first strong 1 (the tracker's downbeat) at or after the start, so a few notes before it are skipped
    # too (replaces the Dec 21 04:21 "first note" rule: The Song Is Over's first piano note is a pickup on beat 2).
    later = dd[dd >= t0 - early]
    t = float(later[0]) if len(later) else float(t0)
    if "snap" not in skip and hits and stepset.on("bar1Snap"):
        H = np.asarray(hits, float)
        j = int(np.argmin(np.abs(H - t))) if len(H) else -1
        if j >= 0 and abs(H[j] - t) <= snap:
            t = float(H[j])
            if "swell" not in skip:
                t = off_swell(song, t)
    return max(0.0, t)


def off_swell(song: Path, t: float) -> float:
    """t, or the start of the drum right after it when t is the end of a noise swell (swell.py; Andy Dec 31, We Dont Care).
    Reads half a second of the Drums stem. Of 254 songs he checked it moves none; of 3,600 the library run did, 2."""
    f = drum_stem(song)
    if not f:
        return t
    try:
        import soundfile as sf
        import swell
        with sf.SoundFile(str(f)) as h:
            a = max(0, int((t - 0.2) * h.samplerate))
            h.seek(min(a, h.frames))
            x = h.read(int(0.5 * h.samplerate), dtype="float32", always_2d=True).mean(1)
            got = swell.after_swell(x, h.samplerate, t - a / h.samplerate)
            return t if got is None else round(got + a / h.samplerate, 4)
    except Exception:  # noqa: BLE001  an unreadable stem: the hit stands
        return t


SPILL_SHARE, SPILL_P90 = 0.15, -15.0  # Mac Dec 27 (114 songs): catches All Right Now + Another Fool only


def drums_spill(song: Path, t0: float) -> bool:
    """Andy 06:14 UTC Dec 27 ("fix quiet drums"): a Drums stem that is only bleed from the band, from its first
    sound to the end: fewer than SPILL_SHARE of its 50 ms frames peak within 20 dB of the full mix, and its loud
    frames (90th percentile) stay SPILL_P90 dB under it. Scan's Bar 1 then ignores the drums. False when unknown."""
    import numpy as np
    try:
        f = stem_path(song, "drm")
        if not f or not Path(song).exists():
            return False
        ps, pf = _aps()._peak50(f), _aps()._peak50(song)
    except Exception:  # noqa: BLE001
        return False
    i = int(max(0.0, t0) / 0.05)
    n = min(len(ps), len(pf))
    if n - i < 20:
        return False
    d = 20 * np.log10(ps[i:n] / pf[i:n])
    return bool((d >= -20).mean() < SPILL_SHARE and np.percentile(d, 90) < SPILL_P90)


STRUM_SHARE = 0.7  # a strum at least this loud next to the Tonal stem's strong ones (99th percentile) is "strong"


def strum_start(song: Path):
    """Seconds of the Tonal stem's first strong strum: the first spectral-flux onset frame at STRUM_SHARE x the
    stem's 99th percentile (Mac test Dec 27 on his drumless songs; 0.5 and 0.9 scored worse). Kept in the hits
    cache. None when unknown."""
    f = stem_path(song, "ton")
    if not f:
        return None

    def make():
        import numpy as np
        import soundfile as sf
        y, sr = sf.read(str(f), always_2d=True, dtype="float32")
        env, dt = _aps().onset_envelope(y, sr)
        if not len(env):
            return {"t": None}
        hit = np.flatnonzero(env >= STRUM_SHARE * float(np.percentile(env, 99)))
        return {"t": round(float(hit[0]) * dt, 4) if len(hit) else None}
    try:
        import hits as H
        return H._cache(song, "strum", make).get("t")
    except Exception:  # noqa: BLE001
        return None


LOOSE_SPREAD = 0.08


def drum_stem(song: Path):
    """The song's Drums stem, or None when it has none or it was set aside in Silent stems (bleed only)."""
    f = stem_path(song, "drm")
    return None if not f or "Silent stems" in str(Path(f).parent) else f  # Andy's card 17:16 UTC Dec 27: a drumless song whose beat wanders more than this gets a warp marker every bar


def loose_song(song: Path, b) -> bool:
    """A drumless song (no Drums stem, or one that is only bleed) whose beats wander: the beat gaps' spread (std over
    median) is over LOOSE_SPREAD. Check warps these with a marker on every bar (Andy 17:11: "one per bar")."""
    import numpy as np
    g = np.diff(np.asarray(b, float))
    if len(g) < 16 or float(np.median(g)) <= 0:
        return False
    if float(np.std(g) / np.median(g)) <= LOOSE_SPREAD:
        return False
    if not drum_stem(song):
        return True
    try:
        log = {e["stem"]: e for e in _read(_aps().undo_dir(song.parent) / "warp-stems.json", [])}
        t = (log.get(stem_path(song, "drm").name) or {}).get("first_sound")
        return t is not None and drums_spill(song, float(t))
    except Exception:  # noqa: BLE001
        return False


def drums_soft_start(song: Path, b, own_db: float = 20.0, need: int = 6, of: int = 8):
    """Where soft drums start playing steadily, judged against the Drums stem's OWN level (Mac Dec 27: on All Right
    Now and Another Fool this lands within half a bar of Andy's Bar 1): the first bar from which `need` of the next
    `of` bars hold a 50 ms peak within `own_db` dB of the stem's 95th-percentile peak. None when unknown."""
    import numpy as np
    try:
        f = stem_path(song, "drm")
        if not f:
            return None
        ps = _aps()._peak50(f)
    except Exception:  # noqa: BLE001
        return None
    bb = np.asarray(b, float)
    if len(bb) < 8 or not len(ps):
        return None
    loud = ps >= np.percentile(ps, 95) * 10 ** (-own_db / 20)
    bars = bb[::4]
    has = np.array([loud[int(a / 0.05):max(int(a / 0.05) + 1, int(z / 0.05))].any() for a, z in zip(bars[:-1], bars[1:])])
    for i in range(len(has) - of + 1):
        if has[i] and has[i:i + of].sum() >= need:
            j = int(np.flatnonzero(loud[int(bars[i] / 0.05):])[0]) + int(bars[i] / 0.05)
            return j * 0.05
    return None


def unsure_spots(b, d, fills=None, drum_first=None, start=None) -> list:
    """The bars worth a listen in Check (Andy's grill Dec 21 09:27: Scan's guesses + orange flags on unsure bars).
    Returns [{t, why}] by time, one per bar: where the drums come in, a bar where the tracker's 1s
    hold more or fewer than 4 beats (a short or long bar, or its 1s slipping), and where the tempo moves 4%+."""
    import numpy as np
    bb, dd = np.asarray(b, float), np.asarray(d, float)
    if len(bb) < 8:
        return []
    spb = float(np.median(np.diff(bb)))
    t0 = float(start) if start is not None else (float(dd[0]) if len(dd) else float(bb[0]))
    out = []
    if drum_first is not None and float(drum_first) > t0 + 2 * spb:
        out.append((float(drum_first), "Drums come in"))
    # Andy's card 18:13 Dec 21: no "After a fill" flags (they sat on most bars); the page flags "Scan hears a 1 here"
    # where Scan's 1s and his bars disagree, which is where a fill throws the count off. (fills kept for callers.)
    for a, z in zip(dd[:-1], dd[1:]):
        if a < t0 - 0.05:
            continue
        n = int(np.sum((bb > a + 0.05 * spb) & (bb < z - 0.05 * spb))) + 1
        if n != 4:
            out.append((float(a), f"Scan hears a {n}-beat bar"))
    k = 8
    for i in range(k, len(bb) - k, k):
        if bb[i] < t0:
            continue
        x, y = np.median(np.diff(bb[i - k:i + 1])), np.median(np.diff(bb[i:i + k + 1]))
        if abs(y - x) / x >= 0.04:
            out.append((float(bb[i]), "Tempo moves"))
    out.sort()
    bar = 4 * spb
    keep = []
    for t, why in out:  # one flag per bar
        if keep and t - keep[-1]["t"] < bar * 0.9:
            if why not in keep[-1]["why"]:
                keep[-1]["why"] += " · " + why
            continue
        keep.append({"t": round(t, 3), "why": why})
    return keep


def drums_settle(hits, downs, bars: int = 4, per_bar: int = 3):
    """Andy 19:52 Dec 21 (Heartbreaker: one stray drum hit at 7.6 s, the drums really start on his Bar 1 at 10.25 s): the
    first of Scan's 1s after which the drums play in each of the next 4 bars (3+ hits a bar). None if they never do."""
    import bisect
    h = sorted(float(x) for x in ([] if hits is None else hits))
    dd = [float(x) for x in ([] if downs is None else downs)]
    if not h:
        return None
    for i in range(len(dd) - bars):
        if all(bisect.bisect_left(h, dd[j + 1] - 0.03) - bisect.bisect_left(h, dd[j] - 0.03) >= per_bar for j in range(i, i + bars)):
            return dd[i]
    return None


def beats_off_hits_ms(b, hits, start=None):
    """Median distance (ms) from each beat (from Bar 1 on) to its nearest band hit, over beats that have one within a
    quarter of a beat. None with too few."""
    import numpy as np
    if not hits or len(b) < 8:
        return None
    H = np.sort(np.asarray(hits, float))
    bb = np.asarray(b, float)
    if start is not None:
        bb = bb[bb >= start - 0.05]
    q = float(np.median(np.diff(np.asarray(b, float)))) / 4
    ds = []
    for x in bb:
        i = int(np.searchsorted(H, x))
        best = min((abs(H[k] - x) for k in (i - 1, i) if 0 <= k < len(H)), default=None)
        if best is not None and best <= q:
            ds.append(best)
    return float(np.median(ds)) * 1000 if len(ds) >= 16 else None


def _after_clips(s, r, answers, pre, flags, b, note, t0, t1, took):
    """The rest of a song's batch work once its clips are written: stem and key checks, pile, tray."""
    if True:
        t2 = time.time()
        mk = mark_of(s) or {}
        # Andy 2026-12-12 05:42: the fill is found only AFTER the grid is confirmed (they rely on a
        # correct grid), so the batch doesn't guess them. A song confirmed earlier still gets its files here.
        if mk.get("confirmed"):
            find_after_confirm(s)
        flags += _stem_flags(s, (pre.get("pre") or {}).get("levels"))
        try:  # key check: Keysh is the only key finder (Andy Dec 23), majority of the song
            import keys
            JOB.update(step="Key check", song=s.name)
            flags += keys.flag(keys.check(s, pre.get("ks")))
        except Exception as e:  # noqa: BLE001
            _log(f"{s.name}: key check skipped ({e})")
        tray_step(r, "clips", "ok")
        # Andy's grill Dec 21 02:05-02:08: no Easy/Check/Hard piles; every flag is a Problem mark with its reason
        # (kept as pile "hard" so old lists still sort it first), no flag = no mark
        flags, notes = split_flags(flags)  # Andy 23:24 Dec 23: only must-fix flags are Problem marks
        pile = {"pile": "hard" if flags else "easy", "pile_why": list(flags), "choices": [], "notes": notes}
        try:  # the app's own markers, so his Confirm can score them (earn it by score, Andy 18:14)
            import earn
            earn.keep_guess(s)
        except Exception as e:  # noqa: BLE001
            _log(f"{s.name}: guesses not kept ({e})")
        try:
            sig = scan_sig(s)
        except Exception:  # noqa: BLE001
            sig = None
        tray_update(r, st="done", flags=flags, reviewed=False, done_at=time.time(), scan_v=SCAN_VERSION, scan_sig=sig, saved_off=0.0, **pile)
        JOB["done"] += 1
        try:  # Andy's grill Q11: the main artist's sex backs the vocal kind; looked up once per artist (singers.py)
            import singers
            singers.sex_of(singers.song_artist(s))
        except Exception as e:  # noqa: BLE001
            _log(f"{s.name}: singer lookup skipped ({e})")
        try:  # Andy Dec 23 23:04-23:05: a scanned song is named "Artist - Song [Key BPM] (stem)"
            import keyname
            keyname.after_scan(s)
        except Exception as e:  # noqa: BLE001
            _log(f"{s.name}: [Key BPM] name skipped ({e})")
        heard = " · ".join(f"{k} {v:.1f}" for k, v in (pre.get("secs") or {}).items())
        _log(f"stopwatch {s.name}: " + (f"listening {heard} · " if heard else "")
             + f"warp+flags {t1 - t0:.1f} · clips {took:.1f} · checks+pile {time.time() - t2:.1f} s")
        _log(f"{s.name}: done{' (unsure: ' + '; '.join(flags) + ')' if flags else ''}")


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
    # where the line starts: its first sound from the bar before on (a pickup), else the bar itself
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


def intro_has_music(song: Path, drop_t: float, gap_db: float = 25.0, share: float = 0.4):
    """Andy 06:30 Dec 18: a non-musical intro is one with no music and no pattern of any kind (talking, rain, noise).
    True when the drum or tonal stem plays in the intro: at least 40% of its 50 ms frames, from the first sound to
    Bar 1, are within 25 dB of that stem's typical level over the 20 s after Bar 1. None without stems (no way to
    tell, so callers keep their old rule)."""
    import numpy as np
    import soundfile as sf
    if drop_t is None or drop_t < 1.0:
        return None
    seen = False
    for typ in ("drm", "ton"):
        p = stem_path(song, typ)
        if not p or not Path(p).exists():
            continue
        try:
            sr = sf.info(str(p)).samplerate
            y, _ = sf.read(str(p), start=0, stop=int((drop_t + 20) * sr), always_2d=True, dtype="float32")
        except Exception:  # noqa: BLE001
            continue
        seen = True
        hop = int(0.05 * sr)
        n = len(y) // hop
        if n < 4:
            continue
        lvl = 20 * np.log10(np.sqrt((y[: n * hop].mean(axis=1) ** 2).reshape(n, hop).mean(axis=1)) + 1e-9)
        k = int(drop_t / 0.05)
        after, before = lvl[k:], lvl[:k]
        if len(after) < 20 or len(before) < 4:
            continue
        on = before >= float(np.median(after)) - gap_db
        first = int(np.argmax(on)) if on.any() else len(on)
        if len(on) - first >= 4 and float(on[first:].mean()) >= share:
            return True
    return False if seen else None


INTRO_KINDS = {"musical": "Musical", "loose": "Loose (no beat)", "odd": "Odd timing", "pickup": "Just a pickup", "none": "No intro"}  # Andy's note per song (06:37)


def _grid_back(bt, t_from):
    """The beat list carried back to t_from at the opening's own beat length (Beat This often starts a beat or two
    after the music does: The Cars' first beat 0.64 s, the music 0.28 s)."""
    import numpy as np
    bt = np.asarray(bt, float)
    if len(bt) < 3:
        return bt
    P = float(np.median(np.diff(bt[:9])))
    if not P > 0:
        return bt
    n = int(max(0.0, bt[0] - t_from) // P) + 1
    pre = bt[0] - P * np.arange(n, 0, -1)
    return np.concatenate([pre[pre >= 0], bt])


GRID_DROP_TOL = 0.03  # seconds: Beat This's 20 ms frames; a Bar 1 further off a beat than this moves the grid onto it


def grid_for_drop(song: Path, drop: float, fresh=None) -> str | None:
    """Andy 17:00 Dec 18 (Brain Damage): he dragged Bar 1 half a beat earlier and nothing changed. The warp is built on
    the song's cached grid, and app_steps.warp_full snaps his Bar 1 to its nearest beat. That grid had been re-tracked
    from his earlier Bar 1, so a new Bar 1 between its beats snapped straight back. When the new Bar 1 is more than a
    quarter beat off every cached beat: Beat This's own grid again if it has a beat there, else the cached grid moved
    to start on his Bar 1. fresh: Beat This's (beats, downs, note) (tests). Returns what was done, or None."""
    import numpy as np
    g = beats_for(song)
    b, d, note = np.asarray(g[0], float), np.asarray(g[1], float), g[2]
    if len(b) < 4:
        return None
    P = float(np.median(np.diff(b[:17])))
    tol = min(GRID_DROP_TOL, P / 4)  # Andy 20:56 Dec 18 (Girl Gone Bad): a 1 dragged 0.16 s off a beat (under a quarter beat) snapped back
    if float(np.min(abs(b - drop))) <= tol:
        return None
    back = _grid_back(b, drop - P)
    k = int(np.argmin(abs(back - drop)))
    if abs(back[k] - drop) <= tol:
        # Funny Cars (Andy set Bar 1 by ear, Dec 30): his 1 at 1.38 s sat one beat before the first beat Scan heard (1.98),
        # so the warp had no beat there and put his 1 on 1.98. The beats before the first heard one are only counted
        # back, so his spot is the better one: the grid gets them, with the 1 exactly where he put it.
        back[k] = drop
        store_beats(song, back, _grid_back(d, drop - 4 * P), note)
        _log(f"{song.name}: Bar 1 at {drop:.2f}s is before the first beat Scan heard: the grid now starts there")
        return "counted back"
    rb, rd, rn = fresh if fresh is not None else __import__("apart").call("engine.track_beats", song)[:3]
    rb, rd = np.asarray(rb, float), np.asarray(rd, float)
    same_tempo = len(rb) >= 4 and abs(np.log(float(np.median(np.diff(rb))) / P)) <= np.log(1.03)  # Andy 21:30 Dec 19: a tapped
    # tempo (65 on a 97.5 song) is its own grid: moving Bar 1 must not swap Beat This's old tempo back in
    if same_tempo and float(np.min(abs(_grid_back(rb, drop - P) - drop))) <= tol:
        store_beats(song, _grid_back(rb, drop - P), _grid_back(rd, drop - 4 * P), rn)
        _log(f"{song.name}: Bar 1 at {drop:.2f}s sat between the grid's beats: Beat This's grid again")
        return "beat this"
    k = int(np.argmin(abs(b - drop)))
    dt = drop - float(b[k])
    store_beats(song, _grid_back(b + dt, drop - P), _grid_back(d + dt, drop - 4 * P), note)
    _log(f"{song.name}: Bar 1 at {drop:.2f}s sat between the grid's beats: grid moved {dt:+.3f}s onto it")
    return "moved"


def _stem_flags(s, levels=None):
    flags = []
    if "vox" in silent_stems(s) and not mark_of(s).get("instrumental"):
        save_mark(s, instrumental=True)  # Andy 2026-12-12: a silent vox means an instrumental: tag it, no flag
    # a silent Drums or Tonal stem is no Problem mark (Andy 23:24 Dec 23: marks only for must-fix); its header greys.
    # A stem that is simply not there (never split, lost in a move) is one.
    flags += [f"{typ} stem missing" for typ in missing_stems(s)]
    if not missing_only_if_sound():  # Settings › Problem marks › "Missing stem only if it had sound" Off: a silent one too
        mk = mark_of(s)
        flags += [f"{t} stem silent" for t in silent_stems(s) if not (t == "vox" and mk.get("instrumental"))]
    flags += gain_flags(s, levels)
    flags += stem_length_flags(s)
    return flags


CLOUD_GPUS = ("T4", "L4", "A10G", "L40S", "A100")
TONAL_PARTS = ("bass", "other", "guitar", "piano")  # the splitter model's parts besides vocals and drums


def cloud_env() -> dict:
    """Settings > General "Cloud GPU" (Andy 04:34 UTC Dec 24) for every modal run the app starts: cloudGpu (one of
    CLOUD_GPUS), cloudMaxGpus (1-20 at once), cloudKeepWarmS (0-300 s a GPU stays up after its last song) and
    cloudTimeoutMin (5-60 per call). Unset or out of range: stemsplit.toml / modal_app's defaults."""
    st, env = settings(), {}
    g = str(st.get("cloudGpu") or "")
    if g in CLOUD_GPUS:
        env["STEMAPP_CLOUD_GPU"] = g
    for key, var, lo, hi in (("cloudMaxGpus", "STEMAPP_CLOUD_MAX_GPUS", 1, 20), ("cloudKeepWarmS", "STEMAPP_CLOUD_KEEP_WARM_S", 0, 300),
                             ("cloudTimeoutMin", "STEMAPP_CLOUD_TIMEOUT_MIN", 5, 60)):
        try:
            v = int(st.get(key))
        except (TypeError, ValueError):
            continue
        if lo <= v <= hi:
            env[var] = str(v)
    try:  # Settings > Split: splitOverlap 1-8 passes (2 = today's)
        v = int(st.get("splitOverlap"))
        if 1 <= v <= 8:
            env["STEMAPP_SPLIT_OVERLAP"] = str(v)
    except (TypeError, ValueError):
        pass
    tonal = st.get("splitTonal")  # the model parts that make Tonal (default bass, other, guitar, piano)
    if isinstance(tonal, list):
        parts = [p for p in dict.fromkeys(tonal) if p in TONAL_PARTS]
        if parts:
            env["STEMAPP_SPLIT_TONAL"] = ",".join(parts)
    return env


def missing_only_if_sound() -> bool:
    """Setting "missingOnlyIfSound" (on unless Andy turns it off, Problem marks page): Andy 04:21 UTC Dec 24, "only show
    missing stem mark if that stem would of had something on it (not instrumentals with missing vocals) or (ballads with
    no drum)". Off: a silent stem is a mark too ("drm stem silent", _stem_flags)."""
    import stepset
    return stepset.on("missingOnlyIfSound")


def missing_stems(s) -> list:
    """The song's stems that are not there and would have had sound: a stem the splitter left out because it was
    silent (the song has its other stems, or Scan deleted it) or the vocals of an instrumental are no Problem mark.
    A song never split (or whose stems were all lost) still gets one for each."""
    have = [typ for typ in ("drm", "ton", "vox") if stem_path(s, typ)]
    gone = [typ for typ in ("drm", "ton", "vox") if typ not in have]
    if not gone:
        return gone
    quiet, mk = set(silent_stems(s)), mark_of(s)
    return [t for t in gone if t not in quiet and not (t == "vox" and (mk.get("instrumental") or "Instrumental" in s.stem))]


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
    dests = {base_name(s): stems_dir(s) for s in songs}  # songs from many song folders: each song's stems go home
    for attempt in range(1, tries + 1):
        todo = [s for s in songs if not song_status(s)]
        if not todo:
            return
        if link.exists():
            shutil.rmtree(link)
        link.mkdir(parents=True)
        for s in todo:
            (link / (base_name(s) + s.suffix)).symlink_to(s)
        cmd = [MODAL, "run", str(REPO / "modal_app.py") + "::main", "--folder", str(link), "--warp-first", "--fmt", "flac", "--cap", "100000"] + (["--listen"] if one_trip() else [])
        _log(f"split ({len(todo)} songs{', try ' + str(attempt) if attempt > 1 else ''}): " + " ".join(cmd[1:]))
        env = dict(os.environ, PYTHONUNBUFFERED="1", **cloud_env())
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
        seen = _move_stems(link, dest, dests)
        _log(f"split: {seen} stem files moved to {dest}")
        _take_heard(link)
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
    cmd = [MODAL, "run", str(REPO / "modal_app.py") + "::main", "--folder", str(link), "--warp-first", "--fmt", "flac",
           "--cap", "100000", "--stream", "--checked"] + (["--listen"] if one_trip() else [])
    _log("split (streaming): " + " ".join(cmd[1:]))
    p = subprocess.Popen(cmd, cwd=str(REPO), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         env=dict(os.environ, PYTHONUNBUFFERED="1", **cloud_env()))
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
        _take_heard(link)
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


def one_trip() -> bool:
    """The one Modal trip (Andy 23:29 UTC Dec 23): a split also hears beats, chords and parts on the same upload.
    Setting "oneTrip", off until the 24-song check on Lab run 6 matches the Mac (tools/cloud_scan/mac.py compare)."""
    return bool(settings().get("oneTrip"))


def _take_heard(link: Path):
    try:
        import cloud
        n = cloud.take_split(link)
        if n:
            _log(f"split: kept beats, chords and parts heard on Modal for {n} song(s)")
    except Exception as e:  # noqa: BLE001  without them Scan hears the song on the Mac, as before
        _log(f"split: cloud results not kept ({e})")


def _split_state(link: Path) -> dict:
    try:
        return json.loads((link / ".stemsplit-state.json").read_text()).get("done", {})
    except (OSError, ValueError):
        return {}


def _move_stems(link: Path, dest: Path, dests: dict | None = None) -> int:
    """Move the stems of songs Modal finished (its state file lists them) into Stems/. A stopped run can leave a
    half-written file; those songs are not in the state file, so they are split again on the next try."""
    moved = 0
    for entry in _split_state(link).values():
        for rel in entry.get("files", []):
            f = link / rel
            if not f.is_file() or not STEM_TAG.search(f.stem):
                continue
            home = (dests or {}).get(STEM_TAG.sub("", f.stem), dest)
            sub = silent_dir(home if in_song_folder(home / "x") else home.parent) if "_Silent" in rel else home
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


def trash_dir(f: Path) -> Path:
    """Where a file goes when Andy deletes a song (Andy 05:42 Dec 18: "delete it from everywhere", files to the Trash).
    macOS keeps one Trash per drive: ~/.Trash for the Mac's own disk, /Volumes/<drive>/.Trashes/<uid> for the 4TB.
    STEMAPP_TRASH (tests, other systems) puts everything in one folder. Nothing is erased: Undo moves it all back."""
    if os.environ.get("STEMAPP_TRASH"):
        return Path(os.environ["STEMAPP_TRASH"])
    parts = Path(f).resolve().parts
    if len(parts) > 2 and parts[1] == "Volumes":
        return Path("/", "Volumes", parts[2], ".Trashes", str(os.getuid()))
    return Path.home() / ".Trash"


def _to_trash(f: Path, stamp: str) -> Path:
    """Move one file into its drive's Trash (a name already there gets the stamp). If that Trash can't be used,
    the file goes to "Stem App/Removed songs" instead, so a delete never stops half way."""
    for d in (trash_dir(f), app_home() / "Removed songs" / stamp):
        try:
            d.mkdir(parents=True, exist_ok=True)
            to = d / f.name
            if to.exists():
                to = d / f"{f.stem} {stamp}{f.suffix}"
            shutil.move(str(f), str(to))
            return to
        except OSError as e:
            _log(f"delete: {f.name} not moved to {d} ({e})")
    raise OSError(f"couldn't move {f.name} anywhere")


def _rack_files(song: Path, rel: str) -> list:
    """The song's rack in Live's folder (Set sends it there), from its mark and from the rack-sent list."""
    out = []
    ex = mark_of(song).get("rack_exported")
    if ex:
        out.append(Path(ex))
    try:
        import rack as R
        out += [Path(x["path"]) for x in R.sent() if x.get("rel") == rel and x.get("path")]
        out.append(R.out_path(rel))
    except Exception:  # noqa: BLE001  (no rack settings yet, a name it can't read)
        pass
    return [p for p in dict.fromkeys(out) if p.suffix == ".adg" and p.exists()]


def remove_preview(rels: list) -> dict:
    """What a delete takes, per song, for the confirm box: stems, rack, answers, tests."""
    import train
    import testruns
    T = train._read()["songs"]
    runs = testruns._read()["runs"]
    out = []
    for rel in rels:
        try:
            song = rel_to_path(rel)
        except ValueError:
            continue
        if not song.exists():
            continue
        files = _song_files(song)
        stems = [f for f in files if f != song and f.suffix.lower() in (".flac", ".wav") and not f.name.startswith("._")]
        out.append({"rel": rel, "stems": len(stems), "rack": len(_rack_files(song, rel)),
                    "set": bool(mark_of(song).get("confirmed")), "checked": rel in T,
                    "tests": [r["name"] for r in runs if rel in r.get("rels", [])]})
    return {"songs": out, "trash": str(trash_dir(rel_to_path(out[0]["rel"]))) if out else ""}


def remove_songs(rels: list) -> dict:
    """Andy 07:12 Dec 15, then 05:42 Dec 18 ("delete it from everywhere" + "both"): a song leaves the library, its
    test runs, its Check record and Scan's answers, and its files (full song, stems, .asd, its rack in Live's folder)
    go to the Trash, after he confirms. Everything taken out is kept in a log so Undo puts it all back."""
    import train
    import testruns
    if JOB.get("running") and any(x.get("st") == "running" and x["rel"] in set(rels) for x in tray()):
        raise ValueError("A song you picked is being worked on right now. Stop the run first.")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    log = {"stamp": stamp, "songs": [], "trash": True}
    t = {x["rel"]: x for x in tray()}
    for rel in rels:
        song = rel_to_path(rel)
        if not song.exists():
            continue
        entry = {"rel": rel, "moved": [], "mark": None, "tray": t.get(rel), "answer": None, "train": None, "runs": [], "sent": []}
        try:  # Scan's answer for this recording: out of answers.json (the notebook keeps it in its history)
            d = _nb().doc(song)
            if d and d.get("answer"):
                entry["answer"] = d["answer"]
                _nb().set_answer(song, None)
        except Exception as e:  # noqa: BLE001
            _log(f"delete: {song.name}: answer not taken out ({e})")
        with train._LOCK:
            T = train._read()
            if rel in T["songs"]:
                entry["train"] = T["songs"].pop(rel)
                train._write(T)
        with testruns._LOCK:
            R = testruns._read()
            for run in R["runs"]:
                if rel in run.get("rels", []):
                    entry["runs"].append([run["id"], run["rels"].index(rel)])
                    run["rels"].remove(rel)
            if entry["runs"]:
                testruns._write(R)
        files = _song_files(song) + _rack_files(song, rel)
        try:
            import rack as RK
            with RK._SEND_LOCK:
                rows = RK.sent()
                entry["sent"] = [x for x in rows if x.get("rel") == rel]
                if entry["sent"]:
                    RK._save_sent([x for x in rows if x.get("rel") != rel])
                if rel in RK._SEND["queue"]:
                    RK._SEND["queue"].remove(rel)
        except Exception:  # noqa: BLE001
            pass
        for f in files:
            if not f.exists():  # a ._ sidecar that moved with its file (exFAT 4TB)
                continue
            try:
                to = _to_trash(f, stamp)
                entry["moved"].append([str(f), str(to)])
                if f == song:
                    _nb().moved(f, to)  # its notebook stays; Undo brings the song back to it
            except OSError as e:  # keep going so the log (and Undo) still covers what did move
                _log(f"delete: couldn't move {f.name} ({e})")
        log["songs"].append(entry)
    tray_remove([x["rel"] for x in log["songs"]])
    d = STATE / "removed"; d.mkdir(exist_ok=True)
    _write(d / f"removed-{stamp}.json", log)
    _log(f"Deleted {len(log['songs'])} song(s): files to the Trash, out of tests and answers (undo: removed-{stamp}.json)")
    return {"ok": True, "stamp": stamp, "songs": len(log["songs"]), "files": sum(len(x["moved"]) for x in log["songs"]), "to": "Trash"}


def undo_remove(stamp: str) -> dict:
    import train
    import testruns
    f = STATE / "removed" / f"removed-{stamp}.json"
    log = _read(f, None)
    if not log:
        raise ValueError("Nothing to undo for that removal")
    back, missing = 0, 0
    for x in log["songs"]:
        for a, b in reversed(x["moved"]):
            if Path(b).exists() and not Path(a).exists():
                Path(a).parent.mkdir(parents=True, exist_ok=True)
                shutil.move(b, a); back += 1
                _nb().moved(Path(b), Path(a))
            elif not Path(a).exists():
                missing += 1  # the Trash was emptied
        song = rel_to_path(x["rel"])
        if x.get("mark") is not None:
            save_mark(song, **x["mark"])
        if x.get("answer") and song.exists():
            try:
                _nb().set_answer(song, x["answer"])
            except Exception as e:  # noqa: BLE001
                _log(f"undo delete: {song.name}: answer not put back ({e})")
        if x.get("train"):
            with train._LOCK:
                T = train._read()
                T["songs"].setdefault(x["rel"], x["train"])
                train._write(T)
        if x.get("runs"):
            with testruns._LOCK:
                R = testruns._read()
                for rid, i in x["runs"]:
                    for run in R["runs"]:
                        if run["id"] == rid and x["rel"] not in run["rels"]:
                            run["rels"].insert(min(i, len(run["rels"])), x["rel"])
                testruns._write(R)
        if x.get("sent"):
            try:
                import rack as RK
                with RK._SEND_LOCK:
                    RK._save_sent(RK.sent() + [r for r in x["sent"] if Path(r["path"]).exists()])
            except Exception:  # noqa: BLE001
                pass
        if x.get("tray"):
            with LOCK:
                tt = tray()
                if not any(y["rel"] == x["rel"] for y in tt):
                    tt.append(x["tray"]); _save_tray(tt)
    f.rename(f.with_name(f.name + ".undone"))
    return {"ok": True, "files": back, "songs": len(log["songs"]), "missing": missing}


_SONG_CHORDS: dict = {}


def song_chords(rel: str) -> dict:
    """Chords of each part (Andy 19:34-19:38 UTC Dec 16): letters for the app (Am F C G), the number loop and family
    for Live tags (6-4-1-5, "Pop four"), and the part's own key when it leaves the song's key. Andy's typed chords for
    a part (marks "part_chords", by the part's beat) win over what the app hears, and his chords on the Tonal bar
    (lanes.andy_chords) win over both, bar by bar.
    Returns {"key", "keys": every key the song uses, "parts": [{b, name, letters, numbers, family, key, by}]}."""
    import numpy as np
    import chords as CH
    s = rel_to_path(rel)
    m = mark_of(s)
    key = key_used(s, m)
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

                from warpmap import WarpMap
                sec = WarpMap(mk).time  # beat -> seconds through the warp, on past the first/last marker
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
    try:  # his chords on the Tonal bar (right-click / ⌘R there, Andy 23:25 UTC Dec 17) win bar by bar
        import lanes
        tonal = lanes.andy_chords(m)
    except Exception as e:  # noqa: BLE001
        _log(f"chords: {s.name}: Tonal bar answers not read ({type(e).__name__}: {e})")
        tonal = []
    N = bar_len(s) if tonal else 4
    for i, p in enumerate(ps):
        b0 = float(p["b"])
        nxt = float(ps[i + 1]["b"]) if i + 1 < len(ps) else max([b0] + [z for _, z, _ in tonal])
        mine = fixed.get(f"{b0:g}")
        bars = mine.split() if mine else (heard[i] if heard else [])
        his = _tonal_bars(tonal, b0, nxt, N, len(heard[i]) if heard else 0)
        if any(his):  # the Tonal bar's chords replace what was heard in those bars (and any older typed progression)
            base = list(heard[i]) if heard else []
            base += ["N"] * (len(his) - len(base))
            bars = [h or c for h, c in zip(his, base)] + base[len(his):]
            mine = True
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


def _tonal_bars(tonal: list, b0: float, b1: float, N: float, n_heard: int = 0) -> list:
    """One entry per bar of the part from b0 to b1: his Tonal-bar chord that fills most of the bar (half or more), else None."""
    import math
    n = max(n_heard, math.ceil((b1 - b0) / N - 1e-6) if b1 > b0 else 0)
    out = []
    for j in range(n):
        a, z = b0 + j * N, b0 + (j + 1) * N
        best, cov = None, 0.0
        for x0, x1, c in tonal:
            o = min(z, x1) - max(a, x0)
            if o > cov:
                best, cov = c, o
        out.append(best if cov >= N / 2 - 1e-6 else None)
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
    cp = chord_parts(sc)
    if cp:
        out["parts"] = cp
    return out


def chord_parts(sc: dict) -> list:
    """The song list's chord boxes (Andy's grill 01:20-01:23 UTC Dec 24): one per part with its own loop, in song
    order, each {"n": part name, "c": chord names "A#m F# G#", "num": "1-b6-b7"}; a loop already shown is not repeated."""
    import chords as CH
    out, seen = [], set()
    for p in sc.get("parts") or []:
        names = " ".join(CH.pretty(c) for c in (p.get("letters") or []) if c and c != "N")
        if not names or names in seen:
            continue
        seen.add(names)
        out.append({"n": p.get("name") or "", "c": names, "num": p.get("numbers") or ""})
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
    """Live tags for a song's chords (Andy 19:35-19:36 UTC Dec 16): Chords|6-4-1-5 per distinct loop (and Chord
    names|Am F C G beside it, Dec 24), Chord family|Pop four, and Key|X for every other key the song uses (the main
    key tag is written already). Names keep # and b so typing them in Live's browser finds them."""
    import chords as CH
    try:
        sc = song_chords(rel)
    except Exception:  # noqa: BLE001
        return []
    out = []
    for p in sc["parts"]:
        if p["numbers"] and 2 <= p["numbers"].count("-") + 1 <= 8 and f"Chords|{p['numbers']}" not in out:
            out.append(f"Chords|{p['numbers']}")
            names = " ".join(CH.pretty(c) for c in p.get("letters") or [] if c and c != "N")
            if names and f"Chord names|{names}" not in out:  # Andy 01:13 UTC Dec 24: both tags, numbers and names
                out.append(f"Chord names|{names}")
        if p["family"] and f"Chord family|{p['family']}" not in out:
            out.append(f"Chord family|{p['family']}")
    out += [f"Key|{k}" for k in sc["keys"][1:]]
    return out


def _beat_map(s: Path):
    """(seconds -> beats, beats -> seconds) through the full song's warp, straight on past the ends; None without."""
    from warpmap import WarpMap
    wm = WarpMap.of(s)
    return (wm.beat, wm.time) if wm else None
