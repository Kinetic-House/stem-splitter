"""The drift run (tools/drift_run.py): only songs whose drums leave the straight grid, only untouched ones, undone in one step."""
import json
import random
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from test_run_library import LR, lib, marks  # noqa: F401
import drift_run as DR


def band(parts, start=1.0):
    """Beats played at [(beats, bpm), ...]; as Scan hears them (20 ms steps), and the hits."""
    t, hits = start, []
    for n, bpm in parts:
        for _ in range(n):
            hits.append(round(t, 4))
            t += 60 / bpm
    return [round(round(x / 0.02) * 0.02, 2) for x in hits], hits


ALCHEMIST = band([(80, 88), (8, 91), (92, 88)])


def look(beats, hits):
    return DR.judge(beats, {"ful": hits, "drm": hits}, hits[0], hits[-1] + 2)


def test_a_push_of_two_bars_is_found_and_warped():
    r = look(*ALCHEMIST)
    assert r["what"] == "warp" and r["now"]["bad"] and not r["then"]["bad"] and r["then"]["w40"] > 0.95 > r["now"]["w40"]
    assert r["markers"][0][0] < 0 and [0.0, 1.0] in r["markers"]


def test_a_steady_song_stays_straight():
    r = look(*band([(200, 120.3)]))
    assert r["what"] == "on the grid" and r["markers"] == []


def quiet(b, hits, a, z):
    return look(b, [h for h in hits if not a <= h < z])


@pytest.mark.parametrize("bpm", [60, 110, 118, 54])
def test_another_tempo_is_followed_where_the_hits_show_it(bpm):
    r = look(*band([(100, 88), (80, bpm), (60, 88)]))
    assert r["what"] == "warp" and r["follows"] and r["far"].startswith("another tempo") and r["then"]["w40"] > 0.95


def test_another_tempo_nobody_plays_is_left():
    r = quiet(*band([(60, 88), (40, 60), (45, 88)]), 42, 999)
    assert r["what"] == "left" and r["why"].startswith("another tempo: about 60") and "0:4" in r["why"] and not r["markers"]


def test_a_quiet_slow_ending_is_warped_up_to_there():
    r = quiet(*band([(80, 88), (8, 91), (40, 88), (30, 54)]), 89, 999)
    end = r["markers"][-1]
    assert r["what"] == "warp" and 86 < r["until"] < 89 and r["markers"][-2][1] < r["until"] and not r["then"]["bad"] and r["now"]["bad"]
    assert abs((end[1] - r["markers"][-2][1]) / (end[0] - r["markers"][-2][0]) * r["bpm"] / 60 - 1) < 0.01  # its one tempo from there


@pytest.mark.parametrize("bpm", [45, 178])
def test_half_and_double_keep_the_count(bpm):
    r = look(*band([(120, 88), (60, bpm), (60, 88)]))
    assert r["what"] == "warp" and r["then"]["w40"] > 0.95


def test_a_groove_behind_bar_1_is_only_listed():
    b, hits = band([(300, 138)])
    hits = hits[:64] + [round(h + 0.018, 4) for h in hits[64:]]
    r = look(b, hits)
    assert r["what"] == "shift" and 15 < r["by"] < 20 and r["then"]["w20"] > 0.95 and r["markers"] == []


def test_markers_that_take_the_drums_off_are_refused():
    """Secret Love (Dec 31): the markers followed the band, and the drums, on the straight grid until then, left it."""
    b, hits = ALCHEMIST
    on = [round(1 + k * DR.page_beat(b), 4) for k in range(180)]
    r = DR.judge(b, {"ful": hits, "drm": on}, 1.0, hits[-1] + 2, drm_all=on)
    assert r["what"] == "left" and r["why"] == "the drums alone sit worse"


def test_a_plan_hears_a_song_once(lib, monkeypatch, tmp_path):  # noqa: F811
    E, rels, _ = lib
    b, hits = ALCHEMIST
    n = []
    monkeypatch.setattr(DR, "hear", lambda r: n.append(r) or {"b": b, "hits": {"ful": hits, "drm": hits}, "bar1": 1.0, "dur": 130.0, "fills": [], "loose": False, "drm_all": hits})
    one = DR.plan(rels, LR.Hands(), heard=tmp_path / "h.jsonl")
    assert DR.plan(rels, LR.Hands(), heard=tmp_path / "h.jsonl") == one and n == rels
    assert DR.summary(one["rows"]) == {"new": {"warp": 6}}


