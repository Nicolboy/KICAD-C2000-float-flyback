"""plan.py carte sortie.json : tout ce qui sert a dessiner et a router (KiCad python)."""
import sys,json,pcbnew
b=pcbnew.LoadBoard(sys.argv[1]);mm=lambda v:round(pcbnew.ToMM(v),4); LN={pcbnew.F_Cu:0,pcbnew.In1_Cu:1,pcbnew.In2_Cu:2,pcbnew.B_Cu:3}
def poly(sp):
    o=[]
    for i in range(sp.OutlineCount()):
        c=sp.Outline(i); o.append([[ [mm(c.CPoint(k).x),mm(c.CPoint(k).y)] for k in range(c.PointCount())]]+[[[mm(sp.Hole(i,h).CPoint(k).x),mm(sp.Hole(i,h).CPoint(k).y)] for k in range(sp.Hole(i,h).PointCount())] for h in range(sp.HoleCount(i))])
    return o
grp={}
for g in b.Groups():
    for i in g.GetItems(): grp[i.m_Uuid.AsString()]=g.GetName() or "sans nom"
O=dict(fp=[],pads=[],trk=[],via=[],zone=[],edge=[],holes=[])
for f in b.GetFootprints():
    c=f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd); q=c.BBox() if c.OutlineCount() else f.GetBoundingBox(False); t=f.Reference().GetBoundingBox()
    O["fp"].append(dict(r=f.GetReference(),v=f.GetValue(),x=mm(f.GetPosition().x),y=mm(f.GetPosition().y),a=f.GetOrientationDegrees(),b=int(f.IsFlipped()),cy=[mm(q.GetLeft()),mm(q.GetTop()),mm(q.GetRight()),mm(q.GetBottom())],g=grp.get(f.m_Uuid.AsString(),""),rv=f.Reference().IsVisible(),t=[mm(t.GetLeft()),mm(t.GetTop()),mm(t.GetRight()),mm(t.GetBottom())],lib=f.GetFPID().GetUniStringLibItemName()))
    for p in f.Pads():
        L=[LN[l] for l in LN if p.IsOnLayer(l)]; q=p.GetBoundingBox()
        ep=pcbnew.SHAPE_POLY_SET(); 
        try: p.TransformShapeToPolygon(ep,p.GetLayerSet().CuStack()[0] if L else pcbnew.F_Cu,0,5000,pcbnew.ERROR_OUTSIDE); po=poly(ep)
        except Exception: po=[]
        O["pads"].append(dict(r=f.GetReference(),n=p.GetNumber(),net=p.GetNetname(),x=mm(p.GetPosition().x),y=mm(p.GetPosition().y),bb=[mm(q.GetLeft()),mm(q.GetTop()),mm(q.GetRight()),mm(q.GetBottom())],L=L,h=mm(p.GetDrillSize().x),shape=int(p.GetShape(pcbnew.F_Cu)),po=po,cls=p.GetNetClassName()))
for t in b.GetTracks():
    if t.GetClass()=="PCB_VIA": O["via"].append(dict(x=mm(t.GetPosition().x),y=mm(t.GetPosition().y),d=mm(t.GetWidth(pcbnew.F_Cu)),h=mm(t.GetDrillValue()),net=t.GetNetname(),g=grp.get(t.m_Uuid.AsString(),""),u=t.m_Uuid.AsString()))
    else: O["trk"].append(dict(a=[mm(t.GetStart().x),mm(t.GetStart().y)],b=[mm(t.GetEnd().x),mm(t.GetEnd().y)],w=mm(t.GetWidth()),L=LN[t.GetLayer()],net=t.GetNetname(),g=grp.get(t.m_Uuid.AsString(),""),u=t.m_Uuid.AsString()))
for z in b.Zones():
    for l in LN:
        if z.IsOnLayer(l): O["zone"].append(dict(net=z.GetNetname(),L=LN[l],rule=z.GetIsRuleArea(),name=z.GetZoneName(),pr=z.GetAssignedPriority(),out=poly(z.Outline()),fill=poly(z.GetFilledPolysList(l)) if z.IsFilled() and not z.GetIsRuleArea() else [],u=z.m_Uuid.AsString()))
for d in b.GetDrawings():
    if d.GetLayer()==pcbnew.Edge_Cuts: O["edge"].append([mm(d.GetStart().x),mm(d.GetStart().y),mm(d.GetEnd().x),mm(d.GetEnd().y),d.GetShapeStr()])
json.dump(O,open(sys.argv[2],"w"))
