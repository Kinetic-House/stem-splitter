"""Drop review page (Andy 2026-12-11): the app suggests each song's Drop, Andy confirms or nudges it and sets the
Intro (none / downbeat / pickup), then Apply rewrites the full-song and stem warps from his marks.

  ~/Documents/Stem\\ Extractor/warp/.venv/bin/python tools/review/server.py '/Volumes/Andy 4TB/Music Stems/Test 2'
  then open http://localhost:8765

Needs the folder trimmed and split (stems in FOLDER/Stems) for the density suggestion; without stems it falls back
to Beat This's first downbeat. Marks are kept in the state folder (marks.json), never in the music folder."""
import json
import pickle
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app_steps as aps  # noqa: E402
import format_proof as fp  # noqa: E402

FOLDER = Path(sys.argv[1]) if len(sys.argv) > 1 else None
PORT = 8765
STATE = aps.undo_dir(FOLDER) if FOLDER else None
LOCK = threading.Lock()
INFO = {}


def songs():
    return [p for p in sorted(FOLDER.glob("*.flac")) if not p.name.startswith("._")]


def load_marks():
    f = STATE / "marks.json"
    return json.loads(f.read_text()) if f.exists() else {}


def save_marks(m):
    (STATE / "marks.json").write_text(json.dumps(m, indent=1))


def beats_for(p):
    cf = STATE / "beats-cache.pkl"
    with LOCK:
        cache = pickle.loads(cf.read_bytes()) if cf.exists() else {}
    if p.name not in cache:
        cache_val = fp.song_beats(p)[:2]
        with LOCK:
            cache = pickle.loads(cf.read_bytes()) if cf.exists() else {}
            cache[p.name] = cache_val
            cf.write_bytes(pickle.dumps(cache))
    b, d = cache[p.name]
    return np.asarray(b, float), np.asarray(d, float)


def suggest(p, beats, downs):
    """Density finder (best of the Dec 11 sweep: 6/17 exact, 12/17 within a bar): parts playing near their groove
    level, drums on, >= 0.7 x the song's median density in 3 of 4 bars. Returns (time, how)."""
    ph = int(np.argmin(abs(beats - downs[len(downs) // 2]))) % 4 if len(downs) else 0
    bars = beats[ph::4]
    st = FOLDER / "Stems"
    if not (st / f"{p.stem} (drm).flac").exists():
        return float(downs[0] if len(downs) else beats[0]), "first downbeat (no stems yet)"
    parts = []
    for tag, band in (("drm", None), ("drm", (20, 150)), ("ton", (20, 150)), ("ton", (150, 8000)), ("vox", None)):
        f = st / f"{p.stem} ({tag}).flac"
        if not f.exists():
            f = st / "_Silent stems to check" / f"{p.stem} ({tag}).flac"
        parts.append(np.clip(aps.stem_bar_levels(f, bars, band), 0, 1) if f.exists() else np.zeros(len(bars) - 1))
    P = np.vstack(parts)
    dens = P.sum(axis=0)
    ok = (dens >= 0.7 * np.median(dens)) & (P[0] >= 0.2)
    i = next((i for i in range(len(ok) - 3) if ok[i] and ok[i:i + 4].sum() >= 3), 0)
    return float(bars[i]), "density finder"


def info(p):
    if p.name in INFO:
        return INFO[p.name]
    beats, downs = beats_for(p)
    t, how = suggest(p, beats, downs)
    y, sr = sf.read(p, always_2d=True)
    m = np.abs(y).max(axis=1)
    hop = max(1, sr // 100)  # 100 peaks per second
    n = len(m) // hop
    peaks = (m[:n * hop].reshape(n, hop).max(axis=1) * 255).astype(int).tolist()
    tempo = 60.0 / float(np.polyfit(np.arange(len(beats)), beats, 1)[0])
    first = None
    nz = np.flatnonzero(m > 10 ** (-40 / 20))
    if len(nz):
        first = float(nz[0] / sr)
    INFO[p.name] = {"beats": [round(float(b), 4) for b in beats], "suggested": round(t, 4), "how": how,
                    "peaks": peaks, "pps": 100, "duration": len(y) / sr, "tempo": round(tempo, 2),
                    "first_sound": first, "key": (re.match(r"^([A-G][#b]?m?) - ", p.name) or [None, ""])[1]}
    return INFO[p.name]


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/":
            b = (Path(__file__).parent / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
        elif u.path == "/api/songs":
            marks = load_marks()
            self._json({"folder": str(FOLDER), "songs": [{"name": p.name, "mark": marks.get(p.stem)} for p in songs()]})
        elif u.path == "/api/song":
            p = FOLDER / q["name"][0]
            try:
                self._json(info(p) | {"mark": load_marks().get(p.stem)})
            except Exception as e:  # shown in the page, not swallowed
                self._json({"error": f"{type(e).__name__}: {e}"}, 500)
        elif u.path == "/audio":
            self._audio(FOLDER / q["name"][0])
        else:
            self.send_error(404)

    def _audio(self, p):
        size = p.stat().st_size
        rng = self.headers.get("Range")
        a, b = 0, size - 1
        if rng:
            m = re.match(r"bytes=(\d*)-(\d*)", rng)
            if m:
                a = int(m[1]) if m[1] else 0
                b = int(m[2]) if m[2] else size - 1
        b = min(b, size - 1)
        self.send_response(206 if rng else 200)
        self.send_header("Content-Type", "audio/flac")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(b - a + 1))
        if rng:
            self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        self.end_headers()
        with open(p, "rb") as f:
            f.seek(a)
            left = b - a + 1
            while left > 0:
                chunk = f.read(min(1 << 16, left))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    return
                left -= len(chunk)

    def do_POST(self):
        u = urlparse(self.path)
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if u.path == "/api/mark":
            m = load_marks()
            m[Path(body["name"]).stem] = {"drop": body["drop"], "intro": body.get("intro"),
                                          "intro_time": body.get("intro_time"), "confirmed": True}
            save_marks(m)
            self._json({"ok": True})
        elif u.path == "/api/apply":
            m = load_marks()
            drops = {k: v["drop"] for k, v in m.items() if v.get("confirmed")}
            dj = STATE / "drops-from-page.json"
            dj.write_text(json.dumps(drops, indent=1))
            import contextlib
            import io
            buf = io.StringIO()
            try:
                with contextlib.redirect_stdout(buf):
                    for k in drops:
                        aps.warp_full(FOLDER, dj, only=k)
                        aps.warp_stems(FOLDER, only=k)
                self._json({"ok": True, "applied": len(drops), "log": buf.getvalue()})
            except Exception as e:
                self._json({"ok": False, "error": f"{type(e).__name__}: {e}", "log": buf.getvalue()}, 500)
        else:
            self.send_error(404)


if __name__ == "__main__":
    if not FOLDER or not FOLDER.is_dir():
        raise SystemExit("usage: server.py FOLDER")
    print(f"Drop review for {FOLDER}: http://localhost:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
