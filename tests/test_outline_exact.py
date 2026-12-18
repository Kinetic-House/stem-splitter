"""The library strip's outline holds the file's real lowest and highest sample per 50 ms (linear, 8-bit)."""
import base64, os, sys, tempfile
from pathlib import Path
import numpy as np, soundfile as sf

os.environ["STEMAPP_STATE"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import outline  # noqa: E402


def test_exact_min_max():
    f = tempfile.mkdtemp() + "/a.flac"
    y = (np.random.RandomState(1).randn(44100 * 3, 2) * 0.05).astype("float32")
    y[44100 + 500, 0] = 0.9
    y[2 * 44100 + 10, 1] = -0.8
    sf.write(f, y, 44100, subtype="PCM_24")
    d = outline.make(f, upgrade=True)
    assert outline.exact(d)
    lo = np.frombuffer(base64.b64decode(d["lo"]), np.uint8) / 127.5 - 1
    hi = np.frombuffer(base64.b64decode(d["hi"]), np.uint8) / 127.5 - 1
    h = int(0.05 * 44100); n = len(y) // h
    r = y[: n * h].reshape(n, h, 2)
    assert abs(lo[:n] - r.min(axis=(1, 2))).max() < 0.005
    assert abs(hi[:n] - r.max(axis=(1, 2))).max() < 0.005
    assert abs(d["dur"] - 3.0) < 1e-3
