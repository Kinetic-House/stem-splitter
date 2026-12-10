"""End to end with a tiny randomly initialised BS-RoFormer (no real weights needed)."""

import dataclasses
import subprocess
import shutil
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
import torch

from stemsplit import batch
from stemsplit.models import BS_ROFORMER_SW
from stemsplit.process import process_track
from stemsplit.separate import Separator, demix, pick_device

TINY = dataclasses.replace(
    BS_ROFORMER_SW,
    filename="tiny.ckpt",
    urls=(),
    chunk_size=512 * 40,
    model_kwargs={**BS_ROFORMER_SW.model_kwargs, "dim": 16, "depth": 1},
)


@pytest.fixture(scope="module")
def separator(tmp_path_factory):
    from bs_roformer import BSRoformer

    wdir = tmp_path_factory.mktemp("w")
    torch.manual_seed(0)
    torch.save(BSRoformer(**TINY.model_kwargs).state_dict(), wdir / TINY.filename)
    return Separator(TINY, wdir, device="cpu")


def test_pick_device_respects_override():
    assert pick_device("cpu") == "cpu"


def test_demix_preserves_length_and_shape(separator):
    mix = np.random.default_rng(0).standard_normal((2, 50_000)).astype(np.float32) * 0.1
    out = demix(separator.model, mix, TINY.chunk_size, TINY.num_overlap, "cpu", 6)
    assert out.shape == (6, 2, 50_000)
    assert np.isfinite(out).all()


def test_full_sw_architecture_matches_checkpoint_layout():
    """The pinned lucidrains version must build the SW model without extra modules."""
    from bs_roformer import BSRoformer

    keys = BSRoformer(**BS_ROFORMER_SW.model_kwargs).state_dict().keys()
    assert not any("static_alpha" in k or "value_residual" in k for k in keys)
    assert any("to_gates" in k for k in keys)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_batch_writes_flat_stems_and_resumes(separator, tmp_path):
    music = tmp_path / "music"
    music.mkdir()
    t = np.linspace(0, 2, 2 * 44100, endpoint=False)
    tone = (0.5 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    sf.write(music / "Bm - 120 - Sade - Sweetest Taboo.wav", np.stack([tone, tone], 1), 44100)
    out = music / "Stems"

    def results(ts):
        for tr in ts:
            yield tr, process_track(separator, tr.read_bytes(), threshold_db=-60.0)

    tracks = batch.pending_tracks(music, out)
    assert len(tracks) == 1
    summary = batch.run(tracks, out, results, log=lambda _: None)
    assert summary["ok"] == 1
    names = sorted(p.name for p in out.glob("*.mp3"))
    written = set(names)
    for label in ("vocals", "tonal", "drums"):
        if label not in summary["silent"].get(tracks[0].name, []):
            assert dict(vocals="120_Bm Sade - Sweetest Taboo (vox).mp3", drums="120_Bm Sade - Sweetest Taboo (drm).mp3", tonal="120_Bm Sade - Sweetest Taboo (ton).mp3")[label] in written
    if names:
        from mutagen.mp3 import MP3

        info = MP3(out / names[0]).info
        assert info.bitrate == 320000 and info.sample_rate == 44100
    assert batch.pending_tracks(music, out) == []  # resumable


def test_flac_output_still_available(separator):
    mix = np.random.default_rng(1).standard_normal((2, 44100)).astype(np.float32) * 0.3
    buf = __import__("io").BytesIO()
    sf.write(buf, mix.T, 44100, format="WAV")
    r = process_track(separator, buf.getvalue(), threshold_db=-90.0, fmt="flac")
    assert r.ext == "flac" and all(v[:4] == b"fLaC" for v in r.audio.values())


def test_unreadable_files_are_skipped_locally(tmp_path):
    import soundfile as sf

    from stemsplit.batch import split_unreadable

    good = tmp_path / "Bm - 90 - Good - Song.wav"
    sf.write(good, np.zeros((4410, 2), dtype=np.float32) + 0.1, 44100)
    bad = tmp_path / "Bm - 90 - Bad - Song.mp3"
    bad.write_bytes(b"\x13\x37" * 50_000)  # not blank, not audio
    ok, skipped = split_unreadable([good, bad], log=lambda m: None)
    assert ok == [good] and skipped == [bad]
