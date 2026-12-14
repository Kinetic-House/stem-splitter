"""Lab only: Andy's 14 Dec finder rules (thread "Simplify the finders' rules", 17:10-18:08), scored beside today's
finders by the scoreboard. Nothing here is used by the app.

  The One   engine.one_by_rule (band groove, or the lead singer over a timed part).
  Intro     the first 1 where a beat starts; with no beat, where the song's most common chord progression first
            starts; whichever is sooner. Loose playing before it isn't the Intro.
  Pickup    only where the lead-in is 70+ ms off the grid (engine.pickup_if_off).
  Next part gone: parts don't anchor on it.
  Parts     a part starts on the 1 where the players/energy OR the chords change; any length, shortest 2 bars; only a
            blurry change leans to the 4-bar phrase line. No automatic Post split of spare chorus bars.
  Names     the 8 types; a key-changed last chorus is still Chorus (chords compared in any key).
  Loops     up to 4, one per kind of part, the 4 most different, calm to busy; each from the kind's first part,
            its own length up to 16 bars.
  Fills     only in the last bar before a part start (The One included).
"""
from __future__ import annotations

import numpy as np

import engine as E
import parts as PT
import section_learn as SL

MIN_BARS, MAX_BARS, WINDOW = 2, 32, 16
CLEAR = 1.0  # a clue this strong is a clear change (no phrase-line lean)
LOOP_MAX, LOOPS = 16, 4


# ---------- Intro ----------
def intro(s, b, one, first_hit=False) -> float | None:
    """The Intro's start: a 1 on The One's bar grid, 2+ bars before it, or None. first_hit: moved back to the first
    beat of the sound that leads into that 1 (within a bar), as Andy placed Intros before 14 Dec (ADR 0083)."""
    b = np.asarray(b, float)
    N = E.bar_len(s)
    i1 = int(np.argmin(abs(b - one)))
    ks = list(range(i1 % N, i1 - 2 * N + 1, N))  # bar 1s before The One, 2+ bars before it
    if not ks:
        return None
    L = E._beat_levels(s, b)
    K, D = np.asarray(L["kick"], float), np.asarray(L["drm"], float)
    on = (K >= E.ONE_RULE["on"]) | (D >= E.ONE_RULE["on"])
    beat = next((k for k in ks if k + 2 * N <= len(on) and float(np.mean(on[k:k + 2 * N])) >= E.ONE_RULE["time"]), None)
    prog = _progression_start(s, b, ks, N)
    c = [k for k in (beat, prog) if k is not None]
    if not c:  # Andy 18:25: any timed playing (an instrument with a pulse) for 2+ bars before The One
        lv = np.maximum.reduce([np.asarray(L[x], float) for x in ("drm", "bass", "other")])
        pulse = lv >= E.ONE_RULE["on"]
        c = [k for k in ks if k + 2 * N <= len(pulse) and float(np.mean(pulse[k:k + 2 * N])) >= E.ONE_RULE["time"]][:1]
    if not c:
        return None
    k = min(c)
    if first_hit:
        lv = np.maximum.reduce([np.asarray(L[x], float) for x in ("drm", "bass", "other")])
        while k > 0 and k > min(c) - N and lv[k - 1] >= 0.3:
            k -= 1
    return float(b[k])


def _progression_start(s, b, ks, N):
    """The first of ks where the song's most common 4-bar chord progression starts (3 of its 4 bars' chords in
    order: chord reading is noisy)."""
    try:
        cf = E._chords_fn(s)
    except Exception:  # noqa: BLE001
        cf = None
    if cf is None:
        return None
    first = ks[0]
    bars = np.asarray(b[first::N], float)
    if len(bars) < 9:
        return None
    C = np.asarray(cf(bars), float)
    lab = [int(np.argmax(r)) if r.sum() else -1 for r in C]
    seqs = {}
    for j in range(len(lab) - 3):
        q = tuple(lab[j:j + 4])
        if -1 not in q:
            seqs[q] = seqs.get(q, 0) + 1
    if not seqs:
        return None
    best, n = max(seqs.items(), key=lambda x: x[1])
    if n < 2:
        return None
    for k in ks:
        j = (k - first) // N
        if j + 4 <= len(lab) and sum(x == y for x, y in zip(lab[j:j + 4], best)) >= 3:
            return k
    return None


