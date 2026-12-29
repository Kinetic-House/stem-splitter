"""Lane steps in Learn (Andy 21:35-22:17 UTC Dec 16): drafts until the step is saved, Enter per section, drum
names filling every part with the same pattern, chords heard again favouring his picks, the song's score boxes,
the training switch and the Lane Learn buttons."""
import sys
from pathlib import Path

import numpy as np
import pytest

APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))
import chords as CH  # noqa: E402
import engine as E  # noqa: E402
import lanes  # noqa: E402


def chroma_of(spec, step=0.1):
    """[(chord label or mix dict, seconds)] -> bass, treble, times (one frame per step)."""
    labs, T = CH._templates()
    row = {l: T[i] for i, l in reversed(list(enumerate(labs)))}
    B, TR, t, x = [], [], [], 0.0
    for c, d in spec:
        mix = c if isinstance(c, dict) else {c: 1.0}
        v = sum(w * row[l] for l, w in mix.items())
        for _ in range(int(round(d / step))):
            B.append(v[:12] / CH.BASS_W)
            TR.append(v[12:])
            t.append(round(x, 3))
            x += step
    return np.array(B), np.array(TR), np.array(t)


@pytest.fixture
def song(tmp_path, monkeypatch):
    """120 BPM (2 s bars), Verse 0-16 beats, Verse 16-32. First verse plainly Am; the second verse sounds halfway
    between Am and C, so the app reads it either way."""
    s, ton, drm, vox = (tmp_path / f"Band - Song{x}.flac" for x in ("", " (ton)", " (drm)", " (vox)"))
    for f in (s, ton, drm, vox):
        f.write_bytes(b"x")
    marks = {"parts": [{"b": 0, "name": "Verse", "by": "andy"}, {"b": 16, "name": "Verse", "by": "andy"}], "parts_by_andy": True}
    monkeypatch.setattr(E, "mark_of", lambda p: dict(marks))
    monkeypatch.setattr(E, "save_mark", lambda p, **kw: marks.update(kw))
    monkeypatch.setattr(E, "rel_to_path", lambda r: s)
    monkeypatch.setattr(E, "stem_path", lambda p, t: {"ton": ton, "drm": drm, "vox": vox}.get(t))
    monkeypatch.setattr(E, "read_asd", lambda p: {"markers": [[0, 0.0], [64, 32.0]]})
    monkeypatch.setattr(E, "song_parts", lambda rel, again=False: {"parts": marks["parts"]})
    monkeypatch.setattr(E, "settings", lambda folder=None: {})
    b, tr, t = chroma_of([("Am", 8), ({"Am": 0.5, "C": 0.52}, 8)])
    monkeypatch.setattr(lanes, "_chroma", lambda p: (b, tr, t))
    ch = CH.decode(b, tr)
    monkeypatch.setattr(E, "_chord_frames", lambda p: (ch, t))
    import soundfile  # noqa: F401
    monkeypatch.setattr("soundfile.info", lambda p: type("I", (), {"duration": 16.0})())
    lanes._CACHE.clear()
    lanes._CH_CACHE.clear()
    return marks


def test_chords_heard_again_favouring_his_pick_in_the_same_named_part(song):
    before = lanes.chord_lane("x")["blocks"]
    first = [x["chord"] for x in before if x["b0"] < 16]
    assert first == ["Am"]
    lanes.set_chord("x", 0, "C", b1=16, draft=True)
    lanes.section_done("x", "ton", 0, draft=True)
    after = lanes.chord_lane("x")["blocks"]
    assert [x["chord"] for x in after if x["b0"] < 16] == ["C"] and after[0]["by"] == "andy" and after[0]["app"] == "Am"
    assert {x["chord"] for x in after if x["b0"] >= 16} == {"C"}  # the repeat favours his chord, by the app
    assert all(x["by"] == "app" for x in after if x["b0"] >= 16)


def test_the_listening_models_chords_are_never_heard_again_by_the_older_reader(song, monkeypatch):
    """Dec 29: finishing a part's chords replaced the rest of the song with the older reader's chords."""
    import chords as CH
    t = np.arange(0, 32, 0.05)
    ch = ["F" if x < 8 else "Bb" if x < 12 else "F" if x < 14 else "Gm" for x in t]  # what the model read
    monkeypatch.setattr(E, "_chord_frames", lambda p: (ch, t))
    monkeypatch.setattr(E, "_saved", lambda f, kind: {"ch": ch} if kind == f"chords{CH.VERSION}" else None)
    monkeypatch.setattr(CH, "lv_ready", lambda: True)
    monkeypatch.setattr(lanes, "_chroma", lambda p: pytest.fail("heard again"))
    read = [(x["b0"], x["chord"]) for x in lanes.chord_lane("x")["blocks"]]
    assert read == [(0, "F"), (16, "A#"), (24, "F"), (28, "Gm")]
    lanes.section_done("x", "ton", 0, draft=True)  # Enter on the first Verse: right as it is
    assert [(x["b0"], x["chord"]) for x in lanes.chord_lane("x")["blocks"]] == read
    lanes.set_chord("x", 0, "Dm", b1=16, draft=True)  # it was a Dm: so is that F in the next Verse, nothing else moves
    assert [(x["b0"], x["chord"], x["by"]) for x in lanes.chord_lane("x")["blocks"]] == [
        (0, "Dm", "andy"), (16, "A#", "app"), (24, "Dm", "app"), (28, "Gm", "app")]
    monkeypatch.setattr(lanes, "learned", lambda: {"chords": {"k": 9}})  # numbers learned for the older reader
    lanes.set_chord("x", 0, None, draft=True)
    assert [(x["b0"], x["chord"]) for x in lanes.chord_lane("x")["blocks"]] == read


