"""A click on a Tonal chord plays it on a soft piano (app/ui/piano.js): the notes picked for each chord, run in node."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

UI = Path(__file__).resolve().parents[1] / "app" / "ui"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_chord_notes():
    sl, pn = (UI / "songlist.js").read_text(), (UI / "piano.js").read_text()
    js = (re.search(r"const SL_PC = .*", sl)[0] + "\n" + sl[sl.index("const SL_IV"):sl.index("function chordKeys(")]
          + pn[pn.index("function pianoVoicing("):pn.index("function pianoLoad(")]
          + "\nconsole.log(JSON.stringify(['C', 'Am', 'F#m7', 'Bbmaj7', 'C/E', 'D#', 'junk', '', null].map(pianoVoicing)));")
    got = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert got == [[48, 60, 64, 67], [45, 57, 60, 64], [42, 54, 57, 61, 64], [46, 58, 62, 65, 69], [40, 60, 64, 67], [51, 63, 67, 70],
                   None, None, None]


def test_every_note_has_a_close_sample():
    have = [int(n) for n in re.findall(r"^  (\d+): '", (UI / "piano-samples.js").read_text(), re.M)]
    assert all(min(abs(n - h) for h in have) <= 1 for n in range(40, 86))