# ---------- Parts ----------
def starts(s, b, one, min_bars=MIN_BARS):
    """(bar features, [part start bars]) from The One: chained like parts.starts, but with no Next-part anchor,
    2-bar parts, any length, and the phrase line only for blurry changes."""
    B = PT.bar_features(s, b, one)
    if B is None:
        return None, []
    W = np.array([SL.current(s)["w"].get(c, 0.0) for c in SL.CLUES])
    d, end = int(B["drop"]), PT._song_end(B)
    out = [d]
    while out[-1] < end - min_bars - 1:
        j0 = out[-1]
        hi = min(end - 1, j0 + MAX_BARS + 1)
        if hi <= j0 + min_bars:
            break
        ks, R = PT._clues(B, j0, hi)
        clear = (R[:, 0] >= CLEAR) | (R[:, 4] >= CLEAR) | (R[:, 5] >= CLEAR) | (R[:, 6] > 0) | (R[:, 7] >= CLEAR) | (R[:, 8] >= CLEAR)
        R = R.copy()
        R[clear, 9] = 0.0
        R[clear, 10] = 0.0
        sc = R @ W
        sc[ks - j0 < min_bars] = -np.inf
        real = (R[:, 0] >= 0.3) | (R[:, 4] >= 0.5) | (R[:, 5] >= 0.5) | (R[:, 6] > 0) | (R[:, 7] >= 0.5) | (R[:, 8] >= 0.5)
        sc[~real] = -np.inf
        near = ks - j0 <= WINDOW
        if np.isfinite(sc[near]).any():
            sc[~near] = -np.inf
        if not np.isfinite(sc).any():
            break
        out.append(int(ks[int(np.argmax(sc))]))
    return B, out


def _chords_any_key(ch):
    """A chord histogram turned to its own key: rotated so its commonest chord's root comes first."""
    ch = np.asarray(ch, float).reshape(12, 2)
    r = int(np.argmax(ch.sum(axis=1)))
    return np.roll(ch, -r, axis=0).ravel()


def _sig(B, a, b):
    v = [B["pat"][a:b].mean(axis=0)]
    ch = _chords_any_key(B["chords"][a:b].sum(axis=0))
    v.append(ch / (np.linalg.norm(ch) + 1e-9) * 0.7)
    v.append(np.array([float(np.mean(B[k][a:b])) for k in ("lv_drm", "lv_ton", "lv_vox") if k in B]) / 20)
    x = np.concatenate(v)
    return x / (np.linalg.norm(x) + 1e-9)


def find_parts(s, b, one, intro_t=None, min_bars=MIN_BARS) -> list:
    """[{bar, end, name, label, t, rel_bar}] with the 14 Dec rules."""
    B, st = starts(s, b, one, min_bars)
    if B is None or not st:
        return []
    ib = int(np.argmin(abs(B["t"] - intro_t))) if intro_t is not None else None
    keep = PT._sig, PT.SHORT_JOINS, PT.POST_SPLIT
    PT._sig, PT.SHORT_JOINS, PT.POST_SPLIT = _sig, False, False  # key-changed choruses alike; 2-bar parts stay; no auto Post
    try:
        P = PT.name(B, st, ib if ib is not None and ib < st[0] else None)
    finally:
        PT._sig, PT.SHORT_JOINS, PT.POST_SPLIT = keep
    for i in range(1, len(P)):  # the vocal drops out after the hook while the beat keeps going: Post
        if P[i]["name"] == "Instrumental" and P[i - 1]["name"] == "Chorus" and P[i]["end"] - P[i]["bar"] <= 4:
            P[i]["name"] = "Post"
    _number(B, P, st[0])
    return P


def _number(B, P, d):
    count = {}
    for p in P:
        count[p["name"]] = count.get(p["name"], 0) + 1
        p["label"] = p["name"] if p["name"] == "Intro" else f"{p['name']} {count[p['name']]}"
        p["t"] = float(B["t"][p["bar"]])
        p["rel_bar"] = int(p["bar"] - d)


