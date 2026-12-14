"""The beat finder's numbers and the folder presets (Andy 2026-12-11, ADR 0072).

current() gives the numbers the batch uses. Since ADR 0089 (Andy 2026-12-14 09:04) they are learned by the one
learner (learner.py) from the songs he confirms; the old "mark 5 teaching songs per group, Fit, Apply" teaching was
removed (its groups.json is still read for the library's behaviour tags). Presets still hold a folder's Grid,
Stems and Clips settings."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import numpy as np

import engine as E

# ---------- the numbers ----------
DEFAULTS = {
    "drop": {"dens": 0.7, "drm": 0.2, "kick": 0.3, "bass": 0.3, "other": 0.3},
    "intro": {"sim": 0.7, "run": 16, "loud": 0.3, "spread": 0.06},
    "start": {"drm": -20.0, "ton": -40.0, "vox": -40.0, "pickup": 3.0},
    "fill": {"on": 1, "ratio": 0.8, "longest": 4, "shortest": 1},
}
RANGES = {  # slider ranges and fit grids
    "drop": {"dens": [0.4, 0.5, 0.6, 0.7, 0.8, 0.9], "drm": [0.1, 0.2, 0.3, 0.4], "kick": [0.1, 0.2, 0.3, 0.4, 0.5, 0.6],
             "bass": [0.1, 0.2, 0.3, 0.4, 0.5, 0.6], "other": [0.1, 0.2, 0.3, 0.4, 0.5, 0.6]},
    "intro": {"sim": [0.5, 0.6, 0.7, 0.8, 0.9], "run": [4, 8, 12, 16], "loud": [0.1, 0.2, 0.3, 0.5], "spread": [0.04, 0.06, 0.1]},
    "start": {"drm": [-15.0, -20.0, -25.0, -30.0], "ton": [-30.0, -35.0, -40.0, -45.0, -50.0], "vox": [-30.0, -35.0, -40.0, -45.0, -50.0]},
    "fill": {"ratio": [0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0], "longest": [1, 2, 4], "shortest": [1, 2, 4]},
}
LEVELS = [-15.0, -20.0, -25.0, -30.0, -35.0, -40.0, -45.0, -50.0]
TEACH = E.STATE / "teach"


def folder_of(song: Path) -> str:
    r = E.path_to_rel(song)
    return r.rsplit("/", 1)[0] if "/" in r else ""


def current(song: Path | None = None) -> dict:
    """The numbers the batch uses: defaults, then the saved tuning in Settings, then what the one learner learned
    (ADR 0089: the same for every song; folder presets and group settings no longer change the finders' numbers)."""
    import learner
    p = json.loads(json.dumps(DEFAULTS))
    src = E.settings().get("tuning") or {}
    for k, v in src.items():
        if k in p and isinstance(v, dict):
            p[k].update(v)
    got = learner.extra()
    if isinstance(got.get("fill"), dict):
        p["fill"].update(got["fill"])
    if isinstance(got.get("loop"), dict):  # the learned loop finder's weights (loops.py)
        p["loop"] = got["loop"]
    if isinstance(got.get("section_w"), dict):  # the learned Section finder's weights (section_learn.py)
        p["section_w"] = got["section_w"]
    return p


def presets() -> dict:
    return E.settings().get("tunings") or {}


def save_preset(name: str, params: dict):
    t = presets()
    t[name] = params
    E.save_settings({"tunings": t})
    return t


def use(params: dict):
    """Make these the numbers the batch uses (and keep the start levels in the app's start_db setting)."""
    E.save_settings({"tuning": params, "startDb": {k: params["start"][k] for k in ("drm", "ton", "vox")}})
    return current()


# ---------- what the app hears on a teaching song ----------
def _key(song: Path) -> str:
    return hashlib.sha1(str(song).encode()).hexdigest()[:16]


_FCACHE = {}


def features(song: Path, refresh=False) -> dict:
    """Everything the rules look at, kept so scoring new numbers is instant."""
    f = TEACH / (_key(song) + ".json")
    if f.exists() and not refresh:
        if str(f) not in _FCACHE:
            _FCACHE[str(f)] = json.loads(f.read_text())
        return _FCACHE[str(f)]
    _FCACHE.pop(str(f), None)
    import soundfile as sf
    aps = E._aps()
    b, d, _ = E.beats_for(song)
    b = np.asarray(b, float); d = np.asarray(d, float)
    out = {"song": str(song), "beats": np.round(b, 4).tolist(), "downs": np.round(d, 4).tolist(), "at": time.time()}
    if E.stem_path(song, "drm"):
        bars, P = E._drop_parts(song, b, d)
        out["drop"] = {"bars": np.round(bars, 4).tolist(), "P": np.round(P, 3).tolist()}
    y, sr = sf.read(song, always_2d=True)
    gb, GP, lv, st = aps.bar_patterns(y, sr, b, d)
    out["intro"] = {"bars": np.round(np.asarray(gb), 4).tolist(), "P": np.round(GP, 4).tolist(),
                    "loud": np.round(lv, 6).tolist(), "steady": np.round(st, 4).tolist()}
    first = {}
    for t in ("drm", "ton", "vox"):
        p = E.stem_path(song, t)
        if p and "Silent stems" not in str(p.parent):
            first[t] = {str(int(l)): aps.stem_first_sound(p, song, l) for l in LEVELS}
    out["first"] = first
    drm = E.stem_path(song, "drm")
    if drm:
        out["fill"] = _drum16(drm, d)
    if drm:
        out["beatfold"] = _beatfold(drm, b)
    out["rms"] = {"ful": _rms(y)}
    for t in ("drm", "ton", "vox"):
        p = E.stem_path(song, t)
        out["rms"][t] = _rms(sf.read(p, always_2d=True)[0]) if p else 0.0
    TEACH.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(out))
    return out


