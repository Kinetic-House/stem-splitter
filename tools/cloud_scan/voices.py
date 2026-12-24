"""The lead/backing split for the vocal kind (Andy's grill Q11, build order step 5), run on Modal on the Vocals stem.

A karaoke model (mel_band_roformer_karaoke_becruily, via python-audio-separator) splits the Vocals stem into the lead
voice and the backing voices. Only frames come back (no audio): every 50 ms the lead's and the backing's level (dB),
the lead's pitch (Hz, 0 = unvoiced) and how many notes the lead holds at once (chroma bins over 60% of the loudest).
app/lanes.py (_vocals_split) turns them into Male / Female / Stacked + BGV per part.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

MODEL = "mel_band_roformer_karaoke_becruily.ckpt"
HOP_S = 0.05
SR = 22050


class Voices:
    def __init__(self, model_dir: str):
        from audio_separator.separator import Separator

        self.out = Path(tempfile.mkdtemp())
        self.sep = Separator(output_dir=str(self.out), model_file_dir=model_dir, output_format="FLAC")
        self.sep.load_model(model_filename=MODEL)
        self.info = {"model": MODEL}

    def hear(self, vox: str) -> dict:
        import librosa
        import numpy as np

        files = [Path(self.out / f) if not Path(f).is_absolute() else Path(f) for f in self.sep.separate(vox)]
        lead = next(f for f in files if "(vocals)" in f.name.lower())
        back = next(f for f in files if f != lead)
        hop = int(SR * HOP_S)
        yl, _ = librosa.load(str(lead), sr=SR, mono=True)
        yb, _ = librosa.load(str(back), sr=SR, mono=True)
        n = min(len(yl), len(yb))
        yl, yb = yl[:n], yb[:n]

        def db(y):
            return 20 * np.log10(librosa.feature.rms(y=y, frame_length=2 * hop, hop_length=hop)[0] + 1e-9)
        f0 = librosa.yin(yl, fmin=70, fmax=1100, sr=SR, frame_length=2048, hop_length=hop)
        ld = db(yl)
        f0 = np.where(ld > ld.max() - 40, f0, 0.0)
        ch = librosa.feature.chroma_stft(y=yl, sr=SR, n_fft=2048, hop_length=hop)
        poly = (ch >= 0.6 * (ch.max(axis=0, keepdims=True) + 1e-9)).sum(axis=0)
        m = min(len(ld), len(f0), ch.shape[1])
        for f in files:
            f.unlink(missing_ok=True)
        return {"hop": HOP_S, "lead_db": np.round(ld[:m], 1).tolist(), "back_db": np.round(db(yb)[:m], 1).tolist(),
                "f0": np.round(f0[:m], 1).tolist(), "poly": poly[:m].astype(int).tolist(), "model": MODEL}
