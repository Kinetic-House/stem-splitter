import pytest
"""Andy's Scan rules (grill "Settle the rules for how Scan works", Dec 21 2026): Scan listens only, md_beat_this's
tempo as heard, Bar 1 guess = md's first 1 where Drums or Tonal plays, hits = kick + snare, hats and light percussion
fill the empty beats, and with no drums a Tonal hit only on a clear attack (pipeline grill, Andy 22:41 Dec 23)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402
import hits as H  # noqa: E402


def test_with_no_beats_yet_hats_count_only_with_no_kick_or_snare_within_a_bar():
    kinds = {"kick": [10.0, 12.0], "snare": [11.0], "other": [0.5, 1.0, 10.5, 30.0]}
    got = H.drum_rule(kinds, bar=2.0)
    assert got == [0.5, 1.0, 10.0, 11.0, 12.0, 30.0]  # 10.5 sits among kicks and snares: gone
    assert H.drum_rule(None, 2.0) == []


def test_hats_only_fill_the_empty_beats():
    kinds = {"kick": [0.0], "snare": [1.0], "other": [0.25, 0.5, 0.75, 1.5, 2.0, 2.25, 2.5]}
    beats = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5]
    assert H.drum_rule(kinds, bar=2.0, beats=beats) == [0.0, 0.5, 1.0, 1.5, 2.0, 2.5]  # 16th hats between beats stay out


def test_tonal_hits_only_on_a_clear_attack(tmp_path, monkeypatch):
    import soundfile as sf
    sr = 22050
    x = np.zeros(sr * 4, np.float32)
    tt = np.arange(int(0.4 * sr)) / sr
    x[sr:sr + len(tt)] = 0.5 * np.sin(2 * np.pi * 220 * tt) * np.exp(-tt * 6)  # a plucked note at 1.0 s
    sw = np.arange(sr * 1) / sr
    x[2 * sr:3 * sr] += (0.3 * np.sin(2 * np.pi * 330 * sw) * np.minimum(1, sw / 0.8)).astype(np.float32)  # a slow pad swell at 2.0 s
    f = tmp_path / "x (ton).flac"
    sf.write(str(f), x, sr)
    monkeypatch.setattr(E, "stem_path", lambda s, t: f if t == "ton" else None)
    assert H.clear_attacks(Path("x"), hits=[1.0, 2.0, 2.5]) == [1.0]


def test_drumless_spans():
    drums = [float(t) for t in np.arange(10, 30, 0.5)]
    sp = H.drumless_spans(drums, 40.0)
    assert sp[0][0] == 0.0 and 7.0 <= sp[0][1] <= 9.0
    assert sp[-1][1] >= 39.5 and 30.0 <= sp[-1][0] <= 32.0


def test_bar1_guess_is_mds_first_one_with_music():
    b = np.arange(0.0, 60.0, 0.5)
    d = b[8::4]  # tracker's first 1 at 4.0 s
    assert E.scan_bar1(Path("x"), b, d, firsts={"drm": 6.05, "ton": 9.0}) == 6.0  # its 1 at 6.0 (within early)
    assert E.scan_bar1(Path("x"), b, d, firsts={"ton": 0.02}) == 0.0  # carried back to the music's start
    assert E.scan_bar1(Path("x"), b, d, firsts={"drm": 6.05}, hits=[6.03]) == 6.03  # lands on a band hit
    assert E.scan_bar1(Path("x"), b, d, firsts={}) is None


def test_tempo_as_heard_without_a_tapped_tempo():
    import feel
    assert feel.AS_HEARD is True


def test_tempo_heard_above_170_is_halved(tmp_path):
    """Andy's card 19:36 Dec 21: as heard, but anything above 170 is halved; 150 stays 150."""
    import soundfile as sf
    import feel
    import format_proof as fp
    sr = 22050
    y = np.zeros(sr * 40)
    for k, t in enumerate(np.arange(0.5, 39.5, 60 / 90)):  # a 90 BPM groove: kick on 1 and 3, snare on 2 and 4
        i = int(t * sr)
        if k % 2 == 0:
            y[i:i + 400] += np.sin(2 * np.pi * 60 * np.arange(400) / sr) * np.linspace(1, 0, 400)
        else:
            y[i:i + 400] += np.random.default_rng(k).normal(0, 0.5, 400) * np.linspace(1, 0, 400)
    f = tmp_path / "s.wav"
    sf.write(str(f), y, sr)
    fast = np.arange(0.5, 39.0, 60 / 180)
    b, _d, _note = feel.decide(f, fast, fast[::4], None)
    assert abs(fp.fit_tempo(b) - 90) < 2
    mid = np.arange(0.5, 39.0, 60 / 150)
    b2, _d2, _n2 = feel.decide(f, mid, mid[::4], None)
    assert abs(fp.fit_tempo(b2) - 150) < 2


