import sys, os, json, time, pickle, numpy as np
sys.path.insert(0,"/private/tmp/claude-501/s/245347214560/scratchpad"); import hits3 as H3
C=pickle.load(open(sys.argv[1],"rb")); songs={s["rel"]:s["drm"] for s in json.load(open(os.path.expanduser("~/Documents/Stem Extractor/scoreboard-test/larsnet/songs.json")))}
out={}
for c in C:
    t0=time.time(); h=H3.analyse(songs[c["rel"]]); d0=float(c["d"][0]) if len(c["d"]) else float(c["b"][0])
    out[c["rel"]]=dict(hits=h,beat=H3.per_beat(h,c["b"],c["n"],d0),secs=time.time()-t0)
    print(round(time.time()-t0,2),{k:len(v[0]) for k,v in h.items()},c["rel"][-35:],flush=True)
pickle.dump(out,open(sys.argv[2],"wb"))
