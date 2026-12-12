"""Tunable beat finder (Andy 2026-12-11): every rule that places a marker runs on numbers Andy can see and set.
He teaches it by placing the markers himself on 3-5 songs (Drop, Intro, clip Starts/Pickup, drum Fill); the app
keeps what it heard on those songs (features), scores any set of numbers against his marks live, fits the numbers
that reproduce them, and saves them as a named setting he can apply to other songs."""
from __future__ import annotations

import hashlib
import itertools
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
    """The numbers the batch uses: defaults, then the saved tuning in Settings, then the folder's own preset
    (ADR 0071), then the setting of the song's group if Andy applied one to that group."""
    p = json.loads(json.dumps(DEFAULTS))
    src = E.settings().get("tuning") or {}
    if song is not None:
        fname = (E.settings().get("folder_tuning") or {}).get(folder_of(song))
        if fname and fname in presets():
            src = presets()[fname]
        f, g = song_group(E.path_to_rel(song))
        name = (E.settings().get("group_tuning") or {}).get(f"{f}|{g}") if g else None
        if name and name in presets():
            src = presets()[name]
    for k, v in src.items():
        if k in p:
            p[k].update(v)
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
        if p and "_Silent" not in str(p.parent):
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


def truth(song: Path) -> dict:
    """Andy's own marks on the song (only what he set by hand counts)."""
    m = E.load_marks(song.parent).get(song.stem, {})
    if not m.get("confirmed"):
        return {}
    t = {}
    if m.get("drop") is not None:
        t["drop"] = float(m["drop"])
    if m.get("intro") not in (None, "none") and m.get("intro_time") is not None:
        t["intro"] = float(m["intro_time"])
    for k, v in (m.get("starts") or {}).items():
        if k in ("drm", "ton", "vox") and v is not None:
            t.setdefault("starts", {})[k] = float(v)
    if m.get("fill"):
        t["fill"] = [float(x) for x in m["fill"]]
    return t


# ---------- the rules, run on stored features ----------
def _bar_s(beats):
    return 4 * float(np.median(np.diff(beats))) if len(beats) > 1 else 2.0


def predict_drop(F, prm):
    if "drop" not in F:
        return None
    bars = np.array(F["drop"]["bars"]); P = np.array(F["drop"]["P"])
    i, _ = E._pick_drop(bars, P, prm["drop"])
    return float(bars[i])


def predict_intro(F, prm, drop_t):
    if drop_t is None:
        return None
    aps = E._aps()
    I = F["intro"]; q = prm["intro"]
    gi, _ = aps.find_groove(np.array(I["bars"]), np.array(I["P"]), np.array(I["loud"]), np.array(I["steady"]),
                            sim_thr=q["sim"], run=int(q["run"]), loud_frac=q["loud"], max_spread=q["spread"])
    if gi is None:
        return None
    g = float(I["bars"][gi]); beats = np.array(F["beats"])
    if g >= drop_t - _bar_s(beats) * 1.1:
        return None
    ig, it = int(np.argmin(abs(beats - g))), int(np.argmin(abs(beats - drop_t)))
    ib = int(round((ig - it) / 4) * 4)
    return float(beats[it + ib]) if it + ib >= 0 and ib < 0 else None


def _beat_of(beats, drop_t, t):
    """Beat number of time t on a straight-ish grid counted from the Drop (the song's 1.1.1)."""
    i0 = int(np.argmin(abs(beats - drop_t)))
    return float(np.interp(t, beats, np.arange(len(beats)) - i0))


def predict_start(F, prm, tag, drop_t):
    """Bar of the stem's first sound over its level; a first sound in the bar's last beat(s) starts on the next 1."""
    fs = (F.get("first") or {}).get(tag)
    if not fs or drop_t is None:
        return None
    lv = prm["start"][tag]
    t0 = fs.get(str(int(min(LEVELS, key=lambda l: abs(l - lv)))))
    if t0 is None:
        return None
    b0 = _beat_of(np.array(F["beats"]), drop_t, t0)
    bar = float(np.floor(b0 / 4) * 4)
    return bar + 4 if b0 - bar >= 2.5 else bar  # pickups from the & of 3 on (Andy 05:20: no setting)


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


