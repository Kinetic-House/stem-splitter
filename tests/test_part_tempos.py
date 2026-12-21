"""Tempo picks from other parts of the song (app/ui/hand.js handPartTempos), run in node.

Andy 04:45 Dec 21: "allow me to also pick other tempos from other parts of song the scan finds". A song whose band
plays 8+ bars at another tempo (The Song Is Over: piano ~90, band ~103) offers that tempo, labelled with where it plays.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

HAND_JS = Path(__file__).resolve().parents[1] / "app" / "ui" / "hand.js"

SCRIPT = r"""
const src = require('fs').readFileSync(process.argv[1], 'utf8');
global.S = {}; eval(src.slice(src.indexOf('const hMSS'), src.indexOf('function handPartTempos')) + 'global.hpt = ' + src.slice(src.indexOf('function handPartTempos')).split('\n// Andy 01:38')[0]);
const song = []; let t = 0.27, end = 0; for (const [d, bpm] of [[60, 90], [180, 103.4]]) { end += d; while (t < end) { song.push(t); t += 60 / bpm; } }
const steady = []; for (let i = 0; i < 400; i++) steady.push(0.5 + i * 60 / 120 + (i % 2 ? 0.004 : -0.004));
console.log(JSON.stringify({ other: hpt(song, 103), all: hpt(song, 0).map((o) => o.label), steady: hpt(steady, 120) }));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_other_parts_tempo_offered():
    r = json.loads(subprocess.run(["node", "-e", SCRIPT, str(HAND_JS)], capture_output=True, text=True, check=True).stdout)
    assert [o["bpm"] for o in r["other"]] == [90]           # the main tempo (103) is not offered again
    assert r["other"][0]["label"].startswith("90 · 0:00-")  # labelled with where it plays
    assert [x.split(" · ")[0] for x in r["all"]] == ["90", "103"]
    assert r["steady"] == []                                # a steady song has no other tempo
