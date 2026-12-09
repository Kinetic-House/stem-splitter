from pathlib import Path

import numpy as np
import pytest

from stemsplit.naming import stem_filename, unique_path
from stemsplit.trim import trim_silence


@pytest.mark.parametrize(
    "label,source,expected",
    [
        ("tonal", "Am - 113 - Sade - Mr. Wrong.mp3", "ton_Am_113 Sade - Mr. Wrong.mp3"),
        ("minus_drums", "Bm - 120 - Sade - Sweetest Taboo.mp3", "ton_Bm_120 Sade - Sweetest Taboo.mp3"),
        ("vocals", "Cm - 190 - Sade - Cherish The Day.mp3", "vox_Cm_95 Sade - Cherish The Day.mp3"),
        ("drums", "F#m - 64 - Artist - Song.flac", "drm_F#m_128 Artist - Song.mp3"),
        ("vocals", "A - 103 - Michael Jackson & Jackson - Touch.mp3", "vox_A_103 Michael Jackson - Touch.mp3"),
        ("vocals", "D - 120 - Kool & The Gang - Get Down On It.mp3", "vox_D_120 Kool & The Gang - Get Down On It.mp3"),
        ("vocals", "Am - 125 - Earth, Wind & Fire - September.mp3", "vox_Am_125 Earth, Wind & Fire - September.mp3"),
        ("vocals", "Ab - 114 - Michael Jackson, Diana Ross - Got to be There.mp3", "vox_G#_114 Michael Jackson - Got to be There.mp3"),
        ("vocals", "Bm - 83 - Sade - No Ordinary Love (2).mp3", "vox_Bm_83 Sade - No Ordinary Love.mp3"),
        ("vocals", "C - 113 - Otis Redding - 634-5789.mp3", "vox_C_113 Otis Redding - 634-5789.mp3"),
        ("vocals", "Bb - 90 - Cousin of Mine.mp3", "vox_A#_90 Cousin of Mine.mp3"),
        ("tonal", "Guitar Man.flac", "ton_x_x Guitar Man.mp3"),
        ("vocals", "Am - 140 - 04 - Artist - 07 Song 2009.mp3", "vox_Am_140 Artist - Song.mp3"),
        ("vocals", "Am - 140 - 07.Song.mp3", "vox_Am_140 Song.mp3"),
        ("vocals", "Am - 140 - Jackson 5 - ABC.mp3", "vox_Am_140 Jackson - ABC.mp3"),
    ],
)
def test_stem_filename_standard(label, source, expected):
    assert stem_filename(label, Path("/music") / source) == expected


@pytest.mark.parametrize(
    "source,expected",
    [
        ("full G#m - 110 Aaliyah - Got to Give It Up.flac", "vox_G#m_110 Aaliyah - Got to Give It Up.mp3"),
        ("full Am - 95 112 - Cupid.flac", "vox_Am_95 112 - Cupid.mp3"),  # numeric artist kept
        ("full Em - 88 Toni Braxton - He Wasn't Man Enough (Alt).flac", "vox_Em_88 Toni Braxton - He Wasn't Man Enough (Alt).mp3"),
        ("full A#m - 127 Beats da Streets.flac", "vox_A#m_127 Beats da Streets.mp3"),
    ],
)
def test_stem_filename_from_full_song(source, expected):
    assert stem_filename("vocals", Path("/music") / source) == expected


def test_same_folder_takes_only_scanned_full_songs(tmp_path: Path):
    from stemsplit import batch

    album = tmp_path / "(1996) Album"
    album.mkdir()
    song = album / "full Cm - 99 Artist - Song.flac"
    for n in [song.name, "vox_Cm_99 Artist - Song.mp3", "full Ginuwine - [silence].flac"]:
        (album / n).write_bytes(b"x" * 70000)
    assert batch.full_songs(tmp_path) == [song]
    state = batch.BatchState(tmp_path)
    assert state.key(song) == "(1996) Album/" + song.name


