from pathlib import Path

import numpy as np
import pytest

from stemsplit.naming import stem_filename, unique_path
from stemsplit.trim import trim_silence


@pytest.mark.parametrize(
    "label,source,expected",
    [
        ("tonal", "Am - 113 - Sade - Mr. Wrong.mp3", "113_Am Sade - Mr. Wrong (ton).mp3"),
        ("minus_drums", "Bm - 120 - Sade - Sweetest Taboo.mp3", "120_Bm Sade - Sweetest Taboo (ton).mp3"),
        ("vocals", "Cm - 190 - Sade - Cherish The Day.mp3", "95_Cm Sade - Cherish The Day (vox).mp3"),
        ("drums", "F#m - 64 - Artist - Song.flac", "128_F#m Artist - Song (drm).mp3"),
        ("vocals", "A - 103 - Michael Jackson & Jackson - Touch.mp3", "103_A Michael Jackson - Touch (vox).mp3"),
        ("vocals", "D - 120 - Kool & The Gang - Get Down On It.mp3", "120_D Kool & The Gang - Get Down On It (vox).mp3"),
        ("vocals", "Am - 125 - Earth, Wind & Fire - September.mp3", "125_Am Earth, Wind & Fire - September (vox).mp3"),
        ("vocals", "Ab - 114 - Michael Jackson, Diana Ross - Got to be There.mp3", "114_G# Michael Jackson - Got to be There (vox).mp3"),
        ("vocals", "Bm - 83 - Sade - No Ordinary Love (2).mp3", "83_Bm Sade - No Ordinary Love (vox).mp3"),
        ("vocals", "C - 113 - Otis Redding - 634-5789.mp3", "113_C Otis Redding - 634 5789 (vox).mp3"),
        ("vocals", "Bb - 90 - Cousin of Mine.mp3", "90_A# Cousin of Mine (vox).mp3"),
        ("tonal", "Guitar Man.flac", "x_x Guitar Man (ton).mp3"),
        ("vocals", "Am - 140 - 04 - Artist - 07 Song 2009.mp3", "140_Am Artist - Song (vox).mp3"),
        ("vocals", "Am - 140 - 07.Song.mp3", "140_Am Song (vox).mp3"),
        ("vocals", "Am - 140 - Jackson 5 - ABC.mp3", "140_Am Jackson - ABC (vox).mp3"),
    ],
)
def test_stem_filename_standard(label, source, expected):
    assert stem_filename(label, Path("/music") / source) == expected


@pytest.mark.parametrize(
    "source,expected",
    [
        ("full G#m - 110 Aaliyah - Got to Give It Up.flac", "110_G#m Aaliyah - Got to Give It Up (vox).mp3"),
        ("full Am - 95 112 - Cupid.flac", "95_Am 112 - Cupid (vox).mp3"),  # numeric artist kept
        ("full Em - 88 Toni Braxton - He Wasn't Man Enough (Alt).flac", "88_Em Toni Braxton - He Wasn't Man Enough (vox).mp3"),
        ("full A#m - 127 Beats da Streets.flac", "127_A#m Beats da Streets (vox).mp3"),
    ],
)
def test_stem_filename_from_full_song(source, expected):
    assert stem_filename("vocals", Path("/music") / source) == expected


def test_same_folder_takes_only_scanned_full_songs(tmp_path: Path):
    from stemsplit import batch

    album = tmp_path / "(1996) Album"
    album.mkdir()
    song = album / "full Cm - 99 Artist - Song.flac"
    for n in [song.name, "99_Cm Artist - Song (vox).mp3", "full Ginuwine - [silence].flac"]:
        (album / n).write_bytes(b"x" * 70000)
    assert batch.full_songs(tmp_path) == [song]
    state = batch.BatchState(tmp_path)
    assert state.key(song) == "(1996) Album/" + song.name


def test_stem_filename_rejects_other_labels():
    with pytest.raises(ValueError):
        stem_filename("bass", Path("Am - 113 - A - B.mp3"))


def test_unique_path_uses_alt_before_tag(tmp_path: Path):
    p = tmp_path / "120_Am X - Song (vox).mp3"
    p.write_bytes(b"")
    assert unique_path(p).name == "120_Am X - Song Alt 2 (vox).mp3"
    assert unique_path(p, {tmp_path / "120_Am X - Song Alt 2 (vox).mp3"}).name == "120_Am X - Song Alt 3 (vox).mp3"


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
        ("C - 84 - Loukeman - Ride.flac", "84_C Loukeman - Ride (vox).flac"),  # MIK key and BPM kept
        ("full C - 84 Loukeman - Ride.flac", "84_C Loukeman - Ride (vox).flac"),
        ("full Cmaj - 84 Loukeman - Ride.flac", "84_C Loukeman - Ride (vox).flac"),
        ("Ebm - 125 - Loukeman - Shadow.flac", "125_D#m Loukeman - Shadow (vox).flac"),
    ],
)
def test_mixed_in_key_prefix_is_kept_short(source, expected):
    assert stem_filename("vocals", Path(source), "flac") == expected


