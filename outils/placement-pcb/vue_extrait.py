"""(Python de KiCad) extrait d'une zone : pastilles, pistes, vias, contours de composants et références sérigraphiées.
Usage : vue_extrait.py carte.kicad_pcb sortie.json x0 y0 x1 y1"""
import sys, json
import pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
x0, y0, x1, y1 = (float(v) for v in sys.argv[3:7])
dedans = lambda bb: mm(bb.GetRight()) > x0 and mm(bb.GetLeft()) < x1 and mm(bb.GetBottom()) > y0 and mm(bb.GetTop()) < y1
box = lambda bb: [mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())]
out = {"pads": [], "tracks": [], "vias": [], "corps": [], "refs": []}
for f in b.GetFootprints():
    if not dedans(f.GetBoundingBox(False)):
        continue
    out["corps"].append(box(f.GetBoundingBox(False)))
    for p in f.Pads():
        out["pads"].append(box(p.GetBoundingBox()) + [p.GetNetname().split("/")[-1], p.GetNumber()])
    r = f.Reference()
    if r.IsVisible():
        out["refs"].append(box(r.GetBoundingBox()) + [f.GetReference()])
for t in b.GetTracks():
    if not dedans(t.GetBoundingBox()):
        continue
    if t.Type() == pcbnew.PCB_VIA_T:
        out["vias"].append([mm(t.GetPosition().x), mm(t.GetPosition().y), t.GetNetname()])
    else:
        out["tracks"].append([mm(t.GetStart().x), mm(t.GetStart().y), mm(t.GetEnd().x), mm(t.GetEnd().y), mm(t.GetWidth()), b.GetLayerName(t.GetLayer())])
json.dump(out, open(sys.argv[2], "w"))
