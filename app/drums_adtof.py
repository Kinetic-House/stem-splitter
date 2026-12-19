"""Runs inside the ADTOF venv (not the app's): python drums_adtof.py <drum stem> <start s> <end s>
Prints one JSON line: {"kick", "snare", "tom", "hat", "cymbal": [seconds on the song file], "level_boost_db"}.
Reads only start..end (plus 2 s of lead-in so the model's memory settles). The stem is scaled so its loud parts
sit near full scale first: quiet old stems were read as near silence (lab, Andy 2026-12-14)."""
import json
import sys

import numpy as np
import torch
import adtof_pytorch.audio as AU
from adtof_pytorch import (FRAME_RNN_THRESHOLDS, LABELS_5, PeakPicker, calculate_n_bins, create_frame_rnn_model,
                           get_default_weights_path, load_audio_for_model, load_pytorch_weights)

NAMES = {35: "kick", 38: "snare", 47: "tom", 42: "hat", 49: "cymbal"}
LEAD = 2.0


def main(path, a, z):
    a, z = float(a), float(z)
    t0 = max(0.0, a - LEAD)
    load, boost = AU.AudioProcessor.load_audio, {}

    def window_loud(self, p):
        x = load(self, p)
        sr = self.sample_rate
        x = x[..., int(t0 * sr):int((z + 0.5) * sr)]
        g = 0.7 / (np.percentile(np.abs(x), 99.9) + 1e-9)
        boost["db"] = 20 * np.log10(g)
        return x * g
    AU.AudioProcessor.load_audio = window_loud
    m = create_frame_rnn_model(calculate_n_bins())
    m.eval()
    m = load_pytorch_weights(m, get_default_weights_path(), strict=False)
    with torch.no_grad():
        pred = m(load_audio_for_model(path)).numpy()
    peaks = PeakPicker(thresholds=FRAME_RNN_THRESHOLDS, fps=100).pick(pred, labels=LABELS_5, label_offset=0)[0]
    out = {NAMES[p]: [round(t + t0, 3) for t in ts] for p, ts in peaks.items()}
    out["level_boost_db"] = round(float(boost.get("db", 0.0)), 1)
    print(json.dumps(out))


if __name__ == "__main__":
    main(*sys.argv[1:4])
