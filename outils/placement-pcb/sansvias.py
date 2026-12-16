import pcbnew,sys,collections
b=pcbnew.LoadBoard(sys.argv[1]); tr=[t for t in b.GetTracks() if t.Type()!=pcbnew.PCB_VIA_T]; pads=[p for f in b.GetFootprints() for p in f.Pads()]; c=collections.Counter(); mm=pcbnew.ToMM
sup=[]
for v in b.GetTracks():
    if v.Type()!=pcbnew.PCB_VIA_T or v.GetNetname() not in("GND","GND_CTRL"): continue
    p=v.GetPosition(); n=v.GetNetname()
    if any(t.GetNetname()==n and t.HitTest(p) for t in tr) or any(q.GetNetname()==n and q.HitTest(p) for q in pads): c[n+" gardé"]+=1
    else: c[n+" retiré"]+=1; sup.append(v)
for v in sup: b.Delete(v)
pcbnew.SaveBoard(sys.argv[2],b,True); print(dict(c))
