"""Is a "lossless" download really lossless? (Andy's grill, Dec 23 2026: files that fail go to Stem App/Problems/Not lossless.)

A FLAC made from an MP3 keeps the MP3's missing top end: everything above a cutoff (about 16 kHz for 128 kbps, 19-20 kHz
for 256-320 kbps) is cut off like a wall. Real recordings roll off gradually, even old ones with little top end, so the
test looks for that wall: a level that drops 30 dB or more within about a kHz, below 20.5 kHz.
"""
from __future__ import annotations

from pathlib import Path

LOSSLESS = {".flac", ".wav", ".aif", ".aiff", ".alac"}
WALL_DB = 30.0  # how far the level falls across the cutoff
TOP_HZ = 20800.0  # a cutoff above this is normal for any real recording


def check(path: str | Path, seconds: float = 30.0) -> dict:
    """{"ok": bool, "cutoff": Hz or None, "drop": dB}. Files that don't claim to be lossless, or can't be read, pass
    (filing's own checks catch damaged files)."""
    p = Path(path)
    if p.suffix.lower() not in LOSSLESS:
        return {"ok": True, "cutoff": None, "drop": 0.0, "why": "not a lossless file type"}
    try:
        import numpy as np
        import soundfile as sf
        info = sf.info(str(p))
        sr = info.samplerate
        if sr < 44100:
            return {"ok": True, "cutoff": None, "drop": 0.0, "why": "low sample rate"}
        n = int(min(info.frames, seconds * sr))
        start = max(0, (info.frames - n) // 2)
        x, _ = sf.read(str(p), start=start, frames=n, dtype="float32", always_2d=True)
    except Exception as e:  # noqa: BLE001
        return {"ok": True, "cutoff": None, "drop": 0.0, "why": f"unreadable ({str(e)[:60]})"}
    return check_samples(x.mean(axis=1), sr)


def check_samples(mono, sr: int) -> dict:
    import numpy as np
    w = 4096
    if len(mono) < w * 4:
        return {"ok": True, "cutoff": None, "drop": 0.0, "why": "too short"}
    hops = range(0, len(mono) - w, w)
    win = np.hanning(w).astype("float32")
    acc = np.zeros(w // 2 + 1)
    for i in hops:
        acc += np.abs(np.fft.rfft(mono[i:i + w] * win)) ** 2
    db = 10 * np.log10(acc / len(hops) + 1e-20)
    f = np.fft.rfftfreq(w, 1 / sr)
    # the wall: the biggest step down from one side of a frequency to the other, between 11 kHz and the top. Measured
    # relative to the sound beside it, so dither or a little noise above an MP3's cutoff doesn't hide it.
    hi = min(sr / 2 - 300, 21800.0)
    best, cut = 0.0, None
    for c in np.arange(11000.0, hi - 600, 50.0):
        below = db[(f > c - 1200) & (f < c - 250)]
        above = db[(f > c + 250) & (f < min(c + 1200, hi + 300))]
        if len(below) and len(above):
            d = float(np.median(below) - np.median(above))
            if d > best:
                best, cut = d, float(c)
    if cut is None:
        return {"ok": True, "cutoff": None, "drop": 0.0, "why": "no top end to judge"}
    ok = best < WALL_DB or cut >= TOP_HZ
    return {"ok": ok, "cutoff": cut, "drop": round(best, 1)}
