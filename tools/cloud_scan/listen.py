"""The cloud ears (Andy 23:29 UTC Dec 23, pipeline grill Q8: ONE MODAL TRIP). Runs on a Modal GPU, never on the Mac.

Scan's two slow models, through the app's own code (tools/format_proof._beat_this and app/chords.lv_segments, copied
next to this file into the Modal image): md_beat_this's beats and downbeats on the full song, lv-chordia's chord
segments on the Tonal stem. Only their RAW outputs come back; every rule that uses them still runs on the Mac, so the
rules never fork (app/cloud.py keeps them, Scan reads them instead of running the models).

Matrix maths is plain float32 (not md_beat_this's TF32 GPU default), so the cloud's beats match the Mac's.
"""
from __future__ import annotations

import os
import time
import traceback


class Ears:
    def __init__(self, tf32: bool = False):
        os.environ["STEMAPP_CLOUD"] = "off"
        import torch
        import format_proof as FP
        import chords as CH
        FP.CLOUD_BEATS = None
        CH.CLOUD_SEGS = None
        t0 = time.time()
        self.FP, self.CH = FP, CH
        self.bt = FP._beat_this()
        if not tf32:
            torch.set_float32_matmul_precision("highest")  # File2Beats switched it to "high" (TF32) when it loaded
            torch.backends.cudnn.allow_tf32 = False
        CH._lv_models()
        self.info = {"gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None, "torch": torch.__version__,
                     "beat_model": FP.BEAT_MODEL, "tf32": tf32, "load_s": round(time.time() - t0, 2)}

    def hear(self, ful: str, ton: str | None) -> dict:
        """{"md_beats": {"beats", "downs", "model"}, "lv_segs": {"segs"} or None, "secs": {...}} or {"error", "trace"}."""
        res = {"secs": {}}
        try:
            t0 = time.time()
            b, d = self.bt(str(ful))
            res["md_beats"] = {"beats": [float(x) for x in b], "downs": [float(x) for x in d], "model": self.FP.BEAT_MODEL}
            res["secs"]["beats"] = round(time.time() - t0, 2)
            res["lv_segs"] = None
            if ton:
                t0 = time.time()
                res["lv_segs"] = {"segs": [[float(a), float(z), str(c)] for a, z, c in self.CH.lv_segments(str(ton), d)],
                                  "v": self.CH.VERSION}
                res["secs"]["chords"] = round(time.time() - t0, 2)
        except Exception as e:  # noqa: BLE001  one bad file never stops a run; the Mac hears that song itself
            res = {"error": f"{type(e).__name__}: {e}"[:300], "trace": traceback.format_exc()[-1200:]}
        return res
