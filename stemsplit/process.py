"""Turn one track into trimmed stems. Shared by the Modal worker and local runs.

Output format (ADR 0018): MP3 320 kbps by default; FLAC (24-bit) still available.
"""

from __future__ import annotations

import io
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf

from .separate import Separator, decode_audio
from .trim import DEFAULT_FADE_MS, DEFAULT_THRESHOLD_DB, trim_silence

FORMATS = ("source", "mp3", "flac", "wav", "aiff")
DEFAULT_FORMAT = "mp3"
# "source": stems keep the song's file type. Lossy types MP3 cannot keep (m4a, ogg...) go to lossless FLAC.
_SOURCE = {".mp3": "mp3", ".flac": "flac", ".wav": "wav", ".aif": "aiff", ".aiff": "aiff"}


def output_format(fmt: str, suffix: str) -> str:
    return _SOURCE.get(suffix.lower(), "flac") if fmt == "source" else fmt


@dataclass
class TrackResult:
    audio: dict[str, bytes] = field(default_factory=dict)  # label -> encoded bytes
    ext: str = DEFAULT_FORMAT
    trims: dict[str, tuple[int, int]] = field(default_factory=dict)  # label -> (start, end) samples removed
    silent: list[str] = field(default_factory=list)  # stems with nothing above the threshold
    silent_audio: dict[str, bytes] = field(default_factory=dict)  # untrimmed silent stems, kept for a listen (ADR 0024)
    sample_rate: int = 44100


def encode_flac(audio: np.ndarray, sample_rate: int, container: str = "FLAC") -> bytes:
    buf = io.BytesIO()
    sf.write(buf, np.clip(audio, -1.0, 1.0), sample_rate, format=container, subtype="PCM_24")
    return buf.getvalue()


def encode_mp3(audio: np.ndarray, sample_rate: int, bitrate: str = "320k") -> bytes:
    """MP3 via ffmpeg/LAME. Temp files, not pipes (pipes deadlocked inside Modal)."""
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / "in.wav", Path(tmp) / "out.mp3"
        sf.write(src, np.clip(audio, -1.0, 1.0), sample_rate, subtype="FLOAT")
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(src), "-codec:a", "libmp3lame", "-b:a", bitrate, str(dst)]
        proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=300, check=False)
        if proc.returncode != 0 or not dst.exists():
            raise RuntimeError(f"ffmpeg could not encode MP3: {proc.stderr.decode(errors='replace')[:300]}")
        return dst.read_bytes()


def encode(audio: np.ndarray, sample_rate: int, fmt: str) -> bytes:
    if fmt == "mp3":
        return encode_mp3(audio, sample_rate)
    if fmt in ("flac", "wav", "aiff"):  # all 24-bit
        return encode_flac(audio, sample_rate, fmt.upper())
    raise ValueError(f"unknown format {fmt!r}; use one of {FORMATS}")


def process_track(
    separator: Separator,
    audio_bytes: bytes,
    threshold_db: float = DEFAULT_THRESHOLD_DB,
    fmt: str = DEFAULT_FORMAT,
    suffix: str = "",
    recipes: dict | None = None,
    fade_ms: float = DEFAULT_FADE_MS,
    keep_silent: bool = False,
    trim: bool = True,
) -> TrackResult:
    """``trim=False`` (warp-first order, ADR 0035/0036): stems keep the full track's length so its warp
    markers fit them; silence is cut later on the Mac, after warping. Silent stems are still flagged."""
    sr = separator.ckpt.sample_rate
    mix = decode_audio(audio_bytes, sr, suffix)
    stems = separator.separate(mix, recipes)
    fmt = output_format(fmt, suffix)
    result = TrackResult(ext=fmt, sample_rate=sr)
    for label, audio in stems.items():
        t = trim_silence(audio, sr, threshold_db, fade_ms)
        if t.audio is not None and not trim:
            result.audio[label] = encode(audio, sr, fmt)
            continue
        result.trims[label] = (t.start, t.end)
        if t.audio is None:
            result.silent.append(label)
            if keep_silent:
                result.silent_audio[label] = encode(audio, sr, fmt)
            continue
        result.audio[label] = encode(t.audio, sr, fmt)
    return result
