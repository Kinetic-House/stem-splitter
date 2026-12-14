exec(open("/private/tmp/claude-501/s/245347214560/scratchpad/hits2_cmp.py").read().split("for s0 in(0.5")[0].replace("bp=max(grid,key=lambda p:np.mean(list(agree(p).values()))); A=agree(bp)","bp=dict(a=0.2,r=1.0,step=1,span=16); A=agree(bp)"))
import json, random, os
songs={s["rel"]:s["drm"] for s in json.load(open(os.path.expanduser("~/Documents/Stem Extractor/scoreboard-test/larsnet/songs.json")))}
root="/Volumes/Andy 4TB/Music Stems/"
worst=sorted(A,key=lambda r:A[r])[:8]; rnd=random.Random(7); items=[]
for r in worst:
    c=next(x for x in C if x["rel"]==r); t=c["P"]["t"]; b=c["b"]
    L=bars_of(c,c["lars"]["snare"],LP); V=bars_of(c,H[r]["snare"],bp)
    ly=[j for j in range(len(t)-1) if L[j] and not V[j]]; vy=[j for j in range(len(t)-1) if V[j] and not L[j]]; ag=[j for j in range(len(t)-1) if L[j]==V[j]]
    pick=rnd.sample(ly,min(3,len(ly)))+rnd.sample(vy,min(3,len(vy)))+rnd.sample(ag,min(1,len(ag)))
    for j in sorted(pick):
        i=int(np.argmin(abs(b-t[j]))); end=float(b[i+c["n"]]) if i+c["n"]<len(b) else float(t[j+1])
        items.append(dict(song=os.path.splitext(os.path.basename(r))[0],bar=j+1,start=round(float(t[j]),3),end=round(end,3),
            beats=[round(float(x),3) for x in b[i:i+c["n"]]],drm=songs[r],mix=root+r,lars=bool(L[j]),v2=bool(V[j])))
print(len(items),"bars from",len(worst),"songs"); json.dump(items,open("/private/tmp/claude-501/s/245347214560/scratchpad/snarecheck.json","w"))
for r in worst: print(" %.0f%% %s"%(100*A[r],r.split("/")[-1]))
