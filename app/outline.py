"""Tiny saved waveform outlines for the library's row strips (Andy 2026-12-12 23:26: scan songs for warp/marker
mistakes, instantly). One byte per 100 ms (peak, square-root scaled), kept in STATE/outline next to the file's
size and date, so each song is unpacked once and every later look is instant."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import threading
from collections import deque
from pathlib import Path

import numpy as np

HOP = 0.1
EXACT_HOP = 0.05
_Q: deque = deque()
_BUSY: set = set()
_LOCK = threading.Lock()
_T = {"t": None}


def _dir() -> Path:
    st = Path(os.environ.get("STEMAPP_STATE", Path.home() / "Documents" / "Stem Extractor" / "state" / "app"))
    d = st / "outline"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _file(f: Path) -> Path:
    return _dir() / (hashlib.sha1(str(f).encode()).hexdigest()[:20] + ".json")


def _sig(f: Path):
    st = f.stat()
    return [st.st_size, int(st.st_mtime)]


def cached(f) -> dict | None:
    f = Path(f)
    try:
        d = json.loads(_file(f).read_text())
        if d.get("sig") == _sig(f):
            return d
    except Exception:  # noqa: BLE001
        pass
    return None


def exact(d: dict | None) -> bool:
    """Has the true top and bottom of the wave (version 2); older outlines only had the peak."""
    return bool(d) and "lo" in d


def _q(x: np.ndarray) -> bytes:
    """-1..1 -> 0..255 (0 dB = the file's real sample value, linear, no scaling tricks)."""
    return np.clip(np.round((x + 1.0) * 127.5), 0, 255).astype(np.uint8).tobytes()


def make(f, upgrade: bool = False) -> dict:
    f = Path(f)
    d = cached(f)
    if d and (exact(d) or not upgrade):
        return d
    import soundfile as sf
    # one pass, a block at a time: the file's real lowest and highest sample in every 50 ms (all channels)
    info = sf.info(str(f))
    sr = info.samplerate
    hop = int(round(EXACT_HOP * sr))
    lo_l, hi_l, carry = [], [], None
    for blk in sf.blocks(str(f), blocksize=hop * 400, dtype="float32", always_2d=True):
        m = blk.shape[0]
        k = m // hop
        if k:
            r = blk[: k * hop].reshape(k, hop, -1)
            lo_l.append(r.min(axis=(1, 2)))
            hi_l.append(r.max(axis=(1, 2)))
        if m - k * hop:  # the short tail (end of the file)
            t = blk[k * hop:]
            lo_l.append(np.array([t.min()], np.float32))
            hi_l.append(np.array([t.max()], np.float32))
    lo = np.concatenate(lo_l) if lo_l else np.zeros(1, np.float32)
    hi = np.concatenate(hi_l) if hi_l else np.zeros(1, np.float32)
    dur = info.frames / sr
    # the old fields stay (sqrt peak per 100 ms) for the steps that find where sound starts
    pk = np.maximum(np.abs(lo), np.abs(hi))
    n2 = len(pk) // 2
    p2 = pk[: n2 * 2].reshape(n2, 2).max(axis=1) if n2 else pk[:1]
    q = np.clip(np.sqrt(np.clip(p2, 0, 1)) * 255, 0, 255).astype(np.uint8)
    d = {"sig": _sig(f), "dur": round(float(dur), 4), "hop": HOP, "pk": base64.b64encode(q.tobytes()).decode(),
         "xhop": EXACT_HOP, "lo": base64.b64encode(_q(lo)).decode(), "hi": base64.b64encode(_q(hi)).decode()}
    tmp = _file(f).with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(d))
    tmp.replace(_file(f))
    return d


def _worker():
    while True:
        with _LOCK:
            if not _Q:
                _T["t"] = None
                return
            f = _Q.popleft()
        try:
            make(f, upgrade=True)
        except Exception:  # noqa: BLE001  damaged file: the row just shows no strip
            pass
        with _LOCK:
            _BUSY.discard(str(f))


def queue(files):
    """Make these outlines in the background (one at a time, newest asks first)."""
    with _LOCK:
        for f in reversed(list(files)):
            if str(f) in _BUSY:
                continue
            _BUSY.add(str(f))
            _Q.appendleft(Path(f))
        if _T["t"] is None and _Q:
            _T["t"] = threading.Thread(target=_worker, daemon=True)
            _T["t"].start()
