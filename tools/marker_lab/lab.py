import pickle, hashlib, os, json, sys, time
from pathlib import Path
import numpy as np
ST = Path(os.environ["HOME"]) / "mnt/Stem Extractor/state"
HEAR = ST / "app/hear"
HSET = set(os.listdir(HEAR))
MROOT = Path("/Volumes/Andy 4TB/Music Stems/Motown")
UD = ST / "undo/Motown-d1e86d9a"
BEATS = pickle.loads((UD / "beats-cache.pkl").read_bytes())
MARKS = json.loads((UD / "marks.json").read_text())
NOTES = json.loads((UD / "grid-notes.json").read_text()) if (UD / "grid-notes.json").exists() else {}
HOP = 0.01
_MEM = {}
def _cf(f): return hashlib.sha1(str(f).encode()).hexdigest()[:20]
def base_name(song): return song.stem[:-6] if song.stem.endswith(" (ful)") else song.stem
def stem_path(song, typ):
    for sub in ("", "_Silent stems to check"):
        f = song.parent / sub / f"{base_name(song)} ({typ}).flac"
        if _cf(f) + ".npz" in HSET: return f
    return None
def _bkey(band): return "full" if not band else f"b{int(band[0])}_{int(band[1])}"
class _H:
    @staticmethod
    def _load(f):
        k = str(f)
        if k not in _MEM:
            if len(_MEM) > 6: _MEM.clear()
            with np.load(HEAR / (_cf(f) + ".npz"), allow_pickle=False) as z: _MEM[k] = {x: z[x] for x in z.files}
        return _MEM[k]
    @staticmethod
    def levels(f, bars, band=None):
        d = _H._load(f); c = d[_bkey(band)]; edges = d["edges"]
        t = np.asarray(bars, float)
        i = np.clip(np.round(t / HOP).astype(int), 0, len(c) - 1)
        e = c[i[1:]] - c[i[:-1]]; cnt = (edges[i[1:]] - edges[i[:-1]]).astype(float)
        lv = np.where(cnt > 0, np.sqrt(np.maximum(e, 0) / np.maximum(cnt, 1)), 0.0)
        if not len(lv): return lv
        ref = float(np.median(lv[lv >= np.median(lv)])) or 1e-9
        return lv / ref
    @staticmethod
    def raw(f, t0, t1, band=None):
        d = _H._load(f); c = d[_bkey(band)]; edges = d["edges"]
        i0, i1 = [int(np.clip(round(x / HOP), 0, len(c) - 1)) for x in (t0, t1)]
        return float(np.sqrt(max(c[i1] - c[i0], 0) / max(edges[i1] - edges[i0], 1)))
    @staticmethod
    def env(f, band=None):
        d = _H._load(f); c = d[_bkey(band)]; edges = d["edges"]
        return np.sqrt(np.maximum(np.diff(c), 0) / np.maximum(np.diff(edges), 1))
    @staticmethod
    def peak50(f): return _H._load(f)["peak"].astype(float)
def _hear(): return _H
class _A: START_DB = {"drm": -20.0, "fill": -20.0, "vox": -40.0, "ton": -40.0}
def _aps(): return _A
def _saved(f, kind):
    p = HEAR / (_cf(f) + f".{kind}.npz")
    if not p.exists(): return None
    with np.load(p, allow_pickle=False) as z: return {k: z[k] for k in z.files if k not in ("size", "mtime")}
def _held_share(f, dn, k0, k1):
    sr, hop = 44100, 128
    k1 = min(k1, len(dn) - 1); out = np.full(len(dn) - 1, np.nan)
    if k1 <= k0: return out
    a, b = int(dn[k0] * sr), int(dn[k1] * sr)
    seen = _saved(f, "pitch") or {}
    pk = f"p{a}_{b}"
    if pk not in seen: return None
    pitch = np.asarray(seen[pk], float)
    t = a / sr + np.arange(len(pitch)) * hop / sr
    held = np.zeros(len(pitch), bool); i, need = 0, int(0.15 * sr / hop)
    while i < len(pitch):
        if pitch[i] <= 0: i += 1; continue
        j, ref = i, pitch[i]
        while j < len(pitch) and pitch[j] > 0 and abs(1200 * np.log2(pitch[j] / ref)) <= 50:
            ref = 0.9 * ref + 0.1 * pitch[j]; j += 1
        if j - i >= need: held[i:j] = True
        i = max(j, i + 1)
    for k in range(k0, k1):
        m = (t >= dn[k]) & (t < dn[k + 1]); out[k] = float(held[m].mean()) if m.any() else np.nan
    return out