# ---------- Loops ----------
def loops(s, b, one, P) -> list:
    """Start beats (from The One) of up to 4 loops: one per kind of part, from its first time, the 4 most
    different (players, energy, chords), calm to busy."""
    if not P:
        return []
    B = PT.bar_features(s, b, one)
    if B is None:
        return []
    N = int(B["N"])
    first = {}
    for p in P:
        if p["name"] not in first and p["end"] > p["bar"]:
            first[p["name"]] = p
    kinds = list(first.values())
    span = lambda p: (p["bar"], p["bar"] + min(p["end"] - p["bar"], LOOP_MAX))  # noqa: E731
    sig = {p["name"]: _sig(B, *span(p)) for p in kinds}
    en = np.mean([B[k] for k in ("lv_drm", "lv_ton") if k in B], axis=0)
    energy = {p["name"]: float(np.mean(en[slice(*span(p))])) for p in kinds}
    pick = []
    if kinds:
        pick.append(max(kinds, key=lambda p: energy[p["name"]]))  # the fullest first, then the most different from those picked
        while len(pick) < min(LOOPS, len(kinds)):
            rest = [p for p in kinds if p not in pick]
            pick.append(min(rest, key=lambda p: max(float(sig[p["name"]] @ sig[q["name"]]) for q in pick)))
    pick.sort(key=lambda p: energy[p["name"]])
    return [float((p["bar"] - int(B["drop"])) * N) for p in pick]


# ---------- Pickup ----------
def pickup(s, b, one) -> float | None:
    """Andy 18:22-18:25: one Pickup per song, leading only into the first section (the Intro, or The One with no
    Intro). Any lead-in counts, on time or not: a part coming in within the last two beats before that 1."""
    first = intro(s, b, one)
    keep = E.PICKUP_FROM
    E.PICKUP_FROM = 2.0  # from beat 3: the last two beats
    try:
        up = E.pickup_spot(s, b, first if first is not None else one)
    finally:
        E.PICKUP_FROM = keep
    return up[0] if up else None


