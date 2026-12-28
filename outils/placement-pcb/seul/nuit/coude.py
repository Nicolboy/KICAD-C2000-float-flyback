import pcbnew,sys
b=pcbnew.LoadBoard(sys.argv[1]); mm=pcbnew.ToMM; n=0
def V(x,y): return pcbnew.VECTOR2I(pcbnew.FromMM(x),pcbnew.FromMM(y))
def nv(p):
    x,y=mm(p.x),mm(p.y)
    if abs(x-183.06)<.02 and abs(y-98.2)<.02: return V(182.9,y)
    if abs(x-184.4)<.02 and abs(y-99.54)<.02: return V(184.35,99.65)
    if abs(x-184.4)<.02 and abs(y-101.1)<.03: return V(184.35,y)
for t in b.GetTracks():
    if t.GetNetname().endswith("Q_TRIP") and t.GetClass()!="PCB_VIA":
        a,c=t.GetStart(),t.GetEnd(); a2,c2=nv(a),nv(c)
        if a2: t.SetStart(a2); n+=1
        if c2: t.SetEnd(c2); n+=1
# extrémité horizontale : y exact de la pastille
print("points déplacés",n); pcbnew.SaveBoard(sys.argv[2],b,True)