def test_tests_only_use_md_heard_songs(monkeypatch):
    import testruns
    import train
    monkeypatch.setattr(train, "_read", lambda: {"songs": {}})
    monkeypatch.setattr(E, "answer_key", lambda: {})
    monkeypatch.setattr(E, "song_status", lambda p: True)
    monkeypatch.setattr(E, "rel_to_path", lambda r: Path(r))
    rows = [{"rel": "A/x.flac", "st": "done", "beats_by": "md_beat_this"}, {"rel": "A/y.flac", "st": "done"}]
    assert [x["rel"] for x in testruns._candidates(rows, set())] == ["A/x.flac"]
    assert len(testruns._candidates(rows, set(), md_only=False)) == 2  # a test that rescans re-tracks with md


def test_md_redo_moves_only_scan_made_warps(monkeypatch, tmp_path):
    import json
    song = tmp_path / "F" / "a.flac"
    (song.parent / "Stems").mkdir(parents=True)
    song.write_bytes(b"x")
    stem = song.parent / "Stems" / "a (drm).flac"
    stem.write_bytes(b"x")
    ours, his = song.with_name("a.flac.asd"), stem.with_name("a (drm).flac.asd")
    ours.write_bytes(b"scan"); his.write_bytes(b"live")
    aps = E._aps()
    monkeypatch.setattr(aps, "_asd_ledger", lambda folder: (None, {"a.flac": aps._sha(ours), "Stems/a (drm).flac": "other"}))
    monkeypatch.setattr(E, "app_home", lambda: tmp_path / "Stem App")
    monkeypatch.setattr(E, "STATE", tmp_path / "state")
    monkeypatch.setattr(E, "tray", lambda: [{"rel": "F/a.flac", "st": "done"}])
    monkeypatch.setattr(E, "rel_to_path", lambda r: song)
    monkeypatch.setattr(E, "stem_path", lambda p, t: stem if t == "drm" else None)
    monkeypatch.setattr(E, "mark_of", lambda p: {})
    monkeypatch.setattr(E, "keeps", lambda *a: False)
    monkeypatch.setattr(E, "answer_key", lambda: {})
    monkeypatch.setattr(E, "_checked", lambda: {})
    monkeypatch.setattr(E, "forget_beats", lambda p: None)
    monkeypatch.setattr(E, "tray_update", lambda *a, **k: None)
    monkeypatch.setattr(E, "_nb", lambda: type("N", (), {"grid": staticmethod(lambda p: None), "put": staticmethod(lambda *a, **k: None)}))
    assert E.md_redo_rels() == ["F/a.flac"]
    stamp = E.rescan_start(["F/a.flac"], md_redo=True)
    assert not ours.exists() and his.exists()  # Scan's warp moved, his Live-saved one never touched
    back = json.loads((tmp_path / "Stem App" / "Undo" / "md-redo" / stamp / "songs.json").read_text())
    assert [Path(a).name for a, _ in back[0]["files"]] == ["a.flac.asd"]
    monkeypatch.setattr(E, "store_beats", lambda *a, **k: None)
    E.undo_rescan(stamp)
    assert ours.read_bytes() == b"scan"


