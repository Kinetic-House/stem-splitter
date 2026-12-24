"""In Check the next test song is loaded and warped ahead, after the open one (app/ui/song.js preloadNext), run in node."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SONG = Path(__file__).resolve().parents[1] / "app" / "ui" / "song.js"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_preload_next_in_check():
    src = SONG.read_text()
    fn = src[src.index("async function preloadNext("):src.index("const audioKeep = new Set();")]
    wsrc = (SONG.parent / "warp.js").read_text()  # the warm-up itself (wpSongAudio, wpWarm), not a stand-in
    warm = wsrc[wsrc.index("function wpSongAudio("):wsrc.index("function wpPlayable(")]
    js = fn + warm + """
const S = { tab: 'learn', song: 'a', full: 'A', stemAudio: { drm: 'Ad' } }, done = [], audioKeep = new Set(), preInfo = {}, prePred = { b: 1 };
let preFull = {};
const testsOnly = () => true, testNextRel = () => 'b', decode = async (r) => r, hasSamples = (a) => !!a;  // song.js hasSamples: these stand-in audios are plain names
const api = async () => ({ stems: [{ rel: 'b(drm)', tag: 'drm' }], warp: { markers: [[0, 0], [4, 2]] } });
const wpPts = () => [[0, 0], [4, 2]], wpModeOf = (t) => (t === 'drm' ? 'beats' : 'tones');
const wpGet = (a, p, m) => { done.push(a + ' ' + m); return { p: Promise.resolve() }; };
preloadNext('a').then(() => console.log(JSON.stringify(done)));"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["A tones", "Ad beats", "b tones", "b(drm) beats"]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_copy_plays_once_the_part_around_bar1_holds_the_play_point():
    """warp.js wpPlayable: whole copies play; a part-made copy plays only inside the part around Bar 1."""
    src = (SONG.parent / "warp.js").read_text()
    fn = src[src.index("const WP_NEAR"):src.index("// make the warped copies soon")]
    js = fn + """
const tl = { u: (t) => t }, part = { ready: false, tl, near: { u0: 0, u1: 20 } };
console.log(JSON.stringify([wpPlayable(null, 5), wpPlayable({ ready: true }, 5), wpPlayable({ ready: false, tl }, 5),
  wpPlayable(part, 5), wpPlayable(part, 15), wpPlayable(part, 15, [15, 18]), wpPlayable(part, 15, [15, 25])]));"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [True, True, False, True, False, True, False]


def _preload(has_grid: bool):
    src = SONG.read_text()
    fn = src[src.index("async function preloadNext("):src.index("const audioKeep = new Set();")]
    js = fn + """
const S = { tab: 'learn', song: 'a' }, calls = [], audioKeep = new Set(), preInfo = {}, prePred = { b: 1 };
let preFull = {};
const testsOnly = () => true, testNextRel = () => 'b', decode = async (r) => r, wpPts = () => null, wpWarm = async () => {};
const api = async (p, body) => { calls.push(p + (body ? ' ' + JSON.stringify(body) : '')); return { stems: [], has_grid: HAS }; };
preloadNext('a').then(() => console.log(JSON.stringify({ calls, kept: Object.keys(preFull) })));""".replace("HAS", "true" if has_grid else "false")
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_next_check_song_full_details_come_ahead():
    """Andy 18:14 Dec 21: the next test song's beats, hits and Scan's Bar 1 are asked for ahead; a song with no beat
    grid yet goes to the front of the server's background queue instead (no second md_beat_this run)."""
    r = _preload(True)
    assert r["calls"][:2] == ["/api/song?fast=1&rel=b", "/api/song/heard?rel=b"] and r["kept"] == ["b"]
    r = _preload(False)
    assert r["calls"][:2] == ["/api/song?fast=1&rel=b", '/api/grids-ahead {"rels":["b"],"first":true}'] and r["kept"] == []
