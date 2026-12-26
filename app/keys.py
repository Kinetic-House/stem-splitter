"""Key check: Keysh is the ONLY key finder (Andy 2026-12-23 20:28 UTC, "ok lets just use Keysh").

- The key is the one that covers MOST of the song: Keysh's network runs on 30 s windows across the whole song and
  the key with the most windows wins, so a key change or a bridge doesn't decide it.
- Keysh's key is used for names, tags, racks and export. Mixed In Key's key (old names, the FLAC's INITIALKEY) no
  longer wins and no longer raises a flag; it only stands in until Keysh has read a song.
- ⚑ Unsure only when Keysh itself is shaky (confidence under 0.5, the Dec 11 test's line): Andy picks from
  multiple-choice options in the song view. His pick always wins and Scan never changes it.
- Was (2026-12-11 to 12-23): Mixed In Key first, Keysh a second opinion that flagged real clashes.
- Chord vote (Andy 2026-12-16): only a hint in the key check ("chords say X"); it never changes the key.
- CHORD-FIT SWITCH (Andy 23:23 UTC Dec 23, pipeline grill): when Keysh is unsure (under 0.5) AND the song's chords
  (one per bar, from the Tonal stem) don't fit Keysh's key, the key becomes the one they fit (chord_fit), and the
  song is no longer ⚑ Unsure. Keysh's other picks (runner-up, relative) win a tie. Andy's pick never changes.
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


def sharp(k: str) -> str:
    """'Bb' -> 'A#', 'Ebm' -> 'D#m': the app's sharp spelling (file names, tags). Keysh spells some keys with flats."""
    from chords import key_name
    p = parse(k or "")
    return key_name(*p) if p else (k or "")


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
    out = {"key": keysh.SHORT[top], "share": round(share, 2), "windows": len(P),
           "conf": round(float(whole.confidence), 3), "whole": whole.short,
           "runner_up": keysh.SHORT[order[0]], "major_p": round(major_p, 3)}
    import keysh_addon
    ad = keysh_addon.of_result(whole)  # Andy 2026-12-26 "add-on + top 2": a small layer on Keysh's own scores
    if ad:
        out["addon"] = ad
    return out


LOW_CONF = 0.5  # Keysh under this is shaky: Andy picks (Dec 11 test: it marked Golden Lady, Respect, ...)
ADDON_SURE = 0.9  # the add-on this sure takes a shaky song off the Unsure list (89% agreement on held-out artists, Dec 26)


def _conf(ks: dict) -> float:
    c = ks.get("conf", ks.get("confidence"))
    return 1.0 if c is None else float(c)


def decide(mik: str, ks: dict) -> dict:
    """The key to use and whether Andy should pick. Keysh's key always (Andy Dec 23); mik (the old Mixed In Key key
    from the name or file info) is only noted and offered. Returns dict(key, unsure, why, relation, options)."""
    key = sharp(ks["key"])
    ad = ks.get("addon") or {}
    a_key, a_p = sharp(ad.get("key") or ""), float(ad.get("p") or 0)
    fixed = bool(a_key) and relation(key, a_key) in ("relative", "parallel")  # the add-on fixes major vs minor only
    keysh_key = key
    if fixed:
        key = a_key
    rel = relation(mik, key)
    opts = []
    # top 2 first (Andy Dec 26): the add-on's two best, then Keysh's own picks, the relative and the old Mixed In Key key
    firsts = ((a_key, "Scan's pick"), (sharp(ad.get("runner_up") or ""), "Scan's 2nd pick")) if a_key else ()
    for k, label in (*firsts, (keysh_key, "Keysh"), (sharp(ks.get("runner_up")), "Keysh runner-up"),
                     (relative_of(key), "relative"), (mik, "old Mixed In Key")):
        if k and parse(k) and all(parse(k) != parse(o["key"]) for o in opts):
            opts.append({"key": k, "label": label})
    c = _conf(ks)
    if opts and opts[0]["key"] != key:  # the key in use always leads
        opts.sort(key=lambda o: parse(o["key"]) != parse(key))
    why = f"Keysh {keysh_key}" + (f", add-on {key} ({a_p:.2f})" if fixed else "")
    out = {"key": key, "unsure": False, "why": why, "relation": rel, "options": opts}
    sure = bool(a_key) and parse(a_key) == parse(key) and a_p >= ADDON_SURE
    if c < LOW_CONF and not sure:
        two = [o["key"] for o in opts[:2]]
        out.update(unsure=True, why=f"Keysh unsure ({c:.2f}): {two[0]} or {two[1] if len(two) > 1 else relative_of(key)}?")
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
        from warpmap import WarpMap
        wm = WarpMap.of(song) if ps else None
        if wm:
            starts = [wm.time(float(p["b"])) for p in ps]  # an Intro before the first marker carries on at its tempo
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


