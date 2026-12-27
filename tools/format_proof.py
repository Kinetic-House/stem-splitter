"""Format proof (APP-PLAN step 1, ADR 0046/0055/0057): can the app write Live 12 .asd files and tags itself?

Works on a COPY of a folder whose songs Live has already warped and saved (the 2026-12-10 warp-first test).
The originals are never touched.

    python tools/format_proof.py setup  SRC PROOF   # PROOF/live = copy with Live's .asd, PROOF/app = audio only, + edge cases
    python tools/format_proof.py write  PROOF       # write our .asd into PROOF/app (Live's markers, our transients)
    python tools/format_proof.py compare PROOF      # ours vs Live's: clip, warp, transients -> PROOF/report.json
    python tools/format_proof.py tune   PROOF       # grid-search our onset detector against Live's drum transients
    python tools/format_proof.py tags   PROOF       # write test tags into PROOF/app (Live must be closed)
    python tools/format_proof.py verify PROOF       # after opening PROOF/app in Live: hashes unchanged? tags in index?

Needs the asdtool helper (tools/asdtool, built with `dotnet publish -c Release -r osx-arm64 --self-contained`)
at $ASDTOOL or tools/asdtool/bin/asdtool.
"""
import hashlib
import json
import re
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

AUDIO = {".flac", ".wav"}
ASDTOOL = os.environ.get("ASDTOOL") or str(Path(__file__).parent / "asdtool" / "bin" / "asdtool")

# Pass marks, written before the proof runs (ADR 0057).
PASS = {
    "marker_ms": 2.0,            # our markers vs Live's saved markers, per marker
    "transient_match_ms": 10.0,  # a Live transient counts as found if ours is within this
    "transient_recall_drums": 0.90,
    "transient_median_ms": 3.0,  # median |ours - Live's| over matched drum transients
}


def tool(*args):
    out = subprocess.run([ASDTOOL, *map(str, args)], capture_output=True, text=True)
    try:
        res = json.loads(out.stdout)
    except json.JSONDecodeError:
        raise SystemExit(f"asdtool {args[0]} failed: {out.stdout}\n{out.stderr}")
    if not res.get("ok"):
        raise SystemExit(f"asdtool {args[0]} {args[1:]}: {res.get('error')}")
    return res


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def audio_files(folder):
    return sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in AUDIO and not p.name.startswith("._"))


def live_saved(asd_path):
    """Live's .asd is a usable reference only if its default clip was saved with at least two markers."""
    g = tool("read", asd_path)
    return g if g["default_clip_saved"] and len(g["markers"]) >= 2 else None


def stem_type(name):
    n = name.lower()
    return "drums" if "(drm)" in n or n.startswith("drums") else "full" if "(ful)" in n else "other"


# ---------- onsets (our transients) ----------
DETECT = {"delta": 0.07, "gap_ms": 30.0, "k": 8}


_TRANSIENTS = {}  # (file, size, mtime, settings) -> onsets; Andy 02:09 Dec 27 ("where it lags"), see transients
CACHE_DIR = None  # set by the app (engine._fp): onsets kept on disk too, so a restart or the idle warm-up keeps them (Dec 27)


def _disk_key(key):
    import hashlib
    return Path(CACHE_DIR) / (hashlib.sha1(repr(key).encode()).hexdigest()[:24] + ".json") if CACHE_DIR else None


def transients(path, hop=256, n_fft=1024, delta=None, gap_ms=None, k=None):
    """Spectral-flux onsets, backtracked to the attack start. Returns [[frame, energy 0..1], ...].
    Remembered per file (by size and change time) and settings: every Bar 1 move or Regrid re-wrote the .asd files
    and found the same onsets again (0.8 s of a 1.7 s save on a 4-minute song). The last 64 are kept."""
    delta = DETECT["delta"] if delta is None else delta
    gap_ms = DETECT["gap_ms"] if gap_ms is None else gap_ms
    k = DETECT["k"] if k is None else k
    try:
        st = os.stat(path)
        key = (os.path.realpath(str(path)), st.st_size, st.st_mtime_ns, hop, n_fft, float(delta), float(gap_ms), int(k))
    except OSError:
        key = None
    if key is not None and key in _TRANSIENTS:
        return [list(x) for x in _TRANSIENTS[key]]
    dk = _disk_key(key) if key is not None else None
    out = None
    if dk is not None:
        try:
            out = json.loads(dk.read_text())
        except (OSError, ValueError):
            out = None
    if out is None:
        out = _transients(path, hop, n_fft, delta, gap_ms, k)
        if dk is not None:
            try:
                dk.parent.mkdir(parents=True, exist_ok=True)
                tmp = dk.with_suffix(".tmp")
                tmp.write_text(json.dumps([[int(f), float(e)] for f, e in out]))
                tmp.replace(dk)
            except OSError:
                pass
    if key is not None:
        if len(_TRANSIENTS) >= 64:
            _TRANSIENTS.pop(next(iter(_TRANSIENTS)))
        _TRANSIENTS[key] = [list(x) for x in out]
    return out


