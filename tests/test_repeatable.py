"""Config file, health check, duplicates, library trim and cost guard (ADR 0024)."""

import json
import subprocess
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from stemsplit import check, config, cost, duplicates, library_trim
from stemsplit.config import Cost, Duplicates, Naming, Trim
from stemsplit.naming import stem_filename


def tone(path: Path, seconds: float, lead: float = 0.0, tail: float = 0.0, amp: float = 0.5, sr: int = 44100):
    t = np.arange(int(sr * seconds)) / sr
    body = (amp * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    audio = np.concatenate([np.zeros(int(sr * lead), np.float32), body, np.zeros(int(sr * tail), np.float32)])
    sf.write(path, np.stack([audio, audio], 1), sr)
    return path


def mp3(path: Path, seconds: float, kbps: int):
    wav = tone(path.with_suffix(".wav"), seconds)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-b:a", f"{kbps}k", str(path)], check=True)
    wav.unlink()
    return path


# --- config ---------------------------------------------------------------

def test_repo_config_loads_and_matches_defaults():
    s = config.load(path=config.REPO_CONFIG)
    assert s.stems.labels == ("vocals", "drums", "tonal")
    assert s.trim.threshold_db == -20 and s.cost.max_gpus == 4 and s.cost.monthly_cap == 30
    assert s.naming.pattern == "{lead} {artist} - {title} ({tag})" and s.naming.tempo_first == ("drm", "vox", "ton", "ful")


def test_folder_config_overrides(tmp_path):
    (tmp_path / "stemsplit.toml").write_text('[stems]\nvocals = ["vocals"]\nbass = ["bass"]\nformat = "flac"\n[trim]\nthreshold_db = -30\n')
    s = config.load(tmp_path, path=config.REPO_CONFIG)
    assert s.stems.recipes == {"vocals": ("vocals",), "bass": ("bass",)}
    assert s.stems.format == "flac" and s.trim.threshold_db == -30
    assert s.cost.max_gpus == 4  # untouched settings come from the main file


@pytest.mark.parametrize("text", ['[trim]\nthreshhold_db = -20\n', '[stems]\nkeys = ["synth"]\n', '[duplicates]\nkeep = "all"\n'])
def test_config_typos_are_caught(tmp_path, text):
    f = tmp_path / "bad.toml"
    f.write_text(text)
    with pytest.raises(ValueError):
        config.load(path=f)


def test_naming_pattern_and_extra_acts():
    rules = Naming(pattern="{artist} - {title} ({label}, {key}, {bpm})", whole_acts=("Peaches & Cream",))
    src = Path("Am - 113 - Peaches & Cream - Song.mp3")
    assert stem_filename("vocals", src, "mp3", rules) == "Peaches & Cream - Song (vocals, Am, 113).mp3"
    assert stem_filename("bass", src, "mp3", rules, ("bass",)).startswith("Peaches & Cream - Song (bass")


# --- check ----------------------------------------------------------------

def test_check_reports_blank_and_broken(tmp_path):
    tone(tmp_path / "Am - 100 - A - Good.wav", 1)
    (tmp_path / "Am - 100 - A - Blank.mp3").write_bytes(b"\0" * 5000)
    (tmp_path / "Am - 100 - A - Broken.mp3").write_bytes(b"ID3" + bytes(range(256)) * 20)
    r = check.check(tmp_path)
    assert r["ok"] == ["Am - 100 - A - Good.wav"]
    assert r["blank"] == ["Am - 100 - A - Blank.mp3"]
    assert r["unreadable"] == ["Am - 100 - A - Broken.mp3"]
    assert (tmp_path / check.REPORT).exists()
    assert len(list(tmp_path.iterdir())) == 4  # nothing moved or removed


# --- duplicates -----------------------------------------------------------

@pytest.fixture
def sade(tmp_path):
    mp3(tmp_path / "Bm - 83 - Sade - No Ordinary Love.mp3", 6, 320)
    mp3(tmp_path / "Bm - 83 - Sade - No Ordinary Love (2).mp3", 6, 128)
    mp3(tmp_path / "Bm - 83 - Sade - No Ordinary Love (Extended Mix).mp3", 20, 320)
    mp3(tmp_path / "Am - 113 - Sade - Mr. Wrong.mp3", 3, 320)
    return tmp_path


def test_duplicates_one_per_song(sade):
    rows = duplicates.plan(sade, Duplicates())
    by_file = {r["file"]: r["action"] for r in rows}
    assert by_file == {
        "Bm - 83 - Sade - No Ordinary Love.mp3": "keep",
        "Bm - 83 - Sade - No Ordinary Love (2).mp3": "move",
        "Bm - 83 - Sade - No Ordinary Love (Extended Mix).mp3": "move",
    }
    assert duplicates.apply(sade, Duplicates()) == 2
    assert sorted(p.name for p in (sade / "Duplicates").iterdir()) == [
        "Bm - 83 - Sade - No Ordinary Love (2).mp3", "Bm - 83 - Sade - No Ordinary Love (Extended Mix).mp3"]
    assert duplicates.undo(sade) == 2
    assert not any((sade / "Duplicates").iterdir())


def test_duplicates_exact_copies_only_keeps_other_mixes(sade):
    rows = duplicates.plan(sade, Duplicates(keep="exact-copies-only"))
    by_file = {r["file"]: r["action"] for r in rows}
    assert by_file["Bm - 83 - Sade - No Ordinary Love (Extended Mix).mp3"] == "keep"
    assert by_file["Bm - 83 - Sade - No Ordinary Love (2).mp3"] == "move"


def test_duplicates_low_bitrate_original_loses(tmp_path):
    mp3(tmp_path / "Bm - 83 - Sade - Smooth.mp3", 5, 96)
    mp3(tmp_path / "Bm - 83 - Sade - Smooth (2).mp3", 5, 320)
    rows = duplicates.plan(tmp_path, Duplicates())
    keep = [r["file"] for r in rows if r["action"] == "keep"]
    assert keep == ["Bm - 83 - Sade - Smooth (2).mp3"]


def test_edited_plan_is_respected(sade):
    rows = duplicates.plan(sade, Duplicates())
    for r in rows:  # Andy flips his choice in the CSV
        r["action"] = "keep" if "Extended" in r["file"] or r["action"] == "keep" else r["action"]
    with open(sade / duplicates.PLAN, "w", newline="") as fh:
        import csv

        w = csv.DictWriter(fh, fieldnames=duplicates.FIELDS)
        w.writeheader()
        w.writerows(rows)
    assert duplicates.apply(sade, Duplicates()) == 1


# --- library trim ---------------------------------------------------------

def test_library_trim_preview_then_apply(tmp_path):
    album = tmp_path / "Jungle Fall" / "Stems"
    album.mkdir(parents=True)
    tone(album / "vocals [Am - 113] A - Song.wav", 1, lead=1.0, tail=0.5)
    tone(album / "drums [Am - 113] A - Song.wav", 1, amp=0.01)  # below -20 dB all through
    (album / "drums [Am - 113] A - Song.wav.asd").write_bytes(b"x")
    tone(album / "notes.wav", 1, lead=1.0)  # not a stem name: never touched
    rules = Trim()

    counts = library_trim.run(tmp_path, ("vocals", "tonal", "drums"), rules, apply=False, workers=1, log=lambda *_: None)
    assert counts == {"would": 1, "silent": 1}
    assert sf.info(album / "vocals [Am - 113] A - Song.wav").duration == pytest.approx(2.5, abs=0.01)

    counts = library_trim.run(tmp_path, ("vocals", "tonal", "drums"), rules, apply=True, workers=1, log=lambda *_: None)
    assert counts == {"trimmed": 1, "silent": 1}
    assert sf.info(album / "vocals [Am - 113] A - Song.wav").duration == pytest.approx(1.0, abs=0.01)
    review = tmp_path / rules.silent_folder / "Jungle Fall" / "Stems"
    assert sorted(p.name for p in review.iterdir()) == ["drums [Am - 113] A - Song.wav", "drums [Am - 113] A - Song.wav.asd"]
    assert sf.info(album / "notes.wav").duration == pytest.approx(2.0, abs=0.01)

    # re-running skips what is already logged and never looks inside the review folder
    assert library_trim.run(tmp_path, ("vocals", "tonal", "drums"), rules, apply=True, workers=1, log=lambda *_: None) == {}


# --- cost -----------------------------------------------------------------

def test_budget_fits_under_cap():
    b = cost.budget(100, Cost(dollars_per_song=0.016, monthly_cap=30), spent=28.0)
    assert b.estimate == 1.6 and b.allowed == 100


def test_budget_trims_to_room_left():
    b = cost.budget(1588, Cost(dollars_per_song=0.016, monthly_cap=30), spent=27.32)
    assert b.allowed == 167
    assert "Only 167 fit" in b.summary(30)


def test_budget_when_spend_unknown():
    assert cost.budget(3000, Cost(dollars_per_song=0.016, monthly_cap=30), spent=None).allowed == 1875


def test_modal_report_costs_are_summed():
    report = [{"interval": "2026-12-01", "cost": "12.5", "tags": {}}, {"interval": "2026-12-02", "cost": 3.25}]
    assert cost._sum_costs(json.loads(json.dumps(report))) == 15.75


# --- silent stems from a new run go to the review folder ------------------

def test_silent_stems_are_kept_for_review(tmp_path):
    from stemsplit import batch
    from stemsplit.process import TrackResult

    src = tone(tmp_path / "Am - 113 - Sade - Pearls.wav", 1)
    out = tmp_path / "Stems"
    out.mkdir()
    r = TrackResult(audio={"tonal": b"T" * 2000}, ext="mp3", silent=["drums"], silent_audio={"drums": b"D" * 2000})
    written = batch.write_result(src, r, out, batch.BatchState(out), config.load(path=config.REPO_CONFIG))
    assert written == ["113_Am Sade - Pearls (ton).mp3"]
    assert (out / "_Silent stems to check" / "113_Am Sade - Pearls (drm).mp3").read_bytes().endswith(b"D" * 2000)
    assert batch.pending_tracks(tmp_path, out) == []  # done, and the review folder isn't mistaken for input
