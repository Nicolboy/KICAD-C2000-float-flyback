import pcbnew,sys; from outil import *
b=pcbnew.LoadBoard(sys.argv[1]); P=lambda r:b.FindFootprintByReference(r)
for r,x,y,a in (("TP18",108.7,72.1,0),("TP17",108.7,77.35,0),("TP16",108.7,78.55,0),("TP15",108.7,80.65,0),("TP14",109.75,83.5,90)):
    t=P(r).Value(); t.SetTextSize(pcbnew.VECTOR2I(800000,800000)); t.SetTextThickness(120000); t.SetTextAngleDegrees(a); t.SetPosition(V(x,y)); q=t.GetBoundingBox()
    t.Move(V(x-mm(q.GetLeft()),y-mm(q.GetCenter().y)) if not a else V(x-mm(q.GetCenter().x),y-mm(q.GetCenter().y)))
for f in b.GetFootprints():
    if f.GetReference()=="G***": q=f.GetPosition(); print("logo",mm(q.x),mm(q.y)); q.y<U(80) and f.SetPosition(pcbnew.VECTOR2I(q.x,q.y-U(.9)))
pcbnew.SaveBoard(sys.argv[2],b,True)
