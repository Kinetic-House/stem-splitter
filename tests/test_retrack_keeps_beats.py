"""Beat test Dec 18: the re-track from Bar 1 + one warp marker drifted, while Beat This's beats sat on the drums.
fit_marks now keeps Beat This's beats when they agree with his two marks, and halves/doubles them when needed."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import feel  # noqa: E402

B = np.arange(0, 200, 0.6)  # 100 BPM, Beat This's beats


def test_same_count_keeps_beat_this():
    # his marker 32 beats after Bar 1, 0.1 s off Beat This's beat: no re-track, the marker stays a warp marker
    assert feel.fit_marks("x.flac", B, 12.0, 12.0 + 32 * 0.6 + 0.1, k_beats=32, down_at=12.0) is None


def test_double_time_uses_beat_this_in_betweens():
    nb, down, note = feel.fit_marks("x.flac", B, 12.0, 12.0 + 32 * 0.6, k_beats=64, down_at=12.0)
    assert np.allclose(np.diff(nb), 0.3) and "double" in note
    assert np.isclose(down[np.argmin(np.abs(down - 12.0))], 12.0)


def test_half_time_takes_every_other_beat():
    nb, down, note = feel.fit_marks("x.flac", B, 12.0, 12.0 + 32 * 0.6, k_beats=16, down_at=12.0)
    assert np.allclose(np.diff(nb), 1.2) and "half" in note and np.isclose(nb, 12.0).any()