# ---------- Fills ----------
def fills(s, b, d, one, P, pickup_t=None) -> list:
    """Fill start times, per part (coordinator 18:28 from Andy 18:28): the fill in the bar before each part start
    (The One's included); a part with none there may take one landing on its halfway point or a phrase line (every
    8 bars from its start). One per part, the strongest."""
    import fills as FL
    beat = float(np.median(np.diff(np.asarray(b, float))))
    B = PT.bar_features(s, b, one)
    starts_t = sorted(set([float(one)] + [p["t"] for p in P if p["t"] > one - beat]))
    spans = []
    for i, t0 in enumerate(starts_t):
        p = next((q for q in P if abs(q["t"] - t0) < beat), None)
        spots = []
        if p is not None and B is not None:
            L = p["end"] - p["bar"]
            for j in sorted(set([L // 2] + list(range(8, L, 8)))):
                if 0 < j < L and p["bar"] + j < len(B["t"]):
                    spots.append(float(B["t"][p["bar"] + j]))
        spans.append((t0, spots))

    def pick(cands):
        out = []
        near = lambda c, t: abs(float(c["t"][1]) - t) <= 0.5 * beat  # noqa: E731
        for t0, spots in spans:
            c = [x for x in cands if near(x, t0)]
            if not c:
                c = [x for x in cands if any(near(x, t) for t in spots)]
            if c:
                out.append(max(c, key=lambda x: x["dev"]))
        return out
    return [float(x["t"][0]) for x in FL.find(s, b, d, one, pickup_t=pickup_t, pick=pick)]


# ---------- self-check ----------
if __name__ == "__main__":
    h = np.zeros(24)
    h[2 * 3] = 3  # C major x3
    h[2 * 10] = 1  # G major
    up = np.roll(h.reshape(12, 2), 2, axis=0).ravel()  # the same, a tone up
    assert np.allclose(_chords_any_key(h), _chords_any_key(up))
    print("ok")


# ---------- The One by main groove (Andy 2026-12-14 19:41): the first bar where the song's main groove starts. An intro
# counts when it plays the same pattern (any players) at a tempo close to what follows. ----------
MAIN = {"theta": 0.7, "bars": 4, "tempo": 0.05, "full_pct": 60, "sound": -30.0}


def _bar_shapes(s, b, d):
    """Per grid bar: (start, 16th-note pattern of drums + band with each stem's mean taken out so any player counts,
    fullness in dB, beat index). From parts.bar_features (cached)."""
    import parts as PT
    F = PT.bar_features(s, b, float(d[0]) if len(d) else float(b[0]))
    if F is None:
        return []
    P = np.asarray(F["pat"], float)
    k = int(F["N"]) * 4
    parts = [P[:, q:q + k] for q in range(0, P.shape[1], k)]
    V = np.concatenate([x - x.mean(axis=1, keepdims=True) for x in parts], axis=1)
    V /= np.linalg.norm(V, axis=1, keepdims=True) + 1e-9
    full = np.mean([F[x][:len(V)] for x in ("lv_drm", "lv_ton") if x in F], axis=0)
    t = np.asarray(F["t"], float)
    return [(float(t[q]), V[q], float(full[q]), int(np.argmin(abs(b - t[q])))) for q in range(len(V))]


def one_main(s, b, d, theta=None, why=None, drop_db=None):
    """The first grid 1 whose next MAIN['bars'] bars, averaged, are shaped like the song's main groove (its fullest
    bars) at its tempo and no more than drop_db quieter than it. None when nothing matches."""
    th = MAIN["theta"] if theta is None else theta
    dd = MAIN.get("drop_db", 10.0) if drop_db is None else drop_db
    b = np.asarray(b, float)
    B = _bar_shapes(s, b, np.asarray(d, float))
    W = MAIN["bars"]
    if len(B) < W * 2:
        return None
    full = np.array([x[2] for x in B])
    big = full >= np.percentile(full, MAIN["full_pct"])
    V = np.array([x[1] for x in B])
    main = V[big].mean(axis=0); main /= np.linalg.norm(main) or 1
    f_main = float(np.median(full[big]))
    ibi = np.diff(b); n = E.bar_len(s)
    t_main = np.median(np.concatenate([ibi[x[3]:x[3] + n] for x, k in zip(B, big) if k]))
    for k in range(len(B) - W + 1):
        w = V[k:k + W].mean(axis=0)
        c = float(w @ main / (np.linalg.norm(w) or 1))
        if c >= th and full[k:k + W].mean() >= f_main - dd:
            i0, i1 = B[k][3], B[k + W - 1][3] + n
            if abs(np.median(ibi[i0:i1]) / t_main - 1) <= MAIN["tempo"]:
                if why is not None:
                    why.update(corr=c, bar=k)
                return float(B[k][0])
    return None


# ---------- The One moved earlier when the intro already plays the main part's riff (Andy 2026-12-14 19:41: same
# pattern, any players, tempo close). Tuned on his 79 One answers: theta 0.2, 2+ bars; leave-one-out 38/53. ----------
RIFF = {"theta": 0.2, "min_bars": 2, "bars": 4, "tempo": 0.05}


def one_riff(s, b, d):
    """The 14 Dec One, moved back over the bars before it whose band (ton) 16th pattern and chord match the first
    4 bars of that One at its tempo. Drums are not needed (a riff, synth or guitar intro counts)."""
    import parts as PT
    b, d = np.asarray(b, float), np.asarray(d, float)
    R = E.one_by_rule(s, b, d)
    F = PT.bar_features(s, b, float(d[0]) if len(d) else float(b[0])) if R is not None else None
    if F is None:
        return R
    P = np.asarray(F["pat"], float); w = int(F["N"]) * 4
    T = P[:, -w:] - P[:, -w:].mean(1, keepdims=True)
    T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
    t = np.asarray(F["t"], float)[:len(T)]
    k = int(np.argmin(abs(t - R)))
    if abs(t[k] - R) > 2 * SB_tol(b):
        return R
    n = E.bar_len(s); ibi = np.diff(b)
    bi = [int(np.argmin(abs(b - x))) for x in t]
    tem = np.array([np.median(ibi[i:i + n]) if i + n <= len(ibi) else np.nan for i in bi])
    W = RIFF["bars"]; tk = np.nanmedian(tem[k:k + W])
    m = T[k:k + W].mean(0); m /= np.linalg.norm(m) or 1
    try:
        cf = E._chords_fn(s); Ch = np.asarray(cf(t), float) if cf is not None else None
    except Exception:  # noqa: BLE001
        Ch = None
    mch = set(np.argmax(Ch[k:k + W], 1)) if Ch is not None else set()
    j = k
    while j - 1 >= 0:
        q = j - 1
        if abs(tem[q] / tk - 1) > RIFF["tempo"] or T[q] @ m < RIFF["theta"] or (Ch is not None and np.argmax(Ch[q]) not in mch):
            break
        j = q
    return float(t[j]) if k - j >= RIFF["min_bars"] else R


def SB_tol(b):
    import scoreboard as SB
    return SB._tol(b)
