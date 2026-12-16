"""Cheap per-song drum-hit sorter: onsets in the drum stem, each described by low / mid-body / high share and
how long its highs ring; groups learned per song. Output: per-beat kick, snare, hat strength (0..~1)."""
import numpy as np, soundfile as sf
from scipy.signal import stft, find_peaks
SR=22050; HOP=256
def load(path):
    x,sr=sf.read(path,dtype="float32",always_2d=True); x=x.mean(1)
    if sr!=SR:
        from scipy.signal import resample_poly; from math import gcd; g=gcd(SR,sr); x=resample_poly(x,SR//g,sr//g)
    return x
def hits(path):
    x=load(path); f,_,Z=stft(x,SR,nperseg=1024,noverlap=1024-HOP,boundary=None); M=np.abs(Z)**2
    band=lambda lo,hi:M[(f>=lo)&(f<hi)].sum(0)
    lo,mid,hi=band(30,150),band(150,1000),band(3000,11000)
    L=np.log1p(np.abs(Z)); flux=np.maximum(L[:,1:]-L[:,:-1],0).sum(0); flux=np.r_[0,flux]
    pk,_=find_peaks(flux,height=np.percentile(flux,75),distance=int(0.04*SR/HOP))
    fps=SR/HOP; w=int(0.03*fps); late=slice(int(0.07*fps),int(0.14*fps))
    H=[]
    for p in pk:
        if p+late.stop>=M.shape[1]: break
        el,em,eh=lo[p:p+w].sum(),mid[p:p+w].sum(),hi[p:p+w].sum(); tot=el+em+eh+1e-12
        ring=hi[p+late.start:p+late.stop].mean()/(hi[p:p+w].mean()+1e-12)
        H.append((p/fps,el/tot,em/tot,eh/tot,ring,tot))
    H=np.array(H)
    if len(H)<40: return None
    t,ls,ms,hs,ring,e=H.T; le=np.log10(e); loud=le>=np.percentile(le,30)
    # per-song groups: thresholds from what most of the song does (2-cluster split on each clue)
    def split(v):
        v=np.sort(v); best=(None,-1)
        for q in np.linspace(0.15,0.85,29):
            c=np.quantile(v,q); a,b=v[v<c],v[v>=c]
            if len(a)<5 or len(b)<5: continue
            s=(a.mean()-b.mean())**2*len(a)*len(b)/len(v)**2
            if s>best[1]: best=(c,s)
        return best[0]
    k_th=split(ls[loud]); body=ms/(ls+ms+1e-9); b_th=split(body[loud]); h_th=split(hs[loud])
    if k_th is None or b_th is None or h_th is None: return None
    kick=loud&(ls>=k_th)&(ls>ms)
    snare=loud&~kick&(body>=b_th)&(hs>=np.quantile(hs[loud],0.25))   # mid body AND a crack
    hat=(hs>=h_th)&((body<b_th)|(ring<0.5))&~kick                    # bright, little body or short; may overlap snare
    clear=snare.sum()>=8 and kick.sum()>=8
    return dict(t=t,e=e,kick=kick,snare=snare,hat=hat,clear=clear)
def per_beat(h,b):
    out={}
    for k in("kick","snare","hat"):
        tk,ek=h["t"][h[k]],h["e"][h[k]]; ref=np.percentile(ek,95) if len(ek) else 1
        v=np.zeros(len(b))
        for i,x in enumerate(b):
            m=(tk>=x-0.04)&(tk<=x+0.06)
            if m.any(): v[i]=min(ek[m].max()/ref,1.5)
        out[k]=np.sqrt(v)  # amplitude-like, comparable to LarsNet envelope peaks
    return out
