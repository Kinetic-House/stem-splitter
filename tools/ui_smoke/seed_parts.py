"""Sandbox seed for parts.test.js: SongFormer segments for every song, a Beats + Bar 1 test, then a Parts test on it.
The sandbox's fake warp: 0.6 s a beat, Bar 1 at 4.8 s (sandbox_server.fake_asd)."""
import json
import os
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app"))
import songformer as SF  # noqa: E402

PORT = os.environ.get("STEMAPP_PORT", "8771")
post = lambda u, b: json.loads(urllib.request.urlopen(urllib.request.Request(f"http://localhost:{PORT}{u}", json.dumps(b).encode(), {"Content-Type": "application/json", "X-Stem-App": "1"})).read())  # noqa: E731
tray = json.loads((Path(os.environ["STEMAPP_STATE"]) / "tray.json").read_text())
B = lambda b: 4.8 + 0.6 * b  # noqa: E731
segs = [(B(-4), B(0.2), "intro"), (B(0.2), B(16.3), "verse"), (B(16.3), B(33.5), "chorus"), (B(33.5), B(47.8), "bridge"), (B(47.8), B(60), "outro"), (B(60), B(62), "silence")]
for x in tray:
    SF.save(x["rel"], segs)
post("/api/tests/next", {"n": 6})
r = post("/api/tests/parts", {"rels": [x["rel"] for x in tray]})
print("parts test:", len(r["rels"]), "songs")
