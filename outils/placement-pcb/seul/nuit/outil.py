"""fonctions communes : lecture d'un résultat de bloc, rotation, pose sur la carte (KiCad python)"""
import pcbnew,math
U=lambda v:int(round(float(v)*1e6)); V=lambda x,y:pcbnew.VECTOR2I(U(x),U(y)); mm=pcbnew.ToMM; LAY=[pcbnew.F_Cu,pcbnew.In1_Cu,pcbnew.In2_Cu,pcbnew.B_Cu]
def lire(f,rot=0):
    P,VI,T,Rf={},[],[],{}
    for l in open(f,encoding="utf-8"):
        t=l.split()
        if t[0]=="part": P[t[1]]=[float(t[2]),float(t[3]),int(t[4])]
        elif t[0]=="via": VI.append([t[1],float(t[2]),float(t[3])])
        elif t[0]=="piste": T.append([t[1],float(t[2]),[[float(v) for v in q.split(",")] for q in t[3:]]])
        elif t[0]=="ref": Rf[t[1]]=[float(t[2]),float(t[3])]
    for _ in range(rot%4):
        r=lambda x,y:(y,-x)
        for p in P.values(): p[0],p[1]=r(p[0],p[1]); p[2]=(p[2]+90)%360
        for v in VI: v[1],v[2]=r(v[1],v[2])
        for t in T: t[2]=[list(r(*q)) for q in t[2]]
        for q in Rf: Rf[q]=list(r(*Rf[q]))
    return P,VI,T,Rf
def court(b,f):
    c=f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd); q=c.BBox() if c.OutlineCount() else f.GetBoundingBox(False); return [mm(q.GetLeft()),mm(q.GetTop()),mm(q.GetRight()),mm(q.GetBottom())]
def pose(b,res,x0,y0,nets,groupe=None,vias=True,pistes=True,dos=False):
    """pose le bloc, coin haut gauche des contours en (x0,y0) ; None garde la coordonnée"""
    P,VI,T,Rf=res; F={r:b.FindFootprintByReference(r) for r in P}
    for r,f in F.items():
        if f.IsFlipped()!=dos: f.Flip(f.GetPosition(),pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(P[r][2]); f.SetPosition(V(P[r][0],P[r][1])); f.BuildCourtyardCaches()
    C=[court(b,f) for f in F.values()]; dx=0 if x0 is None else x0-min(c[0] for c in C); dy=0 if y0 is None else y0-min(c[1] for c in C)
    dx=round(dx/.05)*.05; dy=round(dy/.05)*.05; it=[]
    for r,f in F.items(): f.SetPosition(V(P[r][0]+dx,P[r][1]+dy)); it.append(f); t=f.Reference(); q=Rf.get(r); t.SetTextAngleDegrees(0); t.SetTextSize(pcbnew.VECTOR2I(800000,800000)); t.SetTextThickness(120000); t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER); q and t.SetPosition(V(q[0]+dx,q[1]+dy))
    if vias:
        for n,x,y in VI: v=pcbnew.PCB_VIA(b); v.SetPosition(V(x+dx,y+dy)); v.SetWidth(600000); v.SetDrill(300000); v.SetNetCode(nets[n]); b.Add(v); it.append(v)
    if pistes:
        for n,w,q in T:
            for a,c in zip(q,q[1:]): s=pcbnew.PCB_TRACK(b); s.SetStart(V(a[0]+dx,a[1]+dy)); s.SetEnd(V(c[0]+dx,c[1]+dy)); s.SetWidth(U(w)); s.SetLayer(pcbnew.F_Cu); s.SetNetCode(nets[n]); b.Add(s); it.append(s)
    if groupe:
        for g in list(b.Groups()):
            if g.GetName()==groupe:
                for i in list(g.GetItems()): g.RemoveItem(i)
                for i in it: g.AddItem(i)
    C=[court(b,f) for f in F.values()]; return [min(c[0] for c in C),min(c[1] for c in C),max(c[2] for c in C),max(c[3] for c in C)]
def nets_courts(b):
    N={}
    for f in b.GetFootprints():
        for p in f.Pads(): N[p.GetNetname().split("/")[-1]]=p.GetNetCode()
    return N
