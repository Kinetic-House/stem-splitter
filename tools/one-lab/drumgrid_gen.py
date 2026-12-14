import json, pickle, sys, random, numpy as np, soundfile as sf
S="/private/tmp/claude-501/s/245347214560/scratchpad"; sys.path.insert(0,S); import hits as HT, hits2 as H2
L=json.load(open(S+"/loopcheck.json")); CC=pickle.load(open(S+"/c14.pkl","rb")); C={c["rel"].split("/")[-1].rsplit(".",1)[0]:c for c in CC}
songs={s["rel"]:s["drm"] for s in json.load(open("/Users/andyricardo/Documents/Stem Extractor/scoreboard-test/larsnet/songs.json"))}
hard=[s["song"] for s in L]; byname={s["song"]:s for s in L}
pool=[c for c in CC if c["rel"].split("/")[-1].rsplit(".",1)[0] not in hard and c["n"]==4 and len(c["b"])>80]
rnd=random.Random(1214).sample(pool,4)
out=[]
for name in hard+[c["rel"].split("/")[-1].rsplit(".",1)[0] for c in rnd]:
    c=C[name]; b=np.asarray(c["b"],float); drm=songs[c["rel"]]
    if name in byname: s=dict(byname[name]); q0=s["qs"][0]
    else:
        x,sr=sf.read(drm,dtype="float32",always_2d=True); x=x.mean(1); R=100; hop=sr//R; n=len(x)//hop
        blk=x[:n*hop].reshape(n,hop); mx=blk.max(1); mn=blk.min(1); pk=max(np.abs(np.r_[mx,mn]).max(),1e-6)
        q8=lambda v:[int(round(127*float(z)/pk)) for z in v]
        s=dict(song=name,drm=drm,mix="/Volumes/Andy 4TB/Music Stems/"+c["rel"],beats=[round(float(z),3) for z in b],rate=R,mx=q8(mx),mn=q8(mn),dur=round(len(x)/sr,2))
        q0=int(np.argmin(abs(b-c["truth"])))+16   # 4 bars after Andy's One: inside the groove
    s["q0"]=int(min(q0,len(b)-33)); s.pop("qs",None); s.pop("old",None)
    h=HT.hits(drm)   # kick and hat guesses from the v1 sorter
    s["g_kick"]=[round(float(t),3) for t in h["t"][h["kick"]]] if h else []
    s["g_hat"]=[round(float(t),3) for t in h["t"][h["hat"]]] if h else []
    if "v2" not in s:  # snare guess from v2's per-song snare direction
        t,V,E=H2.hit_shapes(drm); d0=float(c["d"][0]) if len(c["d"]) else float(b[0]); k0=int(np.argmin(abs(b-d0))); pos=(np.arange(len(b))-k0)%4
        near=[np.where((t>=x-.04)&(t<=x+.06))[0] for x in b]; loud=np.array([i[np.argmax(E[i])] if len(i) else -1 for i in near])
        on=lambda ps:np.array([loud[j] for j in range(len(b)) if pos[j] in ps and loud[j]>=0])
        A,Bq=on((1,3)),on((0,2)); u=V[A].mean(0)-V[Bq].mean(0); u/=np.linalg.norm(u)+1e-9
        sa,sb=np.median(V[A]@u),np.median(V[Bq]@u); sc=(V@u-sb)/(sa-sb+1e-9); s["v2"]=[round(float(z),3) for z in t[(sc>=.5)&(E>=np.percentile(E[A],20))]]
    s["g_snare"]=s.pop("v2")
    out.append(s); print(name[-40:], s["q0"], len(s["g_kick"]), len(s["g_snare"]), len(s["g_hat"]))
json.dump(out,open(S+"/drumgrid.json","w"),separators=(",",":"))
