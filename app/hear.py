"""What the app hears in a stem, saved once (Andy 2026-12-12 12:40: "do 1, 2 and 3").

The Drop, Section, Intro and Pickup finders all ask the same few questions of the stems: how loud is the kick, the
snare, the bass, the other instruments or the vocal between two times. Before, every question decoded the whole
stem again and filtered it (a dozen full decodes per song). Now each stem is decoded once, at half the sample rate
(the level checks only look up to 8 kHz), and its band energy is kept every 10 ms on disk. A rule change or a
re-sort then reads these small files instead of listening again.

The files sit in STATE/hear/, one per stem file, and are rebuilt by themselves when the stem changes (size or
modification time). The audio files themselves are never touched.
"""
from __future__ import annotations

import hashlib
import os
from collections import OrderedDict
from pathlib import Path

import numpy as np
import soundfile as sf

HOP = 0.01  # seconds per saved frame
PEAK_HOP = 0.05  # the start finders' 50 ms peak frames
VERSION = 1
BANDS = {  # which bands each stem type is asked about (others are added on first use)
    "drm": (None, (20, 150), (1500, 6000)),
    "ton": (None, (20, 150), (150, 8000)),
    "vox": (None,),
}
_MEM: OrderedDict = OrderedDict()  # a few stems in memory (a song asks several questions in a row)
_MEM_MAX = 8


def _dir() -> Path:
    st = Path(os.environ.get("STEMAPP_STATE", Path.home() / "Documents" / "Stem Extractor" / "state" / "app"))
    d = st / "hear"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _bkey(band) -> str:
    return "full" if not band else f"b{int(band[0])}_{int(band[1])}"


def _tag(f: Path) -> str:
    n = f.stem
    return n[n.rfind("(") + 1:-1] if n.endswith(")") and "(" in n else ""


def _cache_file(f: Path) -> Path:
    return _dir() / (hashlib.sha1(str(f).encode()).hexdigest()[:20] + ".npz")


def _fft():
    try:
        import scipy.fft as sfft
        return sfft.rfft, sfft.irfft, sfft.rfftfreq
    except Exception:  # noqa: BLE001
        return np.fft.rfft, np.fft.irfft, np.fft.rfftfreq


