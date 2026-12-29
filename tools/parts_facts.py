"""What each stem does through the songs whose parts Andy set (Dec 28 2026), so ways of naming parts can be tried and
scored away from the Mac: is anyone singing, is the full band in, does this stretch come back later.

    python tools/parts_facts.py --out DIR [--run 26] [--about]       # read-only on songs; one small .npz a song, resumable

Per song, every quarter second: loudness (dB) of the full song and each stem, 24 mel bands and 12 pitch classes of the
Tonal and Vocals stems. Beside them his parts, the warp, Scan's beats and the parts AI's raw answer. No model runs and
nothing is written outside DIR. One process; songs are read one at a time.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import engine as E  # noqa: E402

SR, HOP = 22050, 5512  # a quarter of a second
STEMS = ("ful", "drm", "ton", "vox")


def load(p: Path):
    """The file in mono at 22,050 Hz (44.1 and 88.2 kHz are halved with a proper filter, others resampled)."""
    import soundfile as sf
    from math import gcd
    from scipy.signal import resample_poly
    y, sr = sf.read(str(p), dtype="float32", always_2d=True)
    y = y.mean(axis=1)
    g = gcd(sr, SR)
    return y if sr == SR else resample_poly(y, SR // g, sr // g).astype("float32")


def facts(files: dict) -> dict:
    """{name: array} for one song's files, {stem: path}."""
    import librosa
    import numpy as np
    out = {}
    for k, p in files.items():
        y = load(p)
        rms = librosa.feature.rms(y=y, frame_length=HOP * 2, hop_length=HOP)[0]
        out[f"{k}_db"] = (20 * np.log10(rms + 1e-6)).astype("float16")
        if k in ("ton", "vox"):
            S = np.abs(librosa.stft(y, n_fft=4096, hop_length=HOP // 4)) ** 2
            for name, X in (("mel", librosa.feature.melspectrogram(S=S, sr=SR, n_mels=24)),
                            ("chroma", librosa.feature.chroma_stft(S=S, sr=SR, norm=None, tuning=0.0))):
                n = X.shape[1] // 4 * 4
                X = X[:, :n].reshape(X.shape[0], -1, 4).mean(axis=2)
                out[f"{k}_{name}"] = (10 * np.log10(X + 1e-8)).astype("float16")
    return out


def about(song: Path, rel: str, m: dict) -> dict:
    """His parts and the grid they sit on."""
    import songformer as SF
    from warpmap import WarpMap
    wm = WarpMap.of(song)
    g = E._cached_beats(song)
    return {"rel": rel, "parts": m.get("parts"), "drop": m.get("drop"), "markers": [[float(b), float(t)] for b, t in (E.read_asd(song) or {}).get("markers") or []],
            "scan": SF.parts_for(song, rel),  # what Scan would say on his grid today
            "bar": E.bar_len(song), "segments": SF.load(rel),
            "part_times": [round(float(wm.time(float(p["b"]))), 3) for p in m["parts"]] if wm else None,
            "bar1": round(float(wm.time(0)), 3) if wm else None,
            "beats": [round(float(t), 3) for t in g[0]] if g is not None else None,
            "downs": [round(float(t), 3) for t in g[1]] if g is not None else None}


def main(argv=None):
    import numpy as np
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=10 ** 6, help="stop after this many songs")
    ap.add_argument("--run", type=int, help="only the songs of this Check round")
    ap.add_argument("--about", action="store_true", help="no sound: his parts, Scan's and the grid of each song, in one about.json")
    a = ap.parse_args(argv)
    only = None
    if a.run:
        import testruns
        only = set(testruns.rels_of(a.run))
        print("songs in the round:", len(only))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    E._nb().flush = lambda *x, **k: None  # looking songs up must not rewrite the notebook index the open app is using
    n, facts_of = 0, []
    for x in E.tray():
        if n >= a.limit:
            break
        if only is not None and x["rel"] not in only:
            continue
        song = E.rel_to_path(x["rel"])
        if not song.is_file():
            continue
        m = E.mark_of(song)
        if not (m.get("parts_by_andy") and m.get("parts")):
            continue
        if a.about:
            n += 1
            facts_of.append(about(song, x["rel"], m))
            continue
        import relfiles
        f = out / relfiles.path_for("songformer", x["rel"]).with_suffix(".npz").name
        n += 1
        if f.exists():
            continue
        t = time.time()
        files = {"ful": song, **{k: E.stem_path(song, k) for k in STEMS[1:]}}
        try:
            d = facts({k: p for k, p in files.items() if p and Path(p).exists()})
            tmp = f.with_name(f.stem + ".part.npz")
            np.savez_compressed(tmp, about=json.dumps(about(song, x["rel"], m)), **d)
            tmp.replace(f)
        except Exception as e:  # noqa: BLE001  one unreadable song never stops the rest
            print(f"skip {song.name}: {type(e).__name__}: {e}", flush=True)
            continue
        print(f"{n} {time.time() - t:.1f}s {song.name}", flush=True)
    if a.about:
        (out / "about.json").write_text(json.dumps(facts_of))
    print("done:", n, "songs with parts Andy set")


if __name__ == "__main__":
    main()
