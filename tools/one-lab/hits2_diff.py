exec(open("/private/tmp/claude-501/s/245347214560/scratchpad/hits2_cmp.py").read().split("print(\"One with LarsNet")[0].replace("bp=max(grid,key=lambda p:np.mean(list(agree(p).values()))); A=agree(bp)","bp=grid[0]; A=agree(bp)").replace("for s0 in(0.5,0.75,1.0,1.25,1.5,2.0):","for s0 in():"))
P2=dict(a=0.2,r=1.0,step=1,span=16)
f=lambda c,p:score(rule3(c,p) if cheap(c,1.2) else c["riff"],c)
nm=lambda c:c["rel"].split("/")[-1][:40]
for s0 in(0.75,-9):
    cs=mix(s0); r=[f(c,P2) for c in cs]; print(s0, "One", sum(x for x,_ in r), sum(y for _,y in r))
    print(" better",[nm(C[i]) for i in range(len(C)) if f(cs[i],P2)[0]>f(C[i],LP)[0]])
    print(" worse",[nm(C[i]) for i in range(len(C)) if f(cs[i],P2)[0]<f(C[i],LP)[0]])
