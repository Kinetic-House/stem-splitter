"""Drum reader (Andy 2026-12-14): kick / snare / hat hit times in a song's main groove, for testing and training.

Reads only the main-groove window (by default 8 bars from The One) of the drum stem, on demand, and only for songs
that need it (needed()). No marker finder reads it. Results are cached in the song's notebook under
"drum_hits:<source>" together with the window they cover.

Sources: adtof (ADTOF drum transcription, run in its own venv as a subprocess; licence CC BY-NC-SA, personal use),
sorter (the cheap per-song sorter: v1 kick / hat, v2 snare from where hits repeat in the bar),
larsnet (hit picking on the lab's LarsNet loudness envelopes). Times are seconds on the song file (the drum stem
lines up with the full song, as everywhere else in the app).
"""
from __future__ import annotations

import json
import subprocess
from math import gcd
from pathlib import Path

import numpy as np

import engine as E

SOURCES = ("adtof", "sorter", "larsnet")
KEY = "drum_hits:"
LAB = Path.home() / "Documents" / "Stem Extractor" / "scoreboard-test"
DEFAULTS = {"adtofVenv": str(LAB / "adtof" / ".venv"), "larsnetDir": str(LAB / "larsnet")}
_warned: set = set()


def _setting(k: str) -> str:
    return E.settings().get(k) or DEFAULTS[k]


def _warn_once(k: str, msg: str):
    if k not in _warned:
        _warned.add(k)
        E._log(msg)


def _song(rel) -> Path:
    return E.rel_to_path(rel) if isinstance(rel, str) else Path(rel)


def _drum_stem(song: Path) -> Path | None:
    drm = E.stem_path(song, "drm")
    return None if not drm or "Silent stems" in str(drm.parent) else drm


# ---------- does this song need it? (the lab's cheap gate, commit 7e72359) ----------
def needed(rel) -> tuple[bool, str]:
    """True only when the song has a drum groove, its One has no clear snare on 2 and 4 yet, and the band gets
    fuller within 16 bars after the One (37 of 79 board songs in the lab, with the lab's One)."""
    song = _song(rel)
    if not _drum_stem(song):
        return False, "no drum stem"
    g = (E.mark_of(song) or {}).get("drop")
    if g is None:
        return False, "no One"
    import parts as PT
    b, d, _ = E.beats_for(song)
    b, d = np.asarray(b, float), np.asarray(d, float)
    if len(b) < 24:
        return False, "too few beats"
    n = E.bar_len(song)
    F = PT.bar_features(song, b, float(d[0]) if len(d) else float(b[0]))
    if F is None:
        return False, "no bars"
    sn = np.asarray(E._beat_levels(song, b)["snare"], float)
    if "lv_drm" not in F:
        return False, "no drum levels"
    t, ld = np.asarray(F["t"], float), np.asarray(F["lv_drm"], float)
    lt = np.asarray(F.get("lv_ton", ld), float)  # no tonal stem: the drums alone (as in the lab)
    m = min(len(t), len(ld), len(lt))
    t, ld, lt = t[:m], ld[:m], lt[:m]
    if not m or np.percentile(ld, 75) < -15:
        return False, "no drum groove"
    k = int(np.argmin(abs(t - g)))
    bi = [int(np.argmin(abs(b - x))) for x in t[k:k + 4]]
    BB = np.array([(np.mean(sn[[i + 1, i + 3]]), np.mean(sn[[i, i + 2]])) if i + n <= len(sn) and n >= 4 else (0, 0) for i in bi])
    if len(BB) and BB[:, 0].mean() >= 0.5 and BB[:, 0].mean() >= 1.2 * max(BB[:, 1].mean(), 1e-3):
        return False, "clear backbeat at the One"
    lv = (ld + lt) / 2
    if any(lv[j:j + 4].mean() - lv[k:j].mean() >= 1 for j in range(k + 1, min(m - 3, k + 17))):
        return True, "band gets fuller after the One"
    return False, "band never gets fuller"