# ---------- scoring against Andy's marks ----------
def score(params=None, songs=None, group=None):
    """Per teaching song and rule: right / wrong / not marked, for these numbers."""
    prm = params or current()
    rows = []
    for song in songs if songs is not None else teaching_songs(group):
        song = Path(song)
        try:
            F = features(song)
        except Exception as e:  # noqa: BLE001
            rows.append({"song": song.name, "error": str(e)[:120]}); continue
        T = truth(song); beats = np.array(F["beats"]); bs = _bar_s(beats)
        r = {"song": song.name, "rel": E.path_to_rel(song) if hasattr(E, "path_to_rel") else str(song), "rules": {}}
        dt = predict_drop(F, prm)
        if "drop" in T:
            r["rules"]["drop"] = {"ok": dt is not None and abs(dt - T["drop"]) < 0.3 * bs, "app": dt, "andy": T["drop"]}
        drop_ref = T.get("drop", dt)
        it = predict_intro(F, prm, drop_ref)
        if "drop" in T:  # an unmarked Intro on a marked song means "no Intro"
            want = T.get("intro")
            ok = (it is None and want is None) or (it is not None and want is not None and abs(it - want) < 0.3 * bs)
            r["rules"]["intro"] = {"ok": ok, "app": it, "andy": want}
        for tag, want in (T.get("starts") or {}).items():
            st = predict_start(F, prm, tag, drop_ref)
            r["rules"]["start_" + tag] = {"ok": st is not None and abs(st - want) < 0.5, "app": st, "andy": want}
        if "drop" in T:
            fl = predict_fill(F, prm, drop_ref); want = T.get("fill")
            ok = (fl is None and want is None) or (fl is not None and want is not None and abs(fl[0] - want[0]) < 0.3 * bs / 4 + 0.15)
            r["rules"]["fill"] = {"ok": ok, "app": fl, "andy": want}
        rows.append(r)
    right = sum(v["ok"] for r in rows for v in r.get("rules", {}).values())
    total = sum(len(r.get("rules", {})) for r in rows)
    return {"right": right, "of": total, "songs": rows, "params": prm}


def fit(rule: str | None = None, base=None, group=None, songs=None):
    """The numbers closest to the current ones that get the most of Andy's marks right, rule by rule."""
    prm = json.loads(json.dumps(base or current()))
    songs = songs if songs is not None else teaching_songs(group)
    for fam in ([rule] if rule else ["drop", "intro", "start", "fill"]):
        keys = list(RANGES[fam])
        best, best_n, best_d = dict(prm[fam]), -1, 1e9
        for vals in itertools.product(*(RANGES[fam][k] for k in keys)):
            cand = json.loads(json.dumps(prm)); cand[fam].update(dict(zip(keys, vals)))
            s = score(cand, songs)
            n = sum(v["ok"] for r in s["songs"] for k2, v in r.get("rules", {}).items() if k2.split("_")[0] == fam)
            dist = sum(abs(cand[fam][k] - prm[fam][k]) / (max(RANGES[fam][k]) - min(RANGES[fam][k]) or 1) for k in keys)
            if n > best_n or (n == best_n and dist < best_d):
                best, best_n, best_d = dict(cand[fam]), n, dist
        prm[fam] = best
    return prm


# ---------- teaching songs ----------
def teaching_songs(group: str | None = None):
    out = [Path(p) for p in (E.settings().get("teach") or []) if Path(p).exists()]
    if group:
        out = [p for p in out if "|".join(map(str, song_group(E.path_to_rel(p)))) == group or song_group(E.path_to_rel(p))[1] == group]
    return out


def set_teaching(song: Path, on: bool):
    t = [p for p in (E.settings().get("teach") or []) if p != str(song)]
    if on:
        t.append(str(song))
        features(song, refresh=True)
    E.save_settings({"teach": t})
    return t


def state(group=None):
    return {"params": current(), "defaults": DEFAULTS, "ranges": RANGES, "presets": presets(),
            "teach": [E.path_to_rel(p) for p in teaching_songs()], "groups": groups(),
            "group_tuning": E.settings().get("group_tuning") or {}}