FIT_LOW = 0.7    # Keysh's key fits the chords worse than this: they don't fit
FIT_GOOD = 0.85  # the chords' own key must fit at least this well ...
FIT_GAIN = 0.15  # ... and this much better than Keysh's


def bar_chords(song: Path) -> list:
    """The chord of each bar of the song (most heard, from the Tonal stem), 'N' where nothing plays."""
    import chords as CH
    ton = E.stem_path(song, "ton")
    if not ton or "Silent stems" in str(ton.parent):
        return []
    ch, t = E._chord_frames(ton)
    _, d, _ = E.beats_for(song)
    d = [float(x) for x in d]
    return CH.bar_chords(ch, t, d) if len(d) > 4 else []


def chord_fit(d: dict, bars: list) -> dict:
    """decide()'s answer switched to the key the chords fit, when Keysh is unsure and its key doesn't fit them
    (Andy 23:23 Dec 23). Returns a new dict; unchanged when the rule doesn't apply."""
    import chords as CH
    if not d.get("unsure") or len([c for c in bars if c and c != "N"]) < 8:
        return d
    here = CH.fit(bars, d["key"])
    if here >= FIT_LOW:
        return d
    pref = [o["key"] for o in d.get("options") or []]
    keys = pref + [CH.key_name(pc, md) for pc in range(12) for md in ("maj", "min")]
    best = max(keys, key=lambda k: (CH.fit(bars, k), k in pref))  # max keeps the first of equals: Keysh's picks first
    got = CH.fit(bars, best)
    if got < FIT_GOOD or got - here < FIT_GAIN:
        return d
    best = sharp(best)
    out = dict(d, key=best, unsure=False, keysh_key=d["key"], fit={"keysh": here, "chords": got},
               why=d["why"].split(":")[0] + f": the chords fit {best} ({got:.2f}) better than {d['key']} ({here:.2f})")
    if all(parse(o["key"]) != parse(best) for o in out.get("options") or []):
        out["options"] = [{"key": best, "label": "fits the chords"}] + list(out.get("options") or [])
    return out


def check(song: Path, ks: dict | None = None) -> dict | None:
    """Run the key check for one song, store it in its mark, and return the result (None if Keysh isn't there).
    ks: Keysh's answer already worked out in a worker process."""
    if ks is None:
        try:
            ks = analyze(song)
        except ImportError:
            return None
    mik = E.song_key(song)
    d = decide(mik, ks)
    m = E.mark_of(song)
    try:
        d = with_chords(d, chord_vote(song))
    except Exception:  # noqa: BLE001  the vote is a helper: without it the old rules stand
        pass
    try:
        import stepset
        if stepset.on("keyChordFit"):  # Settings › Key › "Unsure: key the chords fit"
            d = chord_fit(d, bar_chords(song))
    except Exception as e:  # noqa: BLE001
        E._log(f"{song.name}: chord fit skipped ({e})")
    kw = {"key_check": {**ks, "mik": mik, **{k: d[k] for k in ("why", "relation", "options", "unsure")},
                        "chords": d.get("chords"), **({"fit": d["fit"], "keysh_key": d["keysh_key"]} if d.get("fit") else {})}}
    if not m.get("key_by_andy"):  # Andy's pick never changes
        kw["key"] = d["key"]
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
                x = E.tray_row(r)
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
    rels = rels or [x["rel"] for x in E.tray() if x["st"] == "done"]
    E.claim_job("keys", len(rels), step="Key check")  # claimed before the thread starts: two presses can't start two
    threading.Thread(target=run_folder, args=(rels,), daemon=True).start()
    return {"songs": len(rels)}
