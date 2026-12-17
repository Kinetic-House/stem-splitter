"""Key check (Andy 2026-12-11): Keysh is a second opinion to Mixed In Key's key in the name.

- The key is the one that covers MOST of the song: Keysh's network runs on 30 s windows across the whole song and
  the key with the most windows wins, so a key change or a bridge doesn't decide it.
- Mixed In Key is the PRIORITY (Andy 2026-12-12 04:42): its key is always used unless Andy picks another. Keysh only
  raises a ⚑ for him to check, and only for a real clash (Andy 2026-12-12 05:32): relative keys (Dm vs F) and fifths
  (Am vs Em) mix fine, so MIK's key is kept with no flag. Unrelated keys (Am vs F#m) and same-root major/minor
  (A vs Am) are flagged ⚑ and Andy picks from multiple-choice options in the song view. His pick is the key used for
  names and tags; MIK's name key stays otherwise.
- Chord vote (Andy 2026-12-16 19:14-19:28 UTC): the first-1 chord of every part (his parts, else the app's guess) plus
  the last chord vote for the home chord (chords.vote). It is only a hint in the key check ("chords say X"): scored
  2026-12-16 it lost to today's rules, so the switch that changed keys by it was removed (Andy 2026-12-17).
"""
from __future__ import annotations

import threading
from pathlib import Path

import numpy as np

import engine as E

