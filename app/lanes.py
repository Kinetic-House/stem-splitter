"""The Lane for the drum and vocal stems (Andy 21:04-21:20 UTC Dec 16): one block per song part.

Drums: a groove name from the library's list plus a letter, so the same beat coming back shows the same letter
("Backbeat A", "Backbeat B"). Vocals: Male / Female / Group. A part where the stem is silent gets no block. Both are
guesses (shown faint) until Andy fixes them: drums by picking a name, vocals by right-click cycling. His picks are
kept in the song's marks ("drum_fix", "vocal_fix", by the part's beat) and win from then on.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

import engine as E

GROOVES = ["Backbeat", "Funk", "Disco", "Four on the floor", "Half-time", "Shuffle", "Motown", "Boom bap",
           "Breakbeat", "One drop", "Bossa", "Afrobeat", "Two-step"]  # the library list's names (Andy 20:34)
VOCALS = ["Male", "Female", "Group"]
VERSION = 1
_CACHE: dict = {}


# ---------- parts in seconds ----------
def _parts(rel: str):
    """[(b0, b1, s0, s1, name)] for the song's parts (his, else the app's), or []."""
    s = E.rel_to_path(rel)
    ps = (E.song_parts(rel) or {}).get("parts") or []
    bm = E._beat_map(s)
    if not ps or not bm:
        return []
    _, to_s = bm
    try:
        import soundfile as sf
        end_s = sf.info(str(s)).duration
    except Exception:  # noqa: BLE001
        end_s = float(to_s(ps[-1]["b"] + 64))
    out = []
    for i, p in enumerate(ps):
        b0 = float(p["b"])
        s0 = float(to_s(b0))
        if i + 1 < len(ps):
            b1 = float(ps[i + 1]["b"])
            s1 = float(to_s(b1))
        else:
            s1 = end_s
            b1 = float(E._beat_map(s)[0](s1))
        if s1 - s0 > 0.5:
            out.append((b0, b1, s0, s1, p.get("name")))
    return out


def _cached(rel: str, kind: str, fn):
    s = E.rel_to_path(rel)
    st = E.stem_path(s, "drm" if kind == "drums" else "vox")
    if not st:
        return []
    parts = _parts(rel)
    key = (kind, str(st), st.stat().st_mtime, tuple((round(a, 2), round(b, 2)) for a, b, *_ in parts), VERSION)
    if _CACHE.get(kind + rel, {}).get("k") == key:
        return _CACHE[kind + rel]["v"]
    v = fn(s, st, parts)
    _CACHE[kind + rel] = {"k": key, "v": v}
    return v


# ---------- drums ----------
def _grid16(hits, s0, s1, bar_s, start):
    """Share of bars with a hit on each 16th step (16 steps), counted from `start` on bars of bar_s seconds."""
    nb = max(1, int(round((s1 - s0) / bar_s)))
    G = np.zeros(16)
    for t in hits:
        if s0 - 0.03 <= t < s1:
            ph = ((t - start) / bar_s) % 1.0
            G[int(round(ph * 16)) % 16] += 1
    return np.clip(G / nb, 0, 1)


def groove_name(K, S, H, bpm: float, swung: bool) -> str:
    """A name from the library list for one part's 16-step kick / snare / hat pattern (rules; Andy fixes misses)."""
    q, eighths_off = [0, 4, 8, 12], [2, 6, 10, 14]
    four = min(K[q]) >= 0.6
    back = (S[4] + S[12]) / 2 >= 0.5
    half = S[8] >= 0.5 and (S[4] + S[12]) / 2 < 0.35
    all4 = min(S[q]) >= 0.5
    sync_k = sum(K[i] >= 0.4 for i in range(16) if i not in q)
    ghost = sum(S[i] >= 0.3 for i in range(16) if i not in (4, 12))
    off_hat = np.mean(H[eighths_off]) >= 0.5 and np.mean(H[q]) < 0.4
    if half:
        return "One drop" if K[8] >= 0.5 and K[0] < 0.3 else "Half-time"
    if four and off_hat:
        return "Disco"
    if four:
        return "Four on the floor"
    if all4:
        return "Motown"
    if swung and back:
        return "Shuffle"
    if back and (sync_k >= 3 or ghost >= 3):
        if bpm and bpm < 100:
            return "Boom bap" if ghost < 3 else "Funk"
        return "Funk" if ghost >= 3 else "Breakbeat"
    if back:
        return "Backbeat"
    if sync_k >= 3 and S[4] + S[12] < 0.5:
        return "Afrobeat" if bpm and bpm >= 100 else "Bossa"
    return "Backbeat" if S.sum() >= 1 else "Two-step"


