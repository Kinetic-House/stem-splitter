"""Song status (app/status.py) must give the same answers as the page's rules (app/ui/status.js), so counts on the
Tests panel and Check's next song agree (Dec 17 architecture review idea 3)."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import status  # noqa: E402

DONE = {"st": "done", "reviewed": True}
CASES = [  # (name, tray row, Learn record, check song)
    ("not in the tray yet", None, {}, False),
    ("waiting", {"st": "waiting"}, {}, False),
    ("scanning", {"st": "running"}, {}, False),
    ("damaged", {"st": "failed", "flags": ["can't decode"]}, {}, False),
    ("crashed", {"st": "failed", "flags": []}, {}, False),
    ("no beat", {"st": "done", "pile": "nobeat"}, {}, False),
    ("hard pile", {"st": "done", "pile": "hard"}, {}, False),
    ("flags, no pile", {"st": "done", "flags": ["tempo"]}, {}, False),
    ("easy pile", {"st": "done", "pile": "easy"}, {}, False),
    ("set", DONE, {}, False),
    ("set, then left open", DONE, {"left_open": True, "confirmed_at": 1}, False),
    ("set, then Scan learns from it again", DONE, {"added": True}, False),
    ("added and confirmed", DONE, {"added": True, "confirmed_at": 1}, False),
    ("confirmed in Learn, tray not set", {"st": "done", "pile": "hard"}, {"confirmed_at": 1}, False),
    ("fills to check", {**DONE, "fills_open": True}, {}, False),
    ("first of its kind", DONE, {}, True),
    ("exported", {**DONE, "exported": True}, {}, False),
    ("Set button on, Check never finished (audit Dec 17b)", {"st": "done", "pile": "hard", "set": True}, {}, False),
    ("exported, left open", {**DONE, "exported": True}, {"left_open": True}, False),
]


def test_set_button_wins():  # Andy 15:04 UTC Dec 17 (card): a song with the Set button on counts as set everywhere
    assert status.status_of({"st": "done", "pile": "hard", "set": True})["finished"]
    assert not status.status_of({"st": "done", "pile": "hard"})["finished"]


def test_reopened_song_is_not_done():
    assert status.status_of(DONE)["finished"]
    assert not status.status_of(DONE, {"left_open": True, "confirmed_at": 1})["finished"]
    assert not status.status_of(DONE, {"added": True})["finished"]
    assert not status.status_of(None)["finished"]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_same_answers_as_the_page():
    js = ("const {statusOf}=require(process.argv[1]);const c=JSON.parse(require('fs').readFileSync(0,'utf8'));"
          "console.log(JSON.stringify(c.map(([n,x,r,k])=>statusOf(x,r,k))))")
    out = subprocess.run(["node", "-e", js, str(ROOT / "app" / "ui" / "status.js")], input=json.dumps(CASES),
                         capture_output=True, text=True, check=True).stdout
    for (name, x, rec, chk), want in zip(CASES, json.loads(out)):
        assert status.status_of(x, rec, chk) == want, name


def test_open_fills_are_not_done_on_the_server_either(monkeypatch):
    """Dec 24 review: the Lab view and Export read the page's rows (tray_view), so a song whose fills are still open
    is not done, the same as on the page. The stored row has no fills_open, which made it look done."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
    import engine as E
    stored = {"rel": "F/a.flac", "st": "done"}
    view = {**stored, "fills_open": True, "set": False}
    monkeypatch.setattr(E, "tray_view", lambda: [view])
    monkeypatch.setattr(E, "_TRAY_VIEW", {})
    assert E.tray_view_row("F/a.flac")["fills_open"] is True and E.tray_view_row("nope") == {}
    import status
    assert not status.status_of(view, {})["finished"]