def test_bar1_skips_pickup_in_steady_drumless_intro():
    # The Song Is Over (Mac numbers): piano from 0.25 s on beat 2 (a pickup), drums at 75 s, the tracker's 1 at 2.30 s.
    # Andy 05:35 UTC Dec 27: Bar 1 = where the drums' steady beat comes in, so the piano intro sits before it.
    b = np.r_[0.32, 0.98, 1.64, 2.30 + np.arange(0, 120) * 0.66]
    d = b[3::4]
    assert E.scan_bar1(Path("x"), b, d, firsts={"ton": 0.25, "drm": 75.4}) == pytest.approx(2.30 + 28 * 2.64)
    # no drums at all: the first strong 1 after the pickup
    assert E.scan_bar1(Path("x"), b, d, firsts={"ton": 0.25}) == 2.30
    assert E.scan_bar1(Path("x"), b, d, firsts={"ton": 0.25}, hits=list(b + 0.01)) == pytest.approx(2.31)
    assert E.scan_bar1(Path("x"), b, d, firsts={"ton": 0.25, "drm": 0.3}) == 2.30  # drums from the start: the tracker's 1


def test_bar1_skips_lead_in_up_to_two_bars():
    # Andy's card 09:38 Dec 21: a steady lead-in of up to 2 bars before the drums is a pickup; Bar 1 where drums start
    b = np.arange(0, 100) * 0.5
    d = b[::4]
    assert E.scan_bar1(Path("x"), b, d, firsts={"ton": 0.0, "drm": 3.98}) == 4.0  # 2 bars of guitar, then drums
    # Andy 05:35 UTC Dec 27: a longer steady intro sits before Bar 1 too; Bar 1 where the drums' beat comes in
    assert E.scan_bar1(Path("x"), b, d, firsts={"ton": 0.0, "drm": 5.98}) == 6.0


def test_bar1_after_free_time_intro():
    # Andy 09:32 Dec 21: a free-time intro (uneven, no steady hits) sits before Bar 1; Bar 1 is where the drums start
    rng = np.random.default_rng(1)
    free = np.cumsum(rng.uniform(0.4, 1.1, 20))
    band = free[-1] + 0.6 + np.arange(0, 80) * 0.6
    b = np.r_[free, band]
    d = band[::4]
    td = float(band[0]) - 0.02
    assert E.scan_bar1(Path("x"), b, d, firsts={"ton": 0.3, "drm": td}) == pytest.approx(band[0])


def test_sparse_intro_hits_bar1_at_drums():
    # Dec 26 scoring (Sagittarius - Living Here): 7 bars of even guitar before the drums, only a few band hits on the
    # beats: still a steady intro. Andy's Dec 27 rule puts Scan's Bar 1 where the drums come in anyway.
    b = 0.1 + np.arange(0, 200) * 0.46
    d = b[::4]
    sparse = list(b[:28:8] + 0.01) + list(b[28:] + 0.01)  # 1 hit in 8 beats during the intro, then the drums
    assert E.scan_bar1(Path("x"), b, d, firsts={"ton": 0.1, "drm": float(b[28])}, hits=sparse) == pytest.approx(float(b[28]) + 0.01)


def test_unsure_spots():
    b = np.arange(0, 200) * 0.5
    d = list(b[0:40:4]) + list(b[39:200:4])  # a 3-beat bar at 18.0 s (beats 36-38), then 1s every 4 beats from 19.5
    u = E.unsure_spots(b, np.asarray(d), fills=[{"t": [30.0, 31.5]}], drum_first=10.0, start=0.0)
    whys = {x["t"]: x["why"] for x in u}
    assert whys[10.0] == "Drums come in"
    assert "3-beat bar" in whys[18.0]
    assert 31.5 not in whys  # Andy's card 18:13 Dec 21: no "After a fill" flags
    assert len(u) == 2