def apply(params: dict, rels=None, folder=None, group=None, name=None):
    """Use these numbers, and re-run the finders on the chosen songs (or a whole folder). Songs Andy confirmed by
    hand are never touched; for the rest the old warp is kept in the folder's history, then the batch re-grids them."""
    import shutil
    if group and name:  # a group's own setting: saved by name and used for that group's songs from now on
        f, g = group.split("|", 1)
        save_preset(name, params)
        gt = E.settings().get("group_tuning") or {}; gt[group] = name
        E.save_settings({"group_tuning": gt})
        rels = list(groups(f).get("songs", {}).keys())
        rels = [r for r in rels if groups(f)["songs"][r].get("group") == g]
    else:
        use(params)
    if folder:
        rels = [x["rel"] for x in E.tray() if x["rel"].startswith(folder.rstrip("/") + "/")]
    todo, kept = [], []
    busy = {x["rel"] for x in E.tray() if x["st"] in ("running", "queued")}
    for r in rels or []:
        if r in busy:  # in the running batch, still waiting for its Drop: it picks these numbers up by itself
            continue
        song = E.rel_to_path(r)
        m = E.load_marks(song.parent).get(song.stem, {})
        if m.get("confirmed") or m.get("locked"):
            kept.append(r); continue
        asd = song.with_name(song.name + ".asd")
        if asd.exists():
            bk = E._aps().undo_dir(song.parent) / "asd-history"; bk.mkdir(exist_ok=True)
            shutil.copy2(asd, bk / f"{song.name}.{int(time.time())}.asd")
            asd.unlink()
        E.save_mark(song, drop=None, intro=None, intro_time=None, intro_beat=None,
                    **({"fill": None, "fill_checked": None} if m.get("fill_how") == "fill finder" else {}))
        E.tray_update(r, st="waiting", flags=[], reviewed=False)
        todo.append(r)
    started = False
    if todo and not E.JOB["running"]:
        E.start_batch(E._read(E.STATE / "last-answers.json", {}))
        started = True
    return {"requeued": len(todo), "kept_confirmed": len(kept), "started": started}


# ---------- grouping a folder by how its songs behave (Andy 2026-12-11) ----------
GROUPS = E.STATE / "groups.json"
OPENINGS = {"pickup": "Pickup start", "cold": "Cold start", "drums": "Drum intro", "groove": "Grooving intro", "quiet": "Quiet intro", "nodrums": "No drums"}