def _transients(path, hop, n_fft, delta, gap_ms, k):
    y, sr = sf.read(path, dtype="float32", always_2d=True)
    m = y.mean(axis=1)
    if len(m) < n_fft:
        return []
    win = np.hanning(n_fft).astype(np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(m, n_fft)[::hop] * win
    mag = np.log1p(100 * np.abs(np.fft.rfft(frames, axis=1)))
    flux = np.maximum(mag[1:] - mag[:-1], 0).sum(axis=1)
    flux = np.concatenate([[0], flux])
    if flux.max() <= 0:
        return []
    flux /= flux.max()
    # adaptive threshold: local mean + delta, local maximum within ±3 frames, at least 30 ms apart
    pad = np.pad(flux, k, mode="edge")
    local_mean = np.convolve(pad, np.ones(2 * k + 1) / (2 * k + 1), mode="valid")
    local_max = np.maximum.reduce([np.roll(flux, s) for s in range(-3, 4)])
    peaks = np.where((flux >= local_max) & (flux > local_mean + delta))[0]
    out, last = [], -10**9
    min_gap = max(1, int(gap_ms / 1000 * sr / hop))
    w = max(1, int(0.001 * sr))  # 1 ms energy envelope
    energy = np.sqrt(np.convolve(m.astype(np.float64) ** 2, np.ones(w) / w, mode="same"))
    for p in peaks:
        if p - last < min_gap:
            continue
        last = p
        # backtrack: last point before the rise, i.e. where the short-time energy last sits below
        # 10% of the way from the window's floor to its peak (window: 25 ms before to 10 ms after the flux frame)
        c = p * hop + n_fft // 2
        lo, hi = max(0, c - int(0.025 * sr)), min(len(energy), c + int(0.01 * sr))
        seg = energy[lo:hi]
        if len(seg):
            pk = int(np.argmax(seg))
            th = seg.min() + 0.1 * (seg[pk] - seg.min())
            below = np.where(seg[:pk + 1] < th)[0]
            start = lo + (int(below[-1]) if len(below) else 0)
        else:
            start = c
        start = int(min(max(start, 0), len(m) - 1))
        out.append([start, round(float(flux[p]), 4)])
    out.sort()
    return out


# ---------- setup ----------
def setup(src, proof):
    src, proof = Path(src), Path(proof)
    live, app = proof / "live", proof / "app"
    if proof.exists():
        raise SystemExit(f"{proof} already exists; pick a new folder (nothing is overwritten)")
    live.mkdir(parents=True)
    app.mkdir()
    n = 0
    for p in audio_files(src):
        asd = p.with_name(p.name + ".asd")
        if not asd.exists():
            continue
        shutil.copy2(p, live / p.name)
        shutil.copy2(asd, live / asd.name)
        shutil.copy2(p, app / p.name)
        n += 1
    # edge cases, made from the first full track (or first file)
    fulls = [p for p in audio_files(live) if stem_type(p.name) == "full"] or audio_files(live)
    base = fulls[0]
    y, sr = sf.read(base, always_2d=True)
    edge = {
        "Edge Accénted #1 & Co (ful).flac": (y, sr),
        "Edge Mono (ful).flac": (y.mean(axis=1, keepdims=True), sr),
    }
    if sr != 48000:
        idx = np.linspace(0, len(y) - 1, int(len(y) * 48000 / sr))
        edge["Edge 48k (ful).flac"] = (np.stack([np.interp(idx, np.arange(len(y)), y[:, c]) for c in range(y.shape[1])], 1), 48000)
    if len(y) / sr < 380:
        reps = int(np.ceil(400 * sr / len(y)))
        edge["Edge Long 6m40 (ful).flac"] = (np.tile(y, (reps, 1))[: 400 * sr], sr)
    for name, (data, rate) in edge.items():
        sf.write(app / name, data, rate, subtype="PCM_24")
    meta = {"source": str(src), "base_for_edges": base.name, "edges": list(edge), "low_confidence": "Edge Mono (ful).flac"}
    (proof / "proof.json").write_text(json.dumps(meta, indent=2))
    print(f"copied {n} Live-warped files; made {len(edge)} edge-case files in {app}")


# ---------- write ----------
def write(proof):
    proof = Path(proof)
    meta = json.loads((proof / "proof.json").read_text())
    live, app = proof / "live", proof / "app"
    ledger, results = {}, {}
    template = next((a for a in sorted(live.glob("*.asd")) if not a.name.startswith("._") and live_saved(a)), None)
    for p in audio_files(app):
        golden_src = live / p.name
        if golden_src.exists():
            g = live_saved(golden_src.with_name(golden_src.name + ".asd"))
            if not g:
                print(f"skip {p.name}: Live never saved a warp for it")
                continue
            markers, mode = g["markers"], g["warp"]["Mode"]
            end = g["clip"]["LoopEnd"] if not g["clip"]["LoopOn"] else g["clip"]["OutMarker"]
            start = g["clip"]["LoopStart"] + (g["clip"]["SampleOffset"] if g["clip"]["LoopOn"] else 0)
        else:  # edge case: borrow the base song's markers (same audio timing), or 2 markers for "low confidence"
            base = live / meta["base_for_edges"]
            g = tool("read", base.with_name(base.name + ".asd"))
            markers, mode, start = g["markers"], g["warp"]["Mode"], 0.0
            info = sf.info(p)
            if p.name == meta["low_confidence"]:
                bpm = 60 * (markers[-1][0] - markers[0][0]) / (markers[-1][1] - markers[0][1])
                markers = [markers[0], [markers[0][0] + 0.03125, markers[0][1] + 0.03125 * 60 / bpm]]
            elif info.duration > 380:  # long edge: tile markers along the repeated audio
                bpm = 60 * (markers[-1][0] - markers[0][0]) / (markers[-1][1] - markers[0][1])
                markers = [markers[0], [markers[0][0] + bpm * (info.duration - 1 - markers[0][1]) / 60, info.duration - 1]]
            end = markers[-1][0]
        res = write_one(p, markers, mode, start, end, template)
        ledger[p.name + ".asd"] = res["sha256"]
        results[p.name] = {"mode": mode, "markers": len(markers), "transients": res["n_transients"]}
        print(f"wrote {p.name}.asd  {mode:10s} {len(markers):3d} markers {res['n_transients']:5d} transients")
    (proof / "ledger.json").write_text(json.dumps(ledger, indent=2))
    (proof / "written.json").write_text(json.dumps(results, indent=2))


def write_one(audio, markers, mode, start, end, template=None, read_only=False, detect=None, resolution=None, clip=None):
    y, sr = sf.read(audio, dtype="float32", always_2d=True)
    tr = transients(audio, **(detect or {}))
    with tempfile.TemporaryDirectory() as td:
        raw = Path(td) / "a.f32"
        raw.write_bytes(np.ascontiguousarray(y).tobytes())
        job = {"out": str(audio) + ".asd", "raw": str(raw), "channels": y.shape[1], "file_size": Path(audio).stat().st_size,
               "transients": tr, "markers": markers, "mode": mode, "clip_start_beat": start, "clip_end_beat": end,
               "template": str(template) if template else "", "read_only": read_only}
        if resolution is not None:
            job["transient_resolution"] = resolution
        job.update(clip or {})  # loop brace + launch settings (app, ADR 0067)
        jp = Path(td) / "job.json"
        jp.write_text(json.dumps(job))
        res = tool("write", jp)
    res["n_transients"] = len(tr)
    return res


# ---------- re-trim test (ADR 0046: stem .asd follows the full song's grid after any trim) ----------
def retrim(proof, cut_s=0.5):
    """Cut cut_s more off the start of one stem copy and rewrite its .asd with markers shifted by the cut."""
    proof = Path(proof)
    app = proof / "app"
    stems = [p for p in audio_files(app) if stem_type(p.name) != "full" and not p.name.startswith(("Edge", "Retrim"))]
    if not stems:
        raise SystemExit("no stem to re-trim")
    s = stems[0]
    g = tool("read", s.with_name(s.name + ".asd"))
    y, sr = sf.read(s, always_2d=True)
    for i, cut in enumerate([cut_s, cut_s * 2], 1):  # trim, then re-trim further
        out = app / f"Retrim{i} {s.name}"
        sf.write(out, y[int(cut * sr):], sr, subtype="PCM_24")
        mk = [[b, round(t - cut, 6)] for b, t in g["markers"] if t - cut >= 0]
        if len(mk) < 2:
            raise SystemExit("too few markers left after the cut")
        clip_end = g["clip"]["LoopEnd"]
        res = write_one(out, mk, g["warp"]["Mode"], 0.0, clip_end)
        lp = proof / "ledger.json"
        ledger = json.loads(lp.read_text()) if lp.exists() else {}
        ledger[out.name + ".asd"] = res["sha256"]
        lp.write_text(json.dumps(ledger, indent=2))
        print(f"{out.name}: cut {cut:.2f}s, {len(mk)} markers shifted")


# ---------- compare ----------
def compare(proof):
    proof = Path(proof)
    live, app = proof / "live", proof / "app"
    report, ok = {}, True
    for p in audio_files(live):
        g = live_saved(live / (p.name + ".asd"))
        if not g or not (app / (p.name + ".asd")).exists():
            print(f"skip {p.name}: no saved Live warp to compare with")
            continue
        a = tool("read", app / (p.name + ".asd"))
        dm = max(abs(x[1] - y[1]) * 1000 for x, y in zip(a["markers"], g["markers"]))
        sr = sf.info(p).samplerate
        lt = [t[0] for t in g["transients"]]
        ot = np.array([t[0] for t in a["transients"]] or [10**12])
        d = [abs(ot[np.argmin(abs(ot - x))] - x) / sr * 1000 for x in lt]
        found = [x for x in d if x <= PASS["transient_match_ms"]]
        r = {
            "type": stem_type(p.name),
            "markers_live": len(g["markers"]), "markers_ours": len(a["markers"]), "marker_max_ms": round(dm, 3),
            "mode_live": g["warp"]["Mode"], "mode_ours": a["warp"]["Mode"],
            "transients_live": len(lt), "transients_ours": len(a["transients"]),
            "transient_recall": round(len(found) / len(lt), 3) if lt else None,
            "transient_median_ms": round(float(np.median(found)), 2) if found else None,
            "clip_live": g["clip"], "clip_ours": a["clip"],
            "head_table_live": g["head_table"][:3], "has_tempo_estimate_live": g["has_tempo_estimate"],
        }
        r["pass"] = (dm <= PASS["marker_ms"] and r["mode_live"] == r["mode_ours"] and
                     (r["type"] != "drums" or (r["transient_recall"] or 0) >= PASS["transient_recall_drums"]
                      and (r["transient_median_ms"] or 99) <= PASS["transient_median_ms"]))
        ok &= r["pass"]
        report[p.name] = r
        print(f"{'PASS' if r['pass'] else 'FAIL'} {r['type']:5s} markers Δ{dm:6.2f} ms  transients {len(a['transients']):4d}/{len(lt):4d} "
              f"recall {r['transient_recall']}  median {r['transient_median_ms']} ms  {p.name}")
    (proof / "report.json").write_text(json.dumps({"pass_marks": PASS, "all_pass": ok, "files": report}, indent=2))
    print("ALL PASS" if ok else "SOME FAIL", "->", proof / "report.json")


# ---------- tune the onset detector against Live's own drum transients ----------
def recall_vs_live(audio, live_tr, **kw):
    sr = sf.info(audio).samplerate
    ours = np.array([t[0] for t in transients(audio, **kw)] or [10**12])
    d = np.array([abs(ours[np.argmin(abs(ours - x))] - x) / sr * 1000 for x in live_tr])
    hit = d <= PASS["transient_match_ms"]
    return float(hit.mean()), float(np.median(d[hit])) if hit.any() else 99.0, len(ours)


def tune(proof):
    proof = Path(proof)
    live = proof / "live"
    drums = []
    for p in audio_files(live):
        if stem_type(p.name) == "drums" and (g := live_saved(live / (p.name + ".asd"))):
            drums.append((p, [t[0] for t in g["transients"]]))
    best = []
    for delta in (0.005, 0.01, 0.02, 0.03, 0.05, 0.07):
        for gap in (20.0, 30.0, 45.0):
            for k in (4, 8, 16):
                rs = [recall_vs_live(p, lt, delta=delta, gap_ms=gap, k=k) for p, lt in drums]
                ratio = np.mean([n / len(lt) for (_, _, n), (_, lt) in zip(rs, drums)])
                row = (round(min(r[0] for r in rs), 3), round(float(np.mean([r[0] for r in rs])), 3),
                       round(float(np.median([r[1] for r in rs])), 2), round(float(ratio), 2), delta, gap, k)
                best.append(row)
                print("min recall %.3f  mean %.3f  median %.2f ms  ours/Live %.2f  delta=%s gap=%s k=%s" % row, flush=True)
    best.sort(key=lambda r: (-r[0], abs(r[3] - 1)))
    print("BEST:", best[0])
    (proof / "tune.json").write_text(json.dumps(best, indent=2))


# ---------- A/B listening set for drum stems ----------
def ab(proof):
    """PROOF/ab: each Live-warped drum stem 4 ways, same markers, for Andy to compare by ear in Live's browser.
    A = Live's own .asd; B = ours, even detector; C = ours, dense detector; D = ours, Beats preserving 1/16 notes."""
    proof = Path(proof)
    live, out = proof / "live", proof / "ab"
    out.mkdir(exist_ok=True)
    variants = {"B ours": ({"delta": 0.01, "gap_ms": 20.0, "k": 16}, None),
                "C ours dense": ({"delta": 0.005, "gap_ms": 20.0, "k": 4}, None),
                "D ours 1-16": ({"delta": 0.01, "gap_ms": 20.0, "k": 16}, 4)}
    ledger_p = proof / "ledger.json"
    ledger = json.loads(ledger_p.read_text()) if ledger_p.exists() else {}
    for p in audio_files(live):
        if stem_type(p.name) != "drums" or not (g := live_saved(live / (p.name + ".asd"))):
            continue
        a = out / f"A Live {p.name}"
        shutil.copy2(p, a)
        shutil.copy2(live / (p.name + ".asd"), a.with_name(a.name + ".asd"))
        ledger["ab/" + a.name + ".asd"] = sha(a.with_name(a.name + ".asd"))
        c = g["clip"]
        start = c["LoopStart"] + (c["SampleOffset"] if c["LoopOn"] else 0)
        end = c["OutMarker"] if c["LoopOn"] else c["LoopEnd"]
        for tag, (det, res) in variants.items():
            f = out / f"{tag} {p.name}"
            shutil.copy2(p, f)
            r = write_one(f, g["markers"], g["warp"]["Mode"], start, end, detect=det, resolution=res)
            ledger["ab/" + f.name + ".asd"] = r["sha256"]
        print("A/B set:", p.name)
    ledger_p.write_text(json.dumps(ledger, indent=2))


# ---------- regrid (ADR 0058: anchor the 1 where the drums come in unless the intro grooves) ----------
def _env(y, sr, ms=5):
    m = np.abs(y.mean(axis=1)) if y.ndim > 1 else np.abs(y)
    n = int(sr * ms / 1000)
    m = m[: len(m) // n * n].reshape(-1, n).max(axis=1)
    return m, sr / n


def flac_tags(path):
    """Vorbis comments of a FLAC file as a dict (lower-case keys); {} for other files. Pure Python, no mutagen."""
    path = Path(path)
    if path.suffix.lower() != ".flac":
        return {}
    out = {}
    with open(path, "rb") as f:
        if f.read(4) != b"fLaC":
            return {}
        last = False
        while not last:
            h = f.read(4)
            if len(h) < 4:
                break
            last, kind, n = bool(h[0] & 0x80), h[0] & 0x7F, int.from_bytes(h[1:4], "big")
            data = f.read(n)
            if kind == 4:
                vl = int.from_bytes(data[:4], "little")
                i = 4 + vl
                cnt = int.from_bytes(data[i:i + 4], "little"); i += 4
                for _ in range(cnt):
                    ln = int.from_bytes(data[i:i + 4], "little"); i += 4
                    k, _, v = data[i:i + ln].decode("utf-8", "replace").partition("=")
                    out[k.lower()] = v
                    i += ln
                break
    return out


def stem_offset(full, stem, sr, path=None):
    """Seconds into the full mix where the (trimmed) stem file starts. Uses the splitter's trim tag
    (STEMSPLIT_TRIM_SAMPLES = "start,end" samples cut) when the stem has one; cross-correlation guessed wrong on
    3 of 12 test stems. Falls back to envelope cross-correlation."""
    if path is not None:
        t = flac_tags(path).get("stemsplit_trim_samples", "")
        if re.fullmatch(r"\d+,\d+", t.strip()):
            return int(t.split(",")[0]) / sr
    fe, fps = _env(full, sr)
    se, _ = _env(stem[: int(sr * 60)], sr)
    se = se - se.mean()
    fe = fe - fe.mean()
    c = np.correlate(fe, se, mode="valid")
    return float(np.argmax(c) / fps)


def name_bpm(path):
    """The song's tempo for picking Beat This's octave: only a tempo Andy set by hand (the app's TAPPED hook). Andy's card
    23:50 Dec 20 ("Drop it everywhere"): the BPM in the file name (MIK's) and MIK's beatgrid tag are no longer used, so
    an untapped song's half/double pick comes from the drums alone (feel.decide)."""
    if TAPPED is not None:
        try:
            t = TAPPED(path)
            if t:
                return float(t)
        except Exception:  # noqa: BLE001
            pass
    return None


def mik_grid_bpm(path):
    """MIK's tempo from its beatgrid tag (base64 JSON with "tempo"), when the name carries no BPM."""
    import base64
    raw = flac_tags(path).get("beatgrid") if Path(path).suffix.lower() == ".flac" else None
    if not raw:
        return None
    try:
        txt = raw.strip()
        js = json.loads(base64.b64decode(txt + "=" * (-len(txt) % 4)).decode("utf-8", "replace").strip("\x00"))
        return float(js.get("tempo")) if js.get("tempo") else None
    except Exception:
        return None


def fit_tempo(beats, y=None, sr=None, snap=0.02):
    """The song's tempo from a straight-line fit of beat number against beat time (2026-12-11). Beat This's beats
    sit on its 50 fps frames, so the median gap only comes in 20 ms steps (115.38, 111.11, 107.14...), up to ~2%
    off. With the audio, each beat first moves to the strongest onset within +-20 ms. Beats Beat This dropped or
    added keep their count (gaps are rounded to whole beats), and beats far off the line are left out of a second
    fit. MIK's BPM is never averaged in: it only picks half/double and flags disagreements."""
    b = np.asarray(beats, float)
    if len(b) < 4:
        return 60.0 / float(np.median(np.diff(b))) if len(b) > 1 else 0.0
    if y is not None and sr:
        from app_steps import onset_snap
        y = np.asarray(y)
        y = y[:, None] if y.ndim == 1 else y
        mk, _ = onset_snap(y, sr, [[float(i), float(t)] for i, t in enumerate(b)], win=snap)
        b = np.array([t for _, t in mk])
    med = float(np.median(np.diff(b)))
    b = b[np.r_[True, np.diff(b) >= 0.5 * med]]  # an added in-between beat is left out, not counted
    idx = np.r_[0.0, np.cumsum(np.maximum(1.0, np.round(np.diff(b) / med)))]
    keep = np.ones(len(b), bool)
    for _ in range(2):
        slope, icpt = np.polyfit(idx[keep], b[keep], 1)
        res = np.abs(b - (slope * idx + icpt))
        keep = res <= max(0.04, 3 * float(np.median(res)))
        if keep.sum() < 4:
            break
    return 60.0 / float(slope)


_BT = None


_BT_NAME = None  # the tracker loaded in this process
BEAT_MODEL = None  # which tracker _beat_this loaded: "md_beat_this run1" or "beat_this final0"


def _beat_this():
    """The beat tracker, loaded once per process (it used to load the model again for every song).
    Andy 23:41 Dec 20: use md_beat_this (masked diffusion, the Beat This authors' 2026 successor: it settles the whole
    song's beats together, so downbeats and tempo come out steadier). Same File2Beats call, (beats, downbeats) back.
    Licence CC BY-NC 4.0: research / non-commercial only, fine for Andy's own library. Falls back to the old Beat This
    if md_beat_this isn't installed. STEMAPP_BEATS=beat_this forces the old one. Default = ONE model of the run1 ensemble:
    on Andy's 51 checked songs (Dec 21) it scored as well as all 3 (tempo 43 vs 41, Bar 1 24 vs 28, Beats row 39 vs 38,
    18 vs 19 ms from his markers) at 12 s a song instead of 31 (old Beat This: 1 s). STEMAPP_MD_MODELS=3 uses all 3."""
    global _BT, BEAT_MODEL, _BT_NAME
    if _BT is None:
        import os
        dev = "mps"
        try:
            import torch
            if torch.cuda.is_available():  # the cloud listener (tools/cloud_scan) on a Lightning GPU
                dev = "cuda"
            elif not torch.backends.mps.is_available():
                dev = "cpu"
        except Exception:  # noqa: BLE001
            pass
        if os.environ.get("STEMAPP_BEATS", "md") != "beat_this":
            try:
                from md_beat_this.inference import File2Beats as MD
                n, steps = int(os.environ.get("STEMAPP_MD_MODELS") or 0), 8
                try:  # Settings › Beats and tempo › Listeners / Passes per listen (the env var still wins)
                    import stepset
                    n = n or max(1, min(3, stepset.val("mdModels", 1)))
                    steps = max(1, min(16, stepset.val("mdSteps", 8)))
                except Exception:  # noqa: BLE001
                    n = n or 1
                _BT = MD(checkpoint_path="run1", device=dev, steps=steps, snippets=True, num_models=n)
                BEAT_MODEL = _BT_NAME = "md_beat_this run1"
                return _BT
            except ImportError:
                pass
        from beat_this.inference import File2Beats
        _BT = File2Beats(checkpoint_path="final0", device=dev, dbn=False)
        BEAT_MODEL = _BT_NAME = "beat_this final0"
    return _BT


CLOUD_BEATS = None  # app hook: fn(path) -> (beats, downs, model name) the cloud's beat model heard (app/cloud.py), or None
TAPPED = None  # app hook: fn(path) -> the BPM Andy set by hand, or None
FEEL = None  # app hook: fn(path, beats, downs, name_bpm) -> (beats, downs, note) or None


def song_beats(full_path):
    """Beat This beats + downbeats for the full song. ADR 0065: the TEMPO is Beat This's (decimal, from its beats);
    MIK's BPM in the name only picks the octave, because Beat This sometimes tracks 8th notes (Otis "Shake" 163 vs
    81, Sam Cooke 179 vs 88). Anything else off by more than 2% goes on the listen list.
    Returns (beats, downs, note)."""
    global BEAT_MODEL
    got = CLOUD_BEATS(full_path) if CLOUD_BEATS is not None else None
    if got is not None:  # the same model's raw output, heard on a cloud GPU; every rule below still runs here
        beats, downs, BEAT_MODEL = got
    else:
        beats, downs = _beat_this()(str(full_path))
        BEAT_MODEL = _BT_NAME
    beats, downs = np.asarray(beats, float), np.asarray(downs, float)
    bpm = name_bpm(full_path)
    if FEEL is not None:  # the app's feel detection settles octave and 3:2 (ADR 0071); the name's BPM is only a hint
        try:
            out = FEEL(full_path, beats, downs, bpm)
            if out:
                return out
        except Exception as e:  # noqa: BLE001
            print(f"feel detection skipped for {Path(full_path).name}: {e}")
    if bpm is None or len(beats) < 8:
        return beats, downs, "no name BPM"
    try:
        y, sr = sf.read(str(full_path), always_2d=True)
    except Exception:  # noqa: BLE001
        y, sr = None, None
    found = fit_tempo(beats, y, sr)
    r = found / bpm
    if 1.8 <= r <= 2.2:  # 8th notes: keep every other beat, on the downbeats' phase; every other downbeat is the bar
        # greedy walk from the first downbeat: next beat = the 8th-note beat nearest to one quarter later (Beat This
        # sometimes drops or adds an 8th, which flips a plain every-other pick, e.g. James Brown)
        q = 2 * float(np.median(np.diff(beats)))
        d0 = int(np.argmin(abs(beats - downs[0]))) if len(downs) else 0
        keep, k = [d0], d0
        while True:
            want = beats[k] + q
            if want > beats[-1] + q / 4:
                break
            k2 = int(np.argmin(abs(beats - want)))
            if k2 <= k:
                k2 = k + 1
            if k2 >= len(beats):
                break
            keep.append(k2)
            k = k2
        back = beats[d0] - q * np.arange(1, int(beats[d0] // q) + 1)  # quarters before the first downbeat
        beats = np.r_[back[::-1][back[::-1] > 0], beats[keep]]
        # downbeats: Beat This's downbeats that land on a kept beat, every other one (they were half bars)
        kept = set(np.round(beats, 3))
        dd = [d for d in downs if round(float(d), 3) in kept]
        downs = np.asarray(dd[::2] if len(dd) > len(beats) / 6 else dd)
        return beats, downs, f"folded double time ({found:.1f} -> {fit_tempo(beats, y, sr):.2f}, name {bpm:g})"
    if 0.45 <= r <= 0.55:  # half time: add the midpoints
        mids = (beats[:-1] + beats[1:]) / 2
        return np.sort(np.r_[beats, mids]), downs, f"filled half time ({found:.1f} -> {found * 2:.2f}, name {bpm:g})"
    if not 0.98 <= r <= 1.02 and 0.9 <= r <= 1.1:  # ADR 0065: >2% off the name's BPM goes on the listen list
        return beats, downs, f"TEMPO OFF {abs(r - 1) * 100:.1f}%: Beat This {found:.2f} vs name {bpm:g} (listen list)"
    if not 0.9 <= r <= 1.1:
        return beats, downs, f"TEMPO MISMATCH: Beat This {found:.1f} vs name {bpm:g} (listen list)"
    return beats, downs, f"tempo ok ({found:.2f}, name {bpm:g})"


def plan_anchor(full_path, drum_path, tonal_path=None, threshold_db=-20.0):
    """Returns dict(anchor_index, beats, downbeats, why). Beat indices refer to Beat This's beat list."""
    beats, downs, tempo_note = song_beats(full_path)
    print(f"  grid: {tempo_note}")
    yf, sr = sf.read(full_path, always_2d=True)
    yd, _ = sf.read(drum_path, always_2d=True)
    yd = yd / (np.abs(yd).max() or 1.0)  # threshold relative to the stem's own peak
    off = stem_offset(yf, yd, sr, drum_path)
    thr = 10 ** (threshold_db / 20)

    def loud(y, t, o):  # peak in the 100 ms after time t (full-mix time), for a stem starting at o
        a = int((t - o) * sr)
        if -0.05 * sr <= a < 0:  # beat a hair before the stem's first sample: read from its start
            a = 0
        if a < 0 or a >= len(y):
            return 0.0
        return float(np.abs(y[a:a + int(0.1 * sr)]).max())

    bi = {round(b, 3): i for i, b in enumerate(beats)}
    entry = None
    for d in downs:
        i = bi.get(round(d, 3), int(np.argmin(abs(beats - d))))
        bar = beats[i:i + 4]
        if len(bar) == 4 and sum(loud(yd, t, off) >= thr for t in bar) >= 3:
            entry = i
            break
    if entry is None:
        return {"anchor": int(np.argmin(abs(beats - downs[0]))), "beats": beats, "why": "no drum entry found", "drum_offset": off}
    intro = beats[:entry + 1]
    why = f"drums enter at {beats[entry]:.2f}s"
    if len(intro) >= 17:
        ibi = np.diff(intro)
        steady = float(np.std(ibi) / np.mean(ibi)) < 0.03
        rhythmic = False
        if tonal_path:
            yt, _ = sf.read(tonal_path, always_2d=True)
            yt = yt / (np.abs(yt).max() or 1.0)
            to = stem_offset(yf, yt, sr, tonal_path)
            rhythmic = np.mean([loud(yt, t, to) >= thr for t in intro]) >= 0.5
        if steady and rhythmic:
            first = int(np.argmin(abs(beats - downs[0])))
            return {"anchor": first, "beats": beats, "why": "intro grooves (steady + rhythmic)", "drum_offset": off}
        why += f"; intro loose (beat-gap spread {np.std(ibi) / np.mean(ibi):.1%})"
    return {"anchor": entry, "beats": beats, "why": why, "drum_offset": off, "nonmusical_intro": entry > 0}


def offset_tag(b1):
    """ADR 0061: beats from the nearest downbeat, signed; '' on the 1. Beat 3 counts forward (+2)."""
    off = b1 if b1 <= 2 else b1 - 4
    if off == 0:
        return ""
    txt = f"{off:+.1f}".rstrip("0").rstrip(".")
    return txt


def first_sound(stem, full, off, sr, thr_db=-40.0, hold_s=0.25, bleed_db=20.0):
    """Song time of a stem's first real sound: the first 50 ms frame from which the stem stays above thr_db for
    hold_s, and is not bleed. Bleed = the stem sits more than bleed_db below the full mix at that moment (a quiet copy
    of other instruments, e.g. piano leaking into the vocal stem). Returns None if nothing qualifies."""
    hop = int(0.05 * sr)
    def rms_frames(y):
        m = y.mean(axis=1) if y.ndim == 2 else y
        n = len(m) // hop
        return np.sqrt(np.mean(m[: n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)
    rs = rms_frames(stem)
    i0 = int(round(off * sr)) // hop
    rf = rms_frames(full)[i0: i0 + len(rs)]
    rf = np.pad(rf, (0, len(rs) - len(rf)), constant_values=1e-6)
    thr = 10 ** (thr_db / 20)
    ok = (rs >= thr) & (rs >= rf * 10 ** (-bleed_db / 20))
    need = max(1, int(round(hold_s / 0.05)))
    win = int(round(3.0 / 0.05))  # the 3 s from a candidate must hold >= 1 s of sound in total, so a short pickup
    run = 0                       # that leads into singing counts, but an isolated burst (separation artifact) doesn't
    for i, v in enumerate(ok):
        run = run + 1 if v else 0
        if run >= need:
            st = i - need + 1
            if ok[st:st + win].sum() * 0.05 >= 1.0:
                return off + st * hop / sr
            run = 0
    return None


def regrid(proof, song_substring):
    """Re-plan one song by ADR 0058 and write full mix + stems into PROOF/regrid (copies) for Andy to hear."""
    proof = Path(proof)
    live, out = proof / "live", proof / "regrid"
    out.mkdir(exist_ok=True)
    files = [p for p in audio_files(live) if song_substring.lower() in p.name.lower()]
    full = next(p for p in files if stem_type(p.name) == "full")
    drum = next(p for p in files if stem_type(p.name) == "drums")
    tonal = next((p for p in files if "(ton)" in p.name.lower()), None)
    plan = plan_anchor(full, drum, tonal)
    beats, a = plan["beats"], plan["anchor"]
    idx = list(range(a, len(beats), 32))  # a marker every 8 bars
    if idx[-1] != len(beats) - 1:
        idx.append(len(beats) - 1)
    markers = [[float(i - a), round(float(beats[i]), 4)] for i in idx]
    print(f"{full.name}: 1.1.1 at {beats[a]:.3f}s ({plan['why']}); {len(markers)} markers")
    yf, sr = sf.read(full, always_2d=True)
    for p in files:
        dst = out / p.name
        shutil.copy2(p, dst)
        if p == full:
            off = 0.0
        else:
            yp, _ = sf.read(p, always_2d=True)
            off = stem_offset(yf, yp, sr, p)
        mk = [[b, round(t - off, 4)] for b, t in markers if t - off >= 0]
        cut = [m for m in markers if m[1] - off < 0]
        if cut and mk:  # marker at the stem's first sample, on the cut segment's tempo
            (b0, t0), (b1, t1) = cut[-1], (mk[0][0], mk[0][1] + off)
            t = off + 0.001
            mk.insert(0, [round(b0 + (t - t0) * (b1 - b0) / (t1 - t0), 6), 0.001])
        if len(mk) < 2:
            print(f"  skip {p.name}: too few markers after offset {off:.2f}s")
            continue
        start_beat = 0.0
        if p != full and stem_type(p.name) != "drums" and plan.get("nonmusical_intro"):
            # ADR 0059: vox/ton in a loose-intro song. Marker 1 at the stem's first sound above -40 dBFS, on the beat
            # nearest to it counted back from the drop at the first section's tempo; marker 2 on the drop's downbeat.
            # Bars keep their place, so the first sound may sit on beat 2, 3 or 4 of bar 1.
            yp, _ = sf.read(p, always_2d=True)
            t_drop = markers[0][1]
            t_fs = first_sound(yp, yf, off, sr)  # -40 dB, sustained, not bleed (Andy)
            if t_fs is not None and t_fs > t_drop + 0.05:
                # first sound after the drop (e.g. singing starts at bar 9): clip starts on it too, markers from the
                # full song's grid, bar position kept
                end_t = off + len(yp) / sr
                mk, b1 = derive_markers(markers, t_fs, end_t, off)
                mk = [[round(float(b), 4), t] for b, t in mk]
                start_beat = float(mk[0][0])
                print(f"    first sound after the drop at {t_fs:.2f}s; name tag (ADR 0061): {offset_tag(b1) or '(none, starts on the 1)'}")
            elif t_fs is not None:
                if t_fs < t_drop - 0.05:
                    spb = (markers[1][1] - markers[0][1]) / (markers[1][0] - markers[0][0])
                    back = max(0.5, round(2 * (t_drop - t_fs) / spb) / 2)  # snapped to 8ths (Andy)
                    b1 = (4 - back % 4) % 4  # position of the first sound inside bar 1
                    shift = b1 + back       # the drop's beat number in this stem
                    mk = [[float(b1), round(t_fs - off, 4)]] + [[b + shift, round(t - off, 4)] for b, t in markers if t - off >= 0]
                    start_beat = float(b1)  # no silence padding (Andy): the clip starts on its first sound
                    print(f"    name tag (ADR 0061): {offset_tag(b1) or '(none, starts on the 1)'}")
        mode = "Beats" if stem_type(p.name) == "drums" else "ComplexPro"
        det = {"delta": 0.005, "gap_ms": 20.0, "k": 4} if mode == "Beats" else None
        write_one(dst, mk, mode, start_beat, mk[-1][0], detect=det)
        print(f"  {p.name}: starts {off:.2f}s into the song, {len(mk)} markers, {mode}, first marker {mk[0]}")


# ---------- drum fill / perc intro split (ADR 0060) ----------
def _lowpass(y, sr, hz):
    mono = y.mean(axis=1) if y.ndim == 2 else y
    spec = np.fft.rfft(mono)
    spec[np.fft.rfftfreq(len(mono), 1 / sr) > hz] = 0
    return np.fft.irfft(spec, len(mono))


def _kick_times(y, sr, thr_db=-20.0):
    """Kick onsets: rises in the <120 Hz envelope within thr_db of that band's peak."""
    mono = y.mean(axis=1)
    spec = np.fft.rfft(mono)
    spec[np.fft.rfftfreq(len(mono), 1 / sr) > 120] = 0  # numpy-only low-pass (no scipy in the warp kit venv)
    low = np.abs(np.fft.irfft(spec, len(mono)))
    hop = int(sr * 0.005)
    env = np.array([low[i:i + hop].max() for i in range(0, len(low) - hop, hop)])
    env = env / (env.max() or 1.0)
    on = (env >= 10 ** (thr_db / 20)) & (np.r_[0, env[:-1]] < 10 ** (thr_db / 20))
    return np.where(on)[0] * 0.005


def pad_to_bar(audio, sr, mk):
    """Live's synced browser preview (and a quantized launch) starts the clip's start marker on the next bar, so a
    clip that starts on an upbeat would play its first hit on the 1. Pad silence back to that bar's downbeat so the
    clip starts on 1.1.1 and the pickup lands on its own beat or sub-beat. Returns (audio, markers)."""
    if not mk or mk[0][0] <= 0:
        return audio, mk
    b1, t1 = mk[0]
    spb = (mk[1][1] - mk[0][1]) / (mk[1][0] - mk[0][0]) if len(mk) > 1 else 0.5
    pad_s = b1 * spb - t1  # time from the bar's downbeat to the file's first sample
    n = max(int(round(pad_s * sr)), 0)
    audio = np.concatenate([np.zeros((n, audio.shape[1]), audio.dtype), audio])
    sh = n / sr
    return audio, [[0.0, 0.0]] + [[b, round(t + sh, 4)] for b, t in mk]


def piece_markers(beats, downs, a, b, t0, every=4):
    """Warp markers for a piece cut from song time a to b, whose file starts at song time t0, on the FULL song's
    grid (Andy: fills/intros use the same warp map as the full song). Beat numbers keep the bar position: a piece
    starting on an upbeat gets its first marker at its first sound, snapped to the nearest 8th, on beat 2/3/4 (or an
    'and') of bar 1. Returns (markers [[beat, sec in file]], bar position of the first marker)."""
    spb = float(np.median(np.diff(beats)))
    down_set = {round(float(d), 3) for d in downs}
    is_down = np.array([round(float(t), 3) in down_set for t in beats])
    k0 = int(np.searchsorted(beats, a - spb / 4))  # first grid beat at/after the piece start (within a 16th)
    if k0 >= len(beats):
        return [], 0.0
    nxt = next((k for k in range(k0, len(beats)) if is_down[k]), k0)
    pos0 = (4 - (nxt - k0) % 4) % 4  # bar position of beat k0 (0 = downbeat)
    num = lambda k: float(pos0 + (k - k0))
    dk = [k for k in range(k0, len(beats)) if beats[k] <= b + 0.02 and is_down[k]]
    step = max(1, every // 4)  # every Nth downbeat (bars)
    keep = ([k0] if (not dk or dk[0] != k0) else []) + dk[::step]
    mk = [[num(k), round(float(beats[k]) - t0, 4)] for k in keep]
    lead = (beats[k0] - a) / spb
    if lead >= 0.25:  # first sound clearly before beat k0: its own first marker on the nearest 8th
        back = max(0.5, round(lead * 2) / 2)
        mk.insert(0, [num(k0) - back, round(a - t0, 4)])
    shift = 4 * np.ceil(-mk[0][0] / 4) if mk and mk[0][0] < 0 else 0.0  # keep beat numbers >= 0, bars aligned
    mk = [[m[0] + shift, m[1]] for m in mk]
    end_t = min(b, float(beats[-1]))
    if mk and end_t - t0 > mk[-1][1] + spb / 2:
        mk.append([round(mk[-1][0] + (end_t - t0 - mk[-1][1]) / spb, 4), round(end_t - t0, 4)])
    return mk, (mk[0][0] % 4 if mk else 0.0)


def regular_beats(beats, t_drop):
    """A clean beat list for warping, walked out from the drop in both directions. The expected next beat is one
    local beat-length away (median of the last 8 accepted gaps); Beat This's beat is taken when it is within 15% of
    a beat of that, otherwise the expected time is used. This fixes intros tracked at half speed (Get Down) or
    erratically (ambient intros) without flattening real drift in live songs."""
    beats = np.asarray(beats, float)
    kd = int(np.argmin(abs(beats - t_drop)))
    spb0 = float(np.median(np.diff(beats[kd:kd + 33]))) if len(beats) - kd > 8 else float(np.median(np.diff(beats)))
    def walk(direction, start, limit):
        out, gaps, t = [], [spb0] * 8, start
        while True:
            spb = float(np.median(gaps[-8:]))
            want = t + direction * spb
            if (direction > 0 and want > limit) or (direction < 0 and want < limit):
                return out
            j = int(np.argmin(abs(beats - want)))
            if abs(beats[j] - want) <= 0.15 * spb:
                got = float(beats[j])
            elif (g := _slow_tracker(beats, t, direction, spb)) is not None:
                got = t + direction * g  # Andy 22:21 Dec 19 (Stop Doggin' Me): the tracker counts this stretch 2-4x slower; split its beat evenly
            elif (g := _tempo_change(beats, t, direction, spb)) is not None:
                got, gaps = t + direction * g, [g] * 8  # a new tempo section: follow Beat This's new beat length
                j = int(np.argmin(abs(beats - got)))
                got = float(beats[j]) if abs(beats[j] - got) <= 0.15 * g else got
            else:
                got = want
            gaps.append(abs(got - t))
            out.append(got)
            t = got
    # back to the top of the file even where Beat This found no beats (Get Down's 6 s pad intro), so every stem
    # can start on its first sound (Andy 22:59)
    back = walk(-1, float(beats[kd]), 0.0)
    fwd = walk(+1, float(beats[kd]), float(beats[-1]) + 0.15 * spb0)
    return np.array(back[::-1] + [float(beats[kd])] + fwd), len(back)


def _slow_tracker(beats, t, direction, spb, n=4):
    """The walk's next beat has no tracked beat, but the tracker's next n gaps are each about 2, 3 or 4 beats long
    (within 8% of the same multiple): it is counting this stretch at half, a third or a quarter speed (Stop Doggin' Me
    flips 195/65). Returns the beat length that splits the first gap evenly, so the walk stays locked instead of
    drifting on its old median. One long gap alone is not enough (made 147 of 3,180 saved grids worse, Dec 19)."""
    b = beats[beats > t + 0.5 * spb] if direction > 0 else beats[beats < t - 0.5 * spb][::-1]
    if len(b) < n:
        return None
    g = np.abs(np.diff(np.r_[t, b[:n]]))
    for k in (2, 3, 4):
        if np.all(np.abs(g / (k * spb) - 1) <= 0.08):
            return float(g[0]) / k
    return None


def _tempo_change(beats, t, direction, spb, n=8):
    """Andy 05:56 Dec 18 (songs with tempo changes): when the walk misses Beat This's beat, is it because the song
    changes tempo here? Yes when Beat This's next n beats (from the one just after t) are steady (each gap within 6%
    of their median), that median is more than 8% off the walk's beat length, and it isn't half or double it (those
    are tracker slips, e.g. an intro tracked at half speed, which the walk keeps fixing; so are 3:2 and 4:3). Returns the new beat
    length or None."""
    b = beats[beats > t + 0.3 * spb] if direction > 0 else beats[beats < t - 0.3 * spb][::-1]
    if len(b) < n + 1 or abs(b[0] - t) > 1.6 * spb:
        return None
    g = np.abs(np.diff(np.r_[t, b[:n]]))
    m = float(np.median(g))
    if m <= 0 or np.max(np.abs(g / m - 1)) > 0.06:
        return None
    r = m / spb
    if abs(r - 1) <= 0.08 or abs(r - 0.5) <= 0.06 or abs(r - 2) <= 0.12:
        return None
    if any(abs(r / q - 1) <= 0.025 for q in (1.5, 2 / 3, 4 / 3, 0.75)):
        return None  # 3:2 and 4:3 are Beat This slipping onto a shuffle's triplets or a dotted pulse (checked on 2,656 grids)
    return m


def _dp(points, tol):
    """Douglas-Peucker on (beat, time): keep the fewest markers so every downbeat stays within tol seconds."""
    if len(points) <= 2:
        return points
    (b0, t0), (b1, t1) = points[0], points[-1]
    errs = [abs(t - (t0 + (b - b0) * (t1 - t0) / (b1 - b0))) for b, t in points[1:-1]]
    i = int(np.argmax(errs)) + 1
    if errs[i - 1] <= tol:
        return [points[0], points[-1]]
    return _dp(points[:i + 1], tol)[:-1] + _dp(points[i:], tol)


def full_song_markers(beats, downs, t_drop, every=32, tol=0.03):
    """The full song's warp markers: 1.1.1 on the drop (ADR 0058/0066), beats regularised from the drop outwards,
    and a marker on a downbeat wherever the music drifts more than tol (30 ms, Andy's drift rule) from a straight
    line; first and last beats always kept. Candidates sit every `every` beats (32 = 8 bars: Andy's "at most one
    drift marker per 8 bars", 23:22 Lucille had too many)."""
    rb, kd = regular_beats(beats, t_drop)
    pts = [[float(k - kd), round(float(rb[k]), 4)] for k in range(len(rb)) if (k - kd) % every == 0]
    if pts[0][0] != float(-kd):
        pts.insert(0, [float(-kd), round(float(rb[0]), 4)])
    last = [float(len(rb) - 1 - kd), round(float(rb[-1]), 4)]
    if pts[-1] != last:
        pts.append(last)
    # 1.1.1 always keeps its own marker (otherwise Live interpolates the 1 and the clip start lands 10-20 ms off)
    z = next(i for i, q in enumerate(pts) if q[0] == 0.0)
    keep = (_dp(pts[:z + 1], tol)[:-1] if z else []) + _dp(pts[z:], tol)
    return [[b, t] for b, t in keep]


def derive_markers(full_mk, a, b, t0):
    """Markers for a piece cut from song time a to b (file starts at song time t0), taken from the FULL song's warp
    markers: the full markers inside the piece plus interpolated ones at its edges, so the piece plays on exactly
    the full song's warp map. Beat numbers are shifted by whole bars so the piece's first sound keeps its place in
    bar 1. Returns (markers, bar position of the first sound)."""
    fb = np.array([m[0] for m in full_mk]); fs = np.array([m[1] for m in full_mk])
    def beat_at(t):
        if t <= fs[0]:
            return fb[0] + (t - fs[0]) * (fb[1] - fb[0]) / (fs[1] - fs[0])
        if t >= fs[-1]:
            return fb[-1] + (t - fs[-1]) * (fb[-1] - fb[-2]) / (fs[-1] - fs[-2])
        return float(np.interp(t, fs, fb))
    ba, bb = beat_at(a), beat_at(b)
    shift = 4 * np.floor(ba / 4 + 1e-6)
    mk = [[round(ba - shift, 4), round(a - t0, 4)]]
    mk += [[round(x - shift, 4), round(t - t0, 4)] for x, t in full_mk if a + 0.02 < t < b - 0.02]
    mk.append([round(bb - shift, 4), round(b - t0, 4)])
    return mk, round((ba - shift) * 2) / 2


def drumsplit(proof, src="live"):
    """ADR 0060 test. For each full song + (drm) stem in PROOF/<src> (plus (ton) if present), find the main drop and
    cut what comes before it into pieces: an upbeat lead-in before the first downbeat -> (fill); whole bars before
    the drop -> (perc); a busy last intro bar right before the drop -> its own (fill). The drop is the first downbeat
    with the biggest jump in the full track's bass (<150 Hz; Andy: the drop has more bass). Bar lines come from the full track's grid; the drum stem only says what plays in each bar.
    Writes cut copies + a per-bar table into PROOF/drumsplit/<src>; originals untouched."""
    proof = Path(proof)
    live, out = proof / src, proof / "drumsplit" / src
    out.mkdir(parents=True, exist_ok=True)
    files = audio_files(live)
    report = []
    for drum in [p for p in files if stem_type(p.name) == "drums"]:
        key = drum.name.lower().replace("(drm)", "")
        full = next((p for p in files if stem_type(p.name) == "full" and p.name.lower().replace("(ful)", "") == key), None)
        ton = next((p for p in files if "(ton)" in p.name.lower() and p.name.lower().replace("(ton)", "") == key), None)
        if not full:
            print(f"skip {drum.name}: no full song next to it")
            continue
        beats, downs, tempo_note = song_beats(full)
        print(f"{full.name}: grid {tempo_note}")
        yf, sr = sf.read(full, always_2d=True)
        yd, _ = sf.read(drum, always_2d=True)
        off = stem_offset(yf, yd, sr, drum)
        ydn = yd / (np.abs(yd).max() or 1.0)
        loud_idx = np.where(np.abs(yd).max(axis=1) >= 10 ** (-20 / 20))[0]
        if not len(loud_idx):
            continue
        t_first = off + loud_idx[0] / sr
        onsets = np.array([off + f / sr for f, _ in transients(drum, delta=0.005, gap_ms=20.0, k=4)])
        spb = float(np.median(np.diff(beats)))
        bars = [d for d in downs if d >= t_first - 0.06]
        # bass per bar, relative to the song's median bar: from the FULL track (used for the drop; run 2 on Andy's
        # 6 songs matched best) and from the tonal stem (reported only: some songs have no bass under an intro groove)
        def bar_levels(x):
            vals = [rms(x, d, e) for d, e in zip(bars, ends)]
            m = float(np.median([rms(x, a, b) for a, b in zip(downs[:-1], downs[1:])])) or 1.0
            return [round(v / m, 2) for v in vals]
        def rms(x, a, b):
            seg = x[max(int(a * sr), 0):max(int(b * sr), 0)]
            return float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0
        ends = bars[1:] + [bars[-1] + 4 * spb] if bars else []
        low = bar_levels(_lowpass(yf, sr, 150))
        tlow = None
        if ton:
            yt, _ = sf.read(ton, always_2d=True)
            toff = stem_offset(yf, yt, sr, ton)
            tlow = bar_levels(np.concatenate([np.zeros(max(int(toff * sr), 0)), _lowpass(yt, sr, 150)]))
        # kicks: drum onsets whose <100 Hz peak is near the level of the song's real kicks (calibrated on the loud half)
        lowd = np.abs(_lowpass(yd, sr, 100))
        lp = np.array([lowd[max(int((t - off) * sr), 0):max(int((t - off) * sr), 0) + int(0.05 * sr)].max(initial=0) for t in onsets])
        ref = float(np.percentile(lp, 75)) if len(lp) else 1.0
        is_kick = lp >= 0.4 * ref
        rows = []
        for i, (d, e) in enumerate(zip(bars, ends)):
            sel = (onsets >= d - 0.03) & (onsets < e - 0.03)
            rows.append({"bar": i + 1, "t": round(float(d), 3), "kicks": int((sel & is_kick).sum()), "hits": int(sel.sum()),
                         "bass": low[i], "ton_bass": None if tlow is None else tlow[i]})
        # drop: the biggest step up in bass within the first 16 bars (next 4 bars vs all bars before), if it is a real
        # jump (>= 1.35x) into a normal bass level (>= 50% of the song's median); otherwise the bass is there from bar 1
        main = rows[0] if rows else None
        best = 0.0
        for i in range(1, min(len(rows), 17)):
            pre = float(np.mean([r["bass"] for r in rows[:i]]))
            post = float(np.mean([r["bass"] for r in rows[i:i + 4]]))
            score = post / max(pre, 0.02)
            if score >= 1.35 and post >= 0.5 and score > best:
                best, main = score, rows[i]
        if main is None:
            continue
        t_main = main["t"]
        # ADR 0060: clear drops are cut automatically; unclear ones go on the listen list for Andy to mark
        clear = best >= 1.8 or (best == 0.0 and (t_main - t_first) / spb <= 6)
        verdict = "clear drop" if clear else "LISTEN LIST (unclear drop: Andy marks it in the page)"
        pieces = []
        pre_beats = (t_main - t_first) / spb
        if pre_beats > 0.1:
            # hits per beat in the intro (beat-level, so a fill of any length is found)
            ib = [t for t in beats if t_first - spb / 2 <= t < t_main]
            dens = [int(((onsets >= t - 0.03) & (onsets < t + spb - 0.03)).sum()) for t in ib]
            med = float(np.median(dens)) if dens else 0.0
            start, end = t_first, t_main
            # lead-in: first sound clearly before the first downbeat -> (fill)
            first_down = next((d for d in downs if d >= t_first - spb / 4), t_main)
            if first_down - t_first >= spb / 4 and first_down < t_main:
                pieces.append(["fill", t_first, first_down])
                start = first_down
            # busy beats right before the drop -> (fill): walk back while a beat has >= 1.5x the intro's median hits
            j = len(ib)
            while j > 0 and ib[j - 1] >= start - 0.02 and med and dens[j - 1] >= max(1.5 * med, med + 2):
                j -= 1
            if j < len(ib) and ib[j] > start + 0.02:
                end = float(ib[j])
                pieces.append(["fill", end, t_main])
            elif j < len(ib):
                end = start  # the whole rest of the intro is busy: one fill
                pieces.append(["fill", start, t_main])
            if end - start > 0.05:
                pieces.append(["perc", start, end])
            if not any(t_first + spb / 4 <= d < t_main - spb / 4 for d in downs):
                pieces = [["fill", t_first, t_main]]  # no downbeat inside: a lead-in shorter than a bar is a fill
            print(f"    intro beat density (hits/beat): {dens}  median {med:g}")
        pieces.sort(key=lambda x: x[1])
        row = {"song": drum.name, "first_sound": round(t_first, 3), "drop": t_main, "verdict": verdict, "bass_step": round(best, 2),
               "pre_beats": round((t_main - t_first) / spb, 2),
               "pieces": [[k, round(a, 3), round(b, 3), round((b - a) / spb, 2)] for k, a, b in pieces], "bars": rows[:12]}
        report.append(row)
        print(f"{drum.name}: first sound {t_first:.2f}s, drop {t_main:.2f}s ({row['pre_beats']} beats before); {verdict}, bass step {best:.2f}")
        for k, a, b, nb in row["pieces"]:
            print(f"    {k}: {a:.2f}-{b:.2f}s ({nb} beats)")
        print("    bars (kicks/hits/full bass/tonal bass vs song median):", " ".join(f"{r['bar']}:{r['kicks']}k/{r['hits']}h/{r['bass']}/{r['ton_bass']}" for r in rows[:12]))
        dense = {"delta": 0.005, "gap_ms": 20.0, "k": 4}
        # 1) the full song's warp map: Andy's hand-saved .asd if there is one (ADR 0046), else written by us
        fdst = out / full.name
        shutil.copy2(full, fdst)
        saved = live_saved(full.with_name(full.name + ".asd")) if full.with_name(full.name + ".asd").exists() else None
        if saved:
            full_mk = saved["markers"]
            shutil.copy2(full.with_name(full.name + ".asd"), fdst.with_name(fdst.name + ".asd"))
            print(f"    full song: using its saved .asd ({len(full_mk)} markers)")
        else:
            fm = full_song_markers(beats, downs, t_main)
            write_one(fdst, fm, "ComplexPro", fm[0][0], fm[-1][0])
            full_mk = tool("read", fdst.with_name(fdst.name + ".asd"))["markers"]  # read back: the file is the grid
            print(f"    full song: wrote .asd, 1.1.1 on the drop, {len(full_mk)} markers")
        # 2) every piece takes its markers from the full song's .asd
        seen = {}
        for k, a, b in pieces:
            seen[k] = seen.get(k, 0) + 1
            tag = k if seen[k] == 1 else f"{k} {seen[k]}"
            ia, ib = max(int((a - off) * sr) - int(0.01 * sr), 0), int((b - off) * sr)
            mk, b1 = derive_markers(full_mk, a, b, off + ia / sr)
            name = drum.name.replace("(drm)", f"{offset_tag(b1) + ' ' if offset_tag(b1) else ''}({tag})")
            dst = out / name
            sf.write(dst, yd[ia:ib], sr, subtype="PCM_24")  # no silence padding (Andy)
            write_one(dst, mk, "Beats", mk[0][0], mk[-1][0], detect=dense)
            print(f"    wrote {name}: {len(mk)} markers, first {mk[0]}")
        im = int((t_main - off) * sr)
        dst = out / drum.name
        sf.write(dst, yd[im:], sr, subtype="PCM_24")
        mk, _ = derive_markers(full_mk, t_main, off + len(yd) / sr, off + im / sr)
        write_one(dst, mk, "Beats", mk[0][0], mk[-1][0], detect=dense)
        print(f"    wrote {drum.name}: {len(mk)} markers, first {mk[0]}")
    (out / "drumsplit.json").write_text(json.dumps(report, indent=1))

# ---------- tags ----------
def tags(proof):
    proof = Path(proof)
    app = proof / "app"
    if subprocess.run(["pgrep", "-x", "Live"], capture_output=True).returncode == 0:
        raise SystemExit("Live is running; close it before writing tags (ADR 0055)")
    known = set(tool("known")["keywords"])
    assigns, new = [], set()
    for p in audio_files(app):
        kw = ["Key|A#m", "Format Proof|Test"]  # ADR 0062: one key tag, as in the names
        if stem_type(p.name) == "drums":
            kw.append("Drums|Breakbeat")
        new |= {k for k in kw if k not in known}
        assigns.append({"file": p.name, "keywords": kw})
    with tempfile.TemporaryDirectory() as td:
        jp = Path(td) / "tags.json"
        jp.write_text(json.dumps({"folder": str(app), "assignments": assigns}, ensure_ascii=False))
        res = tool("tags", jp)
    print(f"tagged {res['files_tagged']} files; new tags this creates: {sorted(new) or 'none'}")


# ---------- verify (after Live has opened PROOF/app) ----------
def verify(proof):
    proof = Path(proof)
    ledger = json.loads((proof / "ledger.json").read_text())
    path = lambda n: proof / n if n.startswith("ab/") else proof / "app" / n
    changed = [n for n, h in ledger.items() if not path(n).exists() or sha(path(n)) != h]
    print(f"{len(ledger) - len(changed)}/{len(ledger)} .asd files unchanged after Live")
    for n in changed:
        print("  CHANGED by Live:", n)
    idx = tool("index", proof / "app")["entries"]
    print(f"Live's index holds tags for {len(idx)} files in {proof / 'app'}")
    (proof / "verify.json").write_text(json.dumps({"changed": changed, "index_entries": idx}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    cmd, *rest = sys.argv[1:] or ["help"]
    fn = {"setup": setup, "write": write, "retrim": retrim, "compare": compare, "tune": tune, "ab": ab, "regrid": regrid, "drumsplit": drumsplit, "tags": tags, "verify": verify}.get(cmd)
    if not fn:
        print(__doc__)
        sys.exit(2)
    fn(*rest)
