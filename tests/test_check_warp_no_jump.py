"""In Check, a warp edit never pulls the playhead back to the question's spot (app/ui/rails.js rlWatch, run in node).
Andy 23:32 Dec 18: "I change a warp marker and the playhead goes back there"."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAILS = Path(__file__).resolve().parents[1] / "app" / "ui" / "rails.js"


def run(scenario):
    src = RAILS.read_text()
    fn = src[src.index("function rlSpotOf("):src.index("function rlBox(")]
    watch = src[src.index("function rlSig("):src.index("function rlPartNear(")]
    js = """
let off = 10;  // seconds of Bar 1: moving a warp marker / Bar 1 changes it
const secAt = (b) => off + b * 0.5, barLen = () => 4, railsOn = () => true, ptrDown = false;
const calls = [], zooms = [];
const S = { full: { ab: { duration: 200 } }, info: {}, playing: true, playBeat: 0, cursor: 0, warp: [] };
const RL = { qs: [{ k: 'count' }], i: 0 };
const rlQ = () => RL.qs[RL.i], rlBar = () => {}, rlRoom = () => 1, zoomTo = (a, b) => zooms.push(a);
const tLastSoundBeat = () => 100, tFirstSoundBeat = () => 0, introBeat = () => 0, partsNow = () => [];
function play(tag, at, L) { calls.push([+at.toFixed(3), L ? L.map((x) => +x.toFixed(3)) : null]); S.playLoopArg = L; }
const setTimeout = (f) => f(), clearTimeout = () => {};
""" + fn + watch + scenario
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_inside_loop_keeps_beat_and_view():
    # the question loops bars -2..+2 around Bar 1; he is on beat 3 when a warp edit moves Bar 1 by 0.2 s
    out = run("""rlLoop(); S.playBeat = 3; off = 10.2; rlWatch();
console.log(JSON.stringify({ calls, zooms: zooms.length }));""")
    assert out["calls"][0] == [6.0, [6.0, 14.0]]          # opened on the question's spot, looping
    assert out["calls"][1] == [11.7, [6.2, 14.2]]         # carries on from beat 3 (not back to 6.2), loop follows
    assert out["zooms"] == 1                              # the view did not jump


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_outside_loop_nothing_happens():
    # he clicked bar 20 to listen (plain play, no loop), then moved a warp marker
    out = run("""rlLoop(); S.playLoopArg = null; S.playBeat = 80; off = 10.3; rlWatch();
console.log(JSON.stringify({ calls, zooms: zooms.length }));""")
    assert len(out["calls"]) == 1 and out["zooms"] == 1
