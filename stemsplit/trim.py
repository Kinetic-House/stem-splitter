"""Stage 4: per-stem silence strip (ADR 0006).

Each stem is trimmed on its own: audio before the first sample above the
threshold and after the last one is removed. Nothing inside is touched.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

DEFAULT_THRESHOLD_DB = -20.0
DEFAULT_FADE_MS = 5.0


@dataclass
class TrimResult:
    audio: np.ndarray | None  # (samples, channels) float32, or None if the stem is silent
    start: int  # samples removed from the start
    end: int  # samples removed from the end


def trim_silence(
    audio: np.ndarray,
    sample_rate: int,
    threshold_db: float = DEFAULT_THRESHOLD_DB,
    fade_ms: float = DEFAULT_FADE_MS,
) -> TrimResult:
    """Trim leading/trailing audio whose peak is below ``threshold_db`` dBFS.

    ``audio`` is (samples, channels). Returns None audio when nothing exceeds the
    threshold, so the caller can flag the stem instead of writing an empty file.
    """
    if audio.ndim == 1:
        audio = audio[:, None]
    threshold = 10.0 ** (threshold_db / 20.0)
    loud = np.flatnonzero(np.max(np.abs(audio), axis=1) > threshold)
    total = audio.shape[0]
    if loud.size == 0:
        return TrimResult(None, total, 0)
    first, last = int(loud[0]), int(loud[-1]) + 1
    out = audio[first:last].astype(np.float32, copy=True)
    fade = min(int(sample_rate * fade_ms / 1000.0), out.shape[0] // 2)
    if fade > 1:
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)[:, None]
        if first > 0:
            out[:fade] *= ramp
        if last < total:
            out[-fade:] *= ramp[::-1]
    return TrimResult(out, first, total - last)