def _drums(s: Path, drm: Path, parts):
    import drums as DR
    m = E.mark_of(s)
    try:
        b = np.asarray(E.beats_for(s)[0], float)
        bar_s = 4 * float(np.median(np.diff(b)))
    except Exception:  # noqa: BLE001
        return []
    start = float(m.get("drop") or b[0])
    bpm = 60.0 / (bar_s / 4)
    swung = (m.get("feel") in ("swung", "shuffle", "slow128"))
    out = []
    for b0, b1, s0, s1, name in parts:
        try:
            h = DR._sorter(s, drm, s0, s1)
        except Exception:  # noqa: BLE001
            h = None
        bars = max(1.0, (s1 - s0) / bar_s)
        if not h or (len(h["kick"]) + len(h["snare"])) / bars < 1.5:
            continue  # no drums here: no block
        K, S_, H = (_grid16(h[k], s0, s1, bar_s, start) for k in ("kick", "snare", "hat"))
        out.append({"b0": b0, "b1": b1, "name": groove_name(K, S_, H, bpm, swung), "vec": np.r_[K, S_, H]})
    return out


def _letters(blocks, key="name"):
    """Same groove name + a similar pattern = same letter (A, B, ...), in order of first use."""
    seen: dict = {}
    for x in blocks:
        grp = seen.setdefault(x[key], [])
        v = x.get("vec")
        hit = None
        for j, u in enumerate(grp):
            if v is None or u is None or float(np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-9)) >= 0.85:
                hit = j
                break
        if hit is None:
            grp.append(v)
            hit = len(grp) - 1
        x["letter"] = "ABCDEFGH"[min(hit, 7)]


def drum_lane(rel: str) -> dict:
    s = E.rel_to_path(rel)
    raw = _cached(rel, "drums", _drums)
    fix = E.mark_of(s).get("drum_fix") or {}
    out = []
    for x in raw:
        y = dict(x)
        mine = fix.get(f"{x['b0']:g}")
        y["by"] = "andy" if mine else "app"
        if mine:
            y["name"] = mine
        out.append(y)
    _letters(out)
    for y in out:
        y["label"] = f"{y['name']} {y['letter']}"
        y.pop("vec", None)
    return {"blocks": out, "names": GROOVES}


def set_drum(rel: str, b0: float, name: str | None) -> dict:
    s = E.rel_to_path(rel)
    if name and name not in GROOVES:
        raise ValueError(f"unknown groove: {name}")
    cur = dict(E.mark_of(s).get("drum_fix") or {})
    k = f"{float(b0):g}"
    if name:
        cur[k] = name
    else:
        cur.pop(k, None)
    E.save_mark(s, drum_fix=cur or None)
    return drum_lane(rel)


# ---------- vocals ----------
def voice_kind(f0: np.ndarray, poly: float) -> str:
    """Male / Female / Group from a part's sung pitches (Hz, voiced frames) and how often 2+ notes sound at once."""
    if poly >= 0.45:
        return "Group"
    return "Female" if float(np.median(f0)) >= 255 else "Male"


