"""Build order step 6 (Andy's grill Q10): the drum listening model names a Drums block from the windows heard in it."""
import os
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools")]
import cloud  # noqa: E402
import drum_model as DM  # noqa: E402


def test_block_named_from_its_windows(tmp_path, monkeypatch):
    monkeypatch.setenv("STEMAPP_CLOUD_DIR", str(tmp_path / "cloud"))
    head = tmp_path / "head.npz"
    # two grooves: Funk where the first number is high, Rock where it's low; fill never
    np.savez(head, g_mean=np.zeros(2), g_scale=np.ones(2), g_coef=np.array([[-4.0, 0], [4.0, 0]]), g_icpt=np.zeros(2),
             g_classes=np.array(["Rock", "Funk"]), f_mean=np.zeros(2), f_scale=np.ones(2), f_coef=np.array([[0.0, -9]]),
             f_icpt=np.zeros(1))
    monkeypatch.setattr(DM, "HEAD", head)
    monkeypatch.setattr(DM, "on", lambda: True)
    drm = tmp_path / "A - B (drm).flac"
    drm.write_bytes(b"d" * 10)
    os.utime(drm, (1_700_000_000, 1_700_000_000))
    emb = [[-1.0, 1], [-1.0, 1], [1.0, 1], [1.0, 1]]  # 0-16 s Rock, 16-32 s Funk (2 bars = 4 s... 8 s windows)
    cloud.put(drm, "drum_ears", {"starts": [0.0, 8.0, 16.0, 24.0], "bar_s": 4.0, "emb": emb}, cloud.sig(drm))
    assert DM.block_guesses(drm, 0.0, 16.0)[0] == "Rock"
    assert DM.block_guesses(drm, 16.0, 32.0)[0] == "Funk"
    assert DM.head().fill(np.array(emb)).max() < 0.5