def test_stem_filename_rejects_other_labels():
    with pytest.raises(ValueError):
        stem_filename("bass", Path("Am - 113 - A - B.mp3"))


def test_unique_path_uses_alt_not_numbers(tmp_path: Path):
    p = tmp_path / "vocals X.mp3"
    p.write_bytes(b"")
    assert unique_path(p).name == "vocals X (Alt).mp3"
    assert unique_path(p, {tmp_path / "vocals X (Alt).mp3"}).name == "vocals X (Alt B).mp3"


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


@pytest.mark.parametrize("suffix,fmt", [(".flac", "flac"), (".wav", "wav"), (".aif", "aiff"), (".mp3", "mp3"), (".m4a", "flac")])
def test_source_format_keeps_file_type(tmp_path: Path, suffix, fmt):
    import soundfile as sf

    from stemsplit.process import encode, output_format
    from stemsplit.tags import copy_tags

    assert output_format("source", suffix) == fmt
    assert output_format("mp3", suffix) == "mp3"
    if fmt == "mp3":
        return  # needs ffmpeg; covered by the pipeline tests
    stem = tmp_path / f"vocals x.{fmt}"
    stem.write_bytes(encode(np.zeros((4410, 2)), 44100, fmt))
    assert sf.info(stem).subtype == "PCM_24"
    copy_tags(tmp_path / "missing.flac", stem, "vocals")  # no source tags: still labels the stem


@pytest.mark.parametrize(
    "source,expected",
    [
        ("C - 84 - Loukeman - Ride.flac", "vox_C_84 Loukeman - Ride.flac"),  # MIK key and BPM kept
        ("full C - 84 Loukeman - Ride.flac", "vox_C_84 Loukeman - Ride.flac"),
        ("full Cmaj - 84 Loukeman - Ride.flac", "vox_C_84 Loukeman - Ride.flac"),
        ("Ebm - 125 - Loukeman - Shadow.flac", "vox_D#m_125 Loukeman - Shadow.flac"),
    ],
)
def test_mixed_in_key_prefix_is_kept_short(source, expected):
    assert stem_filename("vocals", Path(source), "flac") == expected


def test_long_key_style_still_available():
    from stemsplit.config import Naming

    rules = Naming(key_style="long")
    assert stem_filename("tonal", Path("Am - 113 - Sade - Mr. Wrong.mp3"), "mp3", rules) == "ton_Amin_113 Sade - Mr. Wrong.mp3"


@pytest.mark.parametrize(
    "source,label,expected",
    [
        ("ful_A_101 John Gary Williams - Come What May.flac", "drums", "drm_A_101 John Gary Williams - Come What May.flac"),
        ("ful_A#m_82 Sade - Feel No Pain.flac", "vocals", "vox_A#m_82 Sade - Feel No Pain.flac"),
        ("ful_Am_95 112 - Cupid.flac", "tonal", "ton_Am_95 112 - Cupid.flac"),
        ("ful_x_x Monica - Miss Thang.flac", "drums", "drm_x_x Monica - Miss Thang.flac"),
        ("full A - 101 - John Gary Williams - Come What May.flac", "tonal", "ton_A_101 John Gary Williams - Come What May.flac"),
    ],
)
def test_short_tag_standard(source, label, expected):
    """ADR 0028: 'drm_A_120 Artist - Song', from any of the library's source forms."""
    assert stem_filename(label, Path(source), "flac") == expected


def test_stems_are_not_taken_for_full_songs(tmp_path):
    from stemsplit.batch import full_songs

    for n in ("ful_A_101 X - Song.flac", "drm_A_101 X - Song.flac", "vox_A_101 X - Song.flac", "ton_A_101 X - Song.flac"):
        (tmp_path / n).write_bytes(b"")
    assert [p.name for p in full_songs(tmp_path)] == ["ful_A_101 X - Song.flac"]
