import pcbnew,sys,json
b=pcbnew.LoadBoard(sys.argv[1]); mm=lambda v:round(pcbnew.ToMM(v),3); o=dict(pads=[],seg=[],via=[],cy=[],txt=[],zone=[])
for f in b.GetFootprints():
    c=f.GetCourtyard(f.GetLayer()).BBox(); o["cy"].append((f.GetReference(),f.GetValue(),mm(c.GetLeft()),mm(c.GetTop()),mm(c.GetWidth()),mm(c.GetHeight()),f.GetLayerName()))
    for p in f.Pads():
        q=p.GetBoundingBox(); o["pads"].append((mm(q.GetLeft()),mm(q.GetTop()),mm(q.GetWidth()),mm(q.GetHeight()),p.GetNumber(),p.GetNetname().split("/")[-1],[l for l in("F.Cu","B.Cu") if p.IsOnLayer(b.GetLayerID(l))]))
for t in b.GetTracks():
    if t.Type()==pcbnew.PCB_VIA_T: o["via"].append((mm(t.GetStart().x),mm(t.GetStart().y),mm(t.GetWidth(pcbnew.F_Cu)),mm(t.GetDrillValue()),t.GetNetname().split("/")[-1]))
    else: o["seg"].append((mm(t.GetStart().x),mm(t.GetStart().y),mm(t.GetEnd().x),mm(t.GetEnd().y),mm(t.GetWidth()),t.GetLayerName(),t.GetNetname().split("/")[-1]))
for z in b.Zones():
    if not z.GetIsRuleArea():
        q=z.Outline().Outline(0); o["zone"].append((z.GetLayerName(),z.GetNetname().split("/")[-1],[(mm(q.CPoint(i).x),mm(q.CPoint(i).y)) for i in range(q.PointCount())]))
json.dump(o,open(sys.argv[2],"w",encoding="utf-8"))
