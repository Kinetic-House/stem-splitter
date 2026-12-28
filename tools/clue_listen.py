"""A second clue for the 1 (thread "Improve tempo, Bar 1 and grid accuracy", Dec 28).

Six ways of asking a beat listener again did not count the 1 better (stems, votes, 3 models, the older listener,
re-counting, hearing the body alone). This measures things the listener does not use, on every one of Scan's beats, so
the scoreboard can try rules on them in seconds without the Mac:

  Drums stem   kick  : how hard the low end (30-120 Hz) hits on the beat
               snare : the body (180-400 Hz) and the crack (2-6 kHz) on the beat
               level : how loud the drums are around the beat (is there a drummer here at all)
  Tonal stem   bass  : how hard the low end (40-300 Hz) hits on the beat
               chord : how much the notes change from the beat before to this beat (0 = same chord, 1 = all new)

Read-only: nothing about a song is saved; one JSON written after every song (run again to carry on).

  python tools/clue_listen.py SET.json SCORE.json [--out clues.json]
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

N_FFT, HOP = 2048, 512
WIN = 0.05  # a hit within 50 ms of the beat counts as on it
BANDS = {"kick": (30, 120), "snare": (180, 400), "crack": (2000, 6000), "bass": (40, 300)}


def spec(y: np.ndarray, sr: int) -> np.ndarray:
    """Magnitude spectrogram (frames x bins) of a mono signal, in chunks so a long song stays small in memory."""
    w = np.hanning(N_FFT).astype(np.float32)
    n = max(0, 1 + (len(y) - N_FFT) // HOP)
    out = np.empty((n, N_FFT // 2 + 1), np.float32)
    for a in range(0, n, 4096):
        idx = (np.arange(a, min(n, a + 4096)) * HOP)[:, None] + np.arange(N_FFT)[None, :]
        out[a:a + len(idx)] = np.abs(np.fft.rfft(y[idx] * w, axis=1))
    return out


def band_onset(S: np.ndarray, sr: int, lo: float, hi: float) -> np.ndarray:
    """How much the band's level jumps at each frame (never negative), as a share of the band's own loud level in this
    song (its 95th percentile), so a quiet band's small jumps and a loud song's big ones read alike."""
    f = np.fft.rfftfreq(N_FFT, 1 / sr)
    e = np.sqrt((S[:, (f >= lo) & (f < hi)] ** 2).sum(axis=1))
    top = float(np.percentile(e, 95)) if len(e) else 0.0
    if top <= 0:
        return np.zeros(len(e))
    return np.concatenate([[0.0], np.maximum(0.0, np.diff(e / top))])


def at_beats(env: np.ndarray, beats: np.ndarray, sr: int) -> np.ndarray:
    """The biggest value of a frame envelope within WIN of each beat."""
    t = (np.arange(len(env)) * HOP + N_FFT / 2) / sr
    out = np.zeros(len(beats))
    for i, b in enumerate(beats):
        a, z = np.searchsorted(t, b - WIN), np.searchsorted(t, b + WIN)
        if z > a:
            out[i] = float(env[a:z].max())
    return out


def chroma(S: np.ndarray, sr: int) -> np.ndarray:
    """12 pitch classes per frame from the 60-2000 Hz bins."""
    f = np.fft.rfftfreq(N_FFT, 1 / sr)
    keep = (f >= 60) & (f < 2000)
    pc = (np.round(12 * np.log2(f[keep] / 440.0)).astype(int) + 9) % 12
    M = np.zeros((12, int(keep.sum())), np.float32)
    M[pc, np.arange(len(pc))] = 1.0
    return (S[:, keep] ** 2) @ M.T


def chord_change(C: np.ndarray, beats: np.ndarray, sr: int) -> np.ndarray:
    """1 - cosine likeness of the notes sounding in the beat before and in this beat (the first beat gets 0)."""
    t = (np.arange(len(C)) * HOP + N_FFT / 2) / sr
    edges = np.searchsorted(t, np.concatenate([beats, [beats[-1] + (beats[-1] - beats[-2])]]))
    per = np.array([C[a:z].mean(axis=0) if z > a else np.zeros(12) for a, z in zip(edges[:-1], edges[1:])])
    out = np.zeros(len(beats))
    for i in range(1, len(beats)):
        a, b = per[i - 1], per[i]
        n = float(np.linalg.norm(a) * np.linalg.norm(b))
        out[i] = 0.0 if n <= 0 else 1.0 - float(a @ b) / n
    return out


def mono(path) -> tuple[np.ndarray, int]:
    import soundfile as sf
    y, sr = sf.read(str(path), dtype="float32", always_2d=True)
    return y.mean(axis=1), sr


def clues(beats, drums=None, tonal=None) -> dict:
    """The per-beat clue lists for one song; a stem that is missing leaves its lists out."""
    b = np.asarray(beats, float)
    out = {}
    if drums is not None:
        y, sr = drums
        S = spec(y, sr)
        for k in ("kick", "snare", "crack"):
            out[k] = at_beats(band_onset(S, sr, *BANDS[k]), b, sr)
        out["level"] = at_beats(np.log1p(100 * (S ** 2).sum(axis=1)), b, sr)
    if tonal is not None:
        y, sr = tonal
        S = spec(y, sr)
        out["bass"] = at_beats(band_onset(S, sr, *BANDS["bass"]), b, sr)
        out["chord"] = chord_change(chroma(S, sr), b, sr)
    return {k: [round(float(x), 3) for x in v] for k, v in out.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("set")
    ap.add_argument("score")
    ap.add_argument("--out", default=str(Path.home() / "Documents/Stem Extractor/scan-improve/stem-listen/clues.json"))
    a = ap.parse_args()
    import engine as E
    rels = json.loads(Path(a.set).read_text())
    rows = {r["rel"]: r for r in json.loads(Path(a.score).read_text())["rows"]}
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = json.loads(out.read_text()) if out.exists() else {}
    t_all = time.time()
    for i, rel in enumerate(rels, 1):
        row = rows.get(rel)
        if rel in done or not row or len(row.get("beats") or []) < 8:
            continue
        t0, rec = time.time(), {}
        try:
            song = E.rel_to_path(rel)
            stems = {}
            for name, f in (("drums", E.drum_stem(song)), ("tonal", E.stem_path(song, "ton"))):
                if f and Path(f).exists() and "Silent stems" not in str(Path(f).parent):
                    stems[name] = mono(f)
            rec = clues(row["beats"], **stems)
            rec["stems"] = sorted(stems)
        except Exception as e:  # noqa: BLE001
            rec["error"] = str(e)[:200]
        rec["secs"] = round(time.time() - t0, 1)
        done[rel] = rec
        tmp = out.with_suffix(".tmp")
        tmp.write_text(json.dumps(done))
        tmp.replace(out)
        print(f"{i:3d}/{len(rels)} {time.time() - t_all:5.0f}s {rec['secs']}s {Path(rel).name}", flush=True)
    print(f"done -> {out}")


if __name__ == "__main__":
    main()