def test_drafts_until_the_step_is_saved(song):
    lanes.set_chord("x", 0, "Dm", b1=16, draft=True)
    lanes.section_done("x", "ton", 0, draft=True)
    assert "chord_fix" not in song or not song["chord_fix"]  # not his answer yet
    assert lanes.lane("x", "ton")["draft"] and lanes.lane("x", "ton")["ok"] == ["0"]
    lanes.commit("x", "ton")
    assert song["chord_fix"]["0"]["c"] == "Dm" and song["lane_ok"]["ton"] == ["0"] and not song.get("lane_draft")
    lanes.set_chord("x", 0, None, draft=True)  # back to the app's, as a draft
    assert lanes.chord_lane("x")["blocks"][0]["by"] == "app" and song["chord_fix"]["0"]["c"] == "Dm"


def test_drum_name_fills_every_part_with_the_same_pattern(song, monkeypatch):
    """Andy 19:56 Dec 17: one rhythm set fills it in wherever else that beat plays, whatever Scan called it,
    but never over a part he named himself."""
    rock = np.r_[[1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1, 0, 0, 0, 0, 0], [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0], [1, 0] * 8]
    four = np.r_[[1, 0, 0, 0] * 4, [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0], [0, 0, 1, 0] * 4]
    raw = [{"b0": float(i * 8), "b1": float(i * 8 + 8), "vec": v, "bpm": 120.0, "swung": False}
           for i, v in enumerate([rock, four, rock, rock])]
    monkeypatch.setattr(lanes, "_cached", lambda rel, kind, fn: [dict(x) for x in raw] if kind == "drums" else [])
    assert [x["name"] for x in lanes.drum_lane("x")["blocks"]] == ["Rock", "Four on the floor", "Rock", "Rock"]
    song["drum_fix"] = {"24": "Motown"}  # he named the last one himself earlier
    out = lanes.set_drum("x", 0, "Funk")["blocks"]
    assert [x["name"] for x in out] == ["Funk", "Four on the floor", "Funk", "Motown"]
    assert [x["by"] for x in out] == ["andy", "app", "andy", "andy"] and out[0]["app"] == "Rock A"
    assert out[1]["guesses"][0] == "Four on the floor" and len(out[1]["guesses"]) == 19
    assert out[0]["twin"] == out[2]["twin"] != out[1]["twin"]


def test_old_drum_names_in_saved_picks_read_as_new(song, monkeypatch):
    rock = np.r_[[1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1, 0, 0, 0, 0, 0], [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0], [1, 0] * 8]
    monkeypatch.setattr(lanes, "_cached", lambda rel, kind, fn: [{"b0": 0.0, "b1": 8.0, "vec": rock}] if kind == "drums" else [])
    song["drum_fix"] = {"0": "Boom bap"}
    assert lanes.drum_lane("x")["blocks"][0]["name"] == "Hip-hop"
    song["lane_cuts"] = {"drm": [{"b": 0, "n": "One drop", "l": "A", "by": "andy"}, {"b": 8, "n": ""}]}
    assert lanes.lane("x", "drm")["blocks"][0]["name"] == "Reggae"
    assert lanes.set_cuts("x", "drm", [{"b": 0, "n": "Disco"}, {"b": 8, "n": ""}])["blocks"][0]["name"] == "Four on the floor"


def test_song_score_boxes_say_what_moved(song, monkeypatch):
    monkeypatch.setattr(lanes, "_cached", lambda rel, kind, fn: [])
    import train
    monkeypatch.setattr(train, "_read", lambda: {"songs": {"x": {"done": [True, False, True, False, True, False, False, True]}}})
    song.update(drop=10.0, app_guess={"drop": 14.0, "parts": [{"b": 0, "name": "Verse"}, {"b": 20, "name": "Bridge"}]},
                parts=[{"b": 0, "name": "Verse", "by": "andy"}, {"b": 16, "name": "Bridge", "by": "andy"}])  # two Verses would score as one
    lanes.set_chord("x", 0, "C", b1=16)
    lanes.section_done("x", "ton", 0, draft=False)
    sc = {s["name"]: s for s in lanes.song_score("x")["steps"]}
    assert sc["Bar 1"]["boxes"][0]["s"] == "fix" and "earlier" in sc["Bar 1"]["boxes"][0]["tip"]  # Bar 1 is its own step (Andy 05:04 Dec 18)
    assert [b["s"] for b in sc["Parts"]["boxes"]] == ["ok", "fix"] and "moved bar 6 → 5" in sc["Parts"]["boxes"][1]["tip"]
    ch = sc["Chords + key"]["boxes"]
    assert ch[0]["s"] == "fix" and "Am → C" in ch[0]["tip"] and all(b["s"] == "todo" for b in ch[1:])


def test_lane_learn_buttons_gone_but_what_they_kept_still_counts(monkeypatch):
    # Dec 20: Teach Scan is the one way Scan learns; what the old Learn buttons kept still shapes the scan
    assert not hasattr(lanes, "learn")
    monkeypatch.setattr(E, "settings", lambda *a: {"lane_learned": {"drum_examples": [{"name": "Funk", "v": [1.0]}]}})
    assert lanes.drum_examples() == [("Funk", [1.0])]
