"""lit2.py carte bloc sortie.txt : geometrie (vue de dessus) + circuit du bloc"""
import sys,pcbnew
from blocs import B,PLANS
b=pcbnew.LoadBoard(sys.argv[1]);mm=pcbnew.ToMM; D=B[sys.argv[2]]; R=D["parts"].split(); L=[]; nets={}; plans=set(PLANS)|set(D.get("plans","").split()); plans-=set(D.get("pasplan","").split())
decl={l.split()[0] for l in D["nets"].strip().split("\n")}
sup={x for l in D["reste"].split("\n") if l.startswith("supply") for x in l.split()[3:5]}|{l.split()[2] for l in D["reste"].split("\n") if l.startswith("supply")}|{l.split()[1] for l in D["reste"].split("\n") if l.startswith("supply")}
for r in sorted(R):
    f=b.FindFootprintByReference(r)
    if f.IsFlipped(): f.Flip(f.GetPosition(),pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    if D.get("oriente") and r==D["fixe"]:
        CT={"GND_CTRL","3V3_ISO","Q5_LED_K","Net-(U20-A)"}; x0=f.GetPosition().x
        for a_ in (0,90,180,270):
            f.SetOrientationDegrees(a_); g=[p.GetPosition().x<x0-1e6 for p in f.Pads() if p.GetNetname() in CT]
            if all(g) and all(abs(p.GetPosition().x-x0)>1e6 for p in f.Pads()): break
    a,p0=f.GetOrientationDegrees(),f.GetPosition(); f.SetOrientationDegrees(0); c=f.GetCourtyard(pcbnew.F_CrtYd); c=c.BBox() if c.OutlineCount() else f.GetBoundingBox(False)
    L.append("part %s %.5f %.5f %d %.4f %.4f %.4f %.4f"%(r,mm(p0.x),mm(p0.y),round(a/90)%4,*(mm(v) for v in (c.GetLeft()-p0.x,c.GetTop()-p0.y,c.GetRight()-p0.x,c.GetBottom()-p0.y))))
    k=0
    for p in f.Pads():
        n=p.GetNetname().split("/")[-1]; k+=1; n="NC_%s_%d"%(r,k) if n.startswith("unconnected") or not n else n; q,t=p.GetPosition(),p.GetBoundingBox(); num=p.GetNumber() or "x%d"%k
        L.append("pad %s %s %.5f %.5f %.4f %.4f"%(num,n,mm(q.x-p0.x),mm(q.y-p0.y),mm(t.GetWidth())/2,mm(t.GetHeight())/2)); nets.setdefault(n,[]).append(r+"."+num)
        if n in plans and r+"."+num not in sup: L.append("via %s.%s"%(r,num))
        elif n in plans and [l for l in D["reste"].split("\n") if l.startswith("supply") and l.split()[2]==r+"."+num]: L.append("via %s.%s"%(r,num))
for n in nets:
    if n in plans: L.append("net %s 1 .4 P %s"%(n,"ctl" if n in("GND_CTRL","3V3_ISO") else ""))
    elif not n.startswith("NC_") and n not in decl: print("ATTENTION net non décrit",n,nets[n])
L+=["net "+l for l in D["nets"].strip().split("\n")]+[l for l in D["reste"].strip().split("\n") if l]
if D.get("fixe"):
    L+=["fixe "+x for x in D["fixe"].split()]; x=mm(b.FindFootprintByReference(D["fixe"].split()[0]).GetPosition().x); L.append("barriere %.4f %.4f"%(x-2.2,x+2.2))
    for i,l in enumerate(L):
        if l.startswith("net NC_"): pass
L.sort(key=lambda l:{"part":0,"pad":0,"net":1}.get(l.split(" ")[0],2)); open(sys.argv[3],"w",encoding="utf-8").write("\n".join(L)+"\n")