def traits(F, prm=None) -> dict:
    """What tells songs apart for the beat finder: how it opens, drifting tempo, swing, density, drums at all."""
    prm = prm or current()
    beats = np.array(F["beats"]); out = {}
    r = F.get("rms") or {}
    ful = r.get("ful") or 1e-9
    out["drums_db"] = round(20 * np.log10(max(1e-9, r.get("drm", 0.0)) / ful), 1)
    out["vox_db"] = round(20 * np.log10(max(1e-9, r.get("vox", 0.0)) / ful), 1)
    ib = np.diff(beats)
    if len(ib) > 16:  # tempo drift: spread of the 8-bar tempos
        fit = E._fp().fit_tempo  # line fits, not median gaps (those come in Beat This's 20 ms steps)
        w = [fit(beats[i:i + 33]) for i in range(0, len(ib) - 32, 16)] or [fit(beats)]
        out["bpm"] = round(fit(beats), 2)
        out["drift_pct"] = round(100 * (max(w) - min(w)) / float(np.median(w)), 1)
    bf = F.get("beatfold")
    if isinstance(bf, dict):
        fold, pb = np.array(bf["fold"]), np.array(bf["per_beat"])
        # swing: hits on the beat's thirds (shuffle / triplets) against its half (straight 8ths)
        thirds, half = fold[7:10].sum() + fold[15:18].sum(), fold[11:14].sum()
        out["swing"] = round(float(thirds / (2 * half + 1e-12)), 3) if thirds + half >= 0.08 else 0.0  # no off-beat hits: no swing to measure
        # Beat This sometimes counts the triplet pulse itself (B.B. King Lucille at 150 = 3 x 50): then the hit
        # pattern repeats every 3 counted beats rather than every 2 or 4
        if len(pb) > 48 and float(np.std(pb)) > 0.05:
            x = pb - pb.mean()
            ac = {l: float(np.dot(x[:-l], x[l:]) / (np.dot(x, x) + 1e-12)) for l in (2, 3, 4, 6)}
            out["triplet_pulse"] = bool(ac[3] > 0.15 and ac[3] > ac[2] + 0.05 and ac[6] > ac[4])
    dt = predict_drop(F, prm)
    out["drop"] = dt
    # first sound of any part, in beats from the Drop: a song that opens with a pickup has it within the bar before
    firsts = [v.get(str(int(min(LEVELS, key=lambda l: abs(l - prm["start"].get(t, -40)))))) for t, v in (F.get("first") or {}).items()]
    firsts = [x for x in firsts if x is not None]
    fb = _beat_of(beats, dt, min(firsts)) if firsts and dt is not None else None
    out["first_beat"] = round(fb, 2) if fb is not None else None
    if out["drums_db"] < -22:
        out["opening"] = "nodrums"
    elif fb is not None and -4 < fb <= -0.5:
        out["opening"] = "pickup"
    elif dt is None or dt - beats[0] < _bar_s(beats) * 1.5:
        out["opening"] = "cold"
    else:
        it = predict_intro(F, prm, dt)
        P = np.array(F["drop"]["P"]); bars = np.array(F["drop"]["bars"])
        k = int(np.searchsorted(bars, dt))
        kick_before = float(np.median(P[1, :k])) if k > 0 else 0.0
        f0 = int(np.searchsorted(bars, beats[0] if fb is None else float(np.interp(fb, np.arange(len(beats)) - int(np.argmin(abs(beats - dt))), beats))))
        seg = P[:, f0:k] if k > f0 else P[:, :k]
        drums_only = seg.shape[1] > 0 and float(np.median(seg[1])) >= 0.3 and float(np.median(seg[2])) < 0.3 and float(np.median(seg[3])) < 0.3
        out["opening"] = "drums" if drums_only else "groove" if it is not None else "drums" if kick_before >= 0.3 else "quiet"
    out["swung"] = bool(out.get("swing", 0) >= 1.0 or out.get("triplet_pulse"))
    out["live"] = bool(out.get("drift_pct", 0) >= 5.0)
    out["unsure"] = bool(out.get("drift_pct", 0) > 20.0)  # Beat This lost the beat: always check by hand
    return out


def group_name(t) -> str:
    if t.get("unsure"):
        return "Beat not sure (check by hand)"
    g = OPENINGS[t["opening"]]
    if t["opening"] != "nodrums":
        g += " · swung" if t["swung"] else ""
        g += " · live tempo" if t["live"] else ""
    return g


def _vec(t):
    return np.array([t.get("drift_pct", 0) / 5, t.get("swing", 0.4) * 5, (t.get("drop") or 0) / 30, t.get("drums_db", 0) / 10, t.get("vox_db", 0) / 10])


def recommend(members: dict, n=5):
    """5 songs that cover the group: the most typical one first, then each next the most different from those picked."""
    rels = [r for r, t in members.items() if "error" not in t]
    if len(rels) <= n:
        return rels
    V = np.array([_vec(members[r]) for r in rels]); V = (V - V.mean(0)) / (V.std(0) + 1e-9)
    pick = [int(np.argmin(np.linalg.norm(V - np.median(V, 0), axis=1)))]
    while len(pick) < n:
        d = np.min([np.linalg.norm(V - V[i], axis=1) for i in pick], axis=0)
        pick.append(int(np.argmax(d)))
    return [rels[i] for i in pick]


