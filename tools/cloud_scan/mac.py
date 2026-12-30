"""The Mac's side of the cloud listener (Andy Dec 23, Lightning AI). Run with the app's Python (warp/.venv).

    python tools/cloud_scan/mac.py pick --test 6 OUT_DIR      songs of a Lab test (or --folder REL, --waiting N)
    python tools/cloud_scan/mac.py apply OUT_DIR               cloud results -> the app's cloud folder (app/cloud.py)
    python tools/cloud_scan/mac.py compare OUT_DIR             runs the same two models here and compares
    modal run modal_app.py::listen --manifest OUT_DIR/manifest.json   the one Modal trip's catch-up (beats, chords, parts)

pick writes OUT_DIR/manifest.json: one entry per song with its full song and Tonal stem, and each file's size and
modified time at that moment. lightning_send.py uploads those files and brings back OUT_DIR/results/<id>.json.
apply keeps a result only when the file is still the one that went up. Nothing here changes a song, a grid or a
mark: Scan reads the kept results the next time it scans the song."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "app"), str(REPO / "tools"), str(REPO)]


def _engine():
    import engine
    return engine


def pick(args) -> dict:
    E = _engine()
    if args.test is not None:
        import testruns
        runs = {int(r["id"]): r for r in testruns._read().get("runs", [])}
        rels = list(runs[args.test]["rels"])
    elif args.folder:
        pre = args.folder.strip("/") + "/"
        rels = [x["rel"] for x in E.tray() if x["rel"].startswith(pre)]
    elif args.no_parts:
        import songformer as SF
        rels = [x["rel"] for x in E.tray() if SF.load(x["rel"]) is None and E.stem_path(E.rel_to_path(x["rel"]), "ton")][: args.no_parts]
    elif args.unsure_keys:  # the chord-fit key switch's songs (tools/chord_fit_keys.py): their Tonal chords from the cloud
        rels = [x["rel"] for x in E.tray() if any(str(f).startswith("key:") for f in x.get("flags") or [])
                and E.stem_path(E.rel_to_path(x["rel"]), "ton")][: args.unsure_keys]
    else:
        rels = [x["rel"] for x in E.tray() if x.get("st") == "waiting"][: args.waiting]
    import cloud
    out = Path(args.out)
    (out / "audio").mkdir(parents=True, exist_ok=True)
    songs, missing, unreadable = [], [], []
    for r in rels:
        p = E.rel_to_path(r)
        if not p.exists():
            missing.append(r)
            continue
        ton = E.stem_path(p, "ton")
        ton = ton if ton and ton.exists() and "Silent stems" not in str(ton.parent) else None
        sid = hashlib.sha1(str(p).encode()).hexdigest()[:16]
        vox = E.stem_path(p, "vox")
        vox = vox if vox and vox.exists() and "Silent stems" not in str(vox.parent) else None
        x = {"id": sid, "rel": r, "ful": str(p), "ful_sig": cloud.sig(p),
             "ton": str(ton) if ton else None, "ton_sig": cloud.sig(ton) if ton else None,
             "vox": str(vox) if vox else None, "vox_sig": cloud.sig(vox) if vox else None}  # sent as it is (44.1k stereo)
        drm = E.stem_path(p, "drm")
        drm = drm if drm and drm.exists() and "Silent stems" not in str(drm.parent) else None
        g = E._cached_beats(p)  # the drum model's 2-bar windows start on the song's own downbeats
        x.update(drm=str(drm) if drm else None, drm_sig=cloud.sig(drm) if drm else None,
                 downs=[float(t) for t in g[1]] if g is not None else None)
        if not args.full_size:
            try:  # Dec 24 catch-up: one FLAC the decoder couldn't read stopped a 3,961-song pick at 1,075
                x["ful_up"] = shrink(p, out / "audio" / f"{sid}.ful.flac", "md")
                x["ton_up"] = shrink(ton, out / "audio" / f"{sid}.ton.flac", "lv") if ton else None
                x["sf_up"] = str(p) if args.sf_full else shrink(p, out / "audio" / f"{sid}.sf.flac", "sf")
            except Exception as e:  # noqa: BLE001  left out and listed; the rest go up
                unreadable.append({"rel": r, "error": f"{type(e).__name__}: {e}"})
                print(f"UNREADABLE {p.name}: {e}", flush=True)
                continue
        songs.append(x)
        print(f"{len(songs)}/{len(rels)} {p.name}", flush=True)
    m = {"made": time.strftime("%Y-%m-%d %H:%M:%S"), "songs": songs, "missing": missing, "unreadable": unreadable}
    (out / "manifest.json").write_text(json.dumps(m, indent=1))
    mb = sum(Path(s.get("ful_up") or s["ful"]).stat().st_size + (Path(s.get("ton_up") or s["ton"]).stat().st_size if s["ton"] else 0)
             for s in songs) / 1e6
    print(f"{len(songs)} songs ({mb:.0f} MB to send), {len(missing)} not found, {len(unreadable)} unreadable")
    return m


def shrink(src: Path, dst: Path, how: str) -> str:
    """The audio exactly as the model hears it (mono at 22,050 Hz: md_beat_this's own ffmpeg decode for the full song,
    lv-chordia's own librosa load for the Tonal stem), kept as 24-bit FLAC: about a fifth of the size, and on the
    Dec 23 trial the beats and chords came out identical to the full-size file. The cloud reads it without
    resampling. A file louder than 24-bit can hold goes up full size instead (returns its own path)."""
    import numpy as np
    import soundfile as sf
    if how == "md":
        from md_beat_this.preprocessing import load_audio, SAMPLE_RATE
        y, sr = load_audio(src)
    else:  # lv-chordia: 22,050 Hz; SongFormer (one Modal trip): 24 kHz, its own input rate
        import librosa
        SAMPLE_RATE = 24000 if how == "sf" else 22050
        y, sr = librosa.load(str(src), sr=SAMPLE_RATE, mono=True)
    if sr != SAMPLE_RATE or not len(y) or float(np.max(np.abs(y))) >= 1.0 - 2 ** -23:
        return str(src)
    sf.write(str(dst), y, SAMPLE_RATE, subtype="PCM_24")
    return str(dst)


def _results(out: Path) -> dict:
    return {p.stem: json.loads(p.read_text()) for p in (out / "results").glob("*.json") if not p.name.startswith("_")}


def apply(args):
    import cloud
    out = Path(args.out)
    m = json.loads((out / "manifest.json").read_text())
    res = _results(out)
    kept = skipped = 0
    for s in m["songs"]:
        r = res.get(s["id"])
        if not r or r.get("error"):
            skipped += 1
            continue
        try:
            if r.get("md_beats"):  # a parts-only catch-up (listen --parts-only) hears no beats
                cloud.put(s["ful"], "md_beats", r["md_beats"], s["ful_sig"])
            if s["ton"] and r.get("lv_segs"):
                cloud.put(s["ton"], "lv_segs", r["lv_segs"], s["ton_sig"])
            if s.get("drm") and r.get("drum_ears"):  # the drum listening model's ears
                cloud.put(s["drm"], "drum_ears", r["drum_ears"], s["drm_sig"])
            if s.get("vox") and r.get("voices"):  # the lead/backing split (vocal kind)
                cloud.put(s["vox"], "voices", r["voices"], s["vox_sig"])
            if r.get("songformer"):  # the one-trip catch-up (modal_app.py::listen) also finds the parts
                import songformer as SF
                SF.save(s["rel"], r["songformer"], model="SongFormer (Modal)")
            if r.get("partsai"):  # and the copy taught Andy's sections
                import partsai
                partsai.save(s["rel"], r["partsai"])
            kept += 1
        except (OSError, ValueError) as e:
            print(f"skip {Path(s['ful']).name}: {e}")
            skipped += 1
    print(f"kept {kept} songs' cloud results, {skipped} left for the Mac to hear itself")


def _frames(segs):
    import chords as CH
    return CH.frames_from_segments([tuple(x) for x in segs])[0]


def compare(args):
    """Runs md_beat_this and lv-chordia here (the Mac's GPU, as Scan does) on the manifest's songs and compares with
    the cloud's outputs. Writes OUT_DIR/compare.json and prints a summary."""
    import numpy as np
    import os
    os.environ["STEMAPP_CLOUD"] = "off"
    import format_proof as FP
    import chords as CH
    FP.CLOUD_BEATS = None
    CH.CLOUD_SEGS = None
    out = Path(args.out)
    m = json.loads((out / "manifest.json").read_text())
    res = _results(out)
    mine_f = out / "mac.json"
    mine = json.loads(mine_f.read_text()) if mine_f.exists() else {}
    bt = FP._beat_this()
    for s in m["songs"]:
        if s["id"] in mine:
            continue
        t0 = time.time()
        b, d = bt(s["ful"])
        t1 = time.time()
        segs = [list(x) for x in CH.lv_segments(s["ton"], d)] if s["ton"] else None
        mine[s["id"]] = {"beats": [float(x) for x in b], "downs": [float(x) for x in d], "segs": segs,
                         "secs": {"beats": round(t1 - t0, 2), "chords": round(time.time() - t1, 2)}}
        mine_f.write_text(json.dumps(mine))
        print(f"{Path(s['ful']).name}: {mine[s['id']]['secs']}", flush=True)
    rows = []
    for s in m["songs"]:
        a, c = mine.get(s["id"]), res.get(s["id"])
        if not a or not c or c.get("error"):
            rows.append({"song": Path(s["ful"]).name, "missing": True})
            continue
        mb, cb = np.asarray(a["beats"]), np.asarray(c["md_beats"]["beats"])
        md, cd = np.asarray(a["downs"]), np.asarray(c["md_beats"]["downs"])
        same_b = len(mb) == len(cb) and bool(np.allclose(mb, cb, atol=1e-4))
        same_d = len(md) == len(cd) and bool(np.allclose(md, cd, atol=1e-4))
        far = float(np.max(np.abs(mb - cb)) * 1000) if len(mb) == len(cb) and len(mb) else None
        row = {"song": Path(s["ful"]).name, "beats_same": same_b, "downs_same": same_d, "beats_mac": len(mb),
               "beats_cloud": len(cb), "downs_mac": len(md), "downs_cloud": len(cd), "max_ms": far,
               "mac_secs": a["secs"], "cloud_secs": c.get("secs")}
        if a["segs"] is not None and c.get("lv_segs"):
            fa, fc = _frames(a["segs"]), _frames(c["lv_segs"]["segs"])
            n = min(len(fa), len(fc))
            row["chords_same"] = a["segs"] == c["lv_segs"]["segs"]
            row["chord_frames_agree"] = round(sum(x == y for x, y in zip(fa[:n], fc[:n])) / max(1, n), 4)
        rows.append(row)
    (out / "compare.json").write_text(json.dumps(rows, indent=1))
    ok = [r for r in rows if not r.get("missing")]
    print(f"{len(ok)} songs compared: beats identical {sum(r['beats_same'] for r in ok)}, downbeats identical "
          f"{sum(r['downs_same'] for r in ok)}, chords identical {sum(bool(r.get('chords_same')) for r in ok)}")
    for r in ok:
        if not (r["beats_same"] and r["downs_same"] and r.get("chords_same", True)):
            print("  differs:", json.dumps(r))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pick")
    p.add_argument("out")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--test", type=int)
    g.add_argument("--folder")
    g.add_argument("--waiting", type=int)
    g.add_argument("--no-parts", type=int, metavar="N", help="the catch-up: N songs with stems and no SongFormer parts yet")
    g.add_argument("--unsure-keys", type=int, metavar="N", help="N songs whose key is still unsure (chords for chord_fit_keys)")
    p.add_argument("--full-size", action="store_true", help="send the files as they are (no 24-bit 22 kHz copies)")
    p.add_argument("--sf-full", action="store_true", help="SongFormer gets the full song as it is (no 24 kHz copy)")
    for c in ("apply", "compare"):
        sub.add_parser(c).add_argument("out")
    a = ap.parse_args()
    import jobs  # the health button's job log (Andy's grill Dec 24: every job shows, app or not)
    label = {"pick": "Cloud scan · getting songs ready", "apply": "Cloud scan · bringing results in", "compare": "Cloud scan · comparing"}[a.cmd]
    with jobs.run("cloud", label):
        {"pick": pick, "apply": apply, "compare": compare}[a.cmd](a)


if __name__ == "__main__":
    main()
