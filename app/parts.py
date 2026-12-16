"""Song parts (Andy 2026-12-13 18:23-18:58, thread "Settle how the app finds song markers", auto-markers.md).

The app cuts each song into parts on bar 1s and guesses their names; 1.1.1 (ex-Drop), the Intro tab, loops and fills
follow from the parts. This first version:
  starts   1.1.1 comes from the Drop finder (same definition: the first part where the groove sets in for 8+ bars).
           The part after it is the learned Section finder's pick (section_learn: 14/29 exact held out vs 7 old).
           Every later part start is found the same way, chained: from the last part start, the best-scoring bar 1
           2-32 bars on, with the same learned clue weights (change in any stem, drum pattern, chords, vocal in/out,
           4/8-bar phrase from the part's start). Before 1.1.1 is the Intro.
  names    rules from Andy's definitions (part-name list below), from vocal share, energy, drum pattern and which
           parts sound alike. A guess: he renames, and names learn later.
Part names (Andy 2026-12-14, 8 types): Intro, Verse, Pre, Chorus, Post, Bridge, Instrumental, Break. No Outro type: the finder
still finds the ending part the old way, then names it Chorus when it's sung, else Instrumental (Andy 00:21 local).
Tracks with no singing get Instrumental parts (was Groove A/B/C), a rising lift is Pre (was Build-up), a strip-down is
Break (was Breakdown), a post-chorus is Post. Part starts are found exactly as before the rename.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

import engine as E
import section_learn as SL

NAMES = ("Intro", "Verse", "Pre", "Chorus", "Post", "Bridge", "Instrumental", "Break")
_NEW = {"Post-chorus": "Post", "Build-up": "Pre", "Breakdown": "Break", "Groove A": "Instrumental", "Groove B": "Instrumental",
        "Groove C": "Instrumental"}  # the finder's inner names (kept so part starts and merges don't move) -> the 8 types
FEAT_DIR = E.STATE / "part-features"
FEAT_VERSION = 1
MIN_BARS, MAX_BARS, WINDOW = 4, 32, 16  # Dec 13 lab: 2-bar parts over-cut (88 of 440 parts were 1-3 bars)
ODD_RULE = True  # an odd part length only where something clearly changes (a bar-count preference; see tools/next_board.py)
SUNG = 0.3   # vocal level (of its own groove level) that counts as singing in a bar
ALIKE = 0.92  # two parts sound alike at this similarity (drum pattern + chords + level shape)
# Andy 23:55 Dec 15: the naming numbers, learned from the part names he marks (learner "names"); these are the
# defaults the rules were written with
NAME_W = {"alike": ALIKE, "sung": SUNG, "sung_share": 0.5, "break_db": 6.0, "outro_db": 2.0, "pre_max": 8, "post_max": 4}


def name_w() -> dict:
    try:
        import learner
        return {**NAME_W, **((learner.extra().get("names")) or {})}
    except Exception:  # noqa: BLE001
        return dict(NAME_W)


def _db(x):
    return 20 * np.log10(np.clip(np.asarray(x, float), 1e-3, None))


def _key(song: Path, beats, drop_t: float) -> str:
    parts = [str(FEAT_VERSION), str(song), f"{drop_t:.3f}", hashlib.sha1(np.asarray(beats, float).round(3).tobytes()).hexdigest()]
    for t in ("drm", "ton", "vox"):
        f = E.stem_path(song, t)
        if f:
            try:
                st = f.stat()
                parts.append(f"{f}:{st.st_size}:{int(st.st_mtime)}")
            except FileNotFoundError:  # gone from disk, but heard (scoreboard.ghosts)
                parts.append(f"{f}:gone")
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:16]


def bar_features(song: Path, beats, drop_t: float) -> dict | None:
    """Per bar of the whole song (bar j0 = the first full bar, the Drop is bar `drop`): bar times, each stem's level
    (dB), the drum/tonal sound (band balance), drum + tonal 16th patterns, the bar's chord (one-hot, Essentia) and
    the vocal level. Cached on disk by stems + grid + Drop."""
    song = Path(song)
    bt = np.asarray(beats, float)
    if len(bt) < 8 or drop_t is None:
        return None
    fk = FEAT_DIR / (_key(song, bt, float(drop_t)) + ".json")
    try:
        d = json.loads(fk.read_text())
        return {k: (np.asarray(v, float) if isinstance(v, list) else v) for k, v in d.items()}
    except (OSError, ValueError):
        pass
    N = E.bar_len(song)
    i0 = int(np.argmin(abs(bt - drop_t)))
    first = i0 % N
    idx = list(range(first, len(bt), N))
    bar_t = bt[idx]
    nb = len(bar_t) - 1
    if nb < 6:
        return None
    H = E._hear()
    stems = {t: f for t in ("drm", "ton", "vox") if (f := E.stem_path(song, t)) and "Silent stems" not in str(f.parent)}
    if "drm" not in stems and "ton" not in stems:
        return None
    out = {"t": bar_t, "drop": (i0 - first) // N, "N": N}
    pats = []
    for t, f in stems.items():
        out["lv_" + t] = _db(H.levels(f, bar_t))
        if t in ("drm", "ton"):
            lo, hi = ((20, 150), (1500, 6000)) if t == "drm" else ((20, 150), (150, 8000))
            out["bd_" + t] = _db(H.levels(f, bar_t, hi)) - _db(H.levels(f, bar_t, lo))
            if t == "ton":
                out["bass"] = _db(H.levels(f, bar_t, lo))
            bi = np.arange(idx[0], idx[-1] + 1)
            six = np.interp(np.arange(len(bi) * 4 - 3) / 4.0, np.arange(len(bi)), bt[bi])
            e16 = np.asarray(H.levels(f, six), float)
            per = N * 4
            v = e16[:(len(e16) // per) * per].reshape(-1, per)[:nb]
            if len(v) < nb:
                v = np.vstack([v, np.zeros((nb - len(v), per))])
            pats.append(v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9))
    out["pat"] = np.concatenate(pats, axis=1)
    if "vox" in stems:
        out["vox"] = np.clip(H.levels(stems["vox"], bar_t), 0, 3)
    C = None
    try:
        cf = E._chords_fn(song)
        if cf is not None:
            C = np.asarray(cf(bar_t), float)[:nb]
    except Exception:  # noqa: BLE001
        C = None
    out["chords"] = C if C is not None else np.zeros((nb, 24))
    FEAT_DIR.mkdir(parents=True, exist_ok=True)
    fk.write_text(json.dumps({k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in out.items()}))
    return out


def _clues(B: dict, j0: int, end: int) -> tuple:
    """section_learn's clues for every bar j0+1..end-1 as the next part start after a part starting at bar j0."""
    nb = len(B["t"]) - 1
    lv = [B[k] for k in ("lv_drm", "lv_ton", "lv_vox") if k in B]
    allx = lv + [B[k] for k in ("bd_drm", "bd_ton") if k in B]
    energy = np.mean([B[k] for k in ("lv_drm", "lv_ton") if k in B], axis=0)
    P, C = B["pat"], B["chords"]
    vox = B.get("lv_vox")
    sung = B.get("vox")

    def step(x, j, w):
        a0 = max(0, j - w)
        if j - a0 < 1 or j + w > nb:
            return 0.0
        return float(np.mean(x[j:j + w]) - np.mean(x[a0:j]))

    ks = list(range(j0 + 1, end))
    rows, big = [], 0.0
    sing_j = None
    if sung is not None:  # the first new sung line after the part start (2 bars up, the bar before quiet)
        sing_j = next((j for j in range(j0 + 1, min(end, nb - 1)) if sung[j] >= 0.4 and sung[j + 1] >= 0.4 and sung[j - 1] < 0.25), None)
    for j in ks:
        k = j - j0
        c4 = min(2.0, max(abs(step(x, j, 4)) for x in allx) / 6)
        c2 = min(2.0, max(abs(step(x, j, 2)) for x in allx) / 6)
        a0 = max(0, j - 4)
        pa, pb = P[a0:j].mean(axis=0), P[j:j + 4].mean(axis=0)
        pt = min(2.0, (1 - float(pa @ pb / (np.linalg.norm(pa) * np.linalg.norm(pb) + 1e-9))) / 0.15)
        ca, cb = C[a0:j].sum(axis=0), C[j:j + 4].sum(axis=0)
        cd = min(2.0, (1 - float(np.minimum(ca, cb).sum()) / max(1.0, min(ca.sum(), cb.sum()))) / 0.5) if ca.sum() and cb.sum() else 0.0
        vs = step(vox, j, 2) / 6 if vox is not None else 0.0
        rows.append([c4, c2, max(0.0, c4 - big) if k > 1 else 0.0, max(-2.0, min(2.0, step(energy, j, 4) / 6)), pt, cd,
                     1.0 if j == sing_j else 0.0, min(2.0, max(0.0, vs)), min(2.0, max(0.0, -vs)),
                     1.0 if k % 4 == 0 else 0.0, 1.0 if k % 8 == 0 else 0.0, -k / 8])
        big = max(big, c4)
    return np.asarray(ks), np.asarray(rows, float).reshape(-1, len(SL.CLUES))


