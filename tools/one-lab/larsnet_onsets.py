# Lab: hit times from the LarsNet kick/snare/hihat loudness envelopes (100 fps): rises of >= RISE dB to a level near the song's loud hits
import numpy as np, glob, os, json
RISE, FLOOR = 4.0, -24.0   # dB rise over the last 30 ms; peak within 24 dB of the stem's 95th-percentile level
def onsets(env):
    db = 20 * np.log10(np.asarray(env, float) + 1e-6); ref = np.percentile(db, 95)
    rise = db - np.minimum.reduce([np.roll(db, k) for k in (1, 2, 3)]); rise[:3] = 0
    out, last = [], -10
    for i in range(3, len(db) - 3):
        if rise[i] >= RISE and rise[i - 1] < RISE and db[i:i + 4].max() >= ref + FLOOR and i - last >= 5:
            out.append(round(i / 100, 3)); last = i
    return out
if __name__ == "__main__":
    B = os.path.dirname(os.path.abspath(__file__))
    for f in sorted(glob.glob(os.path.join(B, "*.npz"))):
        z = np.load(f); json.dump({"kick": onsets(z["kick"]), "snare": onsets(z["snare"]), "hat": onsets(z["hihat"])}, open(os.path.join(B, "hits", os.path.basename(f)[:-4] + ".json"), "w"))
    assert onsets(np.r_[np.full(50, 1e-4), np.ones(20), np.full(50, 1e-4)]) == [0.5], "self-check"
    print(len(glob.glob(os.path.join(B, "hits", "*.json"))), "songs")