def test_light_percussion_fills_empty_beats():
    # God Only Knows (Dec 21): kicks now and then, sleigh bells / wood blocks on the beats; every beat gets a mark
    kinds = {"kick": [0.0, 4.0], "snare": [], "other": [0.01, 0.52, 0.77, 1.49, 2.03, 3.0, 4.02]}
    beats = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0]
    got = H.drum_rule(kinds, bar=2.0, beats=beats)
    assert got == [0.0, 0.52, 1.49, 2.03, 3.0, 4.0]  # off-beat 0.77 and hits beside a kick stay out


def test_groove_turnarounds_are_not_fills():
    # Genius of Love (Dec 21): the groove's own turnaround every two bars was found as 31 fills; real ones stay
    import fills as F
    downs = np.arange(0, 120) * 2.0
    fl = [{"t": [2 * b + 1.6, 2 * b + 2.0]} for b in range(10, 26, 2)] + [{"t": [100.0, 102.0]}]
    out = F.groove_repeats(fl, downs)
    assert [f["t"] for f in out] == [[100.0, 102.0]]
    assert F.groove_repeats(fl[:3] + fl[-1:], downs) == fl[:3] + fl[-1:]  # 3 in a row can be real fills


def test_drums_come_in_flag_sits_where_they_play_every_bar():
    """Andy 19:52 Dec 21: one stray hit before the drums start doesn't count; the flag goes where they play every bar."""
    downs = [i * 2.4 for i in range(12)]
    hits = [7.62] + [10 * 2.4 + k * 0.6 for k in range(0)]  # stray hit in bar 4
    hits += [4 * 2.4 + k * 0.6 for k in range(0, 32)]  # from bar 5 (9.6 s) on, every beat
    assert E.drums_settle(hits, downs) == 9.6
    assert E.drums_settle([7.62], downs) is None


def test_drums_settle_takes_numpy_arrays():
    # song_info passes the drum hits as a numpy array (Mac, Dec 21: "truth value of an array is ambiguous")
    import numpy as np
    from engine import drums_settle
    downs = np.arange(0, 40, 2.0)
    hits = np.concatenate([[7.6], np.arange(10, 40, 0.5)])
    assert drums_settle(hits, downs) == 10.0
    assert drums_settle(None, downs) is None


def test_new_test_run_skips_songs_he_set_or_worked_on(monkeypatch):
    # Dec 21 (test 3): Make next test picked 7 songs set in old Dec 13-16 tests (confirmed + locked in their marks)
    import engine as E
    import testruns
    monkeypatch.setattr(testruns.train, "_read", lambda: {"songs": {}})
    monkeypatch.setattr(E, "answer_key", lambda: {})
    monkeypatch.setattr(E, "song_status", lambda p: {"ok": 1})
    monkeypatch.setattr(E, "rel_to_path", lambda r: r)
    marks = {"A/set": {"confirmed": True, "locked": True}, "A/fills": {"fill_checked": True}, "A/free": {}}
    monkeypatch.setattr(E, "mark_of", lambda p: marks[p])
    tray = [{"rel": r, "st": "done", "beats_by": "md"} for r in marks]
    assert [x["rel"] for x in testruns._candidates(tray, set())] == ["A/free"]


def test_bar1_ignores_drums_that_are_only_bleed(monkeypatch):
    # All Right Now (Soul Stirrers, Dec 27): the Drums stem is band bleed 20-45 dB down; a louder spot at 112 s is not
    # the drums coming in, so Bar 1 stays on the music's first 1.
    b = np.arange(0, 400) * 0.5
    d = b[::4]
    monkeypatch.setattr(E, "drums_spill", lambda song, t0: True)
    monkeypatch.setattr(E, "drums_soft_start", lambda song, b: None)
    assert E.scan_bar1(Path("x"), b, d, firsts={"ton": 0.0, "drm": 112.0}) == 0.0
    # Another Fool: soft drums steady from 40 s against their own level -> Bar 1 there
    monkeypatch.setattr(E, "drums_soft_start", lambda song, b: 39.98)
    assert E.scan_bar1(Path("x"), b, d, firsts={"ton": 0.0, "drm": 112.0}) == 40.0
    monkeypatch.setattr(E, "drums_spill", lambda song, t0: False)
    assert E.scan_bar1(Path("x"), b, d, firsts={"ton": 0.0, "drm": 112.0}) == 112.0


