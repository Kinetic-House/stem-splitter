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
def starts(s, b, one):
    """(bar features, [part start bars]) from The One: chained like parts.starts, but with no Next-part anchor,
    2-bar parts, any length, and the phrase line only for blurry changes."""
    B = PT.bar_features(s, b, one)
    if B is None:
        return None, []
    W = np.array([SL.current(s)["w"].get(c, 0.0) for c in SL.CLUES])
    d, end = int(B["drop"]), PT._song_end(B)
    out = [d]
    while out[-1] < end - MIN_BARS - 1:
        j0 = out[-1]
        hi = min(end - 1, j0 + MAX_BARS + 1)
        if hi <= j0 + MIN_BARS:
            break
        ks, R = PT._clues(B, j0, hi)
        clear = (R[:, 0] >= CLEAR) | (R[:, 4] >= CLEAR) | (R[:, 5] >= CLEAR) | (R[:, 6] > 0) | (R[:, 7] >= CLEAR) | (R[:, 8] >= CLEAR)
        R = R.copy()
        R[clear, 9] = 0.0
        R[clear, 10] = 0.0
        sc = R @ W
        sc[ks - j0 < MIN_BARS] = -np.inf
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


def find_parts(s, b, one, intro_t=None) -> list:
    """[{bar, end, name, label, t, rel_bar}] with the 14 Dec rules."""
    B, st = starts(s, b, one)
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


# ---------- Fills ----------
def fills(s, b, d, one, part_bars_t, pickup_t=None) -> list:
    """Fill start times: today's fill finder, kept only when the fill lands on a part start (its last bar before)."""
    import fills as FL
    got = FL.find(s, b, d, one, pickup_t=pickup_t, part_starts=None)
    beat = float(np.median(np.diff(np.asarray(b, float))))
    ps = np.asarray(sorted(set([float(one)] + list(part_bars_t))), float)
    return [float(x["t"][0]) for x in got if len(ps) and float(np.min(abs(ps - float(x["t"][1])))) <= 0.5 * beat]


# ---------- self-check ----------
if __name__ == "__main__":
    h = np.zeros(24)
    h[2 * 3] = 3  # C major x3
    h[2 * 10] = 1  # G major
    up = np.roll(h.reshape(12, 2), 2, axis=0).ravel()  # the same, a tone up
    assert np.allclose(_chords_any_key(h), _chords_any_key(up))
    print("ok")
