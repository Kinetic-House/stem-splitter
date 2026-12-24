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


def make(f) -> dict:
    f = Path(f)
    d = cached(f)
    if d:
        return d
    pk = None
    try:  # the listening cache already has 50 ms peaks for files the batch heard: no decode needed
        import hear
        cf = hear._cache_file(f)
        if cf.exists():
            with np.load(cf, allow_pickle=False) as z:
                if (int(z["size"]), int(z["mtime"])) == tuple(_sig(f)) and "peak" in z.files:
                    p = z["peak"].astype(np.float32)
                    n = len(p) // 2
                    pk = p[: n * 2].reshape(n, 2).max(axis=1)
    except Exception:  # noqa: BLE001
        pk = None
    if pk is None:
        import soundfile as sf
        y, sr = sf.read(str(f), dtype="float32", always_2d=True)
        a = np.abs(y).max(axis=1)
        del y
        hop = int(HOP * sr)
        n = len(a) // hop
        pk = a[: n * hop].reshape(n, hop).max(axis=1) if n else np.zeros(1, np.float32)
        dur = len(a) / sr
    else:
        dur = len(pk) * HOP
    q = np.clip(np.sqrt(np.clip(pk, 0, 1)) * 255, 0, 255).astype(np.uint8)
    d = {"sig": _sig(f), "dur": round(float(dur), 3), "hop": HOP, "pk": base64.b64encode(q.tobytes()).decode()}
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
            make(f)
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


# Andy 06:07 Dec 24 (thread "Keep playback going between preview and waveform", card "Whole outline at once"): a finer
# outline for the song view, so the whole song's shape shows the moment a song opens, while the browser is still unpacking
# the audio (about a second); it sharpens when that's done. FINE_RATE lowest/highest values a second, as signed bytes,
# kept next to the row outlines (one file per song, made once).
FINE_RATE = 200


def _fine_file(f: Path) -> Path:
    return _dir() / ("fine-" + hashlib.sha1(str(f).encode()).hexdigest()[:20] + ".json")


def fine(f) -> dict:
    f = Path(f)
    ff = _fine_file(f)
    try:
        d = json.loads(ff.read_text())
        if d.get("sig") == _sig(f):
            return d
    except Exception:  # noqa: BLE001
        pass
    import soundfile as sf
    y, sr = sf.read(str(f), dtype="float32", always_2d=True)
    hop = max(1, int(round(sr / FINE_RATE)))
    n = len(y) // hop
    dur = len(y) / sr
    if n:
        z = y[: n * hop].reshape(n, hop, y.shape[1])
        lo, hi = z.min(axis=(1, 2)), z.max(axis=(1, 2))
    else:
        lo = hi = np.zeros(1, np.float32)
    del y
    q = lambda a: np.clip(np.round(a * 127), -127, 127).astype(np.int8).tobytes()  # noqa: E731
    d = {"sig": _sig(f), "dur": round(float(dur), 3), "rate": sr / hop, "mn": base64.b64encode(q(lo)).decode(), "mx": base64.b64encode(q(hi)).decode()}
    tmp = ff.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(d))
    tmp.replace(ff)
    return d