def test_drums_spill_measure(tmp_path, monkeypatch):
    full = np.full(2000, 0.5)
    spill = full * 10 ** (-35 / 20)
    spill[1000:1100] = 0.4  # one louder spot
    real = full * 10 ** (-6 / 20)
    song = tmp_path / "s.flac"
    song.write_bytes(b"")
    aps = E._aps()
    monkeypatch.setattr(E, "stem_path", lambda s, t: tmp_path / "d.flac")
    for drums, want in ((spill, True), (real, False)):
        monkeypatch.setattr(aps, "_peak50", lambda p, drums=drums: full if p == song else drums)
        assert E.drums_spill(song, 0.0) is want


def test_drums_soft_start(tmp_path, monkeypatch):
    b = np.arange(0, 200) * 0.5  # 2 s bars
    ps = np.full(2000, 1e-4)  # 100 s of near silence
    ps[int(1.0 / 0.05)] = 0.05  # one lone tick at 1 s
    for k in range(20, 50):  # soft but steady drums from 40 s, a hit every quarter of the bar
        for q in range(8):
            ps[int(k * 2.0 / 0.05) + 1 + 5 * q] = 0.05
    monkeypatch.setattr(E, "stem_path", lambda s, t: tmp_path / "d.flac")
    monkeypatch.setattr(E._aps(), "_peak50", lambda p: ps)
    assert E.drums_soft_start(tmp_path / "s.flac", b) == pytest.approx(40.05)


def test_bar1_first_strong_strum_without_drums(monkeypatch):
    # Andy 17:14 UTC Dec 27: no drum part at all -> Bar 1 on the first strong strum (soft notes before it are skipped)
    b = np.arange(0, 200) * 0.5
    d = b[::4]
    monkeypatch.setattr(E, "stem_path", lambda s, t: None if t == "drm" else Path("ton.flac"))
    monkeypatch.setattr(E, "strum_start", lambda song: 7.9)
    assert E.scan_bar1(Path("x"), b, d, firsts={"ton": 0.5}) == 8.0
    monkeypatch.setattr(E, "strum_start", lambda song: None)
    assert E.scan_bar1(Path("x"), b, d, firsts={"ton": 0.5}) == 2.0


def test_loose_song(monkeypatch):
    rng = np.random.default_rng(3)
    steady = np.cumsum(np.full(200, 0.5))
    loose = np.cumsum(0.5 * (1 + rng.normal(0, 0.15, 200)))
    monkeypatch.setattr(E, "stem_path", lambda s, t: None)
    assert not E.loose_song(Path("x"), steady)
    assert E.loose_song(Path("x"), loose)
    monkeypatch.setattr(E, "stem_path", lambda s, t: Path("d.flac"))  # real drums: never "loose"
    monkeypatch.setattr(E, "_read", lambda *a, **k: [])
    assert not E.loose_song(Path("x"), loose)


def test_strum_start(tmp_path, monkeypatch):
    import soundfile as sf
    sr = 22050
    y = np.zeros(sr * 6, np.float32)
    y[int(0.5 * sr):int(0.5 * sr) + 200] = 0.05  # a soft pick
    for t in (3.0, 3.5, 4.0, 4.5, 5.0):  # strong strums from 3 s
        y[int(t * sr):int(t * sr) + 800] = 0.8 * np.sin(np.arange(800) * 0.3)
    f = tmp_path / "s (ton).flac"
    sf.write(f, y, sr)
    monkeypatch.setattr(E, "stem_path", lambda s, t: f if t == "ton" else None)
    import hits as H
    monkeypatch.setattr(H, "_cache", lambda song, what, make: make())
    assert abs(E.strum_start(tmp_path / "s.flac") - 3.0) < 0.05