def _beatfold(drm: Path, beats) -> list:
    """Drum onsets folded into one beat (24 steps): straight 8ths peak at step 12, swung ones near 16."""
    import soundfile as sf
    y, sr = sf.read(drm, always_2d=True)
    m = np.abs(y.mean(axis=1)); hop = int(sr * 0.005)
    env = np.sqrt(np.convolve(m[: len(m) // hop * hop].reshape(-1, hop).mean(axis=1) ** 2, np.ones(2) / 2, "same"))
    flux = np.maximum(0, np.diff(env, prepend=env[0]))
    fold = np.zeros(24); per = []
    for a, b2 in zip(beats[:-1], beats[1:]):
        i0, i1 = int(a / 0.005), int(b2 / 0.005)
        if i1 - i0 < 24 or i1 >= len(flux):
            per.append(0.0); continue
        seg = flux[i0:i1]
        fold += np.array([seg[int(k * len(seg) / 24):int((k + 1) * len(seg) / 24)].sum() for k in range(24)])
        per.append(float(seg[:max(1, len(seg) // 6)].sum()))  # hit strength on each counted beat
    return {"fold": np.round(fold / (fold.sum() + 1e-12), 4).tolist(), "per_beat": np.round(np.array(per) / (max(per) or 1), 4).tolist()}


def _rms(y) -> float:
    return round(float(np.sqrt(np.mean(np.asarray(y, float) ** 2))), 6)


def _drum16(drm: Path, downs) -> list:
    """Drum stem energy at each 16th of each bar (n bars x 16), the fill finder's input."""
    import soundfile as sf
    y, sr = sf.read(drm, always_2d=True)
    m = y.mean(axis=1)
    rows = []
    for a, b in zip(downs[:-1], downs[1:]):
        e = np.linspace(a, b, 17)
        rows.append([float(np.sqrt(np.mean(m[int(x * sr):max(int(z * sr), int(x * sr) + 1)] ** 2))) for x, z in zip(e[:-1], e[1:])])
    return np.round(np.array(rows), 6).tolist()


def _bar_s(beats):
    return 4 * float(np.median(np.diff(beats))) if len(beats) > 1 else 2.0


def predict_fill(F, prm, drop_t):
    """Fill finder: drum energy at each 16th of a bar, against the song's usual bar at those 16ths.
    A fill is the last 1, 2 or 4 beats of a bar (kept between `shortest` and `longest`) that depart from the groove by
    more than `ratio` while the start of that bar still sounds normal (so a busier chorus isn't a fill). Andy
    2026-12-12 04:42: a fill can be before the Drop OR later in the song; the bar before the Drop wins when it has one,
    otherwise the strongest fill anywhere after it."""
    if not prm["fill"].get("on") or drop_t is None or not F.get("fill"):
        return None
    R = np.array(F["fill"]); downs = np.array(F["downs"])
    k_drop = int(np.argmin(abs(downs - drop_t)))
    ref = np.median(R[len(R) // 3:], axis=0) + 1e-9
    lo, hi = int(prm["fill"].get("shortest", 1)), int(prm["fill"].get("longest", 4))  # Andy 2026-12-12: fill length is tunable
    ratio = prm["fill"]["ratio"]

    def at(k, strict=True):  # the fill ending on downbeat k (bar k-1's tail), or None
        if k < 1 or k - 1 >= len(R) or k >= len(downs):
            return None
        row = R[k - 1]
        for beats_n in [n for n in (4, 2, 1) if lo <= n <= hi]:
            s = 16 - 4 * beats_n
            if np.mean(row[s:]) < 0.5 * np.mean(ref[s:]):  # Andy 2026-12-12 04:45: real drums must be playing it, not a gap or bleed
                continue
            dev = float(np.mean(np.maximum(row[s:] - ref[s:], 0)) / np.mean(ref[s:]))  # busier than the groove, not quieter
            prev = R[k - 2] if k >= 2 else ref  # a whole-bar fill: the bar before it must sound normal
            head = float(np.mean(np.abs(row[:s] - ref[:s])) / np.mean(ref[:s])) if s else float(np.mean(np.abs(prev - ref)) / np.mean(ref))
            nxt = float(np.mean(np.abs(R[k][s:] - ref[s:])) / np.mean(ref[s:])) if k < len(R) else 0.0  # the groove comes back after it
            if dev >= ratio and (not strict or (head < dev / 2 and nxt < dev / 2)):
                bar0, bar1 = float(downs[k - 1]), float(downs[k])
                return dev, [round(bar0 + (bar1 - bar0) * s / 16, 3), round(bar1, 3)]
        return None
    first = at(k_drop, strict=False)  # before the Drop the bar's start may be an intro, not the groove
    if first:
        return first[1]
    later = [x for x in (at(k) for k in range(k_drop + 1, len(downs) - 4)) if x]  # not in the last bars (outro)
    return max(later)[1] if later else None


GROUPS = E.STATE / "groups.json"
OPENINGS = {"pickup": "Pickup start", "cold": "Cold start", "drums": "Drum intro", "groove": "Grooving intro", "quiet": "Quiet intro", "nodrums": "No drums", "full": "Band from the start", "band": "Band intro"}


REFIX_LOG = E.STATE / "refix-log.json"


def folder_preset_name(folder_rel: str) -> str:
    return f"Folder: {folder_rel or 'Music Stems'}"


def start_from(folder_rel: str, preset: str | None):
    """Batch question "Start from": the folder gets its OWN COPY of the chosen preset (Andy: copies learn
    separately, the original stays as its folder taught it). 'default' = the untaught numbers."""
    name = folder_preset_name(folder_rel)
    ft = E.settings().get("folder_tuning") or {}
    if ft.get(folder_rel) == name and name in presets():
        return name  # the folder already has its own numbers: keep learning on them
    if preset == "all":  # Andy 03:34: a new folder starts from everything learned so far, in every folder
        src = json.loads(json.dumps(default_preset()))
        tl = src.setdefault("settings", {}).setdefault("typeLearned", {})
        for n, p in sorted(presets().items()):
            if n.startswith("Folder: "):
                tl.update(((p.get("settings") or {}).get("typeLearned")) or {})
    else:
        src = default_preset() if not preset or preset == "default" else presets().get(preset) or default_preset()
    save_preset(name, json.loads(json.dumps(src)))
    ft[folder_rel] = name
    E.save_settings({"folder_tuning": ft})
    return name


def preset_choices(rels: list[str]):
    """The "Start from" options: defaults plus every folder's preset, and the closest folder pre-selected. Close =
    shared artists and a similar spread of BPMs in the names (all that is known before a batch has run)."""
    names = [n for n in presets() if n.startswith("Folder: ")]
    want = [E.parse_song_name(E.rel_to_path(r).stem) for r in rels]
    arts = {(d.get("artist") or "").lower() for d in want if d.get("artist")}
    bpms = [d.get("bpm_name") for d in want if d.get("bpm_name")]
    best, best_s = "default", 0.15
    for n in names:
        folder = next((f for f, v in (E.settings().get("folder_tuning") or {}).items() if v == n), None)
        if folder is None:
            continue
        try:
            other = [E.parse_song_name(E.rel_to_path(r).stem) for r in E.songs_under(folder)[:400]]
        except Exception:  # noqa: BLE001
            continue
        oa = {(d.get("artist") or "").lower() for d in other if d.get("artist")}
        ob = [d.get("bpm_name") for d in other if d.get("bpm_name")]
        s1 = len(arts & oa) / max(1, len(arts))
        s2 = 1 - min(1, abs(float(np.median(bpms)) - float(np.median(ob))) / 40) if bpms and ob else 0
        sc = 0.7 * s1 + 0.3 * s2
        if sc > best_s:
            best, best_s = n, sc
    named = [n for n in presets() if not n.startswith("Folder: ")]
    return {"options": [["default", "Default numbers"]] + [[n, n] for n in named] + [[n, n[8:]] for n in names], "suggested": best}


def default_preset() -> dict:
    """The untaught recipe: app-wide Beat finder numbers plus the app-wide Grid/Stems/Clips settings."""
    p = current()
    st = E.settings()
    p["settings"] = {k: st[k] for k in E.PRESET_KEYS if k in st}
    return p


def preset_folders(name: str | None) -> list:
    ft = E.settings().get("folder_tuning") or {}
    return [f for f, n in ft.items() if n == name]


def preset_get(folder_rel: str | None = None, name: str | None = None) -> dict:
    """What the panel shows: the open folder's preset (or the one picked), its lessons and how many it gets right."""
    if name is None and folder_rel is not None:
        name = (E.settings().get("folder_tuning") or {}).get(folder_rel)
    name = name if name in presets() else None
    params = json.loads(json.dumps(presets()[name])) if name else default_preset()
    params.setdefault("settings", {})
    for k in E.PRESET_KEYS:  # a preset made before ADR 0072 gets the app-wide values for what it doesn't hold
        params["settings"].setdefault(k, E.settings().get(k))
    sc = {"right": 0, "of": 0, "songs": []}  # ADR 0089: no teaching songs any more (the learner learns from Confirms)
    return {"name": name or "", "params": params, "defaults": DEFAULTS, "ranges": RANGES, "score": sc,
            "options": [["", "Default (app-wide)"]] + [[n, n[8:] if n.startswith("Folder: ") else n] for n in presets()],
            "folders": preset_folders(name) if name else [], "rerun": len(rerun_rels(name, folder_rel)) if folder_rel is not None else 0,
            "folder": folder_rel}


def preset_save(name: str, params: dict, folder_rel: str | None = None) -> dict:
    if name:
        save_preset(name, params)
    else:  # Default: the app-wide numbers and settings
        p = {k: v for k, v in params.items() if k != "settings"}
        E.save_settings({"tuning": p, **{k: v for k, v in (params.get("settings") or {}).items() if k in E.PRESET_KEYS}})
    return preset_get(folder_rel, name=name or "")


def preset_save_as(new: str, params: dict, folder_rel: str | None = None) -> dict:
    """Andy 2026-12-12: keep the panel's settings as a named preset (e.g. "Motown soul") anyone can start from."""
    new = (new or "").strip()
    if not new or new.startswith("Folder: ") or new.lower().startswith("default"):
        raise ValueError("pick another name")
    p = json.loads(json.dumps(params))
    save_preset(new, p)
    return preset_get(folder_rel, name=new)


def preset_use(name: str, folder_rel: str) -> dict:
    """Use a saved preset for the open folder: the folder's own copy is replaced by a copy of it (it keeps learning
    separately; the saved preset doesn't change). Songs already done keep their Drops until re-run."""
    src = json.loads(json.dumps(presets()[name])) if name else preset_get(None, name="")["params"]
    own = folder_preset_name(folder_rel)
    save_preset(own, src)
    ft = E.settings().get("folder_tuning") or {}
    ft[folder_rel] = own
    E.save_settings({"folder_tuning": ft})
    return preset_get(folder_rel, name=own)


def preset_delete(name: str, folder_rel: str | None = None) -> dict:
    if not name or name.startswith("Folder: "):
        raise ValueError("only presets you saved by name can be deleted")
    t = presets(); t.pop(name, None)
    E.save_settings({"tunings": t})
    return preset_get(folder_rel)


def rerun_rels(name: str | None, folder_rel: str | None) -> list:
    """Finished, unconfirmed songs in the OPEN folder, when it uses this preset (Andy: Motown stays as it is; a re-run
    never reaches other folders)."""
    if folder_rel is None:
        return []
    ft = E.settings().get("folder_tuning") or {}
    if (ft.get(folder_rel) or None) != (name or None):
        return []
    folders = {folder_rel}
    out = []
    for x in E.tray():
        if x.get("st") != "done" or x.get("reviewed"):
            continue
        f = x["rel"].rsplit("/", 1)[0] if "/" in x["rel"] else ""
        if f in folders:
            c = E.rel_to_path(x["rel"])
            if not E.mark_of(c).get("confirmed"):
                out.append(x["rel"])
    return out


def preset_rerun(name: str, folder_rel: str) -> dict:
    """Re-run the unconfirmed songs with this preset (old warps kept in the history; confirmed songs untouched)."""
    import shutil
    if E.JOB["running"]:
        raise RuntimeError("wait for the current run to finish")
    rels = rerun_rels(name or None, folder_rel)
    for r in rels:
        c = E.rel_to_path(r)
        asd = c.with_name(c.name + ".asd")
        if asd.exists():
            hist = E._aps().undo_dir(c.parent) / "asd-history"; hist.mkdir(exist_ok=True)
            shutil.copy2(asd, hist / f"{c.name}.{int(time.time())}.asd")
            asd.unlink()
        m = E.mark_of(c) or {}
        E.save_mark(c, drop=None, intro=None, intro_time=None, intro_beat=None, **({"fill": None, "fill_checked": None} if m.get("fill_how") == "fill finder" else {}))
        E.tray_update(r, st="waiting", flags=[], reviewed=False, auto=None)
    if rels:
        E.start_batch(E._read(E.STATE / "last-answers.json", {}), rels)
    return {"rerun": len(rels)}