def _listen(f: Path, bands) -> dict:
    """Decode the stem once; band energy every 10 ms (as running sums) and 50 ms peaks."""
    try:  # inside a worker's listening, the decode the other checks share
        import engine
        y, sr = engine.read_audio(f)
    except ImportError:
        y, sr = sf.read(str(f), dtype="float32", always_2d=True)
    pk = np.abs(y).max(axis=1)
    hop = int(PEAK_HOP * sr)
    n = len(pk) // hop
    peak = (pk[: n * hop].reshape(n, hop).max(axis=1) + 1e-9).astype(np.float32)
    m = y.mean(axis=1)
    del y, pk
    if sr >= 44100 and len(m) >= 2:  # half rate: plenty for levels up to 8 kHz
        m = m[: len(m) // 2 * 2].reshape(-1, 2).mean(axis=1)
        sr = sr / 2
    out = {"peak": peak, "sr": np.float64(sr), "n": np.int64(len(m))}
    rfft, irfft, rfftfreq = _fft()
    sp = None
    edges = np.round(np.arange(0, len(m) / sr + HOP, HOP) * sr).astype(np.int64)
    edges = edges[edges <= len(m)]
    for band in bands:
        if band:
            if sp is None:
                sp = rfft(m)
                fr = rfftfreq(len(m), 1 / sr)
            s2 = sp.copy()
            s2[(fr < band[0]) | (fr > band[1])] = 0
            x = np.asarray(irfft(s2, len(m)), dtype=np.float64)
            del s2
        else:
            x = m.astype(np.float64)
        c = np.concatenate([[0.0], np.cumsum(x * x)])
        out[_bkey(band)] = c[edges]  # running energy at each 10 ms mark
        del x, c
    out["edges"] = edges
    return out


def _load(f: Path, band=None) -> dict:
    f = Path(f)
    try:
        st = f.stat()
    except FileNotFoundError:
        return _heard(f, band)
    sig = (st.st_size, int(st.st_mtime))
    key = str(f)
    d = _MEM.get(key)
    if d is not None and d["sig"] == sig and _bkey(band) in d:
        _MEM.move_to_end(key)
        return d
    cf = _cache_file(f)
    if d is None or d["sig"] != sig:
        d = None
        try:
            with np.load(cf, allow_pickle=False) as z:
                dz = {k: z[k] for k in z.files}
            if int(dz.get("version", 0)) == VERSION and (int(dz["size"]), int(dz["mtime"])) == sig:
                d = dz
        except Exception:  # noqa: BLE001  missing or half-written: listen again
            d = None
    want = set(BANDS.get(_tag(f), (None,))) | {band}
    if d is None or _bkey(band) not in d:
        have = {} if d is None else d
        new = _listen(f, [b for b in want if _bkey(b) not in have])
        d = {**have, **new, "version": np.int64(VERSION), "size": np.int64(sig[0]), "mtime": np.int64(sig[1])}
        tmp = cf.with_name(cf.stem + f".{os.getpid()}.tmp.npz")
        try:
            np.savez(tmp, **{k: v for k, v in d.items() if k != "sig"})
            tmp.replace(cf)
        except Exception:  # noqa: BLE001  a read-only state folder still works, just slower next time
            tmp.unlink(missing_ok=True)
    d["sig"] = sig
    _MEM[key] = d
    _MEM.move_to_end(key)
    while len(_MEM) > _MEM_MAX:
        _MEM.popitem(last=False)
    return d


class NotHeard(RuntimeError):
    """Something a finder wants from a file that is gone was never measured while it was on disk. A RuntimeError,
    as Essentia raises when it cannot open a file, so every caller treats it as it always did."""


def heard(f) -> bool:
    """Is there saved listening for this stem path (whether or not the file is still there)?"""
    return _cache_file(Path(f)).exists()


def _heard(f: Path, band=None) -> dict:
    """A stem that is no longer on disk (a trashed test copy): what was heard when it was. Andy's answers on those
    songs still count (scoreboard, lessons), and nothing can be listened to again, so a band never heard is an error."""
    key = str(f)
    d = _MEM.get(key)
    if d is None:
        try:
            with np.load(_cache_file(f), allow_pickle=False) as z:
                d = {k: z[k] for k in z.files}
        except Exception:  # noqa: BLE001
            raise FileNotFoundError(f"{f.name}: not on disk and never heard") from None
        if int(d.get("version", 0)) != VERSION:
            raise FileNotFoundError(f"{f.name}: not on disk, heard with an older listener")
        d["sig"] = None
    if _bkey(band) not in d:
        raise FileNotFoundError(f"{f.name}: not on disk, {_bkey(band)} never heard")
    _MEM[key] = d
    _MEM.move_to_end(key)
    while len(_MEM) > _MEM_MAX:
        _MEM.popitem(last=False)
    return d


def levels(f, bars, band=None):
    """Per-span RMS of a stem between consecutive times in `bars` (optionally band-limited), relative to the
    stem's own groove level (median of its louder half of spans). Same answer as app_steps.stem_bar_levels,
    from the saved energy instead of a fresh decode."""
    d = _load(Path(f), band)
    c, sr = d[_bkey(band)], float(d["sr"])
    edges = d["edges"]
    t = np.asarray(bars, float)
    i = np.clip(np.round(t / HOP).astype(int), 0, len(c) - 1)
    e = c[i[1:]] - c[i[:-1]]
    cnt = (edges[i[1:]] - edges[i[:-1]]).astype(float)
    lv = np.where(cnt > 0, np.sqrt(np.maximum(e, 0) / np.maximum(cnt, 1)), 0.0)
    if not len(lv):
        return lv
    ref = float(np.median(lv[lv >= np.median(lv)])) or 1e-9
    return lv / ref


def env(f, band=None):
    """The stem's level every 10 ms (for how the beat is split: swing, triplets)."""
    d = _load(Path(f), band)
    c, edges = d[_bkey(band)], d["edges"]
    return np.sqrt(np.maximum(np.diff(c), 0) / np.maximum(np.diff(edges), 1))


def peak50(f):
    """The stem's peak in each 50 ms frame (for where a part starts)."""
    return _load(Path(f))["peak"].astype(float)