def _song_end(B: dict) -> int:
    """The last bar with the band still playing (a fade's quiet tail and silence are left out)."""
    nb = len(B["t"]) - 1
    e = np.mean([B[k] for k in ("lv_drm", "lv_ton") if k in B], axis=0)
    end = nb
    while end > B["drop"] + 4 and e[end - 1] < np.median(e) - 24:
        end -= 1
    return end


def starts(song: Path, beats, drop_t: float, w: dict | None = None, section_t: float | None = None) -> tuple:
    """(bar features, [part start bars]): the Drop's bar, then the Section (his, or the learned pick), then chained.
    A part start before the Drop only for the Intro (bar 0, or the bar his Intro sits on)."""
    B = bar_features(song, beats, drop_t)
    if B is None:
        return None, []
    w = w or SL.current(song)["w"]
    W = np.array([w.get(c, 0.0) for c in SL.CLUES])
    t = B["t"]
    d = int(B["drop"])
    end = _song_end(B)
    out = [d]
    if section_t is None:
        section_t = SL.find(song, beats, drop_t, w)
    if section_t is not None:
        j = int(np.argmin(abs(t - section_t)))
        if d < j < end - 1:
            out.append(j)
    while out[-1] < end - MIN_BARS - 1:
        j0 = out[-1]
        hi = min(end - 1, j0 + MAX_BARS + 1)
        if hi <= j0 + MIN_BARS:
            break
        ks, R = _clues(B, j0, hi)
        s = R @ W
        s[ks - j0 < MIN_BARS] = -np.inf
        odd = (ks - j0) % 2 == 1  # parts run in 2s and 4s: an odd length only where something clearly changes
        if ODD_RULE:
            s[odd & (R[:, 0] < 1.0)] = -np.inf
        real = (R[:, 0] >= 0.3) | (R[:, 4] >= 0.5) | (R[:, 5] >= 0.5) | (R[:, 6] > 0) | (R[:, 7] >= 0.5) | (R[:, 8] >= 0.5)
        s[~real] = -np.inf  # a part starts only where something changes
        near = ks - j0 <= WINDOW  # most parts are 16 bars or less: look there first, so a big change later can't skip one
        if np.isfinite(s[near]).any():
            s[~near] = -np.inf
        if not np.isfinite(s).any():
            break
        out.append(int(ks[int(np.argmax(s))]))
    return B, out