# ---------- the main-groove window ----------
def window(song: Path, start: float | None = None, bars: int = 8):
    """(start, end) in seconds: `bars` bars from `start` (default The One), counted on the song's beats."""
    if start is None:
        start = (E.mark_of(song) or {}).get("drop")
    if start is None:
        return None
    try:
        b = np.asarray(E.beats_for(song)[0], float)
        n = E.bar_len(song)
    except Exception:  # noqa: BLE001
        return None
    if len(b) < 2:
        return None
    k = int(np.argmin(abs(b - start)))
    j = k + bars * n
    end = float(b[j]) if j < len(b) else float(start + bars * n * np.median(np.diff(b)))
    return round(float(start), 3), round(end, 3)


# ---------- the reader ----------
def hits(rel, source: str = "adtof", start: float | None = None, bars: int = 8, force: bool = False) -> dict | None:
    """{"kick", "snare", "hat": [seconds], optional "tom"/"cymbal", "source", "level_boost_db", "window": [a, b]} for
    the main-groove window, or None (no drum stem, no window, the reader isn't installed, or not needed).
    force=True (tests, training) skips the needed() check."""
    if source not in SOURCES:
        raise ValueError(f"unknown drum source {source!r}")
    song = _song(rel)
    w = window(song, start, bars)
    if w is None:
        return None
    got = (E.mark_of(song) or {}).get(KEY + source)
    if got and got.get("window") == list(w):
        return got
    if not force:
        ok, why = needed(song)
        if not ok:
            _warn_once("skip " + str(song), f"{song.name}: drum reader not run ({why}: not needed)")
            return None
    drm = _drum_stem(song)
    if not drm:
        return None
    try:
        out = {"adtof": _adtof, "sorter": _sorter, "larsnet": _larsnet}[source](song, drm, *w)
    except Exception as e:  # noqa: BLE001
        _warn_once("err " + source, f"drum reader ({source}) failed on {song.name}: {e}")
        return None
    if out is None:
        return None
    a, z = w
    res = {k: [round(float(x), 3) for x in v if a - 0.02 <= x < z] for k, v in out.items() if k != "level_boost_db"}
    res.update(source=source, level_boost_db=round(float(out.get("level_boost_db", 0.0)), 1), window=list(w))
    E.save_mark(song, **{KEY + source: res})
    return res


