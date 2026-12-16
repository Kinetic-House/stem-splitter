"""Groove rule lab: ADTOF drum-to-MIDI over each WHOLE drum stem in <lab>/songs.json (run in the ADTOF venv).
Writes <lab>/hits/adtof/<sha1 of the stem path>.json: {kick, snare, tom, hat, cymbal: [s], sec}. Stem scaled so
its loud parts sit near full scale (quiet old stems were read as near silence, lab 2026-12-14)."""
import hashlib, json, os, sys, time
import numpy as np, torch
import adtof_pytorch.audio as AU
from adtof_pytorch import (FRAME_RNN_THRESHOLDS, LABELS_5, PeakPicker, calculate_n_bins, create_frame_rnn_model,
                           get_default_weights_path, load_audio_for_model, load_pytorch_weights)
LAB = sys.argv[1]; OUT = os.path.join(LAB, "hits", "adtof"); os.makedirs(OUT, exist_ok=True)
NAMES = {35: "kick", 38: "snare", 47: "tom", 42: "hat", 49: "cymbal"}
_load = AU.AudioProcessor.load_audio
AU.AudioProcessor.load_audio = lambda self, p: (lambda a: a * (0.7 / (np.percentile(np.abs(a), 99.9) + 1e-9)))(_load(self, p))
torch.set_num_threads(os.cpu_count())
m = create_frame_rnn_model(calculate_n_bins()); m.eval(); m = load_pytorch_weights(m, get_default_weights_path(), strict=False)
pick = PeakPicker(thresholds=FRAME_RNN_THRESHOLDS, fps=100)
for r in json.load(open(os.path.join(LAB, "songs.json"))):
    dst = os.path.join(OUT, hashlib.sha1(r["drm"].encode()).hexdigest()[:16] + ".json")
    if os.path.exists(dst): continue
    t0 = time.time()
    with torch.no_grad(): pred = m(load_audio_for_model(r["drm"])).numpy()
    peaks = pick.pick(pred, labels=LABELS_5, label_offset=0)[0]
    out = {NAMES[p]: [round(float(t), 3) for t in ts] for p, ts in peaks.items()}
    out["sec"] = round(time.time() - t0, 2)
    json.dump(out, open(dst, "w")); print(f"{out['sec']:5.1f}s {os.path.basename(r['drm'])}", flush=True)
