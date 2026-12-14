import sys, os, json, pickle, numpy as np
from scipy.signal import find_peaks
sys.path.insert(0,"/private/tmp/claude-501/s/245347214560/scratchpad"); import hits3 as H3
C=pickle.load(open(sys.argv[1],"rb")); songs={s["rel"]:s["drm"] for s in json.load(open(os.path.expanduser("~/Documents/Stem Extractor/scoreboard-test/larsnet/songs.json")))}
LD=os.path.expanduser("~/Documents/Stem Extractor/scoreboard-test/larsnet")
sub=C[::3]  # 27 songs for quick tuning
def lars_hits(env):
    on=np.r_[0,np.maximum(np.diff(env),0)]; pk,_=find_peaks(on,height=np.percentile(on,90)*.5,distance=5)
    lv=np.array([env[q:q+4].max() for q in pk]); ref=np.percentile(lv,95) if len(lv) else 1; k=lv>=.15*ref
    return pk[k]/100.0
def f1(a,b,tol=.04):
    if len(a)==0 or len(b)==0: return 0.0
    m=sum(1 for x in a if np.min(abs(b-x))<=tol); p=m/len(a); r=sum(1 for x in b if np.min(abs(a-x))<=tol)/len(b); return 2*p*r/(p+r+1e-9)
LH={c["rel"]:{p:lars_hits(np.load(os.path.join(LD,os.path.splitext(os.path.basename(c["rel"]))[0]+".npz"))[q]) for p,q in (("kick","kick"),("snare","snare"),("hat","hihat"))} for c in sub}
base=dict(H3.CFG)
V=[{},dict(th=.3),dict(th=.3,share=.3),dict(sn_crack=2500,sn_crack_oct=.8),dict(sn_crack=2500,sn_crack_oct=.8,th=.3,share=.3),dict(sn_crack=2500,sn_crack_oct=.8,th=.3,share=.3,keep=.6),dict(sn_crack=2500,sn_crack_oct=.8,sn_crack_w=.4,th=.25,share=.4,keep=.6)]
for v in V:
    c=dict(base,**v); r={p:[] for p in("kick","snare","hat")}; nh={p:0 for p in r}
    for s in sub:
        h=H3.analyse(songs[s["rel"]],c)
        for p in r: r[p].append(f1(h[p][0],LH[s["rel"]][p])); nh[p]+=len(h[p][0])
    nl={p:sum(len(LH[s["rel"]][p]) for s in sub) for p in r}
    print(v, " ".join(f"{p} F1 {100*np.mean(r[p]):.0f}% ({nh[p]}/{nl[p]} hits)" for p in r), flush=True)
