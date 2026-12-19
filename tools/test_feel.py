import sys, numpy as np, soundfile as sf
sys.path[:0] = [str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app'), str(__import__('pathlib').Path(__file__).resolve().parent)]
import feel
sr = 44100
def drums(bpm, pat, dur=60, swing=0):
    y = np.zeros(int(dur*sr)); spb = 60/bpm; rng = np.random.default_rng(0)
    for k in range(int(dur/spb)):
        what = pat[k % len(pat)]; t = k*spb
        i = int(t*sr); n = int(0.1*sr); e = np.exp(-np.arange(n)/800)
        if 'k' in what: y[i:i+n] += e*np.sin(2*np.pi*55*np.arange(n)/sr)
        if 's' in what: y[i:i+n] += 0.6*e*rng.standard_normal(n)
        # hats on 8ths
        j = int((t + spb/2 + swing*spb/6)*sr); m=int(0.02*sr)
        if j+m < len(y): y[j:j+m] += 0.1*rng.standard_normal(m)
    return np.c_[y, y]
def run(name, y, beats, bpm):
    sf.write('' + __import__('tempfile').gettempdir() + '/ft.wav', y, sr); b, d, note = feel.decide('' + __import__('tempfile').gettempdir() + '/ft.wav', beats, beats[::4], bpm)
    import format_proof as fp
    print(name, '->', round(fp.fit_tempo(b),1), '|', note)
# 140 backbeat, Beat This at 70
y = drums(140, ['k','s','k','s'])
run('140 backbeat, BT 70', y, np.arange(0, 60, 60/70), 70)
run('140 backbeat, BT 140', y, np.arange(0, 60, 60/140), 70)
# half time feel at 140 grid: snare on 3 only -> felt 70
y = drums(140, ['k','','s',''])
run('halftime, BT 140', y, np.arange(0, 60, 60/140), 140)
# 3:2: true 96 backbeat, Beat This at 64
y = drums(96, ['k','s','k','s'], swing=1)
run('96 swing, BT 64, name 96', y, np.arange(0, 60, 60/64), 96)
run('96, BT 96, name 64', y, np.arange(0, 60, 60/96), 64)
