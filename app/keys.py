"""Key check (Andy 2026-12-11): Keysh is a second opinion to Mixed In Key's key in the name.

- The key is the one that covers MOST of the song: Keysh's network runs on 30 s windows across the whole song and
  the key with the most windows wins, so a key change or a bridge doesn't decide it.
- Mixed In Key is the PRIORITY (Andy 2026-12-12 04:42): its key is always used unless Andy picks another. Keysh only
  raises a ⚑ for him to check. Relative keys (Dm vs F): flagged only when the feel clearly says the other one
  (happy/uplifting = major, moody/sad = minor). Feel here = how much of the song Keysh hears as major (its major probability, averaged over the
  windows); 0.35-0.65 is too close to call and gets flagged.
- Any other disagreement, or Keysh below 0.5 sure, is flagged ⚑ and Andy picks from multiple-choice options in the
  song view. His pick is the key used for names and tags; MIK's name key stays otherwise.
"""
from __future__ import annotations

import threading
from pathlib import Path

import numpy as np

import engine as E

_K = {"k": None}
_KL = threading.Lock()
WIN_S = 30
CONF_MIN = 0.5
FEEL_MAJ, FEEL_MIN = 0.65, 0.35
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
    import keysh
    p = parse(k)
    if not p:
        return ""
    x, m = p
    return keysh.SHORT[12 + (x - 3) % 12] if m == "maj" else keysh.SHORT[(x + 3) % 12]


def _model():
    with _KL:
        if _K["k"] is None:
            import keysh
            _K["k"] = keysh.Keysh()
        return _K["k"]


def analyze(song: Path) -> dict:
    """Keysh over the whole song in 30 s windows. Returns the majority key and the evidence."""
    import keysh
    import soundfile as sf
    from keysh import model as km
    k = _model()
    whole = k.analyze(str(song), tuning=False)
    y, sr = sf.read(str(song), dtype="float32", always_2d=True)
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
    elif rel == "relative":  # Andy 2026-12-12 04:42: MIK is the priority; feel only flags a clear contradiction
        feel = ks["major_p"]
        mik_major = parse(mik)[1] == "maj"
        if (mik_major and feel <= FEEL_MIN) or (not mik_major and feel >= FEEL_MAJ):
            out.update(unsure=True, why=f"MIK {mik}, but it feels {'minor/moody' if mik_major else 'major/uplifting'} ({feel:.2f}); {ks['key']}?")
        else:
            out["why"] = f"relative keys; MIK's {mik} kept"
    else:
        out.update(unsure=True, why=f"MIK {mik} vs Keysh {ks['key']} ({rel}); MIK's kept until you pick")
    if ks["conf"] < CONF_MIN and not out["unsure"]:
        out.update(unsure=True, why=out["why"] + f"; Keysh only {ks['conf']:.2f} sure")
    return out


def check(song: Path) -> dict | None:
    """Run the key check for one song, store it in its mark, and return the result (None if Keysh isn't there)."""
    try:
        ks = analyze(song)
    except ImportError:
        return None
    mik = E.key_of(E.base_name(song))
    d = decide(mik, ks)
    m = E.load_marks(song.parent).get(song.stem, {})
    kw = {"key_check": {**ks, "mik": mik, **{k: d[k] for k in ("why", "relation", "options", "unsure")}}}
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
    return E.load_marks(song.parent).get(song.stem, {})


def key_for(song: Path) -> str:
    """The key for names and tags: Andy's pick, else Mixed In Key's (the priority, Andy 2026-12-12), else Keysh's."""
    m = E.load_marks(song.parent).get(song.stem, {})
    mik = E.key_of(E.base_name(song))
    if m.get("key_by_andy") and m.get("key"):
        return m["key"]
    return mik or m.get("key") or mik


def run_folder(rels):
    """Background job: key-check songs already done (e.g. the Motown run)."""
    E.JOB.update(running=True, log=[], step="Key check", song="", done=0, total=len(rels), error=None, kind="keys")
    n_flag = 0
    try:
        for r in rels:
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
        E.JOB["running"] = False


def start(rels=None):
    if E.JOB["running"]:
        raise RuntimeError("a run is already going")
    rels = rels or [x["rel"] for x in E.tray() if x["st"] == "done"]
    threading.Thread(target=run_folder, args=(rels,), daemon=True).start()
    return {"songs": len(rels)}