def group_folder(folder_rel: str, in_batch: bool = False):
    """Background job: measure every song in the folder (stems needed) and sort them into groups."""
    songs = [s for s in E.songs_under(folder_rel)] if hasattr(E, "songs_under") else []
    rels = [x if isinstance(x, str) else x.get("rel") for x in songs]
    data = E._read(GROUPS, {})
    res = data.get(folder_rel, {"songs": {}})
    if not in_batch:  # inside a batch the batch owns the job line and its running flag
        E.JOB.update(running=True, log=[], step="Grouping", song="", done=0, total=len(rels), error=None, kind="group")
    n = 0
    try:
        for r in rels:
            song = E.rel_to_path(r)
            E.JOB.update(song=song.name)
            n += 1
            if in_batch:
                E.JOB.update(song=f"{n}/{len(rels)} {song.name}")
            if r in res["songs"] and "error" not in res["songs"][r]:
                E.JOB["done"] += 0 if in_batch else 1; continue
            try:
                if not E.stem_path(song, "drm"):
                    raise ValueError("no stems yet")
                t = traits(features(song))
                t["group"] = group_name(t)
            except Exception as e:  # noqa: BLE001
                t = {"error": str(e)[:100], "group": "Not measured"}
            res["songs"][r] = t
            E.JOB["done"] += 0 if in_batch else 1
            if n % 20 == 0:
                data[folder_rel] = res; E._write(GROUPS, data)
        groups = {}
        for r, t in res["songs"].items():
            groups.setdefault(t["group"], {})[r] = t
        res["groups"] = {g: {"count": len(m), "recommend": recommend(m) if g != "Not measured" else []} for g, m in groups.items()}
        res["at"] = time.time()
        data[folder_rel] = res; E._write(GROUPS, data)
        E._log(f"Grouped {len(rels)} songs into {len(groups)} groups")
    except Exception as e:  # noqa: BLE001
        if in_batch:
            E._log(f"grouping failed ({e}); the batch goes on with the current numbers")
        else:
            E.JOB["error"] = str(e)
    finally:
        if not in_batch:
            E.JOB["running"] = False


def start_grouping(folder_rel: str):
    import threading
    if E.JOB["running"]:
        raise RuntimeError("a run is already going: grouping starts when it ends")
    threading.Thread(target=group_folder, args=(folder_rel,), daemon=True).start()
    return {"ok": True}


def groups(folder_rel: str | None = None):
    data = E._read(GROUPS, {})
    if folder_rel is None:
        return {k: {"groups": v.get("groups", {}), "at": v.get("at")} for k, v in data.items()}
    return data.get(folder_rel, {})


def song_group(rel: str):
    for f, v in E._read(GROUPS, {}).items():
        t = v.get("songs", {}).get(rel)
        if t:
            return f, t.get("group")
    return None, None


def guesses(song: Path, n=3):
    """Andy 2026-12-11: three best guesses for a teaching song, so he picks one and adjusts it instead of placing
    every marker. The Drop candidates are the bars the Drop rule lands on across the whole range of its numbers,
    most often first; each comes with the Intro, clip Starts and Fill the rules give for that Drop."""
    F = features(song); prm = current(song)
    if "drop" not in F:
        raise ValueError("needs stems first")
    bars = np.array(F["drop"]["bars"]); P = np.array(F["drop"]["P"])
    votes = {}
    keys = list(RANGES["drop"])
    for vals in itertools.product(*(RANGES["drop"][k] for k in keys)):
        i, _ = E._pick_drop(bars, P, dict(zip(keys, vals)))
        votes[i] = votes.get(i, 0) + 1
    i_now, _ = E._pick_drop(bars, P, prm["drop"])
    order = sorted(votes, key=lambda i: (i != i_now, -votes[i]))[:n]
    total = sum(votes.values())
    out = []
    for i in order:
        dt = float(bars[i]); k = P[:, i]
        parts = [nm for nm, v in zip(("drums", "kick", "bass", "other", "vocals"), k) if v >= 0.3]
        g = {"drop": round(dt, 3), "why": ("current numbers · " if i == i_now else "") + f"{round(100 * votes[i] / total)}% of settings · in: {', '.join(parts) or 'little'}"}
        it = predict_intro(F, prm, dt)
        if it is not None:
            g["intro"] = round(it, 3)
        st = {t: predict_start(F, prm, t, dt) for t in ("drm", "ton", "vox")}
        g["starts"] = {t: v for t, v in st.items() if v is not None}
        fl = predict_fill(F, prm, dt)
        if fl:
            g["fill"] = fl
        out.append(g)
    return out


