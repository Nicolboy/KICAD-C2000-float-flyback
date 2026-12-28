"""Python de KiCad : exporte le cuivre d'une carte (polygones par net et par couche, vias, pastilles, empilage) en JSON."""
import json, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM; S = pcbnew.SHAPE_POLY_SET
C = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]; out = {"poly": [], "vias": [], "pads": []}


def pts(l): return [[round(mm(l.CPoint(i).x), 4), round(mm(l.CPoint(i).y), 4)] for i in range(l.PointCount())]


def ajoute(net, k, ps):
    for i in range(ps.OutlineCount()):
        out["poly"].append(dict(net=net, c=k, o=pts(ps.Outline(i)), h=[pts(ps.Hole(i, j)) for j in range(ps.HoleCount(i))]))


for z in b.Zones():
    if z.GetIsRuleArea(): continue
    for k, l in enumerate(C):
        if z.IsOnLayer(l) and z.HasFilledPolysForLayer(l): ajoute(z.GetNetname(), k, z.GetFilledPolysList(l))
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        out["vias"].append(dict(net=t.GetNetname(), x=mm(t.GetX()), y=mm(t.GetY()), trou=mm(t.GetDrillValue()), d=mm(t.GetWidth(pcbnew.F_Cu))))
    for k, l in enumerate(C):
        if t.IsOnLayer(l):
            ps = S(); t.TransformShapeToPolygon(ps, l, 0, 5000, pcbnew.ERROR_INSIDE); ajoute(t.GetNetname(), k, ps)
for f in b.GetFootprints():
    for p in f.Pads():
        q = p.GetPosition(); tr = p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH; s = p.GetBoundingBox()
        out["pads"].append(dict(ref=f.GetReference(), n=p.GetNumber(), net=p.GetNetname(), x=mm(q.x), y=mm(q.y), w=mm(s.GetWidth()), h=mm(s.GetHeight()), th=tr, val=f.GetValue()))
        for k, l in enumerate(C):
            if p.IsOnLayer(l):
                ps = S(); p.TransformShapeToPolygon(ps, l, 0, 5000, pcbnew.ERROR_INSIDE); ajoute(p.GetNetname(), k, ps)
        if tr: out["vias"].append(dict(net=p.GetNetname(), x=mm(q.x), y=mm(q.y), trou=mm(p.GetDrillSize().x), d=mm(min(s.GetWidth(), s.GetHeight()))))
e = b.GetBoardEdgesBoundingBox(); out["bord"] = [mm(e.GetX()), mm(e.GetY()), mm(e.GetRight()), mm(e.GetBottom())]
json.dump(out, open(sys.argv[2], "w")); print(len(out["poly"]), "polygones", len(out["vias"]), "vias", out["bord"])