def test_an_intro_without_drums_follows_the_beats_heard():
    """The Alchemist: 8 bars of synth at 88.7, the drums in at 88, and only the singer's pickup as hits before them."""
    b, h = band([(32, 88.7), (80, 88), (8, 91), (60, 88)], start=0.02)
    hits, one = h[32:], h[32]
    vox = [one - 2.45, one - 0.76, one - 0.71, one - 0.49, one - 0.34]
    r = DR.judge(b, {"ful": hits, "drm": hits, "vox": vox}, one, h[-1] + 2, drm_all=hits)
    m = DR.WarpMap(r["markers"])
    assert r["what"] == "warp" and max(abs(m.time(k - 32) - h[k]) for k in range(0, 32, 4)) < 0.02
    assert all(0.9 < 60 / 88 / ((z[1] - y[1]) / (z[0] - y[0])) < 1.1 for y, z in zip(r["markers"], r["markers"][1:]))
    assert DR.with_intro([[-1.0, 1.0], [0.0, 1.7]], [1.0], 1.7, 0.68) == [[-1.0, 1.0], [0.0, 1.7]]  # a plain pickup stays
    wild = [[-12.0, 0.0], [-8.0, 5.0], [-6.0, 5.4], [0.0, 8.0], [100.0, 68.0]]
    back = DR.with_intro(wild, [8 - 0.6 * k for k in range(13)], 8.0, 0.6)
    assert not DR.jumpy(back) and abs(DR.WarpMap(back).time(-8) - 3.2) < 0.01
    assert DR.with_intro(wild, [], 8.0, 0.6) == [[-13.333, 0.0], *wild[3:]]  # nothing heard there: the one tempo


def test_a_guitar_intro_sits_on_the_guitar():
    """Stuck Between Stations: 16 beats of loose guitar before the drums had one marker (Andy: "i just fixed the intro")."""
    b, h = band([(16, 121), (8, 126), (160, 129)], start=0.4)
    guitar = [t + 0.015 * (-1) ** k for k, t in enumerate(h[:24])]
    one = h[24]
    mk = [[-24.0, guitar[0]], [0.0, one], [160.0, one + 160 * 60 / 129]]
    new = DR.with_intro(mk, b, one, 60 / 129, guitar + h[24:])
    m = DR.WarpMap(new)
    assert np.mean([abs(m.time(k - 24.0) - t) < 0.013 for k, t in enumerate(guitar)]) > 0.9 and [m for m in new if m[0] >= 0] == mk[1:]


def test_no_hits_no_verdict():
    b, _ = ALCHEMIST
    assert DR.judge(b, {"ful": [], "drm": []}, 1.0, 130.0)["what"] == "too few hits"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_grid_is_the_pages_own():
    rnd = random.Random(4)
    sets = [ALCHEMIST[0], band([(200, 120.3)])[0], band([(300, 95.1)])[0], band([(30, 95)])[0], band([(100, 80), (100, 84)])[0]]
    sets += [[round(x + rnd.choice((0, 0, 0, 0.02, -0.02, 0.06)), 2) for x in s] for s in sets]
    sets.append(sets[1][:50] + sets[1][53:])
    js = json.loads(subprocess.run(["node", str(Path(__file__).with_name("drift_page.js"))], input=json.dumps(sets), capture_output=True, text=True, check=True).stdout)
    assert np.allclose(js, [DR.page_beat(s) for s in sets], atol=1e-9)
    assert sum(DR.steady_tempo(s) is not None for s in sets) >= 3


def test_writes_only_untouched_songs_and_undoes(lib):  # noqa: F811
    E, rels, folder = lib
    b, hits = ALCHEMIST
    base = {"what": "warp", "kind": "unsure", "beats": [80, 0.5, 40.0], **{k: v for k, v in look(b, hits).items() if k not in ("what", "beats")}}
    for r in rels[:2]:
        E.save_mark(E.rel_to_path(r), scan_sure={"sure": False, "why": "two listens put the 1 on different beats", "run": 2})
    rows = [{**base, "rel": r, "at": E._nb().position(E.rel_to_path(r))} for r in rels[:4]]
    E._nb().update(E.rel_to_path(rels[1]), by="andy", why="notes", notes="his")  # his now
    E.save_mark(E.rel_to_path(rels[3]), notes="x")  # changed since the plan
    before = {r: marks(E, r) for r in rels}
    assert DR.write(rows, LR.Hands(), folder, None, False, say=lambda s: None) == {} and marks(E, rels[0]) == before[rels[0]]
    rep = DR.write(rows, LR.Hands(), folder, None, True)
    assert rep["warped"] == 2 and rep["left alone"] == {"Andy's": 1, "changed since the plan": 1} and rep["errors"] == rep["other notebooks changed"] == []
    a, c = marks(E, rels[0]), marks(E, rels[2])
    assert a["scan_warp"]["markers"] == base["markers"] and a["drop"] == 1.0 and a["notes"] == "kept" and not a.get("locked")
    assert E.unsure_word(a) == "two listens put the 1 on different beats" and E.unsure_word(c) == DR.MOVES
    assert not list(E.ROOT.rglob("*.asd")) and [marks(E, r) for r in (rels[1], *rels[3:])] == [before[r] for r in (rels[1], *rels[3:])]
    assert DR.keep(rows[0], LR.Hands(), folder) == "has Scan's markers"
    LR.undo(folder, write=True, say=lambda s: None)
    assert [marks(E, r) for r in rels] == [before[r] for r in rels]


