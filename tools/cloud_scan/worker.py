"""The cloud listener (Andy 16:01 UTC Dec 23, Lightning AI). Runs on a Lightning GPU Studio, never on the Mac.

It runs only Scan's two slow models, through the app's own code (tools/format_proof._beat_this and
app/chords.lv_segments, uploaded next to this file), and writes their RAW outputs: md_beat_this's beats and downbeats
for the full song, lv-chordia's chord segments for the Tonal stem. Every rule that uses them runs later on the Mac.

    python worker.py INBOX OUTBOX [--tf32]

INBOX/jobs.json = [{"id": "...", "ful": "audio/<id>.ful.flac", "ton": "audio/<id>.ton.flac" or null}, ...]
OUTBOX/<id>.json = {"id", "md_beats": {"beats", "downs", "model"}, "lv_segs": {"segs"} or null, "secs": {...}}
A job already in OUTBOX is skipped, so a stopped run picks up where it left off.

--tf32: md_beat_this's own GPU default (TF32 matrix maths). Off by default: plain float32 like the Mac, so the
cloud's beats match the Mac's."""
from __future__ import annotations

import json
import os
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(argv):
    inbox, outbox = Path(argv[0]).resolve(), Path(argv[1]).resolve()  # lv-chordia reads relative paths from its own folder
    tf32 = "--tf32" in argv
    sys.path[:0] = [str(HERE / "code")]  # format_proof.py and chords.py, copied from the repo by the Mac side
    os.environ["STEMAPP_CLOUD"] = "off"
    import torch
    import format_proof as FP
    import chords as CH
    FP.CLOUD_BEATS = None
    CH.CLOUD_SEGS = None
    outbox.mkdir(parents=True, exist_ok=True)
    jobs = json.loads((inbox / "jobs.json").read_text())
    t_load = time.time()
    bt = FP._beat_this()
    if not tf32:
        torch.set_float32_matmul_precision("highest")  # File2Beats switched it to "high" (TF32) when it loaded
        torch.backends.cudnn.allow_tf32 = False
    CH._lv_models()
    info = {"device": str(getattr(bt, "device", "")), "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
            "torch": torch.__version__, "beat_model": FP.BEAT_MODEL, "tf32": tf32, "load_s": round(time.time() - t_load, 2)}
    (outbox / "_worker.json").write_text(json.dumps(info))
    print(json.dumps(info), flush=True)
    done = bad = 0
    t_all = time.time()
    for j in jobs:
        out = outbox / f"{j['id']}.json"
        if out.exists():
            continue
        res = {"id": j["id"], "secs": {}}
        try:
            t0 = time.time()
            b, d = bt(str(inbox / j["ful"]))
            res["md_beats"] = {"beats": [float(x) for x in b], "downs": [float(x) for x in d], "model": FP.BEAT_MODEL}
            res["secs"]["beats"] = round(time.time() - t0, 2)
            res["lv_segs"] = None
            if j.get("ton"):
                t0 = time.time()
                res["lv_segs"] = {"segs": [list(s) for s in CH.lv_segments(str(inbox / j["ton"]), d)], "v": CH.VERSION}
                res["secs"]["chords"] = round(time.time() - t0, 2)
            done += 1
        except Exception as e:  # noqa: BLE001  one bad file never stops the run; the Mac does that song itself
            res["error"] = f"{type(e).__name__}: {e}"[:300]
            res["trace"] = traceback.format_exc()[-1200:]
            bad += 1
        tmp = out.with_name(out.name + ".tmp")
        tmp.write_text(json.dumps(res))
        tmp.replace(out)
        print(f"{j['id']} {res['secs']} {res.get('error', '')}", flush=True)
    print(json.dumps({"done": done, "failed": bad, "secs": round(time.time() - t_all, 1)}), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
