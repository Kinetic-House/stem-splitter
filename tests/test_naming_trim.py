from pathlib import Path

import numpy as np
import pytest

from stemsplit.naming import stem_filename, unique_path
from stemsplit.trim import trim_silence


def test_stem_filename_uses_mik_name_verbatim():
    src = Path("/music/Bm - 120 - Sade - Sweetest Taboo.mp3")
    assert stem_filename("vocals", src) == "vocals Bm - 120 - Sade - Sweetest Taboo.mp3"
    assert stem_filename("tonal", src, "flac") == "tonal Bm - 120 - Sade - Sweetest Taboo.flac"
    with pytest.raises(ValueError):
        stem_filename("bass", src)


def test_unique_path(tmp_path: Path):
    p = tmp_path / "vocals X.flac"
    p.write_bytes(b"")
    assert unique_path(p).name == "vocals X (2).flac"
    assert unique_path(tmp_path / "new.flac", {tmp_path / "new.flac"}).name == "new (2).flac"


def test_trim_removes_quiet_ends_only():
    sr = 1000
    audio = np.zeros((5000, 2), dtype=np.float32)
    audio[1000:1500] = 0.5  # loud
    audio[2000:2100] = 0.05  # quiet gap content inside (below -20 dBFS = 0.1)
    audio[3000:3500] = 0.5  # loud
    audio[4000:4500] = 0.05  # quiet tail
    r = trim_silence(audio, sr, -20.0, fade_ms=0)
    assert (r.start, r.end) == (1000, 1500)
    assert r.audio.shape == (2500, 2)
    assert np.allclose(r.audio[1000:1100], 0.05)  # inside untouched


def test_trim_fades_cut_edges():
    sr = 1000
    audio = np.full((3000, 1), 0.5, dtype=np.float32)
    audio[:500] = 0.0
    r = trim_silence(audio, sr, -20.0, fade_ms=10)
    assert r.audio[0, 0] == 0.0 and r.audio[-1, 0] == 0.5  # faded in at the cut, original end kept


def test_silent_stem_is_flagged():
    r = trim_silence(np.full((100, 2), 0.01, dtype=np.float32), 1000)
    assert r.audio is None