def _sig(B: dict, a: int, b: int) -> np.ndarray:
    """What a part sounds like, to tell which parts come back: drum + tonal pattern, chords, levels."""
    v = [B["pat"][a:b].mean(axis=0)]
    ch = B["chords"][a:b].sum(axis=0)
    v.append(ch / (np.linalg.norm(ch) + 1e-9) * 0.7)
    lv = np.array([float(np.mean(B[k][a:b])) for k in ("lv_drm", "lv_ton", "lv_vox") if k in B]) / 20
    v.append(lv)
    x = np.concatenate(v)
    return x / (np.linalg.norm(x) + 1e-9)


def name(B: dict, st: list, intro_bar: int | None = None, w: dict | None = None, merge: bool = True) -> list:
    """[{bar, end, name}] for parts starting at the bars in st (st[0] = 1.1.1), plus the Intro before it.
    Rules from Andy's definitions (auto-markers.md 18:44-18:54). w = the naming numbers (name_w()); merge=False
    keeps one part per start (to score names on his own starts)."""
    w = {**NAME_W, **(w if w is not None else name_w())}
    ALIKE, SUNG, SH = float(w["alike"]), float(w["sung"]), float(w["sung_share"])
    end = _song_end(B)
    d = st[0]
    segs = [(a, b) for a, b in zip(st, st[1:] + [end]) if b > a]
    energy = np.mean([B[k] for k in ("lv_drm", "lv_ton") if k in B], axis=0)
    med = float(np.median(energy[d:end])) if end > d else float(np.median(energy))
    sung = B.get("vox")
    share = [float(np.mean(sung[a:b] >= SUNG)) if sung is not None else 0.0 for a, b in segs]
    en = [float(np.mean(energy[a:b])) for a, b in segs]
    sig = [_sig(B, a, b) for a, b in segs]
    n = len(segs)
    names = [None] * n
    vocal_song = sum(1 for s, (a, b) in zip(share, segs) if s >= SH and b - a > 4) >= 2
    if not vocal_song:  # Groove A/B/C (and Build-up, Breakdown, Outro)
        pat_all = B["pat"][d:end].mean(axis=0)
        for i, (a, b) in enumerate(segs):
            pa = B["pat"][a:b].mean(axis=0)
            cos = float(pa @ pat_all / (np.linalg.norm(pa) * np.linalg.norm(pat_all) + 1e-9))
            if i == n - 1 and n > 2 and en[i] < med - 3:
                names[i] = "Outro"
            elif i + 1 < n and b - a <= 8 and en[i + 1] > en[i] + 3 and float(np.polyfit(np.arange(b - a), energy[a:b], 1)[0]) > 0.5:
                names[i] = "Build-up"
            elif en[i] < med - 8 and 0 < i < n - 1:
                names[i] = "Breakdown"
            elif cos < 0.85:
                names[i] = "Groove C"
            else:
                names[i] = "Groove B" if en[i] >= med else "Groove A"
    else:
        sung_i = [i for i in range(n) if share[i] >= SH]
        # which sung parts come back (alike): groups of parts
        grp = list(range(n))
        for i in sung_i:
            for j in sung_i:
                if j < i and grp[j] == j and float(sig[i] @ sig[j]) >= ALIKE:
                    grp[i] = j
                    break
        reps = {g: [i for i in sung_i if grp[i] == g] for g in set(grp[i] for i in sung_i)}
        rep = {g: v for g, v in reps.items() if len(v) >= 2}
        cho = max(rep, key=lambda g: (np.mean([en[i] for i in rep[g]]), np.mean([share[i] for i in rep[g]]))) if rep else None
        if cho is None and sung_i:  # nothing comes back clearly: the loudest sung part is the hook
            cho = grp[max(sung_i, key=lambda i: en[i])]
        chorus = [i for i in sung_i if grp[i] == cho]
        last_ch = max(chorus) if chorus else None
        n_ch = 0
        for i, (a, b) in enumerate(segs):
            L = b - a
            if last_ch is not None and i > last_ch and (i == n - 1 or en[i] < med - float(w["outro_db"])):
                names[i] = "Outro"
            elif i in chorus:
                names[i] = "Chorus"
                n_ch += 1
            elif share[i] >= SH:
                if n_ch >= 2 and len(reps.get(grp[i], [])) == 1 and L > 4:
                    names[i] = "Bridge"  # a new sung part, once, after the 2nd chorus
                elif i + 1 < n and (i + 1) in chorus and L <= int(w["pre_max"]):
                    names[i] = "Pre"
                elif i > 0 and names[i - 1] == "Chorus" and L <= int(w["post_max"]):
                    names[i] = "Post-chorus"
                else:
                    names[i] = "Verse"
            elif L <= 4 and i > 0:
                names[i] = names[i - 1]  # 4 bars or less without vocals stays part of its neighbour
            elif en[i] < med - float(w["break_db"]):
                names[i] = "Breakdown"
            else:
                names[i] = "Instrumental"
    # Outro only for the parts after the last chorus that run to the end, and only in the song's last third
    if "Outro" in names:
        k = n
        while k > 0 and names[k - 1] == "Outro":
            k -= 1
        late = segs[k][0] >= d + 0.66 * (end - d) if k < n else False
        for i in range(n):
            if names[i] == "Outro" and (i < k or not late):
                names[i] = "Verse" if share[i] >= SH else ("Instrumental" if vocal_song else ("Groove B" if en[i] >= med else "Groove A"))
    parts = []
    first = intro_bar if intro_bar is not None else 0
    if d - first >= 2:  # an Intro needs 2+ bars before the 1.1.1 (Andy 06:17); 1 bar is a fill or pickup
        parts.append({"bar": int(first), "end": int(d), "name": "Intro"})
    for i, ((a, b), nm) in enumerate(zip(segs, names)):
        if merge and parts and parts[-1]["name"] == nm and parts[-1]["end"] == a and parts[-1]["bar"] >= d and i > 1 and b - parts[-1]["bar"] <= 32 and (
                nm == "Outro" or float(sig[i] @ _sig(B, parts[-1]["bar"], parts[-1]["end"])) >= ALIKE):  # never the part after 1.1.1 (it pins the grid)
            parts[-1]["end"] = int(b)  # the same part carrying on (e.g. one long verse, not 13)
            continue
        parts.append({"bar": int(a), "end": int(b), "name": nm})
    # a chorus that isn't 4, 8 or 16 bars: its spare bars (up to 4) after the nearest of those become a Post-chorus
    fixed = []
    for p in parts:
        L = p["end"] - p["bar"]
        if merge and p["name"] == "Chorus" and L not in (4, 8, 16):
            core = max((c for c in (4, 8, 16) if c < L), default=None)
            if core and L - core <= 4:
                fixed += [{**p, "end": p["bar"] + core}, {"bar": p["bar"] + core, "end": p["end"], "name": "Post-chorus"}]
                continue
        fixed.append(p)
    vox = B.get("vox")
    for p in fixed:  # the 8 types (Andy 2026-12-14): an ending part is Chorus when sung, else Instrumental
        if p["name"] == "Outro":
            sung = vox is not None and p["end"] > p["bar"] and float(np.mean(vox[p["bar"]:p["end"]] >= SUNG)) >= 0.5
            p["name"] = "Chorus" if sung else "Instrumental"
        else:
            p["name"] = _NEW.get(p["name"], p["name"])
    count = {}
    for p in fixed:  # numbered: Verse 1, Chorus 2 ...
        count[p["name"]] = count.get(p["name"], 0) + 1
        p["label"] = p["name"] if p["name"] == "Intro" else f"{p['name']} {count[p['name']]}"
        p["t"] = float(B["t"][p["bar"]])
        p["rel_bar"] = int(p["bar"] - d)  # bars from 1.1.1
    return fixed


