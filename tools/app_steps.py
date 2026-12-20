"""Step-by-step app test (Andy, 2026-12-10). One command per app step, run on a folder of full songs.

  python tools/app_steps.py trim FOLDER [--db -40]     step 2: strip silence in place (ADR 0064), Undo data kept
  python tools/app_steps.py undo-trim FOLDER           put the cut silence back, byte-exact audio
  python tools/app_steps.py strip-tags FOLDER          remove ALL tags and pictures (audio frames untouched)
  python tools/app_steps.py grid FOLDER                step 3: tempo (Beat This), grid and drop per full song; read-only,
                                                       writes grid.json to the state folder
  python tools/app_steps.py warp-stems FOLDER [--only TEXT]  steps 6/7: each stem in FOLDER/Stems gets the full
                                                       song's warp, clip start on the half beat nearest its first sound
  python tools/app_steps.py warp-full FOLDER [DROPS.json] step 4: write each full song's .asd, 1.1.1 on the drop
                                                       (Andy's marked drops override the finder)
"""
import json
import os
import struct
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

# Undo data lives on the internal disk, not in the music folder (files other than audio get removed from Andy's
# folders, e.g. by Mixed In Key; ADR 0055 puts app state on the internal disk).
STATE = Path(os.environ["STEMAPP_UNDO"]) if os.environ.get("STEMAPP_UNDO") else Path.home() / "Documents" / "Stem Extractor" / "state" / "undo"  # tests set STEMAPP_UNDO so they never touch the real undo data


SILENT_DIR = None  # set by the app: where a song folder's silent stems go (Stem App/Silent stems/...)


def undo_dir(folder):
    import hashlib
    folder = Path(folder).resolve()
    d = STATE / (folder.name + "-" + hashlib.sha1(str(folder).encode()).hexdigest()[:8])
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------- FLAC metadata transplant (keep every tag and the cover art when the audio is rewritten) ----------
def _blocks(data):
    assert data[:4] == b"fLaC", "not a FLAC file"
    i, out = 4, []
    while True:
        h = data[i]; last = bool(h & 0x80); kind = h & 0x7F
        n = int.from_bytes(data[i + 1:i + 4], "big")
        out.append((kind, data[i + 4:i + 4 + n]))
        i += 4 + n
        if last:
            return out, i


def _vorbis_set(body, key, value):
    vl = int.from_bytes(body[:4], "little"); vendor = body[4:4 + vl]; i = 4 + vl
    cnt = int.from_bytes(body[i:i + 4], "little"); i += 4
    items = []
    for _ in range(cnt):
        ln = int.from_bytes(body[i:i + 4], "little"); i += 4
        items.append(body[i:i + ln]); i += ln
    items = [c for c in items if c.split(b"=", 1)[0].lower() != key.lower().encode()]
    if value is not None:
        items.append(f"{key}={value}".encode())
    out = struct.pack("<I", len(vendor)) + vendor + struct.pack("<I", len(items))
    for c in items:
        out += struct.pack("<I", len(c)) + c
    return out


def _vorbis_get(body, key):
    vl = int.from_bytes(body[:4], "little"); i = 4 + vl
    cnt = int.from_bytes(body[i:i + 4], "little"); i += 4
    for _ in range(cnt):
        ln = int.from_bytes(body[i:i + 4], "little"); i += 4
        k, _, v = body[i:i + ln].partition(b"=")
        if k.lower() == key.lower().encode():
            return v.decode()
        i += ln
    return None


def flac_tag(path, key):
    blocks, _ = _blocks(Path(path).read_bytes())
    for kind, body in blocks:
        if kind == 4:
            return _vorbis_get(body, key)
    return None


def rewrite_flac_audio(path, audio, sr, subtype, tag_key, tag_value):
    """Replace a FLAC's audio, keeping all of its metadata blocks (tags, pictures, application blocks) except
    STREAMINFO (taken from the new audio) and SEEKTABLE (offsets change). Sets one Vorbis tag."""
    path = Path(path)
    orig, _ = _blocks(path.read_bytes())
    tmp = path.with_name("._stemsplit_tmp_" + path.name)
    sf.write(tmp, audio, sr, subtype=subtype, format="FLAC")
    new = tmp.read_bytes(); tmp.unlink()
    nblocks, frames_at = _blocks(new)
    streaminfo = next(b for k, b in nblocks if k == 0)
    keep = [(k, b) for k, b in orig if k not in (0, 3)]
    if not any(k == 4 for k, _ in keep):
        keep.append((4, struct.pack("<I", 0) + struct.pack("<I", 0)))
    keep = [(k, _vorbis_set(b, tag_key, tag_value) if k == 4 else b) for k, b in keep]
    allb = [(0, streaminfo)] + keep
    out = bytearray(b"fLaC")
    for j, (k, b) in enumerate(allb):
        out += bytes([(0x80 if j == len(allb) - 1 else 0) | k]) + len(b).to_bytes(3, "big") + b
    out += new[frames_at:]
    part = path.with_name("._stemsplit_part_" + path.name)
    part.write_bytes(out)
    part.replace(path)


def strip_tags(folder):
    """Bare files: keep only STREAMINFO and the audio frames, byte for byte. Tags, cover art, cue sheets, seek
    tables and application blocks (Serato etc.) are all removed."""
    for p in sorted(Path(folder).glob("*.flac")):
        if p.name.startswith("._"):
            continue
        data = p.read_bytes()
        blocks, frames_at = _blocks(data)
        streaminfo = next(b for k, b in blocks if k == 0)
        dropped = [k for k, _ in blocks if k != 0]
        out = b"fLaC" + bytes([0x80]) + len(streaminfo).to_bytes(3, "big") + streaminfo + data[frames_at:]
        part = p.with_name("._stemsplit_part_" + p.name)
        part.write_bytes(out)
        part.replace(p)
        print(f"stripped {p.name}: removed {len(dropped)} metadata blocks, {len(data) - len(out)} bytes")


