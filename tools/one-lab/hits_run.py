import sys, os, json, time, pickle, numpy as np
sys.path.insert(0,"/private/tmp/claude-501/s/245347214560/scratchpad"); import hits as HT
C=pickle.load(open(sys.argv[1],"rb")); songs={s["rel"]:s["drm"] for s in json.load(open(os.path.expanduser("~/Documents/Stem Extractor/scoreboard-test/larsnet/songs.json")))}
out={}
for c in C:
    t0=time.time(); h=HT.hits(songs[c["rel"]])
    out[c["rel"]]=None if h is None else dict(clear=bool(h["clear"]),beat=HT.per_beat(h,c["b"]),n=int(len(h["t"])),secs=time.time()-t0)
    print(round(time.time()-t0,2), None if h is None else (h["kick"].sum(),h["snare"].sum(),h["hat"].sum(),h["clear"]), c["rel"][-40:], flush=True)
pickle.dump(out,open(sys.argv[2],"wb"))