def _adtof(song: Path, drm: Path, a: float, z: float):
    py = Path(_setting("adtofVenv")) / "bin" / "python"
    if not py.exists():
        _warn_once("venv", f"drum reader: ADTOF venv not found at {py.parent.parent} (set adtofVenv); skipped")
        return None
    r = subprocess.run([str(py), str(Path(__file__).with_name("drums_adtof.py")), str(drm), str(a), str(z)],
                       capture_output=True, text=True, timeout=600)
    if r.returncode:
        raise RuntimeError((r.stderr or "").strip()[-300:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def _larsnet(song: Path, drm: Path, a: float, z: float):
    f = Path(_setting("larsnetDir")) / (song.stem + ".npz")
    if not f.exists():
        return None
    e = np.load(f)
    return {"kick": _env_onsets(e["kick"]), "snare": _env_onsets(e["snare"]), "hat": _env_onsets(e["hihat"])}


def _env_onsets(env, rise_db: float = 4.0, floor_db: float = -24.0, fps: int = 100) -> list:
    """Hit times from a 100 fps loudness envelope: a rise of >= rise_db over 30 ms to a level near the stem's loud hits."""
    db = 20 * np.log10(np.asarray(env, float) + 1e-6)
    ref = np.percentile(db, 95)
    rise = db - np.minimum.reduce([np.roll(db, k) for k in (1, 2, 3)])
    rise[:3] = 0
    out, last = [], -10
    for i in range(3, len(db) - 3):
        if rise[i] >= rise_db and rise[i - 1] < rise_db and db[i:i + 4].max() >= ref + floor_db and i - last >= 5:
            out.append(i / fps)
            last = i
    return out


def flux_hits(f, sr: int = 22050, hop: int = 128, delta: float = 0.07, back: int = 2, lead: int = 1024, band=None) -> list:
    """Hit times (s) found by spectral flux on the Drums stem file, for the warp strip. Unlike a loudness envelope it sees a
    hihat sitting on a bed of steady hats: a hit is a jump in how much NEW energy shows up across 48 sound bands.
    Same recipe as librosa's onset_detect (normalised flux, picked where it is the local max and clearly over its
    surroundings), each hit moved back to the start of its rise. band=(lo, hi, n): only n bands between lo and hi Hz
    (the low end of the Tonal stem: bass notes and guitar strums, Andy's warp rule Dec 18)."""
    import soundfile as sf
    from scipy.signal import resample_poly, stft
    x, r = sf.read(str(f), dtype="float32", always_2d=True)
    x = x.mean(1)
    if r != sr:
        g = gcd(sr, int(r))
        x = resample_poly(x, sr // g, int(r) // g).astype(np.float32)
    if len(x) < 4096:
        return []
    fr, _, Z = stft(x, sr, nperseg=1024, noverlap=1024 - hop, boundary=None)
    P = np.abs(Z) ** 2
    edges = np.geomspace(60, 10000, 49) if band is None else np.geomspace(band[0], band[1], int(band[2]) + 1)
    B = np.array([P[(fr >= a) & (fr < b)].sum(0) for a, b in zip(edges[:-1], edges[1:])])
    L = 10 * np.log10(B + 1e-10)
    L = np.maximum(L, L.max() - 80)  # nothing below 80 dB under the loudest bit
    fl = np.r_[0, np.maximum(L[:, 1:] - L[:, :-1], 0).mean(0)]
    fl = fl - fl.min()
    if fl.max() <= 0:
        return []
    fl = fl / fl.max()
    fps = sr / hop
    pm, pa, wait = int(0.03 * fps) + 1, int(0.1 * fps), int(0.03 * fps)
    c = np.cumsum(np.r_[0, fl])
    out, last = [], -10 ** 6
    for i in range(1, len(fl)):
        lo = max(0, i - pm)
        if fl[i] < fl[lo:i + 1].max() - 1e-12:
            continue
        a, z = max(0, i - pa), min(len(fl), i + pa + 1)
        if fl[i] < (c[z] - c[a]) / (z - a) + delta or i - last <= wait:
            continue
        j = i
        while j > 0 and i - j < back and fl[j - 1] < fl[j]:  # back to where the rise began (a few frames at most)
            j -= 1
        out.append(j)
        last = i
    ts = [(j * hop + lead) / sr for j in out]  # lead = the right edge of the frame window, where a hit first shows
    return [round(t, 3) for t in to_attacks(x, sr, ts)]


def to_attacks(x, sr: int, ts, before: float = 0.015, after: float = 0.05, drop_db: float = 15.0) -> list:
    """Each flux hit moved onto its transient (Andy 06:00 Dec 21: "the hits could be tighter to the transients"). Flux
    frames see a hit 10-15 ms before its sound jumps up; this finds the first millisecond whose peak level gets within
    `drop_db` of the hit's own loudest bit (looked for up to `after` s on, never past the next hit). Where nothing
    rises clearly (a soft swell) the hit stays where flux put it."""
    a = np.abs(np.asarray(x, dtype=np.float32))
    w = max(1, int(sr * 0.001))
    out = []
    for k, t in enumerate(ts):
        nxt = ts[k + 1] - 0.005 if k + 1 < len(ts) else t + after
        i0, i1 = max(0, int((t - before) * sr)), min(len(a), int(min(t + after, max(nxt, t + 0.01)) * sr))
        n = (i1 - i0) // w
        if n < 3:
            out.append(t)
            continue
        pk = a[i0:i0 + n * w].reshape(n, w).max(1)
        db = 20 * np.log10(pk + 1e-9)
        top = int(np.argmax(db))
        if db[top] - db[:max(1, top)].min() < 6:  # no clear jump: keep flux's time
            out.append(t)
            continue
        hit = int(np.argmax(db[:top + 1] >= db[top] - drop_db))
        out.append((i0 + hit * w) / sr)
    return out


# ---------- the cheap sorter (lab hits14 v1 + v2, on the window only) ----------
SR, HOP = 22050, 256
EDGES = np.geomspace(40, 11000, 17)


def _sorter(song: Path, drm: Path, a: float, z: float):
    import soundfile as sf
    from scipy.signal import find_peaks, resample_poly, stft
    info = sf.info(str(drm))
    pad = 0.5
    i0 = max(0, int((a - pad) * info.samplerate))
    x, sr = sf.read(str(drm), start=i0, stop=int((z + pad) * info.samplerate), dtype="float32", always_2d=True)
    x = x.mean(1)
    if sr != SR:
        g = gcd(SR, sr)
        x = resample_poly(x, SR // g, sr // g)
    off = i0 / info.samplerate
    f, _, Z = stft(x, SR, nperseg=1024, noverlap=1024 - HOP, boundary=None)
    M = np.abs(Z) ** 2
    L = np.log1p(np.abs(Z))
    flux = np.r_[0, np.maximum(L[:, 1:] - L[:, :-1], 0).sum(0)]
    fps = SR / HOP
    band = lambda lo, hi: M[(f >= lo) & (f < hi)].sum(0)  # noqa: E731
    lo, mid, hi = band(30, 150), band(150, 1000), band(3000, 11000)
    B = np.array([M[(f >= p) & (f < q)].sum(0) for p, q in zip(EDGES[:-1], EDGES[1:])])
    pk, _ = find_peaks(flux, height=np.percentile(flux, 70), distance=int(0.04 * fps))
    w, w2, late = int(0.03 * fps), int(0.04 * fps), slice(int(0.07 * fps), int(0.14 * fps))
    H, V = [], []
    for p in pk:
        if p + late.stop >= M.shape[1]:
            break
        el, em, eh = lo[p:p + w].sum(), mid[p:p + w].sum(), hi[p:p + w].sum()
        tot = el + em + eh + 1e-12
        ring = hi[p + late.start:p + late.stop].mean() / (hi[p:p + w].mean() + 1e-12)
        H.append((p / fps + off, el / tot, em / tot, eh / tot, ring, tot))
        e = B[:, p:p + w2].sum(1) + 1e-10
        s = np.log(e)
        V.append(np.r_[s - s.mean(), np.log(B[8:, p + late.start:p + late.stop].mean() / (B[8:, p:p + w2].mean() + 1e-12) + 1e-6)])
    if len(H) < 16:
        return None
    t, ls, ms, hs, ring, e = np.array(H).T
    V = np.array(V)
    le = np.log10(e)
    loud = le >= np.percentile(le, 30)

    def split(v):  # 2-group split from what most of the window does
        v = np.sort(v)
        best = (None, -1)
        for q in np.linspace(0.15, 0.85, 29):
            c = np.quantile(v, q)
            p_, q_ = v[v < c], v[v >= c]
            if len(p_) >= 5 and len(q_) >= 5:
                sc = (p_.mean() - q_.mean()) ** 2 * len(p_) * len(q_) / len(v) ** 2
                if sc > best[1]:
                    best = (c, sc)
        return best[0]
    body = ms / (ls + ms + 1e-9)
    k_th, b_th, h_th = split(ls[loud]), split(body[loud]), split(hs[loud])
    if k_th is None or b_th is None or h_th is None:
        return None
    kick = loud & (ls >= k_th) & (ls > ms)
    snare = loud & ~kick & (body >= b_th) & (hs >= np.quantile(hs[loud], 0.25))
    hat = (hs >= h_th) & ((body < b_th) | (ring < 0.5)) & ~kick
    # v2 snare: hits on 2 and 4 against hits on 1 and 3 give this song's snare direction
    b = np.asarray(E.beats_for(song)[0], float)
    k0 = int(np.argmin(abs(b - a)))
    bb = b[k0:k0 + 33]
    pos = np.arange(len(bb)) % 4
    near = [np.where((t >= x - 0.04) & (t <= x + 0.06))[0] for x in bb]
    lou = np.array([i[np.argmax(le[i])] if len(i) else -1 for i in near])
    A = np.array([lou[j] for j in range(len(bb)) if pos[j] in (1, 3) and lou[j] >= 0], int)
    Bq = np.array([lou[j] for j in range(len(bb)) if pos[j] in (0, 2) and lou[j] >= 0], int)
    if E.bar_len(song) == 4 and len(A) >= 8 and len(Bq) >= 8:
        u = V[A].mean(0) - V[Bq].mean(0)
        u /= np.linalg.norm(u) + 1e-9
        sa, sb = np.median(V[A] @ u), np.median(V[Bq] @ u)
        sc = (V @ u - sb) / (sa - sb + 1e-9)
        snare = (sc >= 0.5) & (le >= np.percentile(le[A], 20))
    return {"kick": t[kick].tolist(), "snare": t[snare].tolist(), "hat": t[hat].tolist()}
