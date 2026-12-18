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
const testsOnly = () => true, listRels = () => ['a', 'b', 'c'], inTestRun = () => true, testNextRel = () => 'b';
const stepKeyOf = () => 'answer', trainNextAfter = () => null;
console.log(JSON.stringify([checkResume('c'), checkResume('a'), checkResume('gone'), checkResume(null)]));"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["c", "b", "b", "b"]
