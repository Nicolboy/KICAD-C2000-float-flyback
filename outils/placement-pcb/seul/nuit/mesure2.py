import json,math,heapq,sys
def aire(P): return abs(sum(a[0]*c[1]-c[0]*a[1] for a,c in zip(P,P[1:]+P[:1])))/2
for nom in ("base","A6","B7"):
    d=json.load(open(nom+".json")); P={}
    for p in d["pads"]: P.setdefault(p["r"]+"."+p["n"],[]).append(p)
    c=lambda k:(P[k][0]["x"],P[k][0]["y"]); D=lambda a,e:math.dist(c(a),c(e))
    e=d["edge"][0]; W,H=abs(e[2]-e[0]),abs(e[3]-e[1]); L={}
    for t in d["trk"]: L[t["L"]]=L.get(t["L"],0)+math.dist(t["a"],t["b"])
    dos=sum(1 for f in d["fp"] if f["b"]); print("==",nom,"%.0f x %.0f mm"%(W,H),"| dessous",dos,"composants | pistes mm F/In2/B",[round(L.get(k,0)) for k in(0,2,3)],"| vias",len(d["via"]))
    bp=["C1.1","T1.1","T1.3","Q1.2","Q1.3","R19.2","R19.4","C1.2"]; bs=["C3.1","T1.4","T1.2","Q2.2","Q2.3","C3.2"]
    for n,B in (("primaire",bp),("secondaire",bs)): print("  boucle",n,"tour %.0f mm, aire %.0f mm2"%(sum(D(a,k) for a,k in zip(B,B[1:]+B[:1])),aire([c(k) for k in B])))
    dec=[("U%s.%s"%u,"C%s.1"%k) for u,k in ((("1","1"),"19"),(("2","5"),"2"),(("16","5"),"54"),(("14","5"),"48"),(("17","5"),"51"),(("18","8"),"53"),(("6","5"),"12"),(("21","8"),"25"),(("23","8"),"26"),(("24","8"),"27"),(("9","1"),"31"),(("9","8"),"32"),(("7","8"),"28"),(("22","8"),"49"),(("11","8"),"39"))]
    q=[D(a,k) for a,k in dec]; print("  decouplage : moyenne %.1f mm, pire %.1f mm (%s)"%(sum(q)/len(q),max(q),dec[q.index(max(q))][0]))
    for n in ("GATE_Q1","GATE_Q2","ISNS_KP","ISNS_KN","ISNS_AMP","COMP","Q_TRIP","PWM_PRI_OUT","VOUT_SENSE","HV_BIAS_OUT","PWM_LEB"):
        l=sum(math.dist(t["a"],t["b"]) for t in d["trk"] if t["net"].split("/")[-1]==n); v=sum(1 for v in d["via"] if v["net"].split("/")[-1]==n); print("   %s %.0f mm/%d v"%(n,l,v),end=";")
    print()