def _vocals(s: Path, vox: Path, parts):
    import essentia.standard as es
    sr = 22050
    y = es.MonoLoader(filename=str(vox), sampleRate=sr)()
    fr, hop = 2048, 512
    w, sp = es.Windowing(type="hann"), es.Spectrum()
    yin = es.PitchYinFFT(frameSize=fr, sampleRate=sr, minFrequency=70, maxFrequency=1100)
    pk = es.SpectralPeaks(minFrequency=80, maxFrequency=2000, maxPeaks=30, orderBy="magnitude", sampleRate=sr)
    hp = es.HPCP(size=12, sampleRate=sr, minFrequency=80, maxFrequency=2000)
    rms = es.RMS()
    T, F, C, P, L = [], [], [], [], []
    for i, f in enumerate(es.FrameGenerator(y, frameSize=fr, hopSize=hop, startFromZero=True)):
        spec = sp(w(f))
        p, c = yin(spec)
        fq, mg = pk(spec)
        h = hp(fq, mg) if len(fq) else np.zeros(12)
        T.append(i * hop / sr)
        F.append(p)
        C.append(c)
        P.append(int(np.sum(h >= 0.6 * (h.max() + 1e-9))) if h.max() > 0 else 0)
        L.append(rms(f))
    T, F, C, P, L = map(np.asarray, (T, F, C, P, L))
    db = 20 * np.log10(L + 1e-9)
    ref = np.percentile(db, 95)
    out = []
    for b0, b1, s0, s1, name in parts:
        sel = (T >= s0) & (T < s1)
        on = sel & (db >= ref - 25)
        if on.sum() < 0.15 * max(1, sel.sum()) or on.sum() < 20:
            continue  # nobody sings here: no block
        vo = on & (C >= 0.8) & (F > 70)
        if vo.sum() < 10:
            continue
        poly = float(np.mean(P[on] >= 2))
        out.append({"b0": b0, "b1": b1, "label": voice_kind(F[vo], poly)})
    return out


def vocal_lane(rel: str) -> dict:
    s = E.rel_to_path(rel)
    try:
        raw = _cached(rel, "vocals", _vocals)
    except Exception as e:  # noqa: BLE001
        E._log(f"vocal lane: {s.name}: {type(e).__name__}: {e}")
        raw = []
    fix = E.mark_of(s).get("vocal_fix") or {}
    out = []
    for x in raw:
        y = dict(x)
        mine = fix.get(f"{x['b0']:g}")
        y["by"] = "andy" if mine else "app"
        if mine:
            y["label"] = mine
        out.append(y)
    return {"blocks": out, "names": VOCALS}


def cycle_vocal(rel: str, b0: float) -> dict:
    """Right-click a vocal block: Male -> Female -> Group -> Male (Andy 21:15 UTC Dec 16)."""
    s = E.rel_to_path(rel)
    cur = next((x for x in vocal_lane(rel)["blocks"] if abs(x["b0"] - float(b0)) < 1e-6), None)
    if not cur:
        raise ValueError("no vocal block there")
    nxt = VOCALS[(VOCALS.index(cur["label"]) + 1) % len(VOCALS)] if cur["label"] in VOCALS else VOCALS[0]
    fix = dict(E.mark_of(s).get("vocal_fix") or {})
    fix[f"{float(b0):g}"] = nxt
    E.save_mark(s, vocal_fix=fix)
    return vocal_lane(rel)


def summary(rel: str) -> dict:
    """The song's main drums / vocals (the label covering most beats), for the library list."""
    def main(blocks, key):
        w: dict = {}
        for x in blocks:
            w[x[key]] = w.get(x[key], 0) + (x["b1"] - x["b0"])
        return max(w, key=w.get) if w else None
    s = E.rel_to_path(rel)
    d = main(drum_lane(rel)["blocks"], "name") if E.stem_path(s, "drm") else None
    v = main(vocal_lane(rel)["blocks"], "label") if E.stem_path(s, "vox") else None
    return {"drums": d or "No drums", "vocals": v or "None"}
