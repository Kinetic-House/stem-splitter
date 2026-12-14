import sys, os, json, time, pickle, numpy as np
sys.path.insert(0,"/private/tmp/claude-501/s/245347214560/scratchpad"); import hits2 as H2
C=pickle.load(open(sys.argv[1],"rb")); songs={s["rel"]:s["drm"] for s in json.load(open(os.path.expanduser("~/Documents/Stem Extractor/scoreboard-test/larsnet/songs.json")))}
out={}
for c in C:
    t0=time.time(); t,V,E=H2.hit_shapes(songs[c["rel"]])
    d0=float(c["d"][0]) if len(c["d"]) else float(c["b"][0])
    sn,sep=H2.per_beat(t,V,E,c["b"],c["n"],d0)
    out[c["rel"]]=dict(snare=sn,sep=sep,secs=time.time()-t0)
    print(round(time.time()-t0,2), round(sep,2), c["rel"][-40:], flush=True)
pickle.dump(out,open(sys.argv[2],"wb"))
