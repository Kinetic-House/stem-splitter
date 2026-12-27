"""A reload in Check reopens the song he was on, or the next unchecked one (app/ui/shell.js checkResume), run in node."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SHELL = Path(__file__).resolve().parents[1] / "app" / "ui" / "shell.js"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_check_resume():
    src = SHELL.read_text()
    fn = src[src.index("function checkResume("):src.index("function openInLearn(")]
    js = fn + """
const S = { train: { songs: { a: { done: [1,0,0,0,0,0,0,true] } } }, stepTop: 'a' };
const testsOnly = () => true, listRels = () => ['a', 'b', 'c', 'd'], inTestRun = () => true, testNextRel = () => 'b';
const testDone = (r) => r === 'a' || r === 'd';  // a: Bar 1 checked, d: a set (locked) song
const stepKeyOf = () => 'answer', trainNextAfter = () => null;
console.log(JSON.stringify([checkResume('c'), checkResume('a'), checkResume('d'), checkResume('gone'), checkResume(null)]));"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["c", "b", "b", "b", "b"]


TESTS = Path(__file__).resolve().parents[1] / "app" / "ui" / "tests.js"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_check_queue_done_and_next():
    """A test song is done for now when its Bar 1 is checked or it's set (padlock); Next skips done songs, then skipped."""
    src = TESTS.read_text()
    fn = src[src.index("const DONE_BAR1"):src.index("function testPct(")]
    js = """const WARP_FIRST = true;
const S = { train: { songs: { a: { done: [1,0,0,0,0,0,0,true] }, c: { skipped_at: 5 } } }, lib: [{ rel: 'b', locked: true }] };
const libItem = (r) => S.lib.find((d) => d.rel === r);  // songlist.js libItem (a memoised lookup)
const testsShownRun = () => ({ rels: ['a', 'b', 'c', 'd', 'e'] }), inTestRun = () => true;
""" + fn + """
console.log(JSON.stringify([['a','b','c','d'].map(testDone), testNextRel(null), testNextRel('d'), testNextRel('e')]));"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [[True, True, False, False], "d", "e", "d"]
