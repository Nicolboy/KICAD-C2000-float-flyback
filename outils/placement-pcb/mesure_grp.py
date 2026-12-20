import sys, os, pcbnew
b=pcbnew.LoadBoard(sys.argv[1]); mm=pcbnew.ToMM
g=[x for x in b.Groups() if x.GetName()==os.environ["GROUPE"]][0]
T=[i.Cast() for i in g.GetItems() if i.Cast().GetClass()=="PCB_TRACK"]; Vv=[i.Cast() for i in g.GetItems() if i.Cast().GetClass()=="PCB_VIA"]
F=[i.Cast() for i in g.GetItems() if i.Cast().GetClass()=="FOOTPRINT"]
xs=[mm(f.GetBoundingBox(False).GetLeft()) for f in F]+[mm(f.GetBoundingBox(False).GetRight()) for f in F]; ys=[mm(f.GetBoundingBox(False).GetTop()) for f in F]+[mm(f.GetBoundingBox(False).GetBottom()) for f in F]
print("%s : pistes %.1f mm en %d segments, %d vias, encombrement %.1f x %.1f = %.0f mm2" % (os.path.basename(sys.argv[1]), sum(mm(t.GetLength()) for t in T), len(T), len(Vv), max(xs)-min(xs), max(ys)-min(ys), (max(xs)-min(xs))*(max(ys)-min(ys))))
