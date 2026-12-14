# Lab: ADTOF drum transcription on the board songs' drum stems (read-only), hits -> adtof/hits/<song>.json
import json, sys, time, os, numpy as np, torch
import adtof_pytorch.audio as AU
from adtof_pytorch import create_frame_rnn_model, calculate_n_bins, load_audio_for_model, load_pytorch_weights, get_default_weights_path, PeakPicker, FRAME_RNN_THRESHOLDS, LABELS_5
B = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(B, "hits"); os.makedirs(OUT, exist_ok=True)
NAMES = {35: "kick", 38: "snare", 47: "tom", 42: "hat", 49: "cymbal"}
songs = json.load(open(os.path.join(B, "..", "larsnet", "songs.json")))
first = json.load(open(sys.argv[1])) if len(sys.argv) > 1 else []
order = sorted(songs, key=lambda s: not any(x["song"] in s["rel"] for x in first))
_load = AU.AudioProcessor.load_audio
def _loud(self, p):  # scale each stem so its loud parts sit near full scale: quiet old stems were read as near silence
    a = _load(self, p); return a * (0.7 / (np.percentile(np.abs(a), 99.9) + 1e-9))
AU.AudioProcessor.load_audio = _loud
torch.set_num_threads(os.cpu_count())
m = create_frame_rnn_model(calculate_n_bins()); m.eval(); m = load_pytorch_weights(m, get_default_weights_path(), strict=False)
picker = PeakPicker(thresholds=FRAME_RNN_THRESHOLDS, fps=100); log = []
for s in order:
    name = os.path.basename(s["rel"])[:-5]; dst = os.path.join(OUT, name + ".json")
    if os.path.exists(dst): continue
    t0 = time.time(); x = load_audio_for_model(s["drm"])
    with torch.no_grad(): pred = m(x).cpu().numpy()
    peaks = picker.pick(pred, labels=LABELS_5, label_offset=0)[0]
    json.dump({NAMES[p]: [round(t, 3) for t in ts] for p, ts in peaks.items()}, open(dst, "w"))
    np.save(os.path.join(OUT, name + ".act.npy"), pred[0].astype(np.float16))
    dt = time.time() - t0; log.append({"song": name, "sec": round(dt, 2), "dur": round(x.shape[1] / 100, 1) if x.ndim > 1 else None}); print(f"{dt:5.1f}s {name}", flush=True)
    json.dump(log, open(os.path.join(B, "log.json"), "w"), indent=1)
