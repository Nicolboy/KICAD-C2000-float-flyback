# r71.py entrée sortie : noms cachés sous un boîtier (contour F.Fab) ; replace R71 au plus près, hors boîtiers
import pcbnew,sys
b=pcbnew.LoadBoard(sys.argv[1]); mm=pcbnew.ToMM; F=pcbnew.F_SilkS; FAB=pcbnew.F_Fab
def bb(q): return (mm(q.GetLeft()),mm(q.GetTop()),mm(q.GetRight()),mm(q.GetBottom()))
def corps(f):
    q=[bb(g.GetBoundingBox()) for g in f.GraphicalItems() if g.GetLayer()==FAB and g.GetClass()!="PCB_TEXT"]
    return (min(x[0] for x in q),min(x[1] for x in q),max(x[2] for x in q),max(x[3] for x in q)) if q else None
C={f.GetReference():corps(f) for f in b.GetFootprints()}
X=lambda a,c,m=0:a[0]-m<c[2] and a[2]+m>c[0] and a[1]-m<c[3] and a[3]+m>c[1]
def caches():
    L=[]
    for f in b.GetFootprints():
        r=f.Reference()
        if r.IsVisible() and r.GetLayer()==F:
            t=bb(r.GetBoundingBox()); t=(t[0]+.25,t[1]+.25,t[2]-.25,t[3]-.25); L+=[(f.GetReference(),k) for k,c in C.items() if c and X(t,c)]
    return L
print("cachés avant",caches())
r=b.FindFootprintByReference("R71").Reference(); f=b.FindFootprintByReference("R71"); px,py=mm(f.GetPosition().x),mm(f.GetPosition().y)
O=[]
for g in b.GetFootprints():
    if abs(mm(g.GetPosition().x)-px)<20 and abs(mm(g.GetPosition().y)-py)<20:
        O+=[bb(p.GetBoundingBox()) for p in g.Pads()]+[bb(i.GetBoundingBox()) for i in g.GraphicalItems() if i.GetLayer()==F]
        O+=[bb(t.GetBoundingBox()) for t in g.GetFields() if t.IsVisible() and t.GetLayer()==F and not(g.GetReference()=="R71" and t.GetText()=="R71")]
        if C[g.GetReference()]: O.append(C[g.GetReference()])
O+=[bb(g.GetBoundingBox()) for g in b.GetDrawings() if g.GetLayer()==F]+[bb(v.GetBoundingBox()) for v in b.GetTracks() if v.GetClass()=="PCB_VIA"]
best=None
for rot in(0,90):
    r.SetTextAngleDegrees(rot); q=bb(r.GetBoundingBox()); W,H=q[2]-q[0],q[3]-q[1]
    for i in range(-60,61):
        for j in range(-60,61):
            x,y=px+i*.1,py+j*.1; d=(x-px)**2+(y-py)**2
            if (best is None or d<best[0]) and not any(X((x-W/2,y-H/2,x+W/2,y+H/2),o) for o in O): best=(d,x,y,rot)
print("choix",best); _,x,y,rot=best; r.SetTextAngleDegrees(rot); q=r.GetBoundingBox().GetCenter(); p=r.GetPosition()
r.SetPosition(pcbnew.VECTOR2I(p.x+pcbnew.FromMM(x)-q.x,p.y+pcbnew.FromMM(y)-q.y)); print("cachés après",caches()); pcbnew.SaveBoard(sys.argv[2],b,True)
