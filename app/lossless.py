"""Is a "lossless" download really lossless? (Andy's grill, Dec 23 2026: files that fail go to Stem App/Problems/Not lossless.)

A FLAC made from an MP3 keeps the MP3's missing top end: everything above a cutoff (about 16 kHz for 128 kbps, 19-20 kHz
for 256-320 kbps) is cut off like a wall. Real recordings roll off gradually, even old ones with little top end, so the
test looks for that wall: a level that drops 30 dB or more within about a kHz, below 20.5 kHz.

Andy's grill Dec 23 22:47 UTC: the wall alone isn't enough to throw a song out (a mastering filter or an old tape can
make one too). The second test is the FLICKER an MP3 leaves just under its cutoff: the encoder switches that top band
on and off from one short frame to the next and leaves holes in it, where a real recording's top end is steady. Both
must agree before a song is Not lossless; a wall alone keeps the song with a small "maybe MP3" mark.
Tried on a real Sam Cooke FLAC and the same song through LAME at 128/192/256/320 and V0: the real one scores 0.4,
the MP3s 1.4 (320) to 20 (128).
"""
from __future__ import annotations

from pathlib import Path

LOSSLESS = {".flac", ".wav", ".aif", ".aiff", ".alac"}
WALL_DB = 30.0  # how far the level falls across the cutoff
TOP_HZ = 20800.0  # a cutoff above this is normal for any real recording
HOLES = 0.006  # share of the band under the cutoff that is near-silent holes (real ~0.002, MP3 320 0.008+)
OFF = 0.008    # share of loud frames where that band switches off (real ~0, MP3 320 0.014+)


def check(path: str | Path, seconds: float = 30.0) -> dict:
    """{"ok": bool, "maybe": bool, "cutoff": Hz or None, "drop": dB, "flicker": score}. ok False = wall AND flicker
    (Not lossless); maybe True = a wall alone (kept, marked). Files that don't claim to be lossless, or can't be read,
    pass (filing's own checks catch damaged files)."""
    p = Path(path)
    if p.suffix.lower() not in LOSSLESS:
        return {"ok": True, "cutoff": None, "drop": 0.0, "why": "not a lossless file type"}
    try:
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
        return {"ok": True, "maybe": False, "cutoff": None, "drop": 0.0, "why": "too short"}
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
        return {"ok": True, "maybe": False, "cutoff": None, "drop": 0.0, "why": "no top end to judge"}
    wall = best >= WALL_DB and cut < TOP_HZ
    if not wall:
        return {"ok": True, "maybe": False, "cutoff": cut, "drop": round(best, 1)}
    fl = flicker(mono, sr, cut)
    return {"ok": fl < 1.0, "maybe": fl < 1.0, "cutoff": cut, "drop": round(best, 1), "flicker": round(fl, 2)}


def flicker(mono, sr: int, cut: float) -> float:
    """How much the 3 kHz under the cutoff flickers, in short frames (about an MP3 frame): 1.0 or more = like an MP3.
    The larger of: holes (bins 25 dB under their frame's median) / HOLES, and frames where the band drops 15 dB
    under its usual level next to the band below it / OFF. Quiet frames don't count."""
    import numpy as np
    w = 1152
    if len(mono) < w * 8:
        return 0.0
    win = np.hanning(w).astype("float32")
    fr = np.lib.stride_tricks.sliding_window_view(np.asarray(mono, "float32"), w)[::w // 2] * win
    P = np.abs(np.fft.rfft(fr, axis=1)) ** 2 + 1e-20
    f = np.fft.rfftfreq(w, 1 / sr)
    band, ref = (f > cut - 3000) & (f < cut - 200), (f > cut - 7000) & (f < cut - 3000)
    if band.sum() < 4 or ref.sum() < 4:
        return 0.0
    eb, er = 10 * np.log10(P[:, band].sum(axis=1)), 10 * np.log10(P[:, ref].sum(axis=1))
    loud = er > np.percentile(er, 90) - 30
    if loud.sum() < 20:
        return 0.0
    r = (eb - er)[loud]
    off = float(np.mean(r < np.median(r) - 15))
    B = 10 * np.log10(P[loud][:, band])
    holes = float(np.mean(B < np.median(B, axis=1, keepdims=True) - 25))
    return max(holes / HOLES, off / OFF)
