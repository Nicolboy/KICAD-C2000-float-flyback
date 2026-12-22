"""lit.py carte bloc.txt : géométrie du bloc, plus la description électrique du circuit (écrite d'après le schéma)."""
import sys,pcbnew
b=pcbnew.LoadBoard(sys.argv[1]);mm=pcbnew.ToMM
g=[g for g in b.Groups() if "comparateur" in g.GetName()][0]
FP={i.Cast().GetReference():i.Cast() for i in g.GetItems() if i.Type()==pcbnew.PCB_FOOTPRINT_T}; L=[]
for r,f in sorted(FP.items()):
    a,p0=f.GetOrientationDegrees(),f.GetPosition(); f.SetOrientationDegrees(0)
    c=f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd).BBox()
    L.append("part %s %.5f %.5f %d %.4f %.4f %.4f %.4f"%(r,mm(p0.x),mm(p0.y),round(a/90)%4,*(mm(v) for v in (c.GetLeft()-p0.x,c.GetTop()-p0.y,c.GetRight()-p0.x,c.GetBottom()-p0.y))))
    for p in f.Pads():
        n=p.GetNetname().split("/")[-1]; n="NC_"+r if n.startswith("unconnected") else n; q,t=p.GetPosition(),p.GetBoundingBox()
        L.append("pad %s %s %.5f %.5f %.4f %.4f"%(p.GetNumber(),n,mm(q.x-p0.x),mm(q.y-p0.y),mm(t.GetWidth())/2,mm(t.GetHeight())/2))
        if n=="GND": L.append("via %s.%s"%(r,p.GetNumber()))
L+=["via "+c for c in ("C2.1","C12.1","C20.1","C22.1")]
L+=open(sys.argv[3],encoding="utf-8").read().split("\n")
L.sort(key=lambda l:{"part":0,"pad":0}.get(l.split(" ")[0],1))
open(sys.argv[2],"w",encoding="utf-8").write("\n".join(l for l in L if l and l[0]!="#")+"\n")
