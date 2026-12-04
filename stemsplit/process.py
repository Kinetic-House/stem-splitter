"""Turn one track into trimmed FLAC stems. Shared by the Modal worker and local runs."""

from __future__ import annotations

import io
from dataclasses import dataclass, field

import numpy as np
import soundfile as sf

from .separate import Separator, decode_audio
from .trim import DEFAULT_THRESHOLD_DB, trim_silence


@dataclass
class TrackResult:
    flac: dict[str, bytes] = field(default_factory=dict)  # label -> FLAC bytes
    trims: dict[str, tuple[int, int]] = field(default_factory=dict)  # label -> (start, end) samples removed
    silent: list[str] = field(default_factory=list)  # stems with nothing above the threshold
    sample_rate: int = 44100


def encode_flac(audio: np.ndarray, sample_rate: int) -> bytes:
    buf = io.BytesIO()
    sf.write(buf, np.clip(audio, -1.0, 1.0), sample_rate, format="FLAC", subtype="PCM_24")
    return buf.getvalue()


def process_track(separator: Separator, audio_bytes: bytes, threshold_db: float = DEFAULT_THRESHOLD_DB) -> TrackResult:
    sr = separator.ckpt.sample_rate
    mix = decode_audio(audio_bytes, sr)
    stems = separator.separate(mix)
    result = TrackResult(sample_rate=sr)
    for label, audio in stems.items():
        t = trim_silence(audio, sr, threshold_db)
        result.trims[label] = (t.start, t.end)
        if t.audio is None:
            result.silent.append(label)
            continue
        result.flac[label] = encode_flac(t.audio, sr)
    return result
