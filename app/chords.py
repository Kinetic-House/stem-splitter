"""Chords (Andy 2026-12-16, thread "Find keys and chord progressions per song").

- The reader hears 7ths (Am7, Dm9 as Dm7). It is Chordino's method (bass + treble chroma, chord templates, a smooth
  path through them) built only on Essentia, so nothing new has to be installed. Tested on 35 songs whose chords
  music experts wrote down (Billboard, Isophonics, USPop): 72% of chords right on the tonal stem against 58% for the
  old Essentia reader, and 57% vs 42% counting 7ths.
- The key vote: every part's first-1 chord votes for the home chord (a part that comes back more gets more votes),
  plus the song's last chord. keys.py uses it to settle Mixed In Key vs Keysh clashes and Am vs C.
- Progressions are written as letters in the app (Am F C G) and as numbers in tags (6-4-1-5), with a family name
  where one fits (12-bar blues, 2-5 vamp, ...).
"""
from __future__ import annotations

import re
from collections import Counter

import numpy as np

VERSION = 5  # saved readings carry this; a different number means "read again" (4 = lv-chordia, Dec 22; 5 = slower to
#               say "no chord" + like bars listened to together, Dec 28)
NAMES = ["A", "Bb", "B", "C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab"]  # NNLSChroma bins start at A
PC = {"C": 0, "B#": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "Fb": 4, "F": 5, "E#": 5, "F#": 6, "Gb": 6,
      "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11, "Cb": 11}
TYPES = {"": [0, 4, 7], "m": [0, 3, 7], "7": [0, 4, 7, 10], "maj7": [0, 4, 7, 11], "m7": [0, 3, 7, 10],
         "6": [0, 4, 7, 9], "m6": [0, 3, 7, 9], "dim": [0, 3, 6], "aug": [0, 4, 8]}
MINORISH = {"m", "m7", "m6", "dim"}
# Andy 20:48 UTC Dec 16 "drop 6ths": a 6th the reader hears is named as its plain chord (D6 -> D, Am6 -> Am). The
# 6th shapes still listen (without them those notes read as the relative minor 7th: D6 -> Bm7). Andy can type 6ths.
SAY = {"6": "", "m6": "m"}
# Tuned on half the expert songs, checked on the other half (held out: 70% vs 72% on all).
K, STAY, BASS_W = 3.0, 0.9995, 0.5
LAST_W = 2  # the last chord counts as two part starts


def _templates(bass_w: float = BASS_W):
    labs, T = [], []
    for r in range(12):
        for q, iv in TYPES.items():
            tr = np.zeros(12)
            tr[[(r + i) % 12 for i in iv]] = 1
            tr /= np.linalg.norm(tr)
            b = np.zeros(12)
            b[r] = 1
            labs.append(NAMES[r] + SAY.get(q, q))
            T.append(np.r_[b * bass_w, tr])
    return labs, np.array(T)


def chroma(path, sr: int = 44100):
    """Bass and treble chroma (12 bins from A) every 2048 samples, and the frame times."""
    import essentia.standard as es
    y = es.MonoLoader(filename=str(path), sampleRate=sr)()
    fs, hop = 16384, 2048
    w, sp = es.Windowing(type="hann", normalized=False), es.Spectrum()
    ls = es.LogSpectrum(frameSize=fs // 2 + 1, sampleRate=sr, rollOn=1.0)
    L, lt, mt = [], [], []
    for fr in es.FrameGenerator(y, frameSize=fs, hopSize=hop, startFromZero=True):
        lf, mt, loc = ls(sp(w(fr)))
        L.append(lf)
        lt.append(loc)
    if not L:
        return np.zeros((0, 12)), np.zeros((0, 12)), np.zeros(0)
    # useNNLS=False: the NNLS step gives all zeros in Essentia 2.1-beta6; the plain mapping tested fine
    nn = es.NNLSChroma(frameSize=fs // 2 + 1, sampleRate=sr, useNNLS=False, chromaNormalization="none")
    _, _, bass, treb = nn(np.array(L, dtype=np.float32), np.asarray(mt, dtype=np.float32), np.asarray(lt, dtype=np.float32))
    t = np.arange(len(treb)) * hop / sr + fs / 2 / sr
    return np.asarray(bass, float), np.asarray(treb, float), t


def labels(bass_w: float = BASS_W) -> list:
    """The decoder's chord labels in order (the last one, "N", = nothing playing)."""
    return _templates(bass_w)[0] + ["N"]


def decode(bass, treb, k: float = K, stay: float = STAY, quiet: float = 0.03, bass_w: float = BASS_W,
           bonus=None, force=None) -> list:
    """The most likely chord per frame: template match, then a path that only changes chord when the music does.
    bonus: how much likelier each label is (a vector per label, or a frames x labels matrix), e.g. the chords Andy
    picked elsewhere in the song (Andy 21:38 Dec 16: repeats are heard again favouring his chords). force: {frame:
    label index} frames where he set the chord himself."""
    labs, T = _templates(bass_w)
    if len(treb) == 0:
        return []
    X = np.c_[bass * bass_w, treb]
    nrm = np.linalg.norm(X, axis=1, keepdims=True) + 1e-9
    S = (X / nrm) @ T.T
    E = np.exp(k * (S - S.max(1, keepdims=True)))
    loud = nrm[:, 0] / (np.percentile(nrm, 95) + 1e-9)
    E = np.c_[E, np.where(loud < quiet, 1.0, 1e-3)]
    E /= E.sum(1, keepdims=True)
    if bonus is not None:
        E = E * np.asarray(bonus, float)
        E /= E.sum(1, keepdims=True)
    for i, j in (force or {}).items():
        if 0 <= i < len(E):
            E[i] = 1e-6
            E[i, j] = 1.0
    n = E.shape[1]
    lp = np.log(E + 1e-12)
    l_stay, l_move = np.log(stay), np.log((1 - stay) / (n - 1))
    V = lp[0].copy()
    back = np.zeros((len(E), n), dtype=np.int32)
    for i in range(1, len(E)):
        best = int(V.argmax())
        stay_v, move_v = V + l_stay, V[best] + l_move
        back[i] = np.where(stay_v >= move_v, np.arange(n), best)
        V = np.maximum(stay_v, move_v) + lp[i]
    path = [int(V.argmax())]
    for i in range(len(E) - 1, 0, -1):
        path.append(int(back[i][path[-1]]))
    labs = labs + ["N"]
    return [labs[p] for p in path[::-1]]


def read(path, downs=None) -> tuple[list, np.ndarray]:
    """Chord label per frame (e.g. "Bbm7", "N" for none) and frame times, for one audio file. The listening model
    (lv-chordia) when it is installed, else the Essentia reader below. downs: the song's downbeats, when known."""
    if lv_ready():
        return read_lv(path, downs)
    b, tr, t = chroma(path)
    return decode(b, tr), t


# ---- lv-chordia, the listening model (Andy 07:25 UTC Dec 22, thread "Find a better chord model for Scan") ----------
# A trained chord model (Music X Lab, ISMIR 2019 large-vocabulary chords; pip lv-chordia, MIT). Tested on the Tonal
# stems of the 35 songs music experts wrote chords for: 85% of chords right (major/minor) against 71% for the Essentia
# reader, 74% vs 56% counting 7ths; better on 34 of 35 songs. Tsumugi-Chords scored 84% / 71% and needs a GPU.
HOP_S = 2048 / 44100  # same frame step as chroma(), so cached readings and chord_at() work the same
LV_Q = {"maj": "", "min": "m", "7": "7", "maj7": "maj7", "min7": "m7", "dim": "dim", "aug": "aug", "maj6": "",
        "min6": "m", "9": "7", "11": "7", "13": "7", "maj9": "maj7", "min9": "m7", "min11": "m7", "sus4(b7)": "7",
        "sus4": "", "sus2": "", "hdim7": "dim", "dim7": "dim", "minmaj7": "m", "5": "", "1": ""}


def lv_ready() -> bool:
    try:
        import importlib.util
        return importlib.util.find_spec("lv_chordia") is not None
    except Exception:  # noqa: BLE001
        return False


def lv_label(harte: str) -> str:
    """lv-chordia's Harte label ('A:min7', 'C:maj/3', 'D:sus4(b7)') -> the app's ('Am7', 'C', 'D7'); 'N' for none."""
    if not harte or harte in ("N", "X"):
        return "N"
    root, _, q = str(harte).partition(":")
    if root not in PC:
        return "N"
    q = (q or "maj").split("/")[0]
    q = LV_Q.get(q, "m" if q.startswith("min") else "")
    return NAMES[(PC[root] - 9) % 12] + q


_LV: dict = {}  # the 5 lv-chordia models and its chord decoder, loaded once per process (speed, Andy 09:39 Dec 22)


def _lv_models():
    """lv-chordia's 5 models + decoder, built once. Its checkpoints are pre-2019 pickles that the newer torch.load
    refuses by default, so they are loaded with weights_only off just while building (they ship inside the package)."""
    if _LV:
        return _LV
    import importlib.resources
    import multiprocessing
    import os
    import torch
    if multiprocessing.parent_process() is not None:  # a song worker: 4 run at once, so each takes a share of the cores
        torch.set_num_threads(max(1, (os.cpu_count() or 4) // 4))
    import sys
    import lv_chordia  # noqa: F401  (the package's chord_recognition name is the function; the module is in sys.modules)
    R = sys.modules["lv_chordia.chord_recognition"]
    real = torch.load

    def load(*a, **k):
        k["weights_only"] = False
        return real(*a, **k)
    torch.load = load
    try:
        with importlib.resources.path("lv_chordia.data", "submission_chord_list.txt") as f:
            hmm = R.XHMMDecoder(template_file=str(f))
        nets = [R.NetworkInterface(R.ChordNet(None), n, load_checkpoint=False).net for n in R.MODEL_NAMES]
    finally:
        torch.load = real
    # Andy 09:39 Dec 22 ("do 1 and 2"): on the Mac's GPU (MPS). The package only knows CUDA, so it ran on the CPU;
    # on 3 R&B songs the MPS segments were identical to the stock call's, ~3x faster.
    dev = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"  # cuda: the cloud listener
    for n in nets:
        n.to(dev).eval()
        # its LSTM start state is made on the CPU (or CUDA); make it on the models' device
        n.init_hidden = lambda b, h, d=dev: (torch.zeros(2, b, h // 2, device=d), torch.zeros(2, b, h // 2, device=d))
    _LV.update(R=R, hmm=hmm, nets=nets, dev=dev, torch=torch)
    return _LV


try:  # fn(path) -> the segments lv-chordia heard on a cloud GPU (app/cloud.py), or None; the cloud listener sets None
    from cloud import segs as CLOUD_SEGS
except ImportError:
    CLOUD_SEGS = None


# How the five models' hearing becomes chords (thread "Improve Scan's chord detection", Dec 28). Scored on 41 songs the
# models were never trained on, charted by two music experts (Rock Corpus): 77.5% of the time on the right chord
# (major/minor) with the package's own decoder and tuning, 83.7% with these four; the two experts agree with each other 92%.
LV_TUNED = 1 / 6    # semitones off concert pitch the package's own tuning can put right; further off, ours does
LV_CHANGE = 18.0    # cost of changing chord (the package's: 30)
LV_NONE = 3.0       # how much likelier "no chord" must be than any chord. The models gave up on riffs (My Generation: 60% -> 82%);
#                     never allowing it where the stem plays scored 80.9%, but put chords over most silent stretches
LV_ALIKE = 0.5      # how much a bar listens to the bars most like it
LV_ALIKE_MIN = 0.6  # ... and how alike a bar must be to count (0-1)
LV_ALIKE_N = 4      # ... and how many at most
_BAR = 24           # looks per bar when bars are compared


def lv_path(obs: np.ndarray, change: float) -> np.ndarray:
    """The best chord per frame: obs is (frames, chords) log likelihoods, every change of chord costs `change`."""
    n, m = obs.shape
    best, back, stay = obs[0].copy(), np.zeros((n, m), np.int16), np.arange(m)
    for i in range(1, n):
        j = int(best.argmax())
        move = best[j] - change
        keep = best >= move
        back[i] = np.where(keep, stay, j)
        best = np.where(keep, best, move) + obs[i]
    path = np.empty(n, int)
    path[-1] = int(best.argmax())
    for i in range(n - 1, 0, -1):
        path[i - 1] = back[i][path[i]]
    return path


def lv_alike(obs: np.ndarray, hop: float, downs) -> np.ndarray:
    """Every bar's evidence mixed with the bars most like it (a riff or a chorus that comes back is heard several
    times over, so one unclear pass doesn't name a wrong chord). Bars are the song's downbeats (seconds)."""
    n = len(obs)
    downs = [float(d) for d in (downs if downs is not None else []) if 0 <= float(d) < n * hop]
    if len(downs) < 12:
        return obs
    bars = list(zip(downs[:-1], downs[1:]))
    looks = [np.clip(np.linspace(a / hop, b / hop, _BAR, endpoint=False).astype(int), 0, n - 1) for a, b in bars]
    p = np.exp(obs - obs.max(1, keepdims=True))
    p /= p.sum(1, keepdims=True)
    v = np.sqrt(np.stack([p[f] for f in looks]).astype(np.float32)).reshape(len(bars), -1)
    same = v @ v.T / _BAR
    near = same.copy()  # a bar whose neighbours match too is a likelier repeat
    near[1:, 1:] += 0.5 * same[:-1, :-1]
    near[:-1, :-1] += 0.5 * same[1:, 1:]
    np.fill_diagonal(near, -1)
    out = obs.copy()
    for i, (a, b) in enumerate(bars):
        like = [j for j in np.argsort(-near[i])[:LV_ALIKE_N] if j != i and same[i, j] > LV_ALIKE_MIN]
        f0, f1 = int(a / hop), min(int(b / hop), n)
        if not like or f1 <= f0:
            continue
        mean = np.mean([obs[looks[j]] for j in like], axis=0)
        at = ((np.arange(f0, f1) - f0) * _BAR // (f1 - f0)).astype(int)
        out[f0:f1] = (1 - LV_ALIKE) * obs[f0:f1] + LV_ALIKE * mean[at]
    return out


def lv_tuning(y: np.ndarray, sr: int) -> float:
    """How far the recording sits from concert pitch, in semitones (-0.5 to 0.5): old records and tapes often run a
    quarter tone sharp or flat. The average (round the circle) of its strongest partials, louder ones counting more."""
    import librosa
    f, mag = librosa.piptrack(y=y, sr=sr)
    on = f > 0
    if not on.any():
        return 0.0
    on &= mag >= np.median(mag[on])
    turn = (mag[on] * np.exp(2j * np.pi * 12 * np.log2(f[on] / 440.0))).sum()
    return float(np.angle(turn) / (2 * np.pi))


def lv_cqt(y: np.ndarray, off: float) -> np.ndarray:
    """The package's CQT (its CQTV2) with the recording's real pitch. Its own tuning only reaches a sixth of a
    semitone, so records further off were heard between two notes: Louie Louie 3% -> 70% right, Layla 57% -> 93%."""
    import librosa
    return np.abs(librosa.hybrid_cqt(y, sr=22050, hop_length=512, fmin=librosa.note_to_hz("F#0"), n_bins=288,
                                     bins_per_octave=36, tuning=3 * off).T).astype(np.float32)


def lv_decode(names: list, obs: np.ndarray, hop: float, downs=None) -> list:
    """[(start, end, Harte label)] from the models' chord log likelihoods, frame by frame (hop seconds apart)."""
    obs = np.maximum(np.asarray(obs, np.float32), -60.0)
    if not len(obs):
        return []
    obs[:, names.index("N")] -= LV_NONE
    path = lv_path(lv_alike(obs, hop, downs), LV_CHANGE)
    edges = np.r_[0, np.flatnonzero(np.diff(path)) + 1, len(path)]
    return [(round(float(a * hop), 2), round(float(b * hop), 2), str(names[path[a]])) for a, b in zip(edges[:-1], edges[1:])]


def lv_segments(path, downs=None) -> list:
    """[(start, end, Harte label)] from lv-chordia: its own CQT and 5 models averaged, then our decoder (lv_decode),
    with the models kept loaded between songs. downs: the song's downbeats, to listen to like bars together. A
    reading the cloud listener made from this same file is used instead of running the models here (Andy Dec 23)."""
    got = CLOUD_SEGS(path) if CLOUD_SEGS is not None else None
    if got is not None:
        return got
    L = _lv_models()
    R = L["R"]
    entry = R.DataEntry()
    entry.prop.set("sr", R.DEFAULT_SR)
    entry.prop.set("hop_length", R.DEFAULT_HOP_LENGTH)
    entry.append_file(str(path), R.io.MusicIO, "music")
    entry.append_extractor(R.CQTV2, "cqt")
    torch = L["torch"]
    off = lv_tuning(entry.music, R.DEFAULT_SR)
    x = torch.tensor(entry.cqt if abs(off) <= LV_TUNED else lv_cqt(entry.music, off), dtype=torch.float, device=L["dev"])
    with torch.no_grad():  # the nets themselves: NetworkInterface.inference would move them back to the CPU
        probs = [net.inference(x) for net in L["nets"]]
    probs = [np.mean([p[i] for p in probs], axis=0) for i in range(len(probs[0]))]
    names, obs = L["hmm"].get_chord_tag_obs(probs)
    return lv_decode(list(names), obs, R.DEFAULT_HOP_LENGTH / R.DEFAULT_SR, downs)


SPAN_PAD = 0.3  # seconds heard either side of a highlighted stretch: more lets the chords around it leak in (90 made-up one-beat
#                 chords, root + kind right: 77 with 0.3 s, 68 with 2 s)


def lv_span(path, a: float, b: float, n: int = 4) -> list:
    """The likeliest chords for one stretch of a stem (seconds a to b), best first, as the app names them. He has already
    said where the chord starts and ends, so nothing is decided about changes: the models only say which one chord fits
    the whole stretch best (Andy 04:54 UTC Dec 29). [] where nothing plays."""
    import librosa
    L = _lv_models()
    R, torch = L["R"], L["torch"]
    sr, hop = R.DEFAULT_SR, R.DEFAULT_HOP_LENGTH
    if a >= librosa.get_duration(path=str(path)):
        return []
    t0 = max(0.0, a - SPAN_PAD)
    y, _ = librosa.load(str(path), sr=sr, mono=True, offset=t0, duration=b + SPAN_PAD - t0)
    i0, i1 = int((a - t0) * sr), int((b - t0) * sr)
    if i1 - i0 < hop or len(y) <= i0 or float(np.sqrt(np.mean(y[i0:i1] ** 2))) < 1e-3:
        return []
    x = torch.tensor(lv_cqt(y, lv_tuning(y, sr)), dtype=torch.float, device=L["dev"])
    with torch.no_grad():
        probs = [net.inference(x) for net in L["nets"]]
    probs = [np.mean([p[i] for p in probs], axis=0) for i in range(len(probs[0]))]
    names, obs = L["hmm"].get_chord_tag_obs(probs)
    f0 = min(round(i0 / hop), len(obs) - 1)
    return span_rank(list(names), obs[f0:max(f0 + 1, round(i1 / hop))], n)


def span_rank(names: list, obs: np.ndarray, n: int = 4) -> list:
    """The n app chords that explain these frames best together (obs: frames x Harte labels, log likelihoods)."""
    total = np.maximum(np.asarray(obs, float), -60.0).sum(0)
    out: list = []
    for j in np.argsort(-total):
        c = lv_label(names[j])
        if c != "N" and pretty(c) not in out:
            out.append(pretty(c))
        if len(out) == n:
            break
    return out


def frames_from_segments(segs: list, hop: float = HOP_S) -> tuple[list, np.ndarray]:
    """Segments -> one app label per frame (hop seconds apart), like read()."""
    end = max((b for _, b, _ in segs), default=0.0)
    t = np.arange(0.0, end, hop) + hop / 2
    ch = ["N"] * len(t)
    for a, b, lab in segs:
        name = lv_label(lab)
        for i in range(int(np.searchsorted(t, a)), int(np.searchsorted(t, b))):
            ch[i] = name
    return ch, t


def read_lv(path, downs=None) -> tuple[list, np.ndarray]:
    return frames_from_segments(lv_segments(path, downs))



# ---- Chordonomicon chart as a second opinion (Andy 00:13 UTC Dec 17, thread "Match my songs to Chordonomicon via
# Spotify") ------------------------------------------------------------------------------------------------------
# Chordonomicon is fan-made guitar charts (Ultimate Guitar) with section names and no timings. A song only gets one
# when its Spotify preview lined up with Andy's file (same recording). The chart is a HINT, never an answer: chords on
# the chart are made twice as likely for the reader, after shifting the chart to the key the reader hears (charts
# are often written for a capo). A chart that shares less than half its chords with what the reader hears is ignored.
# Tested on 13 files with expert chords (Billboard, Isophonics, USPop): maj/min right 74.5% -> 79.7%, 9 better,
# 1 worse (Heart Magic Man 90 -> 87), La Grange skipped by the 0.5 rule (its chart would have wrecked it: 61 -> 3).
CHART_W = 1.0
CHART_MIN_OVERLAP = 0.5
_CHART_TOK = re.compile(r"^([A-G])(s|b)?(.*)$")


def chart_triads(chart: str) -> list:
    """Chordonomicon chord text ('<verse_1> C Amin Fs7/E ...') -> [(pc, 'maj'|'min'), ...] (section tags skipped)."""
    out = []
    for tok in str(chart or "").split():
        if tok.startswith("<"):
            continue
        m = _CHART_TOK.match(tok.split("/")[0])
        if not m:
            continue
        q = m.group(3)
        minor = q.startswith("min") or (q.startswith("m") and not q.startswith("maj")) or q.startswith("dim")
        out.append(((PC[m.group(1)] + {"s": 1, "b": -1}.get(m.group(2), 0)) % 12, "min" if minor else "maj"))
    return out


def chart_fit(chart: str, ch: list) -> tuple[int, float]:
    """(shift, overlap): the semitone shift that best lines the chart's chords up with the reader's chords ch, and
    how much they share there (0-1, chord shares compared like two histograms)."""
    cs = Counter(chart_triads(chart))
    heard = Counter(x for x in (triad(c) for c in ch) if x)
    if not cs or not heard:
        return 0, 0.0
    n_c, n_h = sum(cs.values()), sum(heard.values())

    def ov(k):
        return sum(min(v / n_c, heard[((r + k) % 12, m)] / n_h) for (r, m), v in cs.items())
    k = max(range(12), key=lambda k: (ov(k), k == 0))
    return k, round(ov(k), 3)


def chart_bonus(chart: str, ch: list, bass_w: float = BASS_W):
    """(bonus vector for decode(), info) or (None, info) when the chart doesn't fit what's heard."""
    k, o = chart_fit(chart, ch)
    info = {"shift": k, "overlap": o, "used": o >= CHART_MIN_OVERLAP}
    if not info["used"]:
        return None, info
    keep = {((r + k) % 12, m) for r, m in chart_triads(chart)}
    labs = _templates(bass_w)[0]
    return np.array([1.0 + CHART_W if triad(l) in keep else 1.0 for l in labs] + [1.0]), info


def chart_key(chart: str, shift: int = 0) -> str | None:
    """The chart's home key, voted like vote(): the first chord of every section, plus the last chord (LAST_W)."""
    votes: Counter = Counter()
    first, last = True, None
    for tok in str(chart or "").split():
        if tok.startswith("<"):
            first = True
            continue
        t = chart_triads(tok)
        if not t:
            continue
        c = ((t[0][0] + shift) % 12, t[0][1])
        if first:
            votes[c] += 1
            first = False
        last = c
    if last:
        votes[last] += LAST_W
    return key_name(*votes.most_common(1)[0][0]) if votes else None


def read_with_chart(path, chart: str, downs=None) -> tuple[list, np.ndarray, dict]:
    """read(), then read again favouring the chart's chords when the chart fits. Returns (ch, t, info)."""
    if lv_ready():  # the listening model beats the chart hint (85% alone vs 80% for Essentia + chart); the chart
        ch, t = read_lv(path, downs)  # still gives its fit and key for the key check
        k, o = chart_fit(chart, ch)
        return ch, t, {"shift": k, "overlap": o, "used": o >= CHART_MIN_OVERLAP, "key": chart_key(chart, k)}
    b, tr, t = chroma(path)
    ch = decode(b, tr)
    bonus, info = chart_bonus(chart, ch)
    if bonus is not None:
        ch = decode(b, tr, bonus=bonus)
    info["key"] = chart_key(chart, info["shift"])
    return ch, t, info

def parse(label: str):
    """'Bbm7' -> (10, 'm7'); 'C' -> (0, ''); 'N' or junk -> None. Takes old Essentia labels too ('A#m')."""
    if not label or label == "N":
        return None
    m = re.match(r"^([A-G][#b]?)(.*)$", str(label))
    if not m or m.group(1) not in PC:
        return None
    q = m.group(2).split("/")[0]
    return PC[m.group(1)], (q if q in TYPES else ("m" if q.startswith("m") and not q.startswith("maj") else ""))


def triad(label: str):
    """(root pitch class, 'maj'|'min') of a chord, or None."""
    p = parse(label)
    if not p:
        return None
    return p[0], "min" if p[1] in MINORISH else "maj"


def key_name(pc: int, mode: str) -> str:
    """(9, 'min') -> 'Am', in the app's sharp spelling."""
    root = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"][pc % 12]
    return root + ("m" if mode == "min" else "")


def pretty(label: str) -> str:
    """A label for the app: sharps like the file names (A#m7), 'N' stays 'N'."""
    p = parse(label)
    if not p:
        return "N"
    return key_name(p[0], "maj") + p[1]


def chord_at(ch: list, t, a: float, b: float):
    """The chord heard most between a and b seconds (ignoring 'N'), or None."""
    t = np.asarray(t, float)
    sel = [c for c, x in zip(ch, t) if a <= x < b and c != "N"]
    return Counter(sel).most_common(1)[0][0] if sel else None


def last_chord(ch: list, t, hold: float = 1.0):
    """The song's last chord held at least `hold` seconds (the ending), or None."""
    t = np.asarray(t, float)
    if not len(t):
        return None
    step = float(np.median(np.diff(t))) if len(t) > 1 else 0.05
    run, cur = 0, None
    for c in reversed(ch):
        if c == "N":
            if cur and run * step >= hold:
                return cur
            run, cur = 0, None
            continue
        if c == cur:
            run += 1
        else:
            if cur and run * step >= hold:
                return cur
            cur, run = c, 1
    return cur if cur and run * step >= hold else None


def vote(ch: list, t, part_starts: list, bar_s: float) -> dict:
    """Andy's key vote (19:14-19:27 UTC Dec 16): the first-1 chord of every part votes (parts that come back more
    vote more, because each time it comes back is a vote), plus the last chord (LAST_W votes).
    Returns {"home": (pc, mode) or None, "votes": {"Am": 4, ...}, "share", "margin", "n"}."""
    votes: Counter = Counter()
    for s in part_starts or []:
        c = triad(chord_at(ch, t, float(s), float(s) + max(0.5, float(bar_s))))
        if c:
            votes[c] += 1
    lc = triad(last_chord(ch, t))
    if lc:
        votes[lc] += LAST_W
    n = sum(votes.values())
    if not n:
        return {"home": None, "votes": {}, "share": 0.0, "margin": 0, "n": 0}
    (home, top), *rest = votes.most_common()
    second = rest[0][1] if rest else 0
    return {"home": home, "votes": {key_name(*k): v for k, v in votes.most_common()}, "share": round(top / n, 2),
            "margin": top - second, "n": n, "last": key_name(*lc) if lc else None}


# ---- progressions ---------------------------------------------------------------------------------------------
DEGREE = {0: "1", 1: "b2", 2: "2", 3: "b3", 4: "3", 5: "4", 6: "b5", 7: "5", 8: "b6", 9: "6", 10: "b7", 11: "7"}
FAMILIES = [  # (name, number shape in a major key, or in a minor key) checked as a loop, any rotation
    ("1-4-5", ["1", "4", "5"]),
    ("Pop four (1-5-6-4)", ["1", "5", "6", "4"]),
    ("Doo-wop (1-6-4-5)", ["1", "6", "4", "5"]),
    ("2-5 vamp", ["2", "5"]),
    ("2-5-1", ["2", "5", "1"]),
    ("1-4 vamp", ["1", "4"]),
    ("Andalusian (1-b7-b6-5)", ["1", "b7", "b6", "5"]),
    ("Minor 1-b7-b6", ["1", "b7", "b6"]),
    ("Mixolydian 1-b7-4", ["1", "b7", "4"]),
]


def numbers(chords: list, key: str) -> list:
    """Chord letters -> numbers from the key's home note ('Am F C G' in C -> 6-4-1-5; in Am -> 1-b6-b3-b7)."""
    k = parse(key.rstrip("m")) if key else None
    if not k:
        return []
    out = []
    for c in chords:
        p = parse(c)
        if p:
            out.append(DEGREE[(p[0] - k[0]) % 12])
    return out


def _loop(seq: list) -> list:
    """The shortest repeating loop of a chord sequence (consecutive repeats merged)."""
    s = [c for i, c in enumerate(seq) if i == 0 or c != seq[i - 1]]
    for n in range(1, len(s) // 2 + 1):
        if all(s[i] == s[i % n] for i in range(len(s))):
            return s[:n]
    return s


def family(nums: list) -> str | None:
    """A family name for a number loop (any starting point), or None."""
    lp = _loop(nums)
    if len(lp) < 2:
        return "One-chord vamp" if lp else None
    rots = [lp[i:] + lp[:i] for i in range(len(lp))]
    for name, shape in FAMILIES:
        if shape in rots:
            return name
    return None


def bar_chords(ch: list, t, bar_t: list) -> list:
    """The chord of each bar (most heard), pretty labels, 'N' where nothing plays."""
    out = []
    for a, b in zip(bar_t[:-1], bar_t[1:]):
        c = chord_at(ch, t, float(a), float(b))
        out.append(pretty(c) if c else "N")
    return out


def part_progression(bars: list, key: str) -> dict:
    """One part's chords: letters (as heard, repeats merged), its number loop and family name."""
    seq = [c for c in bars if c != "N"]
    letters = [c for i, c in enumerate(seq) if i == 0 or c != seq[i - 1]]
    nums = numbers(_loop(letters), key)
    fam = family(nums)
    if fam == "1-4 vamp" and key and key.endswith("m"):
        fam = "Minor 1-4 vamp"
    return {"letters": letters, "loop": _loop(letters), "numbers": "-".join(nums), "family": fam}


# ---- keys of parts (Andy 19:36 UTC Dec 16: a part in another key shows its key; tags list every key) ----------
# the chords that belong to a key, as (steps above home, major/minor); minor keys count both v and V, and IV
MAJOR_CH = {(0, "maj"), (2, "min"), (4, "min"), (5, "maj"), (7, "maj"), (9, "min"), (10, "maj")}
MINOR_CH = {(0, "min"), (3, "maj"), (5, "min"), (5, "maj"), (7, "min"), (7, "maj"), (8, "maj"), (10, "maj")}


def fit(chords: list, key: str) -> float:
    """Share of the chords (one per bar) whose root sits in the key's scale, with a bonus for its home chord."""
    k = parse(key.rstrip("m")) if key else None
    cs = [triad(c) for c in chords if c and c != "N"]
    cs = [c for c in cs if c]
    if not k or not cs:
        return 0.0
    minor = key.endswith("m")
    belong = MINOR_CH if minor else MAJOR_CH
    inn = sum((((c[0] - k[0]) % 12), c[1]) in belong for c in cs) / len(cs)
    homes = sum(c == (k[0], "min" if minor else "maj") for c in cs) / len(cs)
    return round(0.8 * inn + 0.2 * min(1.0, homes * 3), 3)


def part_key(bars: list, main: str) -> str | None:
    """Another key for a part, only when its chords clearly leave the song's key (at least 4 bars of chords)."""
    seq = [c for c in bars if c and c != "N"]
    if len(seq) < 4 or not main:
        return None
    here = fit(seq, main)
    best = max((key_name(pc, md) for pc in range(12) for md in ("maj", "min")), key=lambda k: fit(seq, k))
    if here < 0.7 and fit(seq, best) >= 0.9 and fit(seq, best) - here >= 0.25:
        return best
    return None
