"""Step-by-step app test (Andy, 2026-12-10). One command per app step, run on a folder of full songs.

  python tools/app_steps.py trim FOLDER [--db -40]     step 2: strip silence in place (ADR 0064), Undo data kept
  python tools/app_steps.py undo-trim FOLDER           put the cut silence back, byte-exact audio
  python tools/app_steps.py strip-tags FOLDER          remove ALL tags and pictures (audio frames untouched)
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

# Undo data lives on the internal disk, not in the music folder (files other than audio get removed from Andy's
# folders, e.g. by Mixed In Key; ADR 0055 puts app state on the internal disk).
STATE = Path.home() / "Documents" / "Stem Extractor" / "state" / "undo"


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
def trim(folder, db=-40.0, margin_ms=5):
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


if __name__ == "__main__":
    cmd, *rest = sys.argv[1:] or ["help"]
    if cmd == "trim":
        db = -40.0
        if "--db" in rest:
            db = float(rest[rest.index("--db") + 1]); rest = rest[:rest.index("--db")]
        trim(rest[0], db)
    elif cmd == "strip-tags":
        strip_tags(rest[0])
    elif cmd == "undo-trim":
        undo_trim(rest[0])
    else:
        print(__doc__)
