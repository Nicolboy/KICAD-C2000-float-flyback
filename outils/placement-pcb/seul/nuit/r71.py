import pcbnew,sys
b=pcbnew.LoadBoard(sys.argv[1]); mm=pcbnew.ToMM; F=pcbnew.F_SilkS
r=b.FindFootprintByReference("R71").Reference(); w=mm(r.GetBoundingBox().GetWidth()); h=mm(r.GetBoundingBox().GetHeight())
O=[]
def add(o): q=o.GetBoundingBox(); O.append((mm(q.GetLeft()),mm(q.GetTop()),mm(q.GetRight()),mm(q.GetBottom())))
for f in b.GetFootprints():
    if abs(mm(f.GetPosition().x)-168)<25 and abs(mm(f.GetPosition().y)-48)<20:
        for p in f.Pads(): add(p)
        for g in f.GraphicalItems():
            if g.GetLayer()==F: add(g)
        for t in f.GetFields():
            if t.IsVisible() and t.GetLayer()==F and f.GetReference()!="R71": add(t)
for g in b.GetDrawings():
    if g.GetLayer()==F: add(g)
for v in b.GetTracks():
    if v.GetClass()=="PCB_VIA": add(v)
pos=b.FindFootprintByReference("R71").GetPosition(); px,py=mm(pos.x),mm(pos.y); print("R71",px,py,"texte",w,h,r.GetTextAngleDegrees())
C=[]
for rot in(0,90):
    W,H=(w,h) if (r.GetTextAngleDegrees()%180==rot) else (h,w)
    for i in range(-50,51):
        for j in range(-50,51):
            x,y=px+i*.1,py+j*.1; B=(x-W/2-.12,y-H/2-.12,x+W/2+.12,y+H/2+.12)
            if not any(B[0]<o[2] and B[2]>o[0] and B[1]<o[3] and B[3]>o[1] for o in O): C.append((((x-px)**2+(y-py)**2)**.5,x,y,rot))
C.sort(); print(C[:3])
if C:
    _,x,y,rot=C[0]; r.SetTextAngleDegrees(rot); q=r.GetBoundingBox().GetCenter(); p=r.GetPosition()
    r.SetPosition(pcbnew.VECTOR2I(p.x+pcbnew.FromMM(x)-q.x,p.y+pcbnew.FromMM(y)-q.y))
pcbnew.SaveBoard(sys.argv[2],b,True)