def test_a_shift_brings_bar_1_nearer_his():
    b, hits = band([(300, 138)])
    late = [hits[0], *(round(h + 0.018, 4) for h in hits[1:])]  # the swell before the first kick was read as the kick
    row = {"rel": "a.flac", "beats": b, "band_hits": late, "scan_bar1_now": hits[0], "his_drop": hits[0] + 0.018}
    x, = DR.one_truth([row])
    assert x["steady"] and x["was"] == -18 and abs(x["was"] + x["by"]) < 2


def test_redo_locks_the_hits_and_goes_back_in_one_step(lib, monkeypatch, tmp_path):  # noqa: F811
    """Andy Dec 31: "use the drums stem hits to warp in"; the songs warped by the average get every hit on its beat."""
    import hits as H
    E, rels, folder = lib
    rnd = random.Random(3)
    b, h = band([(80, 88), (8, 91), (92, 88)])
    hits = [h[0]] + [round(t + rnd.uniform(-0.02, 0.02), 4) for t in h[1:]]
    was = DR.scanwarp.markers(b, {"ful": hits, "drm": hits}, 1.0, h[-1] + 2, 88.0, average=True)
    got = {"b": b, "hits": {"ful": hits, "drm": hits}, "bar1": 1.0, "dur": h[-1] + 2, "fills": [], "loose": False, "drm_all": hits}
    monkeypatch.setattr(H, "for_warp", lambda song, sh: (dict(sh), hits))
    monkeypatch.setattr(H, "drum_kinds", lambda song: {"kick": hits[::2], "snare": hits[1::2]})
    monkeypatch.setattr(H, "drum_starts", lambda song: {})
    old = []
    for r in rels[:3]:
        g = E._nb().grid(E.rel_to_path(r))
        old.append({"rel": r, "what": "warp", "kind": "unsure", "at": E._nb().position(E.rel_to_path(r)), "bar1": 1.0, "bpm": 88.0, "trust": 1.0, "markers": was, "now": {}, "then": {},
                    "beats": [len(g[0]), round(float(g[0][0]), 4), round(float(g[0][-1]), 4)]})
    (tmp_path / "h.jsonl").write_text("".join(json.dumps({"rel": r["rel"], "at": r["at"], "got": got}) + "\n" for r in old))
    assert DR.write(old, LR.Hands(), folder, None, True)["warped"] == 3
    before = {r: marks(E, r) for r in rels}
    E._nb().update(E.rel_to_path(rels[2]), by="andy", why="notes", notes="his")  # his now
    new = DR.redo(old, tmp_path / "h.jsonl", LR.Hands())
    assert [r["what"] for r in new["rows"]] == ["warp", "warp"] and new["left out"] == {"Andy's": 1}
    r = new["rows"][0]
    assert r["then"]["w10"] > 0.95 > r["now"]["w10"] and all(q >= 0.8 for *_, q in r["windows"]) and r["slip"] < 0.1
    two = folder.with_name(folder.name + "-lock")
    rep = DR.write(new["rows"], LR.Hands(), two, None, True)
    assert rep["warped"] == 2 and not rep["errors"] and E.mark_of(E.rel_to_path(rels[0]))["scan_warp"]["markers"] == r["markers"]
    assert DR.write(new["rows"], LR.Hands(), two, None, True)["left alone"] == {"has other markers": 2}
    LR.undo(two, None, True, say=lambda s: None)
    assert marks(E, rels[0]) == before[rels[0]]


def test_redo_leaves_a_song_whose_count_would_change():
    b, h = ALCHEMIST
    was = [[0.0, 1.0], [100.0, h[96]], [170.0, h[166]]]
    got = {"b": b, "hits": {"ful": h, "drm": h}, "bar1": 1.0, "dur": h[-1] + 2, "fills": [], "loose": False, "drm_all": h}
    assert DR.relock(was, got)["why"] == "the count changes"


def test_a_bar_1_between_the_kicks_is_held_back():
    """Neighborhood #1 (Andy Dec 31): Scan's 1 half a beat after a kick; the kicks were locked to a count that starts wrong."""
    b, h = ALCHEMIST
    was = DR.scanwarp.markers(b, {"ful": h, "drm": h}, h[0], h[-1] + 2, 88.0, average=True)
    got = {"b": b, "hits": {"ful": h, "drm": h}, "bar1": h[0], "dur": h[-1] + 2, "fills": [], "loose": False, "drm_all": h}
    assert DR.relock(was, {**got, "beat_drums": [t + 0.34 for t in h]}).get("why") == "Bar 1 is between two drum hits"
    assert DR.one_off(h[0], b, h) < 0.05 and DR.one_off(h[0], b, []) == 0.0


def test_a_count_in_doubt_is_held_back():
    b = [26.1 + 0.54 * k for k in range(8)]
    b += [b[-1] + 0.71 + 0.54 * k for k in range(8)]
    b += [b[-1] + 0.46 * (k + 1) for k in range(200)]
    assert DR.count_in_doubt(b, b[0], 60 / 130)
    assert not DR.count_in_doubt(ALCHEMIST[0], ALCHEMIST[0][0], 60 / 88)