_CH = {}
def _chord_frames(ton):
    if str(ton) not in _CH:
        _CH.clear(); s = _saved(ton, "chords")
        if s is None: raise RuntimeError("no chords")
        _CH[str(ton)] = ([str(c) for c in s["ch"]], np.asarray(s["t"], float))
    return _CH[str(ton)]
def drop_params(song=None): return {'dens': 0.7, 'drm': 0.2, 'kick': 0.3, 'bass': 0.3, 'other': 0.3}
def settings(folder=None): return {}
def learned_for(song): return {}
def groove_for(song, beats, t, L=None): return None
def beats_for(song):
    b, d = BEATS[song.name]; return np.asarray(b, float), np.asarray(d, float), NOTES.get(song.name, "")
class _ES: pass
sys.modules.setdefault("essentia", type(sys)("essentia")); sys.modules["essentia.standard"] = type(sys)("essentia.standard"); sys.modules["essentia"].standard = sys.modules["essentia.standard"]
TRUTH = json.loads((Path(__file__).resolve().parent.parent / "data" / "marker-lab-truths.json").read_text())

def _drop_parts(song: Path, beats, downs):
    """Per-bar levels of the parts the Drop rule listens to, each relative to its own groove level:
    drums, kick (drm < 150 Hz), bass (ton < 150 Hz), other instruments (ton 150 Hz-8 kHz), vocals."""
    import numpy as np
    aps = _aps()
    ph = int(np.argmin(abs(beats - downs[len(downs) // 2]))) % 4 if len(downs) else 0
    if DROP_PHASE_FIX:
        ph = _entry_phase(song, beats, ph)
    bars = beats[ph::4]
    parts = []
    for tag, band in (("drm", None), ("drm", (20, 150)), ("ton", (20, 150)), ("ton", (150, 8000)), ("vox", None)):
        f = stem_path(song, tag)
        parts.append(np.clip(_hear().levels(f, bars, band), 0, 1) if f else np.zeros(len(bars) - 1))
    return bars, np.vstack(parts)

DROP_PHASE_FIX = False

DROP_STEADY = True

DROP_BUILD = True

DROP_REFINE = True

def _refine_drop(song, beats, t, reach=4):
    """The bar finder can count bars from the wrong beat (Crosscut Saw, Love and Happiness: 2 beats off). Within
    `reach` beats either side of its bar, the Drop is the EARLIEST beat from which the kick and the bass both play
    on 3 of the next 4 beats at >= half their groove level, with a kick hit on that beat itself. A pickup before it
    (bass on the up, a drum lead-in) doesn't count, since the kick and bass aren't both in and staying yet."""
    import numpy as np
    aps = _aps()
    drm, ton = stem_path(song, "drm"), stem_path(song, "ton")
    if not drm or not ton:
        return t
    b = np.asarray(beats, float)
    i0 = int(np.argmin(abs(b - t)))
    lo, hi = max(0, i0 - reach), min(len(b) - 6, i0 + reach)
    if hi <= lo:
        return t
    kick = np.clip(_hear().levels(drm, b, (20, 150)), 0, 2)  # per beat
    bass = np.clip(_hear().levels(ton, b, (20, 150)), 0, 2)
    for k in range(lo, hi + 1):
        if kick[k] >= 0.5 and (kick[k:k + 4] >= 0.5).sum() >= 3 and (bass[k:k + 4] >= 0.5).sum() >= 3 \
                and (k == 0 or kick[k] >= 1.3 * kick[k - 1] or bass[k] >= 1.3 * bass[k - 1]):
            return float(b[k])
    return t

def _entry_phase(song, beats, ph0):
    """Which beat is the 1: parts come in and sections change on the 1, so the right phase is where the stems' level
    steps up the most (summed rises of drums, kick, bass and other from one beat to the next). Ties keep ph0."""
    import numpy as np
    aps = _aps()
    rise = np.zeros(4)
    for tag, band in (("drm", None), ("drm", (20, 150)), ("ton", (20, 150)), ("ton", (150, 8000))):
        f = stem_path(song, tag)
        if not f:
            continue
        lv = np.clip(_hear().levels(f, beats, band), 0, 2)  # per beat
        d = np.maximum(np.diff(lv), 0)  # rise into beat k+1
        for k, v in enumerate(d):
            rise[(k + 1) % 4] += v
    best = int(np.argmax(rise))
    return best if rise[best] > 1.15 * rise[ph0] else ph0

def _pick_drop(bars, P, prm):
    """Andy 2026-12-11 (Superstition 11.2 s): the Drop is the first bar where the kick, the bass and the other
    instruments are all in (3 of 4 bars). Vocals don't count; a drum intro without kick (handclaps) doesn't either."""
    import numpy as np
    dens = P[:4].sum(axis=0)
    ok = (dens >= prm["dens"] * np.median(dens)) & (P[0] >= prm["drm"]) & (P[1] >= prm["kick"]) & (P[2] >= prm["bass"]) & (P[3] >= prm["other"])
    i = next((i for i in range(len(ok) - 3) if ok[i] and ok[i:i + 4].sum() >= 3), 0)
    if DROP_STEADY:  # every part in from early on and steady for 8 bars, however sparse: that groove is the Drop
        pres = (P[0] >= 0.2) & (P[1] >= 0.25) & (P[2] >= 0.25) & (P[3] >= 0.25)
        for k in range(0, i):
            w = slice(k, k + 8)
            if k + 8 <= len(dens) and pres[w].sum() >= 7 and float(np.std(dens[w])) < 0.25 * float(np.mean(dens[w])) \
                    and float(np.mean(dens[w])) >= 0.35 * float(np.median(dens)):
                i = k
                break
    if DROP_BUILD:  # a build-up: move on to where the full kit lands (the biggest drum step within 6 bars)
        best, bj = 0.0, None
        for j in range(i + 1, min(i + 7, len(dens))):
            step = float(P[0, j] - P[0, j - 1]) + float(P[1, j] - P[1, j - 1])
            if P[0, j] >= 0.9 and P[1, j] >= 0.9 and step >= 0.5 and step > best \
                    and float(np.mean(dens[j:j + 4])) >= float(np.max(dens[i:j])):
                best, bj = step, j
        if bj is not None and float(np.mean(dens[i:bj])) < 0.85 * float(np.mean(dens[bj:bj + 4])):
            i = bj
    flat = float(np.std(dens[: max(8, len(dens) // 3)])) < 0.15 * max(1e-6, float(np.median(dens)))
    return i, bool(flat and i <= 1)

DROP_CHORD_PHASE = False

DROP_GROOVE = True

def _beat_levels(song, beats):
    """Per-beat levels (beat i -> i+1), each relative to its stem's groove level: kick, snare, drums, bass, other."""
    import numpy as np
    aps = _aps()
    out = {}
    for key, tag, band in (("kick", "drm", (20, 150)), ("snare", "drm", (1500, 6000)), ("drm", "drm", None),
                           ("bass", "ton", (20, 150)), ("other", "ton", (150, 8000))):
        f = stem_path(song, tag)
        out[key] = np.clip(_hear().levels(f, beats, band), 0, 2) if f else np.zeros(len(beats) - 1)
    return out

GROOVE = {"kick_on": 0.4, "drums_on": 0.3, "p_kick": 0.5, "p_bass": 0.4, "p_other": 0.2, "p_drums": 0.2, "bars_in": 7,
          "kit_up": 1.3, "snare_up": 1.5, "dab": 0.45, "bass_late": 2.5, "backbeat": 0.45, "fill": 1.35}

GROOVE_DEFAULT = dict(GROOVE)

def groove_params(song=None) -> dict:
    """The groove finder's numbers: the defaults, with the tuning Andy chose (Use it) on top."""
    g = dict(GROOVE_DEFAULT)
    g.update({k: float(v) for k, v in (settings().get("grooveTuning") or {}).items() if k in g})
    return g

OPENINGS = {"cold": "Cold start", "pickup": "Pickup start", "drums": "Drum intro", "groove": "Grooving intro",
            "quiet": "Quiet intro", "nodrums": "No drums"}

def song_opening(song: Path, beats, drop_t, L=None) -> str:
    """How the song gets to its Drop, from the saved hearing (cheap): no drums (the drum stem is silent), cold start
    (under a beat before the Drop), pickup start (under 2 bars), drum intro (drums without the band), grooving intro
    (drums and band), quiet intro (no drums before the Drop)."""
    import numpy as np
    f = stem_path(song, "drm")
    if not f or "_Silent" in str(f.parent):
        return "nodrums"
    b = np.asarray(beats, float)
    k = int(np.argmin(abs(b - float(drop_t))))
    if k <= 1:
        return "cold"
    if k < 8:
        return "pickup"
    L = L if L is not None else _beat_levels(song, b)
    drums = float(np.mean(np.asarray(L["drm"][:k]) >= 0.5))
    band = float(np.mean((np.asarray(L["bass"][:k]) >= 0.4) | (np.asarray(L["other"][:k]) >= 0.4)))
    if drums >= 0.5:
        return "groove" if band >= 0.5 else "drums"
    return "quiet"

def _groove_drop(beats, downs, L, phase=None, every=False, g=None):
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
    n = len(b) - 1
    di = sorted({int(np.argmin(abs(b - x))) for x in downs})
    bpb = int(round(float(np.median(np.diff(di))))) if len(di) > 2 else 4
    cands = set(di)
    if bpb == 4:
        cands |= {i + 2 for i in di} | {i - 2 for i in di if i >= 2}
        if phase is not None:  # the chords say which beat is the 1
            cands = {c for c in range(0, len(b)) if c % 4 == phase}
    K, S, D, B, O = L["kick"], L["snare"], L["drm"], L["bass"], L["other"]
    kit = (K + S + D) / 3
    nb = (n // 4) * 4
    smax = [float(S[i:i + 4].max()) for i in range(0, nb, 4)]
    song_bb = float(np.median(smax)) if smax else 0.0  # the song's usual backbeat (snare per bar)
    bmean = [float(B[i:i + 4].mean()) for i in range(0, nb, 4)]
    song_bass = float(np.median(bmean)) if bmean else 0.0  # the song's usual bass level

    def bass_on(i):
        return max(B[i], B[i + 1]) >= 0.25
    found = []
    for k in sorted(c for c in cands if 0 <= c and c + 32 <= n):
        if K[k] < g["kick_on"] or D[k] < g["drums_on"]:
            continue
        # the bass lands with it; if it doesn't and the hit half a bar later is the real start (kick, drums and bass),
        # this one is a drum lead-in (Sho' You Right). A sparse groove whose bass comes late in the bar counts (Dr. Feelgood)
        if B[k] < 0.15 and B[k + 1] >= 0.8 and K[k + 1] >= 0.4:
            continue  # the bass lands on the next beat: this kick is a pickup hit (Woke Up)
        if bpb == 4 and not bass_on(k) and k + 34 <= n and K[k + 2] >= 0.4 and D[k + 2] >= 0.3 and bass_on(k + 2):
            continue
        ch = [slice(k + 4 * j, k + 4 * j + 4) for j in range(8)]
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

def suggest_drop(song: Path, beats, downs):
    """Density finder on the stems, with thresholds learned from Andy's marks. Returns (time, how, flat)."""
    if not stem_path(song, "drm") or len(beats) < 24:
        return float(downs[0] if len(downs) else beats[0]), "first downbeat (no stems yet)", False
    bars, P = _drop_parts(song, beats, downs)
    i, flat = _pick_drop(bars, P, drop_params(song))
    t = float(bars[i])
    dens = _refine_drop(song, beats, t) if DROP_REFINE else t
    DROP_SEEN[str(song)] = {"density": float(dens)}
    if DROP_GROOVE:
        import numpy as np
        dph = {int(np.argmin(abs(np.asarray(beats) - x))) % 4 for x in list(downs)[:3]}
        # Andy 2026-12-12 06:53: chords are one more voice; they only get a say when the bar finder disagrees with itself
        L = _beat_levels(song, beats)
        cp = _chord_phase(song, beats) if len(dph) > 1 else None
        k = _groove_drop(beats, downs, L, cp)
        g = groove_for(song, beats, beats[k] if k is not None else dens, L)  # ADR 0074: this song type's own numbers
        if g:
            k = _groove_drop(beats, downs, L, cp, g=g)
        if k is not None:
            DROP_SEEN[str(song)]["groove"] = float(beats[k])
            return float(beats[k]), "groove finder", flat
    return dens, "density finder", flat

DROP_SEEN = {}

def _same(a, b, tol):
    return a is not None and b is not None and abs(float(a) - float(b)) <= tol

def _later_one(x, t, beats, tol) -> bool:
    """x lands on a 1 a whole number of bars (1 or more) after t, counting beats on the song's grid
    (Andy 2026-12-12 19:05: the singer coming in bars after the band's Drop agrees with it; that's the Section)."""
    import numpy as np
    if x is None or t is None or x < t + tol:
        return False
    b = np.asarray(beats, float)
    ix, it = int(np.argmin(abs(b - x))), int(np.argmin(abs(b - t)))
    return abs(float(b[ix]) - x) <= tol and (ix - it) >= 4 and (ix - it) % 4 == 0

def vote_drop(t: float, seen: dict, beats) -> float:
    """Andy 2026-12-12 18:49-18:51: three finders vote on the Drop (groove, band entry = density, singer entry).
    Where two or more land on the same beat (within half a beat) that spot is the Drop (the groove finder's own
    time when it is one of them); with no two agreeing the first pick stands."""
    import numpy as np
    b = np.asarray(beats, float)
    tol = 0.5 * float(np.median(np.diff(b))) if len(b) > 2 else 0.25
    votes = [seen.get(k) for k in ("groove", "density", "vocal")]
    votes = [float(v) for v in votes if v is not None]
    best = None
    for v in votes:
        n = sum(1 for w in votes if _same(v, w, tol))
        if n >= 2 and (best is None or n > best[0]):
            best = (n, v)
    return best[1] if best else t

OLD_DROP_FLAGS = ("finders disagree on the drop", "no clear drop")

def drop_pile(song: Path, beats, t: float, how: str, flags: list, section) -> dict:
    """Andy 2026-12-12 08:23-08:28: after the batch each song goes in Easy / Check / Hard by its shakiest call
    (Drop, Section, tempo, key, stems); the reason names it. Andy 18:49-18:52: the Drop's three finders (groove,
    band entry, singer entry) vote: all agree = fine, 2 of 3 = Check (the pair's spot is the Drop, the odd one is
    choice B), all different = Hard. The Section's three clues (singer, band change, chord change) vote the same
    way: disagreement = Check with Section choices."""
    import numpy as np
    b = np.asarray(beats, float)
    beat = float(np.median(np.diff(b))) if len(b) > 2 else 0.5
    tol = 0.5 * beat
    seen = DROP_SEEN.pop(str(song), {})
    clues = SECTION_SEEN.pop(str(song), {})
    level, why = 0, []

    def worse(lv, text):
        nonlocal level
        level = max(level, lv)
        why.append(text)
    voters = {k: seen.get(k) for k in ("groove", "density", "vocal")}
    if seen.get("new") is not None and voters["groove"] is None:
        voters["groove"] = seen["new"]  # an older song: today's groove pick
    got = {k: float(v) for k, v in voters.items() if v is not None}
    # the band-entry finder works bar by bar and then nudges to a beat, so a beat away still counts as agreeing
    agree = sum(1 for k, v in got.items() if _same(v, t, tol) or (k == "density" and _same(v, t, 1.1 * beat))
                or (k == "vocal" and _later_one(v, t, b, tol)))
    choices = [round(float(t), 3)]
    for k, v in got.items():
        if k == "vocal" and _later_one(v, t, b, tol):
            continue  # the singer's entry agrees: it's the Section, not a Drop choice
        if all(abs(v - c) > tol for c in choices):
            choices.append(round(v, 3))
    if how.startswith("first downbeat"):
        worse(2, "Drop is a guess (no stems)")
    elif len(got) >= 2 and agree == len(got):
        pass  # every finder hears it on this beat
    elif agree >= 2:
        worse(1, f"Drop: {agree} of {len(got)} finders agree")
    elif len(got) >= 2:
        worse(2, "Drop: the finders all disagree")
    else:
        worse(1, "Drop: only one finder heard it")
    sec_choices = []
    if section is None:
        worse(1, "Section not found")
    else:
        sg = [float(v) for v in clues.values() if v is not None]
        sec_choices = [round(float(section), 3)]
        for v in sg:
            if all(abs(v - c) > tol for c in sec_choices):
                sec_choices.append(round(v, 3))
        # a clue landing whole bars after the Section agrees with it (the next change in the song)
        if len(sg) >= 2 and sum(1 for v in sg if _same(v, section, tol) or _later_one(v, section, b, tol)) < 2:
            worse(1, "Section: clues disagree")
    for f in flags or []:
        fl = f.lower()
        if any(o in fl for o in OLD_DROP_FLAGS):
            continue
        if "drop" in fl or fl.startswith("tempo"):
            worse(2, f)
        else:
            worse(1, f)
    try:
        opening = song_opening(song, b, t)
    except Exception:  # noqa: BLE001
        opening = None
    return {"pile": ["easy", "check", "hard"][level], "pile_why": why, "choices": choices[:3],
            "sec_choices": sec_choices[:3], "opening": opening}

def _chord_phase(song: Path, beats):
    """Andy 2026-12-12 06:45: chords change on the 1. Which beat of 4 the song's chord changes land on (a change =
    the beat's chord differs from the beat before and holds on the next beat), when one phase clearly beats the one
    2 beats away (the beat finder's usual half-bar mistake). None without Essentia, a tonal stem or a clear answer."""
    import numpy as np
    ton = stem_path(song, "ton")
    if not ton or not DROP_CHORD_PHASE:
        return None
    try:
        ch, t = _chord_frames(ton)
    except Exception:  # noqa: BLE001
        return None
    b = np.asarray(beats, float)
    lab = []
    for i in range(len(b) - 1):
        sel = [c for c, x in zip(ch, t) if b[i] <= x < b[i + 1]]
        lab.append(max(set(sel), key=sel.count) if sel else None)
    votes = np.zeros(4)
    for i in range(1, len(lab) - 1):
        if lab[i] and lab[i - 1] and lab[i] != lab[i - 1] and lab[i + 1] == lab[i]:
            votes[i % 4] += 1
    p = int(np.argmax(votes))
    return p if votes[p] >= 8 and votes[p] >= 1.4 * votes[(p + 2) % 4] else None

def _chords_fn(song: Path):
    """Essentia's chord reader on the tonal stem (Andy 2026-12-12 06:37): returns bar_t -> (n, 24) one-hot of each
    bar's majority chord (root * 2 + minor). None when Essentia isn't installed or there's no tonal stem."""
    ton = stem_path(song, "ton")
    if not ton:
        return None
    try:
        import essentia.standard as es
    except Exception:  # noqa: BLE001
        return None
    import numpy as np

    def fn(bar_t):
        ch, t = _chord_frames(ton)
        names = ["A", "A#", "B", "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#"]
        alias = {"Bb": "A#", "Db": "C#", "Eb": "D#", "Gb": "F#", "Ab": "G#"}
        bt = np.asarray(bar_t, float)
        out = np.zeros((len(bt) - 1, 24))
        for j in range(len(bt) - 1):
            sel = [c for c, x in zip(ch, t) if bt[j] <= x < bt[j + 1]]
            if not sel:
                continue
            c = max(set(sel), key=sel.count)
            minor = c.endswith("m")
            root = alias.get(c.rstrip("m"), c.rstrip("m"))
            if root in names:
                out[j, names.index(root) * 2 + minor] = 1
        return out
    return fn

VOX_TALK_CHECK = True

def _talking(lv, held, k):
    """The vocal that comes in at bar k is talk, not singing: in at least half of its first 4 bars where the stem is
    up, it holds notes less than 12% of the bar (Can't Get Enough's spoken intro: 3 of 4; Every Day: 1 of 4)."""
    import numpy as np
    sel = [held[j] for j in range(k, min(k + 4, len(held))) if lv[j] >= 0.3 and not np.isnan(held[j])]
    return len(sel) >= 2 and sum(1 for h in sel if h < 0.12) >= 0.5 * len(sel)

def vocal_drop(s, beats, downs, lead_beats=2.0, after=None):
    """The 1 the first SUNG vocal line lands on (Andy 2026-12-12 05:30-06:03). Only real singing counts, not ad-libs,
    shouts, sound effects or chatter: the vocal stem has to stay up (>= 0.4 of its groove level) for two bars running.
    A line that starts on beat 3 or later of the bar before lands on the next 1. None when nobody sings."""
    import numpy as np
    f = stem_path(s, "vox")
    if not f or "_Silent" in str(f.parent) or len(downs) < 3:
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
    # where the line starts: its first sound from the bar before on (a lead-in), else the bar itself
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

SECTION_BAND = "stems+chords"

def find_section(s, beats, downs, drop_t, max_bars=40):
    """The Section: the earliest of its three clues (see section_clues)."""
    cl = section_clues(s, beats, downs, drop_t, max_bars)
    c = [v for v in cl.values() if v is not None]
    try:  # ADR 0074: Andy's Section answers taught which clue to trust for this song type
        pref = (learned_for(s).get(song_opening(s, beats, drop_t)) or {}).get("section")
    except Exception:  # noqa: BLE001
        pref = None
    if pref and cl.get(pref) is not None:
        return cl[pref]
    return min(c) if c else None

SECTION_SEEN = {}

def section_clues(s, beats, downs, drop_t, max_bars=40):
    """Andy 2026-12-12 07:47: the Section marker goes on the first 1 after the Drop (bar 5 or later) where the singing
    comes in (a new sung line after the Drop, not talk) OR the band's part changes: the drum or tonal stem 6 dB up/down
    over 4 bars (the vocal has its own rule), or (stems+chords) a 4-bar chord pattern not heard in the 12 bars before
    (an ordinary progression like a blues going to the IV repeats, so it doesn't count).
    Andy 2026-12-12 18:52: the three clues vote, so each is returned on its own: {singer, band, chords} (time or None)."""
    import numpy as np
    bt = np.asarray(beats, float)
    i0 = int(np.argmin(abs(bt - drop_t)))
    bars = [float(bt[i0 + 4 * j]) for j in range(max_bars + 1) if i0 + 4 * j < len(bt)]
    out = {"singer": None, "band": None, "chords": None}
    if len(bars) >= 6:
        vt = vocal_drop(s, beats, bars, after=bars[4] if len(bars) > 4 else drop_t)  # on the Drop's own bar lines, bar 5 on
        if vt is not None and vt > drop_t + 1.0:
            out["singer"] = float(vt)
    if len(bars) >= 9 and SECTION_BAND != "off":
        bt_ = np.asarray(bars)
        fs = [f for t in ("drm", "ton") if (f := stem_path(s, t)) and "_Silent" not in str(f.parent)]
        L = 20 * np.log10(np.clip(np.vstack([_hear().levels(f, bt_) for f in fs]), 1e-3, None)) if fs else None
        C = None
        if SECTION_BAND == "stems+chords":
            cf = _chords_fn(s)
            try:
                C = np.asarray(cf(bt_), float) if cf else None
            except Exception:  # noqa: BLE001
                C = None
        n = len(bars) - 1
        for j in range(4, n - 3):  # bar j+1 (1-based); the earliest is bar 5
            parts = float(np.max(np.abs(L[:, j - 4:j].mean(axis=1) - L[:, j:j + 4].mean(axis=1)))) / 6 if L is not None else 0.0
            chord = 0.0
            if C is not None and j >= 8:
                cb = C[j:j + 4]
                if cb.sum():  # new pattern: differs from every 4-bar window in the 12 bars before
                    best = max((float(np.minimum(C[i:i + 4].sum(axis=0), cb.sum(axis=0)).sum()) for i in range(max(0, j - 12), j - 3)), default=0.0)
                    chord = (4 - best) / 4 / 0.5  # 1.0 = half of the new 4 bars' chords not in any earlier 4 bars
            if parts >= 1.0 and out["band"] is None:
                out["band"] = float(bars[j])
            if chord >= 1.0 and out["chords"] is None:
                out["chords"] = float(bars[j])
            if out["band"] is not None and (out["chords"] is not None or C is None):
                break
    SECTION_SEEN[str(s)] = dict(out)
    return out

def straight_before_drop(beats, drop_t, tol=0.2):
    """When the beats before the Drop wander (a gap more than tol off the groove's beat, e.g. Love and Happiness at
    11 s), the intro gets a straight grid at the groove's tempo counted back from the Drop. Returns (beats, downs) or
    None when the intro already sits on a steady beat."""
    import numpy as np
    b = np.asarray(beats, float)
    i0 = int(np.argmin(abs(b - drop_t)))
    if i0 < 2 or len(b) - i0 < 9:
        return None
    P = float(np.median(np.diff(b[i0:i0 + 17])))
    g = np.diff(b[:i0 + 1])
    if not len(g) or float(np.max(np.abs(g / P - 1))) <= tol:
        return None
    n = int((b[i0] - max(0.0, b[0] - P)) / P)
    n = min(n, int(b[i0] / P))
    pre = b[i0] - P * np.arange(n, 0, -1)
    nb = np.r_[pre[pre >= 0], b[i0:]]
    k = int(np.argmin(abs(nb - drop_t)))
    return nb, nb[k % 4::4]

PICKUP_FROM = 2.5

def _intro_full_kit(s, bt, ig, it, frac=0.5):
    """Andy 2026-12-12 05:15: an Intro is a steady groove or chord progression (the groove finder already found a
    pattern that repeats) WITHOUT the full drum kit; a fill doesn't count. Full kit on a bar = the drum stem at >= half
    its groove level with both kick (< 150 Hz) and snare/claps (1.5-6 kHz) at >= 0.4 of theirs. The last bar before
    the Drop is left out (that's where fills sit). Returns why there's no Intro, or "" when the Intro stands."""
    import numpy as np
    f = stem_path(s, "drm")
    if not f:
        return ""
    aps = _aps()
    ph = it % 4
    bars = bt[ph::4]
    j0, jd = (ig - ph) // 4, (it - ph) // 4
    look = list(range(max(0, j0), max(0, jd - 1)))  # intro bars, minus the bar before the Drop
    if not look or len(bars) < 3:
        return ""
    drm = _hear().levels(f, bars)
    kick = _hear().levels(f, bars, (20, 150))
    snr = _hear().levels(f, bars, (1500, 6000))
    full = [(drm[j] >= frac) and (kick[j] >= 0.4) and (snr[j] >= 0.4) for j in look if j < len(drm)]
    n = int(sum(full))
    if full and n >= max(1, len(full) / 2):
        return f"the full drum kit plays on {n} of {len(full)} bars before the Drop"
    return ""