_K = {"k": None}
_KL = threading.Lock()
WIN_S = 30
PC = {"C": 0, "B#": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "Fb": 4, "F": 5, "E#": 5, "F#": 6, "Gb": 6,
      "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11, "Cb": 11}


def parse(k: str):
    """'Ebm' -> (3, 'min'), 'F#' -> (6, 'maj'), '' -> None."""
    if not k:
        return None
    minor = k.endswith("m")
    t = k[:-1] if minor else k
    return (PC[t], "min" if minor else "maj") if t in PC else None


def relation(a: str, b: str) -> str:
    pa, pb = parse(a), parse(b)
    if not pa or not pb:
        return "unknown"
    if pa == pb:
        return "same"
    (x, mx), (y, my) = pa, pb
    if mx != my:
        maj, mn = (x, y) if mx == "maj" else (y, x)
        if (maj - 3) % 12 == mn:
            return "relative"
        if maj == mn:
            return "parallel"
    if mx == my and (x - y) % 12 in (5, 7):
        return "fifth"
    return "other"


def relative_of(k: str) -> str:
    """'C' -> 'Am', 'Am' -> 'C' (sharp spelling, like Keysh's and the file names)."""
    from chords import key_name
    p = parse(k)
    if not p:
        return ""
    x, m = p
    return key_name((x - 3) % 12, "min") if m == "maj" else key_name((x + 3) % 12, "maj")


def _model():
    with _KL:
        if _K["k"] is None:
            import keysh
            _K["k"] = keysh.Keysh()
        return _K["k"]


def analyze(song: Path) -> dict:
    """Keysh over the whole song in 30 s windows. Returns the majority key and the evidence."""
    import keysh
    from keysh import model as km
    k = _model()
    whole = k.analyze(str(song), tuning=False)
    y, sr = E.read_audio(song)  # the same decode the worker's other checks use
    mono = y[:, :2].mean(1)
    loud = np.flatnonzero(np.abs(mono) > 10 ** (-60 / 20))
    if len(loud):
        mono = mono[loud[0]:loud[-1] + 1]
    import soxr
    m = soxr.resample(mono, sr, km.SR).astype(np.float32) if sr != km.SR else mono
    n = WIN_S * km.SR
    probs = []
    for a in range(0, max(1, len(m) - km.SR), n):
        seg = m[a:a + n]
        if len(seg) < 10 * km.SR and probs:
            break
        p, _ = k.net.outputs(km.frames(seg))
        probs.append(np.asarray(p, float))
    P = np.vstack(probs)
    votes = np.bincount(P.argmax(1), minlength=24)
    top = int(votes.argmax())
    share = float(votes[top] / len(P))
    major_p = float(P[:, :12].sum(1).mean())
    mean = P.mean(0)
    order = [int(i) for i in np.argsort(-mean) if int(i) != top]
    return {"key": keysh.SHORT[top], "share": round(share, 2), "windows": len(P),
            "conf": round(float(whole.confidence), 3), "whole": whole.short,
            "runner_up": keysh.SHORT[order[0]], "major_p": round(major_p, 3)}


def decide(mik: str, ks: dict) -> dict:
    """The key to use and whether Andy should pick. Returns dict(key, unsure, why, options)."""
    rel = relation(mik, ks["key"])
    opts = []
    for k, label in ((mik, "Mixed In Key"), (ks["key"], "Keysh"), (ks["runner_up"], "Keysh runner-up"),
                     (relative_of(mik), "relative of MIK's"), (relative_of(ks["key"]), "relative of Keysh's")):
        if k and all(parse(k) != parse(o["key"]) for o in opts):
            opts.append({"key": k, "label": label})
    out = {"key": mik, "unsure": False, "why": "", "relation": rel, "options": opts}
    if rel == "same":
        out["why"] = "MIK and Keysh agree"
    elif not mik:  # no key in the name: Keysh's is the only one, and Andy checks it
        out.update(key=ks["key"], unsure=True, why=f"no Mixed In Key key; Keysh says {ks['key']}")
    elif rel in ("relative", "fifth"):  # Andy 2026-12-12 05:32: relative keys and fifths mix fine: MIK kept, no flag
        out["why"] = f"{rel} keys (Keysh {ks['key']}); MIK's {mik} kept"
    else:  # only real clashes (unrelated keys, major vs minor on the same root) need Andy's ear
        out.update(unsure=True, why=f"MIK {mik} vs Keysh {ks['key']} ({rel}); MIK's kept until you pick")
    return out


def _part_starts(song: Path) -> tuple[list, float]:
    """Seconds where each part starts (his parts, else the app's guess), and one bar's length in seconds. Without
    parts, every 8th bar from the Groove stands in for a part start."""
    m = E.mark_of(song)
    starts = []
    try:
        ps = m.get("parts")
        if ps is None and m.get("drop") is not None and E.has_warp(song):
            ps = E.song_parts(E.path_to_rel(song)).get("parts")
        g = E.read_asd(song) or {}
        mk = g.get("markers") or []
        if ps and len(mk) >= 2:
            mb, ms = np.array([x[0] for x in mk], float), np.array([x[1] for x in mk], float)
            starts = [float(np.interp(float(p["b"]), mb, ms)) for p in ps]
    except Exception:  # noqa: BLE001
        starts = []
    bar_s = 2.0
    try:
        b, d, _ = E.beats_for(song)
        d = np.asarray(d, float)
        if len(d) > 2:
            bar_s = float(np.median(np.diff(d)))
            if not starts:
                g0 = float(m["drop"]) if m.get("drop") is not None else float(d[0])
                i0 = int(np.argmin(abs(d - g0)))
                starts = [float(x) for x in d[i0::8]]
    except Exception:  # noqa: BLE001
        pass
    return starts, bar_s


def chord_vote(song: Path) -> dict | None:
    """The chords' vote for the home key of one song (chords.vote), or None without a tonal stem or Essentia."""
    import chords as CH
    ton = E.stem_path(song, "ton")
    if not ton:
        return None
    try:
        ch, t = E._chord_frames(ton)
    except Exception:  # noqa: BLE001
        return None
    starts, bar_s = _part_starts(song)
    v = CH.vote(ch, t, starts, bar_s)
    info = E.CHART_INFO.get(str(ton)) or {}
    chart_key = info.get("key") if info.get("used") else None
    if v["home"] is None:
        return {"key": None, "chart": chart_key, "votes": {}, "n": 0} if chart_key else None
    v["chart"] = chart_key
    v["key"] = CH.key_name(*v["home"])
    v.pop("home")
    return v


def with_chords(d: dict, v: dict | None) -> dict:
    """Note the chord vote (and a same-recording chart's key) in decide()'s answer. Returns a new dict; the key itself
    never changes."""
    out = dict(d)
    if not v:
        return out
    out["chords"] = v
    if v.get("chart"):  # Chordonomicon chart (same recording): a note only, like the chord vote (Andy 00:13 Dec 17)
        out["why"] += f"; chart says {v['chart']}" if out["why"] else f"chart says {v['chart']}"
    if v.get("key"):
        out["why"] += f"; chords say {v['key']}" if out["why"] else f"chords say {v['key']}"
    return out


def check(song: Path, ks: dict | None = None) -> dict | None:
    """Run the key check for one song, store it in its mark, and return the result (None if Keysh isn't there).
    ks: Keysh's answer already worked out in a worker process."""
    if ks is None:
        try:
            ks = analyze(song)
        except ImportError:
            return None
    mik = E.key_of(E.base_name(song))
    d = decide(mik, ks)
    m = E.mark_of(song)
    try:
        d = with_chords(d, chord_vote(song))
    except Exception:  # noqa: BLE001  the vote is a helper: without it the old rules stand
        pass
    kw = {"key_check": {**ks, "mik": mik, **{k: d[k] for k in ("why", "relation", "options", "unsure")},
                        "chords": d.get("chords")}}
    if not m.get("key_by_andy"):
        kw["key"] = d["key"] if d["key"] != mik else None
    E.save_mark(song, **kw)
    return d


def flag(d: dict | None) -> list:
    return [f"key: {d['why']}"] if d and d["unsure"] else []


def pick(rel: str, key: str):
    """Andy's choice from the options: used for names and tags from now on; clears the key flag."""
    song = E.rel_to_path(rel)
    if not parse(key):
        raise ValueError(f"not a key: {key}")
    E.save_mark(song, key=key, key_by_andy=True)
    for x in E.tray():
        if x["rel"] == rel:
            E.tray_update(rel, flags=[f for f in x.get("flags", []) if not f.startswith("key:")])
    return E.mark_of(song)


def run_folder(rels):
    """Background job: key-check songs already done (e.g. the Motown run)."""
    E.JOB.update(running=True, log=[], step="Key check", song="", done=0, total=len(rels), error=None, kind="keys", stop=False)
    n_flag = 0
    try:
        for r in rels:
            if E.JOB.get("stop"):
                E._log("Key check stopped by you")
                break
            s = E.rel_to_path(r)
            E.JOB.update(song=s.name)
            try:
                d = check(s)
                if d is None:
                    E._log("Key check: Keysh isn't installed (pip install keysh in the app's Python)")
                    break
                x = next((t for t in E.tray() if t["rel"] == r), None)
                if x is not None:
                    fl = [f for f in x.get("flags", []) if not f.startswith("key:")] + flag(d)
                    E.tray_update(r, flags=fl, **({"reviewed": False} if d["unsure"] else {}))
                n_flag += bool(d["unsure"])
            except Exception as e:  # noqa: BLE001
                E._log(f"Key check skipped {s.name}: {e}")
            E.JOB["done"] += 1
        E._log(f"Key check: {E.JOB['done']} songs, {n_flag} flagged ⚑ for you to pick")
    finally:
        E.JOB.update(running=False, stop=False)


def start(rels=None):
    if E.JOB["running"]:
        raise RuntimeError("a run is already going")
    rels = rels or [x["rel"] for x in E.tray() if x["st"] == "done"]
    threading.Thread(target=run_folder, args=(rels,), daemon=True).start()
    return {"songs": len(rels)}