def holdout(rule: str | None = None, base=None, group=None):
    """Does the fit hold on songs it was not fitted on? Each teaching song in turn is left out, the numbers are
    fitted on the others, and the left-out song is scored. Right / of over all of them."""
    songs = teaching_songs(group)
    if len(songs) < 3:
        return None
    right = of = 0; per = []
    for i, s in enumerate(songs):
        rest = songs[:i] + songs[i + 1:]
        prm = fit(rule, base, songs=rest)
        r = score(prm, [s])["songs"][0].get("rules", {})
        rr = {k: v for k, v in r.items() if not rule or k.split("_")[0] == rule}
        right += sum(v["ok"] for v in rr.values()); of += len(rr)
        per.append({"song": s.name, "right": sum(v["ok"] for v in rr.values()), "of": len(rr)})
    return {"right": right, "of": of, "songs": per}


def spot_songs(group: str, n=10):
    """Up to n random finished songs of the group that Andy has neither taught nor confirmed, for a quick listen."""
    import random
    f, g = group.split("|", 1)
    taught = {E.path_to_rel(p) for p in teaching_songs()}
    done = {x["rel"] for x in E.tray() if x.get("st") == "done"}
    rels = []
    for r, t in (groups(f).get("songs") or {}).items():
        if t.get("group") != g or r in taught or (done and r not in done):
            continue
        song = E.rel_to_path(r)
        if E.load_marks(song.parent).get(song.stem, {}).get("confirmed"):
            continue
        rels.append(r)
    random.shuffle(rels)
    return rels[:n]


def spot_log(rel: str, ok: bool, group: str | None):
    data = E._read(E.STATE / "spot-checks.json", [])
    data.append({"rel": rel, "ok": bool(ok), "group": group, "at": time.time()})
    E._write(E.STATE / "spot-checks.json", data)
    if not ok:  # a wrong one becomes a teaching song
        set_teaching(E.rel_to_path(rel), True)
    return state()


# ---------- learning from review (Andy 2026-12-12, ADR 0071) ----------
DROP_FLAGS = ("no clear Drop", "Drop is a guess", "finders disagree on the Drop")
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


def _drop_flag(flags):
    return next((f for f in flags or [] if f in DROP_FLAGS), None)


PENDING = {}  # rel -> similar songs found when it was taught, waiting for Andy's Yes


def teach(song: Path) -> dict:
    """Andy taps Teach (2026-12-12): the song becomes a lesson and the folder's numbers are re-fitted to its lessons.
    Nothing else changes yet: the similar unconfirmed songs the new numbers would move are only counted, and are
    re-fixed when he answers Yes (refix_pending)."""
    if not E.stem_path(song, "drm"):
        return {"ok": False, "error": "This song has no drum stem yet, so there's nothing to learn from."}
    rel = E.path_to_rel(song)
    x = next((t for t in E.tray() if t["rel"] == rel), {})
    flags_before = x.get("fix_flags") or x.get("flags") or []
    if not (E.load_marks(song.parent).get(song.stem) or {}).get("confirmed"):
        E.save_mark(song, confirmed=True)  # tapping Teach on a suggested Drop says it's right
    set_teaching(song, True)
    frel = folder_of(song)
    name = start_from(frel, None)
    lessons = [p for p in teaching_songs() if p.parent == song.parent and truth(p).get("drop") is not None]
    old = current(song)
    new = fit("drop", old, songs=lessons)
    new = fit("fill", new, songs=lessons)  # Andy 2026-12-12: the Fill row (or no Fill) on a lesson tunes the fill finder too
    prm = presets()[name]; prm["drop"] = new["drop"]; prm["fill"] = new["fill"]
    save_preset(name, prm)
    E._log(f"Learned from {song.name} ({len(lessons)} lesson{'s' if len(lessons) != 1 else ''} in this folder)")
    picked = find_similar(song, flags_before)
    if picked:
        PENDING[rel] = picked
    else:
        PENDING.pop(rel, None)
    return {"ok": True, "lessons": len(lessons), "similar": len(picked), "busy": bool(E.JOB["running"])}


