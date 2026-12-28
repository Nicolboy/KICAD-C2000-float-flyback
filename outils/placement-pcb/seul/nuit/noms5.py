"""noms2.py carte sortie ref... : place un groupe de noms ensemble (0,8 mm), essais d'ordres aléatoires, coût = distance au composant"""
import sys,pcbnew,math,random,time; from outil import *
b=pcbnew.LoadBoard(sys.argv[1]); Q=sys.argv[3:]; O=[]; random.seed(1)
bx=lambda q,m:(mm(q.GetLeft())-m,mm(q.GetTop())-m,mm(q.GetRight())+m,mm(q.GetBottom())+m); hit=lambda z,o:z[0]<o[2] and o[0]<z[2] and z[1]<o[3] and o[1]<z[3]
C0=b.FindFootprintByReference(Q[0]).GetPosition()
for f in b.GetFootprints():
    if f.IsFlipped(): continue
    for p in f.Pads(): O.append(bx(p.GetBoundingBox(),.08))
    for g in f.GraphicalItems():
        if g.GetLayer()==pcbnew.F_SilkS: O.append(bx(g.GetBoundingBox(),.06))
    for t in(f.Reference(),f.Value()):
        if t.IsVisible() and t.GetLayer()==pcbnew.F_SilkS and not(f.GetReference() in Q and t.GetClass()==f.Reference().GetClass() and t.GetText()==f.GetReference()): O.append(bx(t.GetBoundingBox(),.05))
for g in b.GetDrawings():
    if g.GetLayer()==pcbnew.F_SilkS: O.append(bx(g.GetBoundingBox(),.1))
K={}
for r in Q:
    f=b.FindFootprintByReference(r); t=f.Reference(); t.SetVisible(True); t.SetLayer(pcbnew.F_SilkS); c=f.GetPosition(); t.SetTextSize(pcbnew.VECTOR2I(U(.8),U(.8))); t.SetTextThickness(U(.12)); L=[]
    e=court(b,f); px,py=mm(c.x),mm(c.y); loc=[o for o in O if o[0]<px+9 and o[2]>px-9 and o[1]<py+9 and o[3]>py-9]
    for a in(0,90):
        t.SetTextAngleDegrees(a); t.SetPosition(c); q=bx(t.GetBoundingBox(),0); w,h=q[2]-q[0],q[3]-q[1]
        for i in range(-60,61):
            for j in range(-60,61):
                z=(q[0]+i/10,q[1]+j/10,q[2]+i/10,q[3]+j/10); d=math.hypot(max(0,e[0]-z[2],z[0]-e[2]),max(0,e[1]-z[3],z[1]-e[3])); x=math.hypot((z[0]+z[2])/2-px,(z[1]+z[3])/2-py)
                if d>4.2 or any(hit(z,o) for o in loc): continue
                L.append((d*3+.25*x+(.25 if a else 0)+(2 if d>1.1 else 0),a,i/10,j/10,z))
    L.sort(); K[r]=L[:900]; print(r,len(L),round(L[0][0],2) if L else "AUCUNE")
best=None; t0=time.time(); n=0
while time.time()-t0<4:
    o=[r for r in Q if K[r]]; random.shuffle(o); o.sort(key=lambda r:len(K[r])*random.uniform(.5,2)); P={}; S=0
    for r in o:
        k=next((k for k in K[r] if not any(hit(k[4],q[4]) for q in P.values())),None)
        if k is None: S+=30; continue
        P[r]=k; S+=k[0]**1.5
        if best and S>=best[0]: break
    n+=1
    if not best or S<best[0]: best=(S,P)
print(n,"ordres, coût",round(best[0],1),"non placés",[r for r in Q if r not in best[1]])
for r,k in best[1].items():
    f=b.FindFootprintByReference(r); t=f.Reference(); c=f.GetPosition(); t.SetTextAngleDegrees(k[1]); t.SetPosition(V(mm(c.x)+k[2],mm(c.y)+k[3]))
pcbnew.SaveBoard(sys.argv[2],b,True)