def test_strum_rule_skips_silent_drums_and_vocal_band(monkeypatch):
    b = np.arange(0, 400) * 0.5
    d = b[::4]
    monkeypatch.setattr(E, "strum_start", lambda song: 7.9)
    # a drum stem set aside in Silent stems counts as no drums
    monkeypatch.setattr(E, "stem_path", lambda s, t: Path("/x/Silent stems/a/d.flac") if t == "drm" else Path("t.flac"))
    assert E.scan_bar1(Path("x"), b, d, firsts={"ton": 0.5}) == 8.0


def test_drumless_songs_show_softer_tonal_attacks(monkeypatch, tmp_path):
    # Andy 19:19 UTC Dec 27: acoustic songs showed almost no hits; with no drums the Tonal attacks need only 4 dB
    import soundfile as sf
    f = tmp_path / "s.flac"
    sf.write(str(f), np.zeros(22050 * 8, np.float32), 22050)
    seen = []
    monkeypatch.setattr(H, "drum_kinds", lambda s: None)
    monkeypatch.setattr(H, "clear_attacks", lambda s, rise=H.CLEAR_DB: seen.append(rise) or [1.0, 2.0])
    monkeypatch.setattr(H, "_cache", lambda s, what, make: make())
    monkeypatch.setattr(E, "stem_hits", lambda s, t, band=None: [])
    out = H.song_hits(f, beats=list(np.arange(0, 8, 0.5)), downs=[0.0, 2.0])
    assert seen == [H.CLEAR_DB_DRUMLESS] and out["ful"] == [1.0, 2.0] and out["ton"] == [1.0, 2.0]
    seen.clear()
    monkeypatch.setattr(H, "drum_rule", lambda *a, **k: list(np.arange(0, 8, 0.5)))  # a song with drums keeps the 9 dB rule
    H.song_hits(f, beats=list(np.arange(0, 8, 0.5)), downs=[0.0, 2.0])
    assert seen == [H.CLEAR_DB]


def test_alt_grids(tmp_path, monkeypatch):
    # Andy's card 19:35 UTC Dec 27: Check shows other beat finders' grids with the tempo and Bar 1 Scan would take from them
    import json
    monkeypatch.setattr(E, "STATE", tmp_path)
    rel = "a/b.flac"
    f = E.grids_file(rel)
    f.parent.mkdir(parents=True)
    b = [0.3 + 0.6 * i for i in range(64)]
    f.write_text(json.dumps({"rel": rel, "plpdp": {"beats": b, "downs": b[1::4]}, "beatnet": {"beats": b[:4]}}))
    monkeypatch.setattr(E, "scan_bar1", lambda song, bb, dd, hits=None: float(dd[0]))
    g = E.alt_grids(Path("x"), rel)
    assert list(g) == ["plpdp"]  # too few beats: left out
    assert g["plpdp"]["name"] == "PLPDP" and g["plpdp"]["bpm"] == 100.0 and g["plpdp"]["bar1"] == 0.9
    assert E.alt_grids(Path("x"), "other.flac") == {}


def test_low_notes_under_a_ringing_guitar(tmp_path, monkeypatch):
    # Andy 07:26 UTC Dec 28 (Obsession): "the lowest notes of the guitar part arent hits when theyre clearly the bass of the riff"
    import soundfile as sf
    sr = 22050
    t = np.arange(sr * 6) / sr
    x = 0.4 * np.sin(2 * np.pi * 660 * t) + 0.3 * np.sin(2 * np.pi * 990 * t)  # high notes that never stop ringing
    for at in (1.0, 2.0, 3.0, 4.0):
        n = np.arange(int(0.6 * sr)) / sr
        i = int(at * sr)
        x[i:i + len(n)] += 0.12 * np.sin(2 * np.pi * 82.4 * n) * np.exp(-4 * n)  # the low E
    f = tmp_path / "x (ton).flac"
    sf.write(str(f), (x * 0.8).astype(np.float32), sr)
    monkeypatch.setattr(E, "stem_path", lambda s, k: f if k == "ton" else None)
    at = [1.0, 2.0, 3.0, 4.0]
    assert H.clear_attacks(Path("x"), hits=at, rise=H.CLEAR_DB_DRUMLESS) == []
    assert H.low_notes(Path("x"), hits=[*at, 4.8]) == at


