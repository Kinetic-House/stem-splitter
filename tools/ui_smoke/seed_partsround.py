"""Sandbox seed for partsround.test.js: SongFormer segments for every song (seed_segments.py), and a round of the first two
that asks Beats, Bar 1 and Parts (testruns.list_run parts=True). Run it before the page's first look at the Lab tab."""
import json
import os
import runpy
import sys
from pathlib import Path

runpy.run_path(str(Path(__file__).with_name("seed_segments.py")))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app"))
import testruns  # noqa: E402

rels = [x["rel"] for x in json.loads((Path(os.environ["STEMAPP_STATE"]) / "tray.json").read_text())]
print(json.dumps(testruns.list_run(rels[:2], "No singing: parts", parts=True)["rels"]))
