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
    js = fn + """
const S = { tab: 'learn', song: 'a', full: 'A', stemAudio: { drm: 'Ad' } }, done = [], audioKeep = new Set(), preInfo = {}, prePred = { b: 1 };
const testsOnly = () => true, testNextRel = () => 'b', decode = async (r) => r;
const api = async () => ({ stems: [{ rel: 'b(drm)', tag: 'drm' }], warp: { markers: [[0, 0], [4, 2]] } });
const wpPts = () => [[0, 0], [4, 2]], wpModeOf = (t) => (t === 'drm' ? 'beats' : 'tones');
const wpGet = (a, p, m) => { done.push(a + ' ' + m); return { p: Promise.resolve() }; };
preloadNext('a').then(() => console.log(JSON.stringify(done)));"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["A tones", "Ad beats", "b tones", "b(drm) beats"]