def test_a_beat_with_no_clear_attack_takes_its_nearest_note():
    assert H.tonal_rule([1.0], [0.52, 1.01, 1.6, 2.03, 2.3], [0.5, 1.0, 1.5, 2.0]) == [0.52, 1.0, 2.03]
    assert H.join([1.0, 2.0], [1.03, 1.5]) == [1.0, 1.5, 2.0]
    assert H.few_drums([], [1, 2]) and H.few_drums([1.0], range(8)) and not H.few_drums([1.0, 2.0], range(8))


def test_song_hits_adds_notes_only_without_drums(monkeypatch, tmp_path):
    import soundfile as sf
    f = tmp_path / "s.flac"
    sf.write(str(f), np.zeros(22050 * 8, np.float32), 22050)
    names = []
    monkeypatch.setattr(H, "drum_kinds", lambda s: None)
    monkeypatch.setattr(H, "clear_attacks", lambda s, rise=H.CLEAR_DB: [1.0])
    monkeypatch.setattr(H, "low_notes", lambda s: [1.25])
    monkeypatch.setattr(H, "_cache", lambda s, what, make: names.append(what) or make())
    monkeypatch.setattr(E, "stem_hits", lambda s, t, band=None: [0.51, 1.0, 1.7] if t == "ton" else [])
    b = list(np.arange(0, 8, 0.5))
    assert H.song_hits(f, beats=b, downs=[0.0, 2.0])["ful"] == [0.51, 1.0, 1.25]
    assert H.band_hits(f, b, [0.0, 2.0]) == [1.0]  # Scan's Bar 1 guess lands on clear attacks only, as before
    names.clear()
    H.song_hits(f, beats=b, downs=[0.0, 2.0])
    assert names == [names[0]] and names[0].startswith("songhits3-")
    names.clear()
    drums = [x + 0.01 for x in b]
    monkeypatch.setattr(H, "drum_rule", lambda *a, **k: drums)
    assert H.song_hits(f, beats=b, downs=[0.0, 2.0]) and names[-1].startswith("songhits2-")
    out = H.song_hits(f, beats=b, downs=[0.0, 2.0])
    assert out["ful"] == drums and out["ton"] == [1.0]
    assert names[0].startswith("songhits2-")  # songs with drums keep their saved hits


def test_soft_chords_show_where_the_drums_are_quiet(monkeypatch, tmp_path):
    """Drift (Alina Baraz): soft keys change chord without getting louder; the hits were 5 for about 50 chords."""
    pytest.importorskip("librosa")
    import soundfile as sf
    sr, n = 22050, 16
    t = np.arange(sr) / sr
    chords = [(220, 277.2, 329.6), (174.6, 220, 261.6), (196, 246.9, 293.7), (261.6, 329.6, 392)]
    x = np.concatenate([sum(np.sin(2 * np.pi * h * t) for h in chords[i % 4]) * 0.05 for i in range(n)]).astype(np.float32)
    f = tmp_path / "ton.wav"
    sf.write(str(f), x, sr)
    got = H.chord_attacks(f, 0.0, float(n))
    assert sum(any(abs(g - k) < 0.05 for g in got) for k in range(1, n)) >= n - 2 and len(got) <= n + 1
    monkeypatch.setattr(E, "stem_path", lambda s, tag: f)
    monkeypatch.setattr(H, "_cache", lambda s, what, make: make())
    monkeypatch.setattr(H, "clear_attacks", lambda s, rise=9: [3.0, 15.5])
    out = H.soft_hits(tmp_path / "s.flac", {"drm": [14.0], "drumless": [[0.0, 12.0], [13.0, 15.0]]})
    assert 3.0 in out and max(out) < 12  # only where the drums are quiet for 8 s or more
    assert H.soft_hits(tmp_path / "s.flac", {"drm": [], "drumless": [[0.0, 16.0]]}) == []  # no drums at all: song_hits has its own rule