def find(song: Path, beats, drop_t: float, section_t: float | None = None, intro_t: float | None = None) -> list:
    B, st = starts(song, beats, drop_t, section_t=section_t)
    if B is None or not st:
        return []
    ib = int(np.argmin(abs(B["t"] - intro_t))) if intro_t is not None else None
    return name(B, st, ib if ib is not None and ib < st[0] else None)


LOOP_PREF = ("Chorus", "Verse", "Instrumental", "Pre", "Bridge", "Intro", "Break", "Post")


def loops_from_parts(song: Path, beats, drop_t: float, parts: list, bars: int = 8) -> tuple:
    """Andy 18:57: loop1 and loop2 from TWO DIFFERENT parts, each on its part's first 1; when those two parts sound
    very alike, the Bridge or the Intro instead. Parts as [{b (beats from 1.1.1), name}]. Returns (a, b) start beats
    (b may be None for a one-part song) or (None, None)."""
    B = bar_features(song, beats, drop_t)
    if B is None or not parts:
        return None, None
    N, d = int(B["N"]), int(B["drop"])
    ps = sorted(parts, key=lambda p: p["b"])
    end_b = (_song_end(B) - d) * N
    spans = [(p["b"], (ps[i + 1]["b"] if i + 1 < len(ps) else end_b), p["name"]) for i, p in enumerate(ps)]
    ok = [x for x in spans if x[1] - x[0] >= bars * N]  # (no Outro type since 2026-12-14; endings may hold loops)
    if not ok:
        ok = [x for x in spans if x[1] - x[0] >= bars * N]
    if not ok:
        return None, None
    rank = lambda x: (LOOP_PREF.index(x[2]) if x[2] in LOOP_PREF else 99, x[0])
    ok.sort(key=rank)
    a = ok[0]
    j = lambda x: (d + int(x[0] // N), d + int(x[0] // N) + bars)
    others = [x for x in ok if x[2] != a[2]]
    if not others:
        return a[0], None
    b = others[0]
    sa = _sig(B, *j(a))
    if float(sa @ _sig(B, *j(b))) >= ALIKE:  # too alike: the Bridge or the Intro instead
        alt = [x for x in ok if x[2] in ("Bridge", "Intro") and x[2] != a[2]]
        if alt:
            b = alt[0]
    return a[0], b[0]