def find_similar(song: Path, flags_before, limit=25):
    """Unconfirmed done songs in the same folder with the same Drop problem (and group) whose Drop the folder's
    current numbers would move by a third of a bar or more, compared with what they were run with."""
    frel, rel = folder_of(song), E.path_to_rel(song)
    kind = _drop_flag(flags_before)
    _, grp = song_group(rel)
    new_prm = current(song)
    picked = []
    for x in E.tray():
        r = x["rel"]
        if r == rel or x.get("st") != "done" or x.get("reviewed") or not r.startswith(frel + "/") or "/" in r[len(frel) + 1:]:
            continue
        if kind and _drop_flag(x.get("flags")) != kind:
            continue
        if not kind and not _drop_flag(x.get("flags")):
            continue
        if grp and song_group(r)[1] not in (None, grp):
            continue
        c = E.rel_to_path(r)
        m = E.load_marks(c.parent).get(c.stem) or {}
        if m.get("confirmed") or m.get("locked") or m.get("drop") is None:
            continue
        try:
            F = features(c)
        except Exception:  # noqa: BLE001
            continue
        b = predict_drop(F, new_prm)
        if b is None or abs(b - float(m["drop"])) < 0.3 * _bar_s(np.array(F["beats"])):
            continue
        picked.append(r)
        if len(picked) >= limit:
            break
    return picked


def teachq(rel: str, on: bool) -> dict:
    """Teach tray (Andy 2026-12-12 04:14): a song whose Fill/tonA/tonB are set is sent to the tray; Learn all teaches from
    every song there at once."""
    if not any(x["rel"] == rel for x in E.tray()):
        raise ValueError("Run this song through the app first (it isn't in the list yet).")
    E.tray_update(rel, teachq=bool(on))
    return {"n": sum(1 for x in E.tray() if x.get("teachq"))}


def learn_all(rels=None) -> dict:
    """Teach from every song in the teach tray (or the given ones), one after another, so the last fit sees all of them.
    The similar songs the new numbers would move are pooled under the first song (Yes/No asked once)."""
    rels = rels or [x["rel"] for x in E.tray() if x.get("teachq")]
    done, errs, pool = [], [], []
    for r in rels:
        out = teach(E.rel_to_path(r))
        if out.get("ok"):
            done.append(r); pool += PENDING.pop(r, [])
            E.tray_update(r, teachq=False)
        else:
            errs.append(f"{r.rsplit('/', 1)[-1]}: {out.get('error')}")
    pool = [r for r in dict.fromkeys(pool) if r not in done]
    if done and pool:
        PENDING[done[0]] = pool
    return {"ok": bool(done), "taught": len(done), "errors": errs, "similar": len(pool), "rel": done[0] if done else None,
            "busy": bool(E.JOB["running"])}


def refix_pending(rel: str) -> dict:
    picked = PENDING.pop(rel, None)
    if not picked:
        return {"n": 0}
    if E.JOB["running"]:
        PENDING[rel] = picked
        return {"n": 0, "busy": True}
    refix_run(E.rel_to_path(rel), picked)
    return {"n": len(picked)}


def refix_run(song: Path, picked):
    import shutil
    entry = {"id": int(time.time() * 1000), "t": time.time(), "lesson": song.name, "songs": []}
    for r in picked:
        c = E.rel_to_path(r)
        asd = c.with_name(c.name + ".asd")
        bak = None
        if asd.exists():
            hist = E._aps().undo_dir(c.parent) / "asd-history"; hist.mkdir(exist_ok=True)
            bak = hist / f"{c.name}.{int(time.time())}.refix.asd"
            shutil.copy2(asd, bak)
            asd.unlink()
        m = E.load_marks(c.parent).get(c.stem) or {}
        x = next((t for t in E.tray() if t["rel"] == r), {})
        entry["songs"].append({"rel": r, "asd": str(bak) if bak else None, "flags": x.get("flags") or [],
                               "mark": {k: m.get(k) for k in ("drop", "drop_how", "intro", "intro_time", "intro_beat", "intro_how", "fill", "fill_how")}})
        E.save_mark(c, drop=None, intro=None, intro_time=None, intro_beat=None, **({"fill": None, "fill_checked": None} if m.get("fill_how") == "fill finder" else {}))
        E.tray_update(r, st="waiting", flags=[], reviewed=False, auto=song.name)
    log = E._read(REFIX_LOG, [])[-50:] + [entry]
    E._write(REFIX_LOG, log)
    E.JOB["refix"] = {"id": entry["id"], "n": len(picked), "lesson": song.name}
    E._log(f"Re-fixing {len(picked)} song{'s' if len(picked) != 1 else ''} like {song.name}")
    E.start_batch(E._read(E.STATE / "last-answers.json", {}), picked)


