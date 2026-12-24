"""Andy's grill Q11 (23:39 UTC Dec 23): the lead's kind (Male / Female / Stacked) + a BGV tag; the main artist's sex
from MusicBrainz is a strong opinion; the lead/backing split decides."""
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools")]
import lanes  # noqa: E402


def test_artist_sex_wins_unless_far_off():
    assert lanes.voice_kind([270.0], 0.1) == "Female"
    assert lanes.voice_kind([270.0], 0.1, sex="male") == "Male"  # a high male lead (falsetto soul)
    assert lanes.voice_kind([360.0], 0.1, sex="male") == "Female"  # a featured woman
    assert lanes.voice_kind([200.0], 0.1, sex="female") == "Female"
    assert lanes.voice_kind([200.0], 0.6, sex="female") == "Stacked"


def test_old_group_reads_as_stacked():
    assert lanes.voice_name("Group") == "Stacked" and lanes.voice_name("Group + BGV") == "Stacked + BGV"
    assert "Female + BGV" in lanes.VOCALS


def test_split_finds_bgv_in_the_chorus():
    hop, n = 0.05, 400  # 20 s: verse 0-10 s lead only, chorus 10-20 s lead + backing
    lead = np.full(n, -10.0)
    back = np.where(np.arange(n) * hop >= 10, -14.0, -80.0)
    v = {"hop": hop, "lead_db": lead.tolist(), "back_db": back.tolist(), "f0": [220.0] * n, "poly": [1] * n}
    out = lanes._vocals_split(None, None, [(0, 16, 0.0, 10.0, "Verse"), (16, 32, 10.0, 20.0, "Chorus")], v)
    assert [x["bgv"] for x in out] == [False, True] and all(x["poly"] == 0.0 for x in out)
