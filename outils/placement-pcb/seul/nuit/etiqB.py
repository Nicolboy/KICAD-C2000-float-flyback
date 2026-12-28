import pcbnew,sys; from outil import *
b=pcbnew.LoadBoard(sys.argv[1]); F=lambda r:b.FindFootprintByReference(r)
def c(t,x,y,a=0): t.SetTextAngleDegrees(a); q=t.GetBoundingBox().GetCenter(); t.Move(V(x-mm(q.x),y-mm(q.y)))
c(F("In1").Value(),190.35,91.0,90); c(F("Out1").Value(),142.7,133.15); c(F("J2").Value(),100.2,106.3); c(F("F1").Value(),186.5,83.5); c(F("F1").Reference(),179.5,83.5); c(F("TP5").Value(),144.6,129.35); c(F("R71").Reference(),166.9,46.2,90)
for f in b.GetFootprints():
    if f.GetReference()=="G***" and "cartouche" not in f.GetFPIDAsString(): f.SetPosition(V(156.8,59.5))
for d in b.GetDrawings():
    if d.GetClass()=="PCB_TEXT" and d.GetText(): c(d,181.5,120.6)
c(F("TP21").Value(),185.7,131)
pcbnew.SaveBoard(sys.argv[2],b,True)