def refix_undo(rid: int):
    """Put the songs of one re-fix back as they were: old warp, marks and flags; their stems get the old copy."""
    import shutil
    log = E._read(REFIX_LOG, [])
    entry = next((e for e in log if e["id"] == rid), None)
    if not entry:
        raise ValueError("that re-fix is no longer in the log")
    if E.JOB["running"]:
        raise RuntimeError("wait for the run to finish")
    for s in entry["songs"]:
        c = E.rel_to_path(s["rel"])
        asd = c.with_name(c.name + ".asd")
        if s["asd"] and Path(s["asd"]).exists():
            shutil.copy2(s["asd"], asd)
        E.save_mark(c, **s["mark"])
        E.clips(c, E.folder_answers(c.parent))
        E.tray_update(s["rel"], st="done", flags=s["flags"], auto=None, reviewed=False)
    E._write(REFIX_LOG, [e for e in log if e["id"] != rid])
    if (E.JOB.get("refix") or {}).get("id") == rid:
        E.JOB["refix"] = None
    return {"undone": len(entry["songs"])}


# ---------- one settings panel (Andy 2026-12-12, ADR 0072) ----------
def default_preset() -> dict:
    """The untaught recipe: app-wide Beat finder numbers plus the app-wide Grid/Stems/Clips settings."""
    p = current()
    st = E.settings()
    p["settings"] = {k: st[k] for k in E.PRESET_KEYS if k in st}
    return p


def preset_folders(name: str | None) -> list:
    ft = E.settings().get("folder_tuning") or {}
    return [f for f, n in ft.items() if n == name]


def preset_lessons(name: str | None) -> list:
    """Songs Andy saved or confirmed in the folders that use this preset."""
    folders = set(preset_folders(name)) if name else None
    out = []
    for p in teaching_songs():
        f = folder_of(p)
        if (folders is None and f not in (E.settings().get("folder_tuning") or {})) or (folders is not None and f in folders):
            if truth(p):
                out.append(p)
    return out


def preset_get(folder_rel: str | None = None, name: str | None = None) -> dict:
    """What the panel shows: the open folder's preset (or the one picked), its lessons and how many it gets right."""
    if name is None and folder_rel is not None:
        name = (E.settings().get("folder_tuning") or {}).get(folder_rel)
    name = name if name in presets() else None
    params = json.loads(json.dumps(presets()[name])) if name else default_preset()
    params.setdefault("settings", {})
    for k in E.PRESET_KEYS:  # a preset made before ADR 0072 gets the app-wide values for what it doesn't hold
        params["settings"].setdefault(k, E.settings().get(k))
    lessons = preset_lessons(name)
    sc = score(params, lessons) if lessons else {"right": 0, "of": 0, "songs": []}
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


def preset_refit(name: str, folder_rel: str | None = None) -> dict:
    """Fit the Beat finder numbers to every lesson of this preset."""
    cur = preset_get(folder_rel, name=name or "")
    lessons = preset_lessons(name or None)
    if not lessons:
        raise ValueError("no lessons yet: save or confirm a few songs in review first")
    new = fit(None, cur["params"], songs=lessons)
    new["settings"] = cur["params"]["settings"]
    return preset_save(name, new, folder_rel)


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
            if not (E.load_marks(c.parent).get(c.stem) or {}).get("confirmed"):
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
        m = E.load_marks(c.parent).get(c.stem) or {}
        E.save_mark(c, drop=None, intro=None, intro_time=None, intro_beat=None, **({"fill": None, "fill_checked": None} if m.get("fill_how") == "fill finder" else {}))
        E.tray_update(r, st="waiting", flags=[], reviewed=False, auto=None)
    if rels:
        E.start_batch(E._read(E.STATE / "last-answers.json", {}), rels)
    return {"rerun": len(rels)}