def test_long_key_style_still_available():
    from stemsplit.config import Naming

    rules = Naming(key_style="long")
    assert stem_filename("tonal", Path("Am - 113 - Sade - Mr. Wrong.mp3"), "mp3", rules) == "113_Amin Sade - Mr. Wrong (ton).mp3"


@pytest.mark.parametrize(
    "source,label,expected",
    [
        ("ful_A_101 John Gary Williams - Come What May.flac", "drums", "101_A John Gary Williams - Come What May (drm).flac"),
        ("ful_A#m_82 Sade - Feel No Pain.flac", "vocals", "82_A#m Sade - Feel No Pain (vox).flac"),
        ("ful_Am_95 112 - Cupid.flac", "tonal", "95_Am 112 - Cupid (ton).flac"),
        ("ful_x_x Monica - Miss Thang.flac", "drums", "x_x Monica - Miss Thang (drm).flac"),
        ("full A - 101 - John Gary Williams - Come What May.flac", "tonal", "101_A John Gary Williams - Come What May (ton).flac"),
    ],
)
def test_short_tag_standard(source, label, expected):
    """ADR 0028: 'drm_A_120 Artist - Song', from any of the library's source forms."""
    assert stem_filename(label, Path(source), "flac") == expected


def test_new_full_song_names_are_sources(tmp_path):
    """ADR 0029: '95_Am 112 - Cupid (ful)' splits like the old 'ful_' form; tag-at-end stems are skipped."""
    assert stem_filename("drums", Path("95_Am 112 - Cupid (ful).flac"), "flac") == "95_Am 112 - Cupid (drm).flac"
    assert stem_filename("vocals", Path("x_x Monica - Miss Thang (ful).flac"), "flac") == "x_x Monica - Miss Thang (vox).flac"
    from stemsplit.batch import full_songs

    for n in ("95_Am X - Song (ful).flac", "95_Am X - Song (drm).flac", "95_Am X - Song (vox).flac", "95_Am X - Song (ton).flac"):
        (tmp_path / n).write_bytes(b"")
    assert [p.name for p in full_songs(tmp_path)] == ["95_Am X - Song (ful).flac"]


def test_stems_are_not_taken_for_full_songs(tmp_path):
    from stemsplit.batch import full_songs

    for n in ("ful_A_101 X - Song.flac", "101_A X - Song (drm).flac", "101_A X - Song (vox).flac", "101_A X - Song (ton).flac"):
        (tmp_path / n).write_bytes(b"")
    assert [p.name for p in full_songs(tmp_path)] == ["ful_A_101 X - Song.flac"]


@pytest.mark.parametrize(
    "source,expected",
    [
        ("Am_81 D'Angelo - Shit, Damn, Motherfucker (Remastered) (ful).flac", "81_Am DAngelo - Shit, Damn, Motherfucker (vox).flac"),
        ("119_F Prince - (1999) (ful).flac", "119_F Prince - 1999 (vox).flac"),
        ("90_Am Tony! Toni! Toné! - Señorita’s Song [Live] (ful).flac", "90_Am Tony Toni Tone - Señorita's Song (vox).flac"),
        ("x_x Usher - Intro‐lude (feat. X) (ful).flac", "x_x Usher - Intro lude (vox).flac"),
    ],
)
def test_plain_names(source, expected):
    """ADR 0029: brackets and symbols go; artists lose apostrophes and accents, titles keep them."""
    assert stem_filename("vocals", Path(source), "flac") == expected


def test_tempo_first_sources_are_read():
    """ADR 0030: full songs named '122_Am Artist - Song (ful)' give '122_Am Artist - Song (ton)'."""
    assert stem_filename("tonal", Path("122_Am Blackstreet - The Lord Is Real (ful).flac"), "flac") == "122_Am Blackstreet - The Lord Is Real (ton).flac"
    assert stem_filename("drums", Path("96_A Amel Larrieux - Make Me Whole (ful).flac"), "flac") == "96_A Amel Larrieux - Make Me Whole (drm).flac"