# ---------- step 2: trim ----------
def body_level_db(yf, sr):
    """The song's own loudness (Andy 00:52): median 50 ms RMS over the frames where kick/bass (<150 Hz) are in
    their loudest half, i.e. where the groove plays. dBFS."""
    mono = yf.mean(axis=1)
    hop = int(0.05 * sr)
    n = len(mono) // hop
    rms = np.sqrt(np.mean(mono[:n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)
    low = _band(mono, sr, 20, 150)
    lrms = np.sqrt(np.mean(low[:n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)
    groove = lrms >= np.median(lrms)
    return 20 * np.log10(float(np.median(rms[groove]))), rms


def trim(folder, db=-40.0, margin_ms=5, relative=None):
    """relative=40: cut start/end quieter than 40 dB below the song's own groove loudness, on 50 ms RMS frames
    (Andy 00:53; the fixed -40 dBFS sample-peak rule stopped at hiss, e.g. Say It Loud). Otherwise the fixed rule."""
    folder = Path(folder)
    undo = undo_dir(folder)
    thr = 10 ** (float(db) / 20)
    for p in sorted(folder.glob("*.flac")):
        if p.name.startswith("._"):
            continue
        if flac_tag(p, "STEMSPLIT_TRIM_SAMPLES"):
            print(f"skip (already trimmed): {p.name}")
            continue
        info = sf.info(p)
        y, sr = sf.read(p, always_2d=True, dtype="int32" if info.subtype == "PCM_24" else "int16")
        full_scale = 2 ** 31 if info.subtype == "PCM_24" else 2 ** 15
        if relative is not None:
            body, rms = body_level_db(y.astype(np.float64) / full_scale, sr)
            hop = int(0.05 * sr)
            fr = np.where(rms >= 10 ** ((body - float(relative)) / 20))[0]
            loud = np.r_[fr[:1] * hop, fr[-1:] * hop + hop - 1] if len(fr) else np.array([], int)
            print(f"  {p.name}: groove level {body:.1f} dBFS, cut below {body - float(relative):.1f}")
        else:
            loud = np.where(np.abs(y.astype(np.int64)).max(axis=1) >= thr * full_scale)[0]
        if not len(loud):
            print(f"skip (silent): {p.name}")
            continue
        m = int(sr * margin_ms / 1000)
        a = max(int(loud[0]) - m, 0)
        b = min(int(loud[-1]) + 1 + m, len(y))
        if a == 0 and b == len(y):
            print(f"nothing to trim: {p.name}")
            continue
        stem = undo / p.stem
        if a > 0:  # an empty piece isn't a valid FLAC; a missing piece means nothing was cut there
            sf.write(f"{stem}.head.flac", y[:a], sr, subtype=info.subtype)
        if b < len(y):
            sf.write(f"{stem}.tail.flac", y[b:], sr, subtype=info.subtype)
        (undo / f"{p.stem}.json").write_text(json.dumps({"file": p.name, "cut_start": a, "cut_end": len(y) - b,
                                                         "frames": len(y), "sr": sr, "subtype": info.subtype}))
        rewrite_flac_audio(p, y[a:b], sr, info.subtype, "STEMSPLIT_TRIM_SAMPLES", f"{a},{len(y) - b}")
        print(f"trimmed {p.name}: start {a / sr:.3f}s, end {(len(y) - b) / sr:.3f}s, now {(b - a) / sr:.2f}s")


def undo_trim(folder):
    folder = Path(folder); undo = undo_dir(folder)
    for j in sorted(undo.glob("*.json")):
        meta = json.loads(j.read_text())
        p = folder / meta["file"]
        dt = "int32" if meta["subtype"] == "PCM_24" else "int16"
        y, sr = sf.read(p, always_2d=True, dtype=dt)
        def piece(name):
            f = undo / name
            if not f.exists() or f.stat().st_size == 0:
                return np.zeros((0, y.shape[1]), y.dtype)
            return sf.read(str(f), always_2d=True, dtype=dt)[0]
        h, t = piece(f"{p.stem}.head.flac"), piece(f"{p.stem}.tail.flac")
        rewrite_flac_audio(p, np.concatenate([h, y, t]), sr, meta["subtype"], "STEMSPLIT_TRIM_SAMPLES", None)
        for f in (j, undo / f"{p.stem}.head.flac", undo / f"{p.stem}.tail.flac"):
            f.unlink(missing_ok=True)
        print(f"restored {p.name}")


# ---------- drop = start of the steady groove the rest of the song follows (Andy, 21:40) ----------
BANDS = ((20, 150), (150, 2000), (5000, 16000))  # bass/kick, body/snare, hats


def bar_patterns(y, sr, beats, downs):
    """One rhythm 'fingerprint' per bar: energy in 3 bands at each 16th note of the bar (3 x 16 values), plus the
    bar's beat-gap steadiness. Returns (bars [t], patterns [n x 48], loud [n], steady [n])."""
    mono = y.mean(axis=1)
    spec_env = []
    fft = _fft()
    full = fft.rfft(np.asarray(mono, np.float64))  # once, not once per band (timing test 2026-12-13: a 192 kHz song took 226 s here)
    f = np.fft.rfftfreq(len(mono), 1 / sr)
    for lo, hi in BANDS:
        sp = full.copy()
        sp[(f < lo) | (f > hi)] = 0
        spec_env.append(np.abs(fft.irfft(sp, len(mono))))
    bars = [float(d) for d in downs]
    pats, loud, steady = [], [], []
    for i, d in enumerate(bars):
        e = bars[i + 1] if i + 1 < len(bars) else d + 4 * float(np.median(np.diff(beats)))
        edges = np.linspace(d, e, 17)
        v = []
        for env in spec_env:
            for a, b in zip(edges[:-1], edges[1:]):
                seg = env[int(a * sr):max(int(b * sr), int(a * sr) + 1)]
                v.append(float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0)
        pats.append(v)
        loud.append(float(np.mean(v)))
        bb = beats[(beats >= d - 0.02) & (beats < e - 0.02)]
        gaps = np.diff(np.r_[bb, e]) if len(bb) else np.array([e - d])
        steady.append(float(np.std(gaps) / (np.mean(gaps) or 1)))
    P = np.array(pats)
    P = P / (np.linalg.norm(P, axis=1, keepdims=True) + 1e-12)
    return bars, P, np.array(loud), np.array(steady)


def find_groove(bars, P, loud, steady, sim_thr=0.7, run=16, loud_frac=0.3, max_spread=0.06):  # tuned on Andy's 6 drops
    """Drop = first bar that starts `run` bars in a row which (a) look like the song's typical groove (cosine
    similarity to the median bar of the song's second half >= sim_thr), (b) are at least loud_frac of the song's
    median loudness and (c) keep a steady beat (beat-gap spread <= max_spread). Returns (bar index, sims)."""
    n = len(bars)
    ref = np.median(P[n // 2:], axis=0)
    ref /= np.linalg.norm(ref) + 1e-12
    sims = P @ ref
    ok = (sims >= sim_thr) & (loud >= loud_frac * np.median(loud)) & (steady <= max_spread)
    for i in range(n):
        if ok[i:i + run].all() and len(ok[i:i + run]) == run:
            return i, sims
    return None, sims


# ---------- step 3: grid, tempo and drop (read-only) ----------
def grid(folder):
    sys.path.insert(0, str(Path(__file__).parent))
    import format_proof as fp
    folder = Path(folder)
    out = []
    for p in sorted(folder.glob("*.flac")):
        if p.name.startswith("._"):
            continue
        beats, downs, note = fp.song_beats(p)
        y, sr = sf.read(p, always_2d=True)
        spb = float(np.median(np.diff(beats)))
        # tempo from a straight-line fit through all beat times (the median gap sits on Beat This's 20 ms frames)
        tempo = 60.0 / float(np.polyfit(np.arange(len(beats)), beats, 1)[0])
        mik = fp.mik_grid_bpm(p)
        low = fp._lowpass(y, sr, 150)
        def rms(a, b):
            seg = low[max(int(a * sr), 0):max(int(b * sr), 0)]
            return float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0
        bars = list(downs)
        ends = bars[1:] + [bars[-1] + 4 * spb]
        lv = [rms(a, b) for a, b in zip(bars, ends)]
        med = float(np.median(lv)) or 1.0
        lv = [v / med for v in lv]
        drop, best = 0, 0.0
        for i in range(1, min(len(lv), 33)):  # first 32 bars
            pre = float(np.mean(lv[:i])); post = float(np.mean(lv[i:i + 4]))
            sc = post / max(pre, 0.02)
            if sc >= 1.35 and post >= 0.5 and sc > best:
                best, drop = sc, i
        clear = best >= 1.8 or best == 0.0  # 0.0 = no bass step at all: bass plays from bar 1 (no intro)
        gb, P, loudv, stv = bar_patterns(y, sr, beats, downs)
        gi, sims = find_groove(gb, P, loudv, stv)
        # confidence: the groove must clearly differ from what comes before it; a groove "from bar 1" or a flat
        # similarity curve (abstract tracks like Numberzzz) goes on the listen list for Andy to mark
        if gi is None:
            gverdict = "LISTEN LIST (no steady groove found)"
        elif gi == 0:
            gverdict = "LISTEN LIST (groove from bar 1: confirm, or mark where it really starts)"
        else:
            contrast = float(np.mean(sims[gi:gi + 16]) - np.mean(sims[max(0, gi - 8):gi]))
            gverdict = "clear" if contrast >= 0.15 else f"LISTEN LIST (weak change {contrast:.2f})"
        mism = mik and not (0.98 <= tempo / mik <= 1.02 or 0.98 <= tempo / (2 * mik) <= 1.02 or 0.98 <= 2 * tempo / mik <= 1.02)
        row = {"song": p.name, "tempo_beat_this": round(tempo, 2), "mik_tempo": mik and round(mik, 2), "grid_note": note,
               "first_downbeat": round(float(bars[0]), 3), "drop": round(float(bars[drop]), 3), "drop_bar": drop + 1,
               "bass_step": round(best, 2), "drop_verdict": ("no intro, bass from bar 1" if best == 0.0 else "clear") if clear else "LISTEN LIST",
               "tempo_verdict": "LISTEN LIST (Beat This vs MIK > 2%)" if mism else "ok",
               "bass_by_bar": [round(v, 2) for v in lv[:16]],
               "groove_drop": None if gi is None else round(gb[gi], 3), "groove_bar": None if gi is None else gi + 1,
               "groove_verdict": gverdict}
        out.append(row)
        print(f"{p.name}: tempo {tempo:.2f} (MIK {mik}), {note}; first downbeat {bars[0]:.2f}s; drop bar {drop + 1} at "
              f"{bars[drop]:.2f}s, bass step {best:.2f} -> {row['drop_verdict']}; tempo {row['tempo_verdict']}")
        print(f"    steady-groove drop: {'none' if gi is None else f'bar {gi + 1} at {gb[gi]:.2f}s'} -> {gverdict}")
    (undo_dir(folder) / "grid.json").write_text(json.dumps(out, indent=1))


def _asd_ledger(folder):
    """Hashes of every .asd the app wrote (ADR 0055 hash ledger). A Live-saved .asd whose hash is in here is ours,
    not Andy's, so it may be rewritten; one Andy re-saved in Live has a new hash and is kept."""
    f = undo_dir(folder) / "asd-ledger.json"
    return f, (json.loads(f.read_text()) if f.exists() else {})


import threading
LEDGER_LOCK = threading.RLock()  # the batch writes stems' clips on writer threads while the main thread writes full-song warps


def _ledger_put(folder, key, sha):
    """Record one .asd hash: re-read under the lock so two writers never drop each other's entries."""
    with LEDGER_LOCK:
        f, led = _asd_ledger(folder)
        led[key] = sha
        tmp = f.with_name(f.name + f".{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(led, indent=1))
        os.replace(tmp, f)


def _sha(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def phase_to_mark(beats, t_mark):
    """Shift the beat grid so a beat lands on Andy's marked time. Returns (beats, t_drop, shift in beats)."""
    beats = np.asarray(beats, float)
    k = int(np.argmin(abs(beats - t_mark)))
    gaps = np.diff(beats)
    spb = float(np.median(gaps[max(0, k - 4):k + 4]))
    frac = (t_mark - beats[k]) / spb
    if abs(frac) <= 0.25:
        return beats, float(beats[k]), 0.0
    g = np.r_[gaps, gaps[-1]] if frac > 0 else np.r_[gaps[0], gaps]
    return beats + frac * g, float(beats[k] + frac * g[k]), round(float(frac), 2)


def bass_entry(y, sr, beats, t_drop, max_bars=4, ratio_db=-6.0):
    """Move the 1 forward bar by bar while the bar's <150 Hz level is more than 6 dB under the median of the 8
    bars after it. Returns (t_drop, bars moved, per-bar dB profile from the original 1)."""
    sys.path.insert(0, str(Path(__file__).parent))
    import format_proof as fp
    low = fp._lowpass(y, sr, 150)
    beats = np.asarray(beats, float)
    kd = int(np.argmin(abs(beats - t_drop)))
    def bar_db(k):
        if k + 4 >= len(beats):
            return None
        seg = low[int(beats[k] * sr):int(beats[k + 4] * sr)]
        return 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-9)
    prof = [bar_db(kd + 4 * i) for i in range(max_bars + 9)]
    prof = [round(float(v), 1) for v in prof if v is not None]
    moved = 0
    while moved < max_bars and len(prof) > moved + 8:
        if prof[moved] - float(np.median(prof[moved + 1:moved + 9])) < ratio_db:
            moved += 1
        else:
            break
    return float(beats[kd + 4 * moved]), moved, prof


def onset_envelope(y, sr, hop=256, n=1024, fmax=None, fmin=None):
    """Spectral-flux onset envelope of the full mix (numpy only); fmax = only the bins below fmax Hz (the low end),
    fmin = only the bins from fmin Hz up. Returns (env, seconds per frame)."""
    mono = y.mean(axis=1).astype(np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(mono, n)[::hop] * np.hanning(n).astype(np.float32)
    env = np.empty(len(frames), np.float32)
    prev = None
    for i in range(0, len(frames), 4096):  # in chunks to keep memory down
        m = np.log1p(100 * np.abs(np.fft.rfft(frames[i:i + 4096], axis=1)))
        if fmax:
            m = m[:, : max(2, int(fmax * n / sr) + 1)]
        if fmin:
            m = m[:, min(m.shape[1] - 2, int(fmin * n / sr)):]
        d = np.diff(m, axis=0, prepend=m[:1] if prev is None else prev[None])
        env[i:i + len(m)] = np.maximum(d, 0).sum(axis=1)
        prev = m[-1]
    return env, hop / sr


def onset_snap(y, sr, markers, win=0.03, min_rise=1.5, fixed=()):
    """Move each marker to the strongest onset within +-win s, if that onset clearly stands out (peak at least
    min_rise x the window's median). Returns (markers, {beat: shift_s})."""
    env, dt = onset_envelope(y, sr)
    out, shifts = [], {}
    for b, t in markers:
        if b in fixed:
            out.append([b, t])
            continue
        i0, i1 = max(0, int((t - win) / dt)), min(len(env), int((t + win) / dt) + 1)
        seg = env[i0:i1]
        if len(seg) > 2 and seg.max() >= min_rise * (np.median(seg) + 1e-9):
            # n/2 offset: frame i covers samples i*hop .. i*hop+n, its centre is the onset time
            nt = round((i0 + int(np.argmax(seg))) * dt + 512 / sr, 4)
            if abs(nt - t) > 0.002:
                shifts[b] = round(nt - t, 4)
                t = nt
        out.append([b, t])
    return out, shifts


def smooth_beats(times, hit, half=6, min_hits=4):
    """A steady click that still follows a live drummer (Andy 15:40 Dec 15: one flag per humanised hit made the click
    wobble). Each beat's time is a straight-line fit over the beats within +-`half` beats, using only the beats with
    a drum hit when there are at least `min_hits` of them, else every beat (the tracker carries sparse bits)."""
    t = np.asarray(times, float)
    h = np.asarray(hit, bool)
    out = t.copy()
    for k in range(len(t)):
        lo, hi = max(0, k - half), min(len(t), k + half + 1)
        idx = np.arange(lo, hi)
        use = idx[h[lo:hi]] if h[lo:hi].sum() >= min_hits else idx
        if len(use) >= 3:
            a, b = np.polyfit(use.astype(float), t[use], 1)
            out[k] = a * k + b
    return out


def straight_fit(y, sr, beats, t_drop, drm=None, tol=0.025):
    """The straight grid that puts the most drum-stem hits on a 16th: (share, bpm of the felt beat, phase s)."""
    src = y
    if drm is not None:
        try:
            src, dsr = sf.read(str(drm), always_2d=True)
            if dsr != sr:
                src = y
        except Exception:  # noqa: BLE001
            src = y
    env, dt = onset_envelope(src, sr)
    from numpy.lib.stride_tricks import sliding_window_view as _sw
    r = max(1, int(0.05 / dt))  # a hit = the biggest onset within +-50 ms and at least 30% of the loud hits
    loc = _sw(np.pad(env, r, mode="edge"), 2 * r + 1).max(axis=1)
    pk = np.where((env >= loc) & (env >= 0.3 * np.percentile(env, 99.5)))[0]
    if len(pk) < 32:
        return 0.0, 0.0, 0.0
    on = pk * dt + 512 / sr
    b = np.asarray(beats, float)
    b = b[b >= t_drop - 0.06] if int((b >= t_drop - 0.06).sum()) >= 8 else b  # Andy 07:34 Dec 16: the tempo from the Groove on
    bpm0 = float(fp_mod().fit_tempo(b))
    if bpm0 <= 0:
        return 0.0, 0.0, 0.0
    k = 2 if bpm0 < 90 else 1  # felt half time: test the 16ths of the double
    best = (0.0, bpm0, 0.0)
    for f in np.linspace(-0.08, 0.08, 641):  # the tracker's tempo can be a few % off when it wanders
        step = 60.0 / (bpm0 * k * (1 + f)) / 4
        for ph in np.arange(-0.02, 0.0201, 0.005):
            q = np.mod(on - (t_drop + ph), step)
            share = float(np.mean(np.minimum(q, step - q) <= tol))
            if share > best[0]:
                best = (share, bpm0 * (1 + f), float(ph))
    return best


def straight_share(y, sr, beats, t_drop, drm=None, tol=0.025):
    """Andy 15:50 Dec 15 (Night and Morning): the share of the drum stem's strong hits within +-25 ms of a 16th of
    the best straight grid (tempo searched +-8% around the tracker's fit, phase from The One +-20 ms). A steady
    song scores ~0.9+, a live drummer far lower."""
    return straight_fit(y, sr, beats, t_drop, drm, tol)[0]


def straight_markers(t_drop, bpm, n_before, n_after, fixed_one=False, ph=0.0):
    """A straight grid from The One: markers on the first bar line, The One and the last bar line."""
    spb = 60.0 / bpm
    t0 = t_drop if fixed_one else t_drop + ph
    mk = [[0.0, round(t0, 4)]]
    if n_before > 0:
        mk.insert(0, [-float(n_before), round(t0 - n_before * spb, 4)])
    if n_after > 0:
        mk.append([float(n_after), round(t0 + n_after * spb, 4)])
    return mk


def nonmusical_intro(beats, t_drop, min_beats=4, match=0.7, wobble=0.05) -> bool:
    """Andy 06:06 Dec 18: "if its a looser intro it warps to the bpm of the next section" (06:38: call them non-musical intros). An intro (the beats walked
    back from Bar 1, at least a bar of them) is loose when Beat This finds no steady beat in it: under 70% of the
    walked beats have a Beat This beat within 10% of a beat, or its gaps wander more than 5% (typical deviation).
    A steady intro, even at another tempo, keeps following its beats."""
    b = np.asarray(beats, float)
    rb, kd = fp_mod().regular_beats(b, t_drop)
    if kd < min_beats:
        return False
    intro = rb[:kd + 1]
    spb = float(np.median(np.diff(rb[kd:kd + 17]))) if len(rb) > kd + 4 else float(np.median(np.diff(rb)))
    hit = [float(np.min(np.abs(b - t))) <= 0.1 * spb for t in intro[:-1]]
    if np.mean(hit) < match:
        return True
    bt = b[(b >= intro[0] - 0.1 * spb) & (b <= intro[-1] + 0.01)]
    g = np.diff(bt)
    if len(g) < 3:
        return True
    return float(np.median(np.abs(g / np.median(g) - 1))) > wobble


def changes_tempo(beats, t_drop) -> bool:
    """True when the walked beats show a real tempo section (4+ bars, 6%+ off the main tempo; warpmap.main_tempo)."""
    sys.path.insert(0, str(Path(__file__).parents[1] / "app"))
    from warpmap import main_tempo
    rb, kd = fp_mod().regular_beats(beats, t_drop)
    return main_tempo([[float(k - kd), float(rb[k])] for k in range(len(rb)) if (k - kd) % 4 == 0]) is not None


def grid_markers(y, sr, beats, downs, t_drop, fixed_one, half, checks=None, straight=None, live=None):
    """The full song's warp markers (everything warp_full writes except kick mode), so the scoreboard can score
    the grid without writing it. straight = the learned share above which a straight grid fitted to the drums wins
    over the beat tracker (Andy 23:55 Dec 15: learn from his grid fixes); None = the app setting STRAIGHT_FIT."""
    checks = checks if checks is not None else []
    fp = fp_mod()
    straight = STRAIGHT_FIT if straight is None else straight
    live = LIVE_BAR if live is None else live
    if (not live or LIVE_AUTO) and (LIVE_DRM is not None or ANCHOR_TON is not None):  # Andy 08:03 Dec 18: markers wherever the music drifts
        got = anchor_markers(beats, t_drop, LIVE_DRM, ANCHOR_TON, fixed_one=fixed_one, tol=DRIFT_TOL)
        if got:
            mk, label, share = got
            checks.append(f"markers where the music drifts over {DRIFT_TOL * 1000:.0f} ms, timed from the {label} "
                          f"({len(mk)} markers, an attack on {share:.0%} of the beats)")
            return mk
        checks.append("no pattern on the Drums or Tonal stem: markers from the beat tracker")
    if not half and straight and straight < 1.0 and changes_tempo(beats, t_drop):
        checks.append("no straight grid: the song changes tempo")  # Andy 05:56 Dec 18: one straight tempo would flatten it
        straight = 0.0
    if not half and straight and straight < 1.0:
        sh, bpm, ph = straight_fit(y, sr, beats, t_drop, drm=LIVE_DRM)
        if sh >= straight and bpm > 0:
            spb, dur = 60.0 / bpm, len(y) / sr
            k = 4 if live == 0 else int(live)
            mk = straight_markers(t_drop, bpm, int(t_drop / spb / k) * k, int((dur - t_drop) / spb / k) * k, fixed_one, ph)
            checks.append(f"straight grid fitted to the drums: {bpm:.3f} BPM, {sh:.0%} of hits on a 16th")
            return mk
    mk = fp.full_song_markers(beats, downs, t_drop, every=32, tol=DRIFT_TOL)
    if MARKER_EVERY and not half:
        mk, skipped = regular_markers(y, sr, beats, t_drop, int(MARKER_EVERY), mk, fixed_one=fixed_one)
        checks.append(f"marker every {int(MARKER_EVERY) // 4} bars ({len(mk)} markers{', ' + str(skipped) + ' skipped: no clear hit' if skipped else ''})")
    on = bool(live) and not half
    if on and LIVE_AUTO:
        sh = straight_share(y, sr, beats, t_drop, drm=LIVE_DRM)
        if sh >= 0.8:
            on = False
            checks.append(f"Live tempo skipped: the drums fit a straight grid ({sh:.0%} of hits within 25 ms)")
    if on:
        mk, hits = live_markers(y, sr, beats, t_drop, int(live), fixed_one=fixed_one, drm=LIVE_DRM)
        checks.append(f"Live tempo: a smoothed marker on every bar's 1 following the drums ({len(mk)} markers, {hits} beats with a drum hit)")
        return mk
    # Faint-drum genres (Andy 22:27, You Send Me "a little early"): every marker snaps to the strongest
    # full-mix onset within 30 ms, so the 1 sits on the attack you hear, not on Beat This's 20 ms frame grid.
    mk, shifts = onset_snap(y, sr, mk, fixed=(0.0,) if fixed_one else ())  # Andy's 1 isn't moved
    if shifts:
        checks.append(f"1.1.1 snapped {shifts.get(0.0, 0) * 1000:+.0f} ms to the onset; {len(shifts)} markers snapped")
    return mk


def anchor_markers(beats, t_drop, drm=None, ton=None, fixed_one=False, tol=0.03, win=0.06, min_rise=1.5,
                   min_share=0.35, low_hz=200.0):
    """Andy 08:03 Dec 18: "warp markers placed wherever they need to to make the song align to the grid; if the song
    has drums use the drum stem, if no drums use the lowest frequencies from the tonal stem".
    The beats are walked along Beat This (regular_beats). Each beat takes the clear attack on the anchor (the Drums
    stem; with no drums, the Tonal stem below low_hz) within +-60 ms (never more than under half a 16th); a light
    smoothing (+-4 beats) keeps a humanised hit from pulling the grid. Then a warp marker goes on a bar's 1 only where
    the music drifts more than tol (30 ms) off a straight line between markers (fewest markers, Douglas-Peucker),
    plus Bar 1 and the first and last beats. A stem with an attack on under 35% of the beats from Bar 1 on has no
    pattern to follow. Returns (markers, "drums" | "tonal low end", share) or None."""
    fp = fp_mod()
    rb, kd = fp.regular_beats(beats, t_drop)
    if len(rb) - kd < 16:
        return None
    both = mixed_anchor_markers(rb, kd, drm, ton, fixed_one, tol, win, min_rise, min_share, low_hz)
    if both:
        return both
    for path, label, fmax in ((drm, "drums", None), (ton, "tonal low end", low_hz)):
        if path is None or "Silent stems" in str(path) or not Path(path).exists():
            continue
        try:
            src, ssr = sf.read(str(path), always_2d=True, dtype="float32")
        except Exception:  # noqa: BLE001
            continue
        env, dt = onset_envelope(src, ssr, fmax=fmax)
        times, hit = [float(x) for x in rb], [False] * len(rb)
        for k in range(len(rb)):
            t = float(rb[k])
            spb = float(rb[min(k + 1, len(rb) - 1)] - rb[max(k - 1, 0)]) / (2 if 0 < k < len(rb) - 1 else 1)
            w = min(win, 0.45 * spb / 4)
            i0, i1 = max(0, int((t - w) / dt)), min(len(env), int((t + w) / dt) + 1)
            lo, hi = max(0, int((t - spb / 2) / dt)), min(len(env), int((t + spb / 2) / dt))
            seg = env[i0:i1]
            if len(seg) > 2 and seg.max() >= min_rise * (np.median(env[lo:hi]) + 1e-9):
                nt = (i0 + int(np.argmax(seg))) * dt + 512 / ssr
                if abs(nt - t) <= w:
                    times[k], hit[k] = nt, True
        share = float(np.mean(hit[kd:]))
        if share < min_share:
            continue  # no pattern on this stem: try the next one
        sm = np.r_[smooth_beats(times[:kd], hit[:kd], half=4), smooth_beats(times[kd:], hit[kd:], half=4)]
        if fixed_one:
            sm[kd] = float(rb[kd])  # Andy's own Bar 1 stays where he put it
        pts = [[float(k - kd), round(float(sm[k]), 4)] for k in range(len(rb)) if (k - kd) % 4 == 0]
        if pts[0][0] != float(-kd):
            pts.insert(0, [float(-kd), round(float(sm[0]), 4)])
        last = [float(len(rb) - 1 - kd), round(float(sm[-1]), 4)]
        if pts[-1] != last:
            pts.append(last)
        z = next(i for i, q in enumerate(pts) if q[0] == 0.0)
        keep = (fp._dp(pts[:z + 1], tol)[:-1] if z else []) + fp._dp(pts[z:], tol)
        return [[b, t] for b, t in keep], label, share
    return None


def _attacks(path, rb, fmax, win, min_rise):
    """Per beat of rb: the clear attack on this stem within +-win (under half a 16th), or None."""
    if path is None or "Silent stems" in str(path) or not Path(path).exists():
        return None
    try:
        src, ssr = sf.read(str(path), always_2d=True, dtype="float32")
    except Exception:  # noqa: BLE001
        return None
    env, dt = onset_envelope(src, ssr, fmax=fmax)
    out = [None] * len(rb)
    for k in range(len(rb)):
        t = float(rb[k])
        spb = float(rb[min(k + 1, len(rb) - 1)] - rb[max(k - 1, 0)]) / (2 if 0 < k < len(rb) - 1 else 1)
        w = min(win, 0.45 * spb / 4)
        i0, i1 = max(0, int((t - w) / dt)), min(len(env), int((t + w) / dt) + 1)
        lo, hi = max(0, int((t - spb / 2) / dt)), min(len(env), int((t + spb / 2) / dt))
        seg = env[i0:i1]
        if len(seg) > 2 and seg.max() >= min_rise * (np.median(env[lo:hi]) + 1e-9):
            nt = (i0 + int(np.argmax(seg))) * dt + 512 / ssr
            if abs(nt - t) <= w:
                out[k] = nt
    return out


def lowest_note(src, sr, t0, t1, lo=40.0, hi=400.0, n=8192):
    """Andy 21:52 Dec 20: "in drumless stretches use the lowest frequency in that section for the tonal stem". The
    lowest note really played between t0 and t1: the lowest peak of the stretch's average spectrum (lo-hi Hz) that
    reaches a quarter of the strongest peak there (a rumble or a faint bleed stays under that). Hz, or None."""
    mono = src.mean(axis=1).astype(np.float32)
    a, z = int(t0 * sr), min(len(mono), int(t1 * sr))
    if z - a < n:
        return None
    starts = np.linspace(a, z - n, num=min(200, max(1, (z - a) // n)), dtype=int)
    win = np.hanning(n).astype(np.float32)
    spec = np.mean([np.abs(np.fft.rfft(mono[i:i + n] * win)) for i in starts], axis=0)
    f = np.fft.rfftfreq(n, 1 / sr)
    sel = (f >= lo) & (f <= hi)
    fs, sp = f[sel], np.convolve(spec[sel], np.ones(3) / 3, mode="same")
    if not len(sp) or sp.max() <= 0:
        return None
    top = sp.max()
    for i in range(1, len(sp) - 1):
        if sp[i] >= 0.25 * top and sp[i] >= sp[i - 1] and sp[i] >= sp[i + 1]:
            return float(fs[i])
    return None


def lowest_note_attacks(path, rb, quiet_k, win=0.06, min_rise=2.0, floor=0.25):
    """Per beat of rb inside the drumless stretches (quiet_k): the attack of the stretch's lowest note (lowest_note,
    its band from a third below to an octave and a fifth above), only when it is a clear transient: at least min_rise x
    the local median AND at least `floor` of the stretch's strong attacks (95th percentile), so stem bleed and rumble
    don't count. Other beats: None. None when the stem can't be read."""
    if path is None or "Silent stems" in str(path) or not Path(path).exists():
        return None
    try:
        src, ssr = sf.read(str(path), always_2d=True, dtype="float32")
    except Exception:  # noqa: BLE001
        return None
    out = [None] * len(rb)
    k = 0
    while k < len(rb):
        if not quiet_k[k]:
            k += 1
            continue
        j = k
        while j < len(rb) and quiet_k[j]:
            j += 1
        t0, t1 = float(rb[k]), float(rb[j - 1])
        f0 = lowest_note(src, ssr, t0, t1)
        if f0:
            env, dt = onset_envelope(src, ssr, n=2048, fmin=f0 / 1.25, fmax=f0 * 3.0)
            ia, iz = int(t0 / dt), min(len(env), int(t1 / dt) + 1)
            strong = float(np.percentile(env[ia:iz], 95)) if iz > ia else 0.0
            for q in range(k, j):
                t = float(rb[q])
                spb = float(rb[min(q + 1, len(rb) - 1)] - rb[max(q - 1, 0)]) / (2 if 0 < q < len(rb) - 1 else 1)
                w = min(win, 0.45 * spb / 4)
                i0, i1 = max(0, int((t - w) / dt)), min(len(env), int((t + w) / dt) + 1)
                lo, hi = max(0, int((t - spb / 2) / dt)), min(len(env), int((t + spb / 2) / dt))
                seg = env[i0:i1]
                if len(seg) > 2 and seg.max() >= min_rise * (np.median(env[lo:hi]) + 1e-9) and seg.max() >= floor * strong:
                    nt = (i0 + int(np.argmax(seg))) * dt + 0.89 * 2048 / ssr  # where a sharp attack peaks in a 2048 window (measured)
                    if abs(nt - t) <= w:
                        out[q] = nt
        k = j
    return out


def mixed_anchor_markers(rb, kd, drm, ton, fixed_one, tol, win, min_rise, min_share, low_hz, quiet=8):
    """Andy 21:47 Dec 20 (Behind Blue Eyes: 73 bars of acoustic intro, no drums): one song can need both anchors. Each
    beat takes the drum attack; in a stretch where the drums have no attack for `quiet` beats running, it takes the
    Tonal stem's low-end attack instead. Used only when the song has both kinds of stretch (a drum song keeps the
    drums-only rule). Returns (markers, "drums + tonal low end", share) or None."""
    dr = _attacks(drm, rb, None, win, min_rise)
    if dr is None or float(np.mean([x is not None for x in dr[kd:]])) < min_share:
        return None
    # drumless stretches: runs of `quiet`+ beats with no drum attack
    quiet_k = [False] * len(rb)
    k = 0
    while k < len(rb):
        if dr[k] is None:
            j = k
            while j < len(rb) and dr[j] is None:
                j += 1
            if j - k >= quiet:
                for q in range(k, j):
                    quiet_k[q] = True
            k = j
        else:
            k += 1
    if sum(quiet_k) < 16:
        return None
    tn = lowest_note_attacks(ton, rb, quiet_k, win)
    if tn is None:
        return None
    times = [float(x) for x in rb]
    hit = [False] * len(rb)
    for k in range(len(rb)):
        a = tn[k] if quiet_k[k] else dr[k]
        if a is not None:
            times[k], hit[k] = a, True
    share = float(np.mean(hit))
    sm = np.r_[smooth_beats(times[:kd], hit[:kd], half=4), smooth_beats(times[kd:], hit[kd:], half=4)]
    if fixed_one:
        sm[kd] = float(rb[kd])
    pts = [[float(k - kd), round(float(sm[k]), 4)] for k in range(len(rb)) if (k - kd) % 4 == 0]
    if pts[0][0] != float(-kd):
        pts.insert(0, [float(-kd), round(float(sm[0]), 4)])
    last = [float(len(rb) - 1 - kd), round(float(sm[-1]), 4)]
    if pts[-1] != last:
        pts.append(last)
    fp = fp_mod()
    z = next(i for i, q in enumerate(pts) if q[0] == 0.0)
    keep = (fp._dp(pts[:z + 1], tol)[:-1] if z else []) + fp._dp(pts[z:], tol)
    return [[b, t] for b, t in keep], "drums + tonal low end", share


def live_markers(y, sr, beats, t_drop, bar, fixed_one=False, drm=None, win=0.06, min_rise=1.5):
    """Andy 15:17-15:40 Dec 15 (Live tempo feel): follow a live drummer's slide without a wobbling click. The beats
    are walked along Beat This (regular_beats); each beat with a clear drum attack within +-60 ms (never more than
    under half a 16th) takes that attack; then every beat is smoothed over +-6 beats (smooth_beats) and a warp
    marker goes on every bar's 1. Kick and snare land on their beats give or take the drummer's own feel.
    Returns (markers, n beats with a drum hit)."""
    rb, kd = fp_mod().regular_beats(beats, t_drop)
    src = y
    if drm is not None:
        try:
            src, dsr = sf.read(str(drm), always_2d=True)
            if dsr != sr:
                src = y
        except Exception:  # noqa: BLE001
            src = y
    env, dt = onset_envelope(src, sr)
    times, hit = [float(x) for x in rb], [False] * len(rb)
    for k in range(len(rb)):
        t = float(rb[k])
        spb = float(rb[min(k + 1, len(rb) - 1)] - rb[max(k - 1, 0)]) / (2 if 0 < k < len(rb) - 1 else 1)
        w = min(win, 0.45 * spb / 4)
        i0, i1 = max(0, int((t - w) / dt)), min(len(env), int((t + w) / dt) + 1)
        lo, hi = max(0, int((t - spb / 2) / dt)), min(len(env), int((t + spb / 2) / dt))
        seg = env[i0:i1]
        if len(seg) > 2 and seg.max() >= min_rise * (np.median(env[lo:hi]) + 1e-9):
            nt = (i0 + int(np.argmax(seg))) * dt + 512 / sr
            if abs(nt - t) <= w:
                times[k], hit[k] = nt, True
    sm = np.r_[smooth_beats(times[:kd], hit[:kd]), smooth_beats(times[kd:], hit[kd:])]  # Andy 07:34 Dec 16: the intro's beats don't pull the Groove's
    out = []
    for k in range(len(rb)):
        if (k - kd) % bar and k not in (0, len(rb) - 1):
            continue
        b = float(k - kd)
        t = float(rb[k]) if (b == 0.0 and fixed_one) else float(sm[k]) if 0 < k < len(rb) - 1 else float(rb[k])
        out.append([b, round(t, 4)])
    return out, int(sum(hit))


def regular_markers(y, sr, beats, t_drop, every, drift_mk, fixed_one=False, win=0.02, min_rise=2.0):
    """Andy 2026-12-11: a warp marker on the 1 every `every` beats (8 = 2 bars), each on the downbeat's transient
    (strongest onset within +-20 ms). A bar line with no clear hit there (break, quiet bit: the peak isn't at least
    2x the local median of the onset curve) gets no marker, so one bad beat can't pull the grid. The drift
    markers (>30 ms off the line) and the first/last beats are kept. Returns (markers, number skipped)."""
    rb, kd = fp_mod().regular_beats(beats, t_drop)
    env, dt = onset_envelope(y, sr)
    keep, skipped = {}, 0
    for k in range(len(rb)):
        if (k - kd) % every:
            continue
        b, t = float(k - kd), float(rb[k])
        if b == 0.0 and fixed_one:
            keep[b] = t
            continue
        i0, i1 = max(0, int((t - win) / dt)), min(len(env), int((t + win) / dt) + 1)
        lo, hi = max(0, int((t - 0.25) / dt)), min(len(env), int((t + 0.25) / dt))
        seg = env[i0:i1]
        if len(seg) > 2 and seg.max() >= min_rise * (np.median(env[lo:hi]) + 1e-9):
            keep[b] = (i0 + int(np.argmax(seg))) * dt + 512 / sr
        elif b == 0.0:
            keep[b] = t  # the 1 always keeps its marker
        else:
            skipped += 1
    for b, t in drift_mk:
        keep.setdefault(float(b), float(t))
    return [[b, round(keep[b], 4)] for b in sorted(keep)], skipped


def fp_mod():
    sys.path.insert(0, str(Path(__file__).parent))
    import format_proof as fp
    return fp


def warp_full(folder, drops_json=None, only=None, half=None, kick_bars=None, why_given="marked by Andy"):
    """Step 4: the full song's warp map (.asd next to the song): 1.1.1 on the drop, a marker on every bar of the
    intro (negative beats) and every 8 bars after, ComplexPro. Drops Andy marked (listen list) win over the finder.
    Skips a song whose .asd Andy saved by hand in Live (ADR 0051)."""
    sys.path.insert(0, str(Path(__file__).parent))
    import format_proof as fp
    folder = Path(folder)
    marked = json.loads(Path(drops_json).read_text()) if drops_json else {}
    ledger_f, ledger = _asd_ledger(folder)
    log_f = undo_dir(folder) / "warp-full.json"
    log = {e["song"]: e for e in (json.loads(log_f.read_text()) if log_f.exists() else [])}
    exact = set(only) if isinstance(only, (list, tuple, set)) else None  # the app passes exact file names
    only = [o.strip().lower() for o in only.split(",")] if isinstance(only, str) and only else None
    for p in sorted([*folder.glob("*.flac"), *folder.glob("*.wav")]):
        if p.name.startswith("._") or (only and not any(o in p.name.lower() for o in only)) or (exact is not None and p.name not in exact):
            continue
        asd = p.with_name(p.name + ".asd")
        if asd.exists() and fp.live_saved(asd) and ledger.get(p.name) != _sha(asd):
            print(f"keep hand-saved warp: {p.name}")
            continue
        beats, downs, note = fp.song_beats(p)
        key = next((k for k in marked if k.lower() in p.name.lower()), None)
        if key is not None:
            t_drop, why = float(marked[key]), why_given
        else:
            y, sr = sf.read(p, always_2d=True)
            gb, P, lv, st = bar_patterns(y, sr, beats, downs)
            gi, _ = find_groove(gb, P, lv, st)
            t_drop, why = (gb[gi], "steady-groove finder") if gi is not None else (float(downs[0]), "first downbeat")
        checks = []
        if key is not None:
            # Andy's marks are by ear (+-0.2 s), so they pick WHICH beat is the 1; the beat itself stays Beat This's
            # (moving the whole grid to the mark put it a quarter beat off the real beats, 22:30 run).
            k = int(np.argmin(abs(np.asarray(beats) - t_drop)))
            if abs(beats[k] - t_drop) > 0.02:
                checks.append(f"1 on the Beat This beat {beats[k] - t_drop:+.2f} s from the mark")
            t_drop = float(beats[k])
        else:
            t_drop = float(downs[int(np.argmin(abs(downs - t_drop)))])  # snap to the nearest downbeat of the grid
        # (bass_entry is kept but OFF: Andy 22:27, the 1 is the compositional bar start, not where the bass enters.)
        y, sr = sf.read(p, always_2d=True)
        if half is True or (isinstance(half, str) and half and any(h.strip().lower() in p.name.lower() for h in half.split(","))):
            # felt half time (Andy 23:22: Lucille is a swung blues that feels ~76): keep every 2nd beat, on the 1
            b = np.asarray(beats, float)
            k1 = int(np.argmin(abs(b - t_drop)))
            beats = b[k1 % 2::2]
            checks.append("felt half time")
        kick_mode = bool(kick_bars and any(h.strip().lower() in p.name.lower() for h in kick_bars.split(",")))
        if kick_mode:
            # Heavily swung songs (Andy 23:32, Lucille): a marker on the kick every 4 beats instead of the
            # 8-bar drift rule; each bar's marker snaps to the nearest kick within 60 ms (the 1 Andy marked stays).
            rb, kd = fp.regular_beats(beats, t_drop)
            kicks = fp._kick_times(y, sr)
            mk = []
            for k in range(len(rb)):
                if (k - kd) % 4 and k not in (0, len(rb) - 1):
                    continue
                t = float(rb[k])
                if kicks.size and not (k == kd and key is not None):
                    j = int(np.argmin(abs(kicks - t)))
                    if abs(kicks[j] - t) <= 0.06:
                        t = float(kicks[j])
                mk.append([float(k - kd), round(t, 4)])
            checks.append(f"kick marker every 4 beats ({len(mk)} markers)")
        if not kick_mode:  # tracker grid, Live tempo or a straight grid fitted to the drums (grid_markers)
            mk = grid_markers(y, sr, beats, downs, t_drop, key is not None, half is True, checks)
            # Andy 06:06 + 06:30 Dec 18: a non-musical intro (no music, no pattern of any kind: talking, rain, noise) plays
            # at the next section's tempo. An intro with music keeps following its own beats. Without stems to tell,
            # an intro with no steady beat at all counts as non-musical.
            music = INTRO_MUSIC(p, t_drop) if INTRO_MUSIC is not None else None
            if music is False or (music is None and nonmusical_intro(beats, t_drop)):
                mk = [m for m in mk if m[0] >= 0]
                checks.append("non-musical intro: no warp markers before Bar 1 (it plays at the groove's tempo)")
        if BAR1_PLACE is not None:  # Bar 1 on its hit (Scan's guess) and on the zero line: app/bar1.py
            mk = BAR1_PLACE(p, mk, checks)
        # Clip start on 1.1.1 (Andy 22:27 + warp-start-point rule): a drag from the browser starts on the 1; the
        # audio before it stays in the file and the warp markers before it are kept.
        fp.write_one(p, mk, "ComplexPro", 0.0, mk[-1][0], clip=CLIP_FOR("ful", p.stem) if CLIP_FOR else None)
        ledger[p.name] = _sha(asd)
        _ledger_put(folder, p.name, ledger[p.name])
        back = fp.tool("read", asd)
        _b = np.asarray(beats, float)
        tempo = fp.fit_tempo(_b[_b >= t_drop - 0.06] if int((_b >= t_drop - 0.06).sum()) >= 8 else _b)  # from the Groove on
        print(f"{p.name}: 1.1.1 at {t_drop:.2f}s ({why}{'; ' + '; '.join(checks) if checks else ''}); "
              f"{len(back['markers'])} markers, first {back['markers'][0]}; tempo {tempo:.2f}; {note}")
        log[p.name] = {"song": p.name, "drop": t_drop, "why": why, "checks": checks, "markers": len(back["markers"]), "tempo": round(tempo, 2)}
        log_f.write_text(json.dumps(list(log.values()), indent=1))


DRIFT_TOL = 0.03  # app hook (Grid setting driftMs): a bar's 1 gets a drift marker when the band is this far off the line
MARKER_EVERY = 0  # app hook (Grid setting): 0 = drift markers only (8-bar max); N = a marker on the 1 every N beats
LIVE_BAR = 0  # app hook (Andy 15:17 Dec 15, feel Live tempo): beats per bar; a warp marker on EVERY bar's 1 that follows the drummer
LIVE_AUTO = False  # app hook: Live tempo came from a loose count, not Andy's pick, so test a straight grid first
BAR1_PLACE = None  # app hook: fn(song, markers, checks) -> markers with Bar 1 placed (hit snap + zero line, app/bar1.py)
INTRO_MUSIC = None  # app hook (Andy 06:30 Dec 18): fn(song, Bar 1 s) -> True/False/None, does the intro have music
LIVE_DRM = None  # app hook: the drum stem's path, so Live tempo markers land on the drum attack
ANCHOR_TON = None  # app hook (Andy 08:03 Dec 18): the tonal stem's path; its low end times the markers when there are no drums
STRAIGHT_FIT = 0.0  # app hook (learned, Andy 23:55 Dec 15): share of drum hits on a straight 16th grid above which the grid is straight from The One; 0 = off
CLIP_FOR = None  # app hook: fn(stem type, song stem) -> clip settings for the .asd (loop brace, launch)
START_DB = {"drm": -20.0, "fill": -20.0, "perc": -20.0, "vox": -40.0, "ton": -40.0}  # first-sound level per stem type (silent-stem check, name offset)


def _peak50(path):
    y, sr = sf.read(path, always_2d=True)
    m = np.abs(y).max(axis=1)
    hop = int(0.05 * sr)
    n = len(m) // hop
    return m[: n * hop].reshape(n, hop).max(axis=1) + 1e-9


def stem_first_sound(stem, full, thr_db, min_s=None, bleed_db=20.0):
    """Seconds of a stem's first real sound: the first 50 ms frame whose PEAK is over thr_db (drum hits are short,
    so RMS missed soft drums, 23:05 run) and that has at least min_s of frames over it in the next 3 s (drums 0.2 s
    = a few hits, vox/ton 0.5 s), and is not bleed (peak more than bleed_db under the full mix's peak). Each file
    is read at its own rate, so a 44.1 kHz stem of a 96 kHz song is fine."""
    ps, pf = _peak50(stem), _peak50(full)
    pf = np.pad(pf[:len(ps)], (0, max(0, len(ps) - len(pf))), constant_values=1e-9)
    ok = (ps >= 10 ** (thr_db / 20)) & (ps >= pf * 10 ** (-bleed_db / 20))
    need = int(round((min_s if min_s is not None else (0.2 if thr_db > -30 else 0.5)) / 0.05))
    for i in np.flatnonzero(ok):
        if ok[i:i + 60].sum() >= need:
            return i * 0.05
    return None


def warp_stems(folder, only=None, bases=None, files=None, clip_for=None, start_db=None):
    """Steps 6/7 (Andy 22:42): every stem in FOLDER/Stems is the WHOLE song split, so it takes the full song's
    saved .asd markers unchanged. Every stem clip starts on Bar 1 (1.1.1): there are no clip starts any more (Andy
    06:26 Dec 18, the rack pads' clips start at their sections). The stem's first sound (over the stem type's level:
    drums -20 dB, vox/ton -40 dB) is still found, only to set a stem with nothing but bleed aside and for the
    name's beat offset. Drums are Beats mode with dense transients, vox/ton Complex Pro. Audio is not touched."""
    sys.path.insert(0, str(Path(__file__).parent))
    import format_proof as fp
    folder = Path(folder)
    # per-call settings (the batch writes several songs' clips at once on threads; module globals are the fallback)
    clip_for = clip_for if clip_for is not None else CLIP_FOR
    sdb = dict(start_db) if start_db is not None else START_DB
    ledger_f, ledger = _asd_ledger(folder)
    log = []
    # files: {stem path: (full song path, type)} from the app, for stems already renamed at export
    items = list(files.items()) if files else [(s, None) for s in sorted((folder / "Stems").glob("*.flac"))]
    for stem, given in items:
        stem = Path(stem)
        if stem.name.startswith("._") or (only and only.lower() not in stem.name.lower()):
            continue
        if given:
            full, typ = Path(given[0]), given[1]
            base = full.stem
        else:
            base, _, tag = stem.stem.rpartition(" (")
            typ = tag.rstrip(")")
            if bases is not None and base not in bases:  # the app passes exact song names
                continue
            full = folder / (base + ".flac")
            if not full.exists() and (folder / (base + ".wav")).exists():
                full = folder / (base + ".wav")
        fasd = full.with_name(full.name + ".asd")
        if typ not in sdb or not fasd.exists():
            print(f"skip {stem.name}: {'unknown type' if typ not in sdb else 'no full-song warp'}")
            continue
        sasd = stem.with_name(stem.name + ".asd")
        if sasd.exists() and fp.live_saved(sasd) and ledger.get("Stems/" + stem.name) != _sha(sasd):
            print(f"keep hand-saved warp: {stem.name}")
            continue
        g = fp.tool("read", fasd)
        mk = g["markers"]
        bs, ts = np.array([m[0] for m in mk], float), np.array([m[1] for m in mk], float)
        thr = float(sdb[typ])
        t0 = stem_first_sound(stem, full, thr)
        drums = typ in ("drm", "fill", "perc")
        if t0 is None:
            # nothing but bleed (Green Onions vox, Andy 00:24): set aside for a listen, never deleted
            dest = SILENT_DIR(full.parent) if SILENT_DIR else stem.parent / "_Silent stems to check"  # the app: Stem App/Silent stems
            dest.mkdir(parents=True, exist_ok=True)
            stem.rename(dest / stem.name)
            if sasd.exists():
                sasd.rename(dest / sasd.name)
            print(f"{stem.name}: no sound over {thr:g} dB -> {dest}")
            log.append({"stem": stem.name, "silent": True})
            continue
        start = 0.0  # every stem clip starts on Bar 1 (old from/starts/ends/drums_from/start_db in a song's marks are ignored)
        end = float(bs[-1])  # the whole stem to the last marker: no clip end either (Andy 06:51 Dec 18)
        fp.write_one(stem, mk, "Beats" if drums else "ComplexPro", start, max(end, start + 1), clip=clip_for(typ, base) if clip_for else None,
                     detect={"delta": 0.005, "gap_ms": 20.0, "k": 4} if drums else None)
        ledger["Stems/" + stem.name] = _sha(sasd)
        _ledger_put(folder, "Stems/" + stem.name, ledger["Stems/" + stem.name])
        back = fp.tool("read", sasd)
        same = back["markers"] == mk
        ts0 = f"{t0:.2f}s" if t0 is not None else "none"
        print(f"{stem.name}: first sound {ts0}, clip start beat {start:+g} ({float(np.interp(start, bs, ts)):.2f}s); "
              f"{len(mk)} markers {'= full song' if same else 'DIFFER from full song'}")
        log.append({"stem": stem.name, "first_sound": t0, "start_beat": start, "markers_match": same})
    lf = undo_dir(folder) / "warp-stems.json"  # merged, so a one-song run keeps the other songs' entries
    with LEDGER_LOCK:
        old = {e["stem"]: e for e in (json.loads(lf.read_text()) if lf.exists() else [])}
        old.update({e["stem"]: e for e in log})
        tmp = lf.with_name(lf.name + f".{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(list(old.values()), indent=1))
        os.replace(tmp, lf)


def _fft():
    """scipy's FFT when it's there: numpy's takes ~40 s on a long song whose length has big prime factors (a
    291 s file at 192 kHz = 19 x 631 x 4663 samples), scipy's ~3.5 s. Same transform, same results."""
    try:
        import scipy.fft as sfft
        return sfft
    except Exception:  # noqa: BLE001
        return np.fft


def _band(mono, sr, lo, hi):
    fft = _fft()
    sp = fft.rfft(np.asarray(mono, np.float64))
    f = np.fft.rfftfreq(len(mono), 1 / sr)
    sp[(f < lo) | (f > hi)] = 0
    return fft.irfft(sp, len(mono))


def bar_phase(y, sr, beats):
    """Which beat of 4 is the 1, from the whole song (Andy 00:44: Bobby Brown's 1 landed on a fill's 4th beat).
    Per beat: kick strength (<120 Hz rise around the beat) + bass-note change (<300 Hz spectrum before vs after).
    The 1 is the phase where these land most, over all bars. Returns (phase 0-3, scores)."""
    mono = y.mean(axis=1)
    kick = np.abs(_band(mono, sr, 20, 120))
    bass = _band(mono, sr, 30, 300)
    beats = np.asarray(beats, float)
    w = int(0.04 * sr)
    k_s, b_s = [], []
    for i, t in enumerate(beats):
        c = int(t * sr)
        pre = kick[max(0, c - 3 * w):max(1, c - w)]
        k_s.append(float(kick[c:c + 2 * w].max() / (pre.mean() + 1e-9)) if c + 2 * w < len(kick) and len(pre) else 0.0)
        if 0 < i < len(beats) - 1:
            h = int(0.5 * (beats[i + 1] - beats[i]) * sr)
            a, b = bass[max(0, c - h):c], bass[c:c + h]
            if len(a) > 64 and len(b) > 64:
                n = min(len(a), len(b), 8192)
                A, B = np.abs(np.fft.rfft(a[-n:])), np.abs(np.fft.rfft(b[:n]))
                b_s.append(float(1 - (A @ B) / (np.linalg.norm(A) * np.linalg.norm(B) + 1e-12)))
                continue
        b_s.append(0.0)
    k_s, b_s = np.array(k_s), np.array(b_s)
    k_s, b_s = k_s / (np.median(k_s) + 1e-9), b_s / (np.median(b_s) + 1e-9)
    sc = [float(np.mean(k_s[p::4]) + np.mean(b_s[p::4])) for p in range(4)]
    return int(np.argmax(sc)), sc


def find_drop2(y, sr, beats, phase=None, sim_thr=0.8, run=4, loud_frac=0.6, max_spread=0.1, top_q=0.6):
    """The 1 where the song really comes in (Andy 00:44: v1 caught intros, fills, reverse swells).
    1) bar lines from bar_phase; 2) the MAIN GROOVE = median rhythm fingerprint of the song's loud bars (loudness
    >= the top_q quantile, so choruses/verses with drums and bass, not intros); 3) the drop is the first bar that
    starts `run` bars that each match the main groove (cosine >= sim_thr), are >= loud_frac of the main groove's
    loudness, and keep a steady beat (no fill bars). Returns (t_drop, info)."""
    beats = np.asarray(beats, float)
    if phase is None:
        phase, _ = bar_phase(y, sr, beats)
    downs = beats[phase::4]
    bars, P, loud, st = bar_patterns(y, sr, beats, downs)
    main = loud >= np.quantile(loud, top_q)
    ref = np.median(P[main], axis=0)
    ref /= np.linalg.norm(ref) + 1e-12
    sims = P @ ref
    lref = float(np.median(loud[main]))
    ok = (sims >= sim_thr) & (loud >= loud_frac * lref) & (st <= max_spread)
    for i in range(len(bars) - run + 1):
        if ok[i:i + run].all():
            return float(bars[i]), {"bar": i, "phase": phase, "sims": sims}
    return float(bars[0]), {"bar": None, "phase": phase, "sims": sims}


def tune_drop2(truth_json):
    """Sweep find_drop2 against Andy's confirmed 1s in several folders. Beat This beats are cached per song."""
    sys.path.insert(0, str(Path(__file__).parent))
    import format_proof as fp
    import itertools
    import pickle
    truth = json.loads(Path(truth_json).read_text())
    data = {}
    for folder, marks in truth.items():
        if folder.startswith("_"):
            continue
        cache_f = undo_dir(folder) / "beats-cache.pkl"
        cache = pickle.loads(cache_f.read_bytes()) if cache_f.exists() else {}
        for p in sorted(Path(folder).glob("*.flac")):
            key = next((k for k in marks if k.lower() in p.name.lower()), None)
            if p.name.startswith("._") or key is None:
                continue
            if p.name not in cache:
                cache[p.name] = fp.song_beats(p)[:2]
                cache_f.write_bytes(pickle.dumps(cache))
            beats, downs = cache[p.name]
            y, sr = sf.read(p, always_2d=True)
            ph, sc = bar_phase(y, sr, beats)
            spb = float(np.median(np.diff(beats)))
            # what phase is Andy's 1? (nearest beat index mod 4)
            tph = int(np.argmin(abs(np.asarray(beats) - marks[key]))) % 4
            bt_ph = int(np.argmin(abs(np.asarray(beats) - downs[len(downs) // 2]))) % 4 if len(downs) else -1
            print(f"{key}: phase found {ph} (scores {[round(x, 2) for x in sc]}), Andy's {tph}, Beat This {bt_ph}")
            downs4 = {q: np.asarray(beats)[q::4] for q in range(4)}
            pats = {q: bar_patterns(y, sr, beats, downs4[q]) for q in {ph, tph}}
            data[key] = (marks[key], spb, ph, tph, pats)
    res = []
    for thr, run, lf, ms, tq in itertools.product([0.7, 0.75, 0.8, 0.85, 0.9], [2, 4, 8], [0.4, 0.5, 0.6, 0.7],
                                                  [0.06, 0.1, 1.0], [0.5, 0.6, 0.75]):
        hits, errs = 0, {}
        for k, (t, spb, ph, tph, pats) in data.items():
            bars, P, loud, st = pats[ph]
            main = loud >= np.quantile(loud, tq)
            ref = np.median(P[main], axis=0); ref /= np.linalg.norm(ref) + 1e-12
            sims = P @ ref
            ok = (sims >= thr) & (loud >= lf * float(np.median(loud[main]))) & (st <= ms)
            i = next((i for i in range(len(bars) - run + 1) if ok[i:i + run].all()), 0)
            e = bars[i] - t
            errs[k] = round(e, 2)
            hits += abs(e) <= 0.3 * spb
        res.append((hits, -sum(min(abs(e), 30) for e in errs.values()), thr, run, lf, ms, tq, errs))
    res.sort(key=lambda r: (r[0], r[1]), reverse=True)
    print(f"phase right on {sum(d[2] == d[3] for d in data.values())}/{len(data)} songs")
    for r in res[:6]:
        print(f"hits {r[0]}/{len(data)} err {-r[1]:.1f}s sim>={r[2]} run={r[3]} loud>={r[4]} spread<={r[5]} top_q={r[6]}  {r[7]}")


def stem_bar_levels(stem_path, bars, band=None):
    """Per-bar RMS of a stem (optionally band-limited), relative to the stem's own groove level (median of its
    louder half of bars)."""
    y, sr = sf.read(stem_path, always_2d=True)
    m = y.mean(axis=1)
    if band:
        m = _band(m, sr, *band)
    lv = []
    for a, b in zip(bars[:-1], bars[1:]):
        seg = m[int(a * sr):int(b * sr)]
        lv.append(float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0)
    lv = np.array(lv)
    ref = float(np.median(lv[lv >= np.median(lv)])) or 1e-9
    return lv / ref


def find_drop3(drm, ton, bars, d_frac=0.5, b_frac=0.4, run=4, need_bass=True, of=None):
    """Drop from the STEMS (Andy's definition: where the drums, with the bass, come in and stay): the first bar that
    starts `run` bars in a row where the drum stem is >= d_frac of its groove level and (need_bass) the tonal stem's
    low end (<150 Hz) is >= b_frac of its groove level. Returns bar index or None."""
    ok = drm >= d_frac
    if need_bass:
        ok &= ton >= b_frac
    of = of or run  # "on in >= run of the next `of` bars" (a short drum dropout doesn't break it)
    for i in range(len(ok) - of + 1):
        if ok[i] and ok[i:i + of].sum() >= run:
            return i
    return None


def tune_drop3(truth_json):
    """Sweep find_drop3 against Andy's 1s, using the stems already split in FOLDER/Stems. Bars = Beat This's
    downbeat phase (right on 12/17 of Andy's songs; v2's phase guess was worse)."""
    import itertools
    import pickle
    truth = json.loads(Path(truth_json).read_text())
    data = {}
    for folder, marks in truth.items():
        if folder.startswith("_"):
            continue
        cache = pickle.loads((undo_dir(folder) / "beats-cache.pkl").read_bytes())
        for p in sorted(Path(folder).glob("*.flac")):
            key = next((k for k in marks if k.lower() in p.name.lower()), None)
            if p.name.startswith("._") or key is None or p.name not in cache:
                continue
            beats, downs = (np.asarray(x, float) for x in cache[p.name])
            ph = int(np.argmin(abs(beats - downs[len(downs) // 2]))) % 4
            bars = beats[ph::4]
            st = Path(folder) / "Stems"
            drm, ton = st / (p.stem + " (drm).flac"), st / (p.stem + " (ton).flac")
            if not drm.exists() or not ton.exists():
                print(f"{key}: stems missing"); continue
            d = stem_bar_levels(drm, bars)
            dl = stem_bar_levels(drm, bars, (20, 150))
            t = stem_bar_levels(ton, bars, (20, 150))
            spb = float(np.median(np.diff(beats)))
            data[key] = (marks[key], spb, bars, d, dl, t)
            print(f"{key}: truth {marks[key]}  drm {np.round(d[:24], 2).tolist()}  bass {np.round(t[:24], 2).tolist()}")
    res = []
    for df, bf, (run, of), nb, kick in itertools.product([0.2, 0.25, 0.3, 0.4, 0.5], [0.2, 0.3, 0.4],
                                                         [(1, 1), (3, 4), (6, 8), (7, 8), (12, 16), (14, 16)],
                                                         [True, False], [False, True]):
        hits, errs = 0, {}
        for k, (tr, spb, bars, d, dl, t) in data.items():
            dd = np.maximum(d, dl) if kick else d
            i = find_drop3(dd, t, bars, df, bf, run, nb, of)
            tb = bars[i] if i is not None else bars[0]
            # Andy's 1 is on the grid; count a hit within half a beat, and also note whole-bar errors
            errs[k] = round(float(tb - tr), 2)
            hits += abs(tb - tr) <= 0.5 * spb
        res.append((hits, -sum(min(abs(e), 30) for e in errs.values()), df, bf, f"{run}/{of}", nb, kick, errs))
    res.sort(key=lambda r: (r[0], r[1]), reverse=True)
    for r in res[:8]:
        print(f"hits {r[0]}/{len(data)} err {-r[1]:.1f}s drm>={r[2]} bass>={r[3]} run={r[4]} need_bass={r[5]} "
              f"kick={r[6]}  {r[7]}")


def tune_drop4(truth_json):
    """Andy 01:16: 'how it's doing it now plus what's more dense'. Per bar, DENSITY = how many parts play near their
    own groove level (drums, drum low end, bass, tonal, vocal; each clipped 0..1) + the full mix's onset rate
    (hits per bar vs the song's median). Two drop rules are swept:
      A) first bar where density >= q x the song's median and stays (k of n bars), drums on (>= d);
      B) the biggest density step (mean of next 4 bars minus mean of previous 4) in the first `head` of the song."""
    import itertools
    import pickle
    truth = json.loads(Path(truth_json).read_text())
    data = {}
    for folder, marks in truth.items():
        if folder.startswith("_"):
            continue
        cache = pickle.loads((undo_dir(folder) / "beats-cache.pkl").read_bytes())
        for p in sorted(Path(folder).glob("*.flac")):
            key = next((k for k in marks if k.lower() in p.name.lower()), None)
            if p.name.startswith("._") or key is None or p.name not in cache:
                continue
            beats, downs = (np.asarray(x, float) for x in cache[p.name])
            ph = int(np.argmin(abs(beats - downs[len(downs) // 2]))) % 4
            bars = beats[ph::4]
            st = Path(folder) / "Stems"
            parts = []
            for tag, band in (("drm", None), ("drm", (20, 150)), ("ton", (20, 150)), ("ton", (150, 8000)), ("vox", None)):
                f = st / f"{p.stem.removesuffix(" (ful)")} ({tag}).flac"
                parts.append(np.clip(stem_bar_levels(f, bars, band), 0, 1) if f.exists() else np.zeros(len(bars) - 1))
            y, sr = sf.read(p, always_2d=True)
            env, dt = onset_envelope(y, sr)
            thr = np.median(env) * 3
            pk = np.flatnonzero((env[1:-1] > env[:-2]) & (env[1:-1] >= env[2:]) & (env[1:-1] > thr)) + 1
            on = np.array([((pk * dt >= a) & (pk * dt < b)).sum() for a, b in zip(bars[:-1], bars[1:])], float)
            on = np.clip(on / (np.median(on) or 1), 0, 1.5)
            P = np.vstack(parts)
            spb = float(np.median(np.diff(beats)))
            data[key] = (marks[key], spb, bars, P, on)
    res = []
    for w_on, d, q, (k, n) in itertools.product([0.0, 0.5, 1.0], [0.0, 0.2, 0.3], [0.6, 0.7, 0.8, 0.9],
                                                [(1, 1), (3, 4), (6, 8), (14, 16)]):
        hits, errs = 0, {}
        for key, (tr, spb, bars, P, on) in data.items():
            dens = P.sum(axis=0) + w_on * on
            ok = (dens >= q * np.median(dens)) & (P[0] >= d)
            i = next((i for i in range(len(ok) - n + 1) if ok[i] and ok[i:i + n].sum() >= k), 0)
            errs[key] = round(float(bars[i] - tr), 2)
            hits += abs(bars[i] - tr) <= 0.5 * spb
        res.append((hits, -sum(min(abs(e), 30) for e in errs.values()), f"A on*{w_on} drm>={d} q={q} {k}/{n}", errs))
    for w_on, head, win in itertools.product([0.0, 0.5, 1.0], [0.25, 0.4, 0.6], [2, 4, 8]):
        hits, errs = 0, {}
        for key, (tr, spb, bars, P, on) in data.items():
            dens = P.sum(axis=0) + w_on * on
            m = max(win + 1, int(len(dens) * head))
            step = [np.mean(dens[i:i + win]) - np.mean(dens[max(0, i - win):i]) if i else -9 for i in range(m)]
            i = int(np.argmax(step))
            errs[key] = round(float(bars[i] - tr), 2)
            hits += abs(bars[i] - tr) <= 0.5 * spb
        res.append((hits, -sum(min(abs(e), 30) for e in errs.values()), f"B on*{w_on} head={head} win={win}", errs))
    res.sort(key=lambda r: (r[0], r[1]), reverse=True)
    for r in res[:8]:
        print(f"hits {r[0]}/{len(data)} err {-r[1]:.1f}s {r[2]}  {r[3]}")
    # per-song density view for the best rule
    for key, (tr, spb, bars, P, on) in data.items():
        dens = P.sum(axis=0) + on
        print(f"{key}: truth {tr}  density/bar {np.round(dens[:24], 1).tolist()}")


def tune_drop(folder, truth_json):
    """Sweep the groove-finder settings against Andy's drops (song-name substring -> seconds in the file)."""
    sys.path.insert(0, str(Path(__file__).parent))
    import format_proof as fp
    import itertools
    truth = json.loads(Path(truth_json).read_text())
    data = {}
    for p in sorted(Path(folder).glob("*.flac")):
        if p.name.startswith("._"):
            continue
        key = next((k for k in truth if k.lower() in p.name.lower()), None)
        if key is None:
            continue
        beats, downs, _ = fp.song_beats(p)
        y, sr = sf.read(p, always_2d=True)
        data[key] = bar_patterns(y, sr, beats, downs)
    res = []
    for thr, run, lf, ms in itertools.product([0.6, 0.7, 0.75, 0.8, 0.85, 0.9], [4, 8, 16], [0.3, 0.5, 0.7], [0.04, 0.06, 0.1, 1.0]):
        errs = {}
        for k, (bars, P, loud, st) in data.items():
            gi, _ = find_groove(bars, P, loud, st, thr, run, lf, ms)
            t = bars[gi] if gi is not None else bars[0]
            errs[k] = round(t - truth[k], 2)
        score = sum(min(abs(e), 10) for e in errs.values())
        res.append((score, thr, run, lf, ms, errs))
    res.sort(key=lambda r: r[0])
    for r in res[:8]:
        print(f"err {r[0]:.1f}s  sim>={r[1]} run={r[2]} loud>={r[3]} spread<={r[4]}  {r[5]}")
    # per-bar view for the best setting
    _, thr, run, lf, ms, _ = res[0]
    for k, (bars, P, loud, st) in data.items():
        gi, sims = find_groove(bars, P, loud, st, thr, run, lf, ms)
        print(k, "truth", truth[k], "found", None if gi is None else round(bars[gi], 2),
              "sims:", [f"{b:.0f}s:{x:.2f}" for b, x in list(zip(bars, sims))[:40]])


if __name__ == "__main__":
    cmd, *rest = sys.argv[1:] or ["help"]
    if cmd == "trim":
        db, rel = -40.0, None
        if "--relative" in rest:
            rel = float(rest[rest.index("--relative") + 1]); rest = rest[:rest.index("--relative")]
        if "--db" in rest:
            db = float(rest[rest.index("--db") + 1]); rest = rest[:rest.index("--db")]
        trim(rest[0], db, relative=rel)
    elif cmd == "warp-full":
        only = rest[rest.index("--only") + 1] if "--only" in rest else None
        pos = [r for i, r in enumerate(rest) if r != "--only" and (i == 0 or rest[i - 1] != "--only")]
        half = rest[rest.index("--half") + 1] if "--half" in rest else None
        kick = rest[rest.index("--kick-bars") + 1] if "--kick-bars" in rest else None
        flags = ("--only", "--half", "--kick-bars")
        pos = [r for i, r in enumerate(rest) if r not in flags and (i == 0 or rest[i - 1] not in flags)]
        warp_full(pos[0], pos[1] if len(pos) > 1 else None, only, half, kick)
    elif cmd == "warp-stems":
        warp_stems(rest[0], rest[2] if len(rest) > 2 and rest[1] == "--only" else None)
    elif cmd == "tune-drop4":
        tune_drop4(rest[0])
    elif cmd == "tune-drop3":
        tune_drop3(rest[0])
    elif cmd == "tune-drop2":
        tune_drop2(rest[0])
    elif cmd == "tune-drop":
        tune_drop(rest[0], rest[1])
    elif cmd == "grid":
        grid(rest[0])
    elif cmd == "strip-tags":
        strip_tags(rest[0])
    elif cmd == "undo-trim":
        undo_trim(rest[0])
    else:
        print(__doc__)
