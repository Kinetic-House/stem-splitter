"""Sandbox seed for scanparts.test.js: SongFormer segments for every song (0.6 s a beat, Bar 1 at 4.8 s), nothing else."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app"))
import songformer as SF  # noqa: E402

B = lambda b: 4.8 + 0.6 * b  # noqa: E731
for x in json.loads((Path(os.environ["STEMAPP_STATE"]) / "tray.json").read_text()):
    SF.save(x["rel"], [(B(-8), B(0), "intro"), (B(0), B(16), "verse"), (B(16), B(32), "chorus"), (B(32), B(60), "outro")])
