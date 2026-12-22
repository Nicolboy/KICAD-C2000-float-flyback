"""finit.py carte drc.json sortie [refs=toutes|R1,R2] : raccords minuscules, bouts en l'air, freins thermiques, références"""
import sys,json,math,pcbnew; from outil import *
b=pcbnew.LoadBoard(sys.argv[1]); D=json.load(open(sys.argv[2],encoding="utf-8")); qui=sys.argv[4].split("=")[1] if len(sys.argv)>4 else ""
G={}
for g in b.Groups():
    for i in g.GetItems(): G[i.m_Uuid.AsString()]=g
def ote(t):
    u=t.m_Uuid.AsString()
    if u in G: G[u].RemoveItem(t)
    b.Delete(t)
# 1. raccords < 0,06 mm : tous les bouts du voisinage vont au centre de la pastille (ou au premier bout)
PD=[p for f in b.GetFootprints() for p in f.Pads()]; n1=0; TPV='tpval' in sys.argv
while True:
    T=[t for t in b.GetTracks() if t.GetClass()=="PCB_TRACK"]; c=next((t for t in T if mm(t.GetLength())<.06),None)
    if not c: break
    a,e=pcbnew.VECTOR2I(c.GetStart()),pcbnew.VECTOR2I(c.GetEnd()); l=c.GetLayer(); nc=c.GetNetCode(); cible=None
    pr=lambda q,r:math.hypot(q.x-r.x,q.y-r.y)<20000
    for v in b.GetTracks():
        if v.GetClass()=="PCB_VIA" and v.GetNetCode()==nc:
            for q in (a,e):
                if pr(v.GetPosition(),q): cible=pcbnew.VECTOR2I(v.GetPosition())
    if cible is None:
        for p in PD:
            if p.GetNetCode()==nc and p.IsOnLayer(l):
                for q in (a,e):
                    if pr(p.GetPosition(),q): cible=pcbnew.VECTOR2I(p.GetPosition())
    cible=cible or a; ote(c); n1+=1
    for t in b.GetTracks():
        if t.GetClass()!="PCB_TRACK" or t.GetNetCode()!=nc or t.GetLayer()!=l: continue
        for q in (a,e):
            if pr(t.GetStart(),q): t.SetStart(cible)
            if pr(t.GetEnd(),q): t.SetEnd(cible)
# 2. éléments en l'air selon le DRC
U_={i["uuid"] for v in D["violations"] if v["type"] in("via_dangling","track_dangling") for i in v["items"]}; n2=0
for t in list(b.GetTracks()):
    if t.m_Uuid.AsString() in U_: ote(t); n2+=1
# 3. freins thermiques insuffisants : pastille déjà reliée par piste -> rien ; sinon plein
U_={i["uuid"] for v in D["violations"] if v["type"]=="starved_thermal" for i in v["items"]}; n3=0
for p in PD:
    if p.m_Uuid.AsString() in U_:
        rel=any(t.GetNetCode()==p.GetNetCode() and (p.HitTest(t.GetStart()) or p.HitTest(t.GetEnd())) and (t.GetClass()=="PCB_VIA" or p.IsOnLayer(t.GetLayer())) for t in b.GetTracks())
        p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_NONE if rel else pcbnew.ZONE_CONNECTION_FULL); n3+=1; print("  frein",p.GetParentFootprint().GetReference(),p.GetNumber(),"sans zone" if rel else "plein")
# 4. références : essai de positions autour du corps, coût = recouvrement
FP=list(b.GetFootprints())
def boite(t): q=t.GetBoundingBox(); return [mm(q.GetLeft()),mm(q.GetTop()),mm(q.GetRight()),mm(q.GetBottom())]
inter=lambda a,c,m=0:max(0,min(a[2],c[2])-max(a[0],c[0])+m)*max(0,min(a[3],c[3])-max(a[1],c[1])+m)
E=b.GetBoardEdgesBoundingBox(); eb=[mm(E.GetLeft())+.8,mm(E.GetTop())+.8,mm(E.GetRight())-.8,mm(E.GetBottom())-.8]; n4=0
for dos in (False,True):
    sk=pcbnew.B_SilkS if dos else pcbnew.F_SilkS; cu=pcbnew.B_Cu if dos else pcbnew.F_Cu; obs=[]; corps={}
    for f in FP:
        for p in f.Pads():
            if p.IsOnLayer(cu) or p.GetDrillSizeX(): obs.append((boite(p),6))
        for g in f.GraphicalItems():
            if g.GetLayer()==sk:
                if g.GetClass()=="PCB_SHAPE" and g.GetShape()==pcbnew.SHAPE_T_SEGMENT:
                    s,e=g.GetStart(),g.GetEnd(); n=max(1,int(mm(math.hypot(s.x-e.x,s.y-e.y))/.5)); w=.08
                    for k in range(n+1): x=mm(s.x+(e.x-s.x)*k/n); y=mm(s.y+(e.y-s.y)*k/n); obs.append(([x-w,y-w,x+w,y+w],8))
                else: obs.append((boite(g),2))
        for t in ((f.Value(),) if not (TPV and f.GetReference()[:2]=='TP') else ()):
            if t.IsVisible() and t.GetLayer()==sk: obs.append((boite(t),5))
        if f.IsFlipped()==dos: corps[f.GetReference()]=court(b,f)
    for g in b.GetDrawings():
        if g.GetLayer()==sk: obs.append((boite(g),3))
    for v in b.GetTracks():
        if v.GetClass()=="PCB_VIA": obs.append((boite(v),1.2))
    tx=lambda f:f.Value() if TPV and f.GetReference()[:2]=='TP' else f.Reference()
    L=[f for f in FP if f.IsFlipped()==dos and tx(f).IsVisible() and tx(f).GetLayer()==sk]; M=[f for f in L if qui=="toutes" or f.GetReference() in qui.split(",")]
    txt={f.GetReference():boite(tx(f)) for f in L if f not in M}
    M.sort(key=lambda f:(corps[f.GetReference()][2]-corps[f.GetReference()][0])*(corps[f.GetReference()][3]-corps[f.GetReference()][1]))
    ch={}
    for tour in range(4):
        for f in M:
            r=f.GetReference(); t=tx(f); c=corps[r]; cx,cy=(c[0]+c[2])/2,(c[1]+c[3])/2; best=None
            if tour==0:
                t.SetTextSize(pcbnew.VECTOR2I(800000,800000)); t.SetTextThickness(120000); t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
            proches=[o for o in obs if o[0][2]>c[0]-6 and o[0][0]<c[2]+6 and o[0][3]>c[1]-6 and o[0][1]<c[3]+6]; aut=[(q,8) for k,q in txt.items() if k!=r and q[2]>c[0]-6 and q[0]<c[2]+6 and q[3]>c[1]-6 and q[1]<c[3]+6]; aut+=[(q,1.) for k,q in corps.items() if k!=r and q[2]>c[0]-4 and q[0]<c[2]+4 and q[3]>c[1]-4 and q[1]<c[3]+4 and q[2]-q[0]<14]
            for a in (0,90):
                t.SetTextAngleDegrees(a); t.SetPosition(V(cx,cy)); q=boite(t); ox,oy=(q[0]+q[2])/2-cx,(q[1]+q[3])/2-cy; w,h=(q[2]-q[0])/2-.12,(q[3]-q[1])/2-.12; P=[(cx,cy,4.)]
                for m in (.02,.35,.8):
                    for k in range(-8,9):
                        s=k/8; P+=[(cx+s*max(0,(c[2]-c[0])/2+w*.6),c[1]-h-m,abs(s)*.25+m),(cx+s*max(0,(c[2]-c[0])/2+w*.6),c[3]+h+m,abs(s)*.25+m),(c[0]-w-m,cy+s*max(0,(c[3]-c[1])/2+h*.6),abs(s)*.25+m),(c[2]+w+m,cy+s*max(0,(c[3]-c[1])/2+h*.6),abs(s)*.25+m)]
                for x,y,e in P:
                    z=[x-w,y-h,x+w,y+h]; j=e*.3+(.15 if a else 0)+(50 if z[0]<eb[0] or z[1]<eb[1] or z[2]>eb[2] or z[3]>eb[3] else 0)
                    for o,k in proches+aut: j+=k*inter(z,o,.06)
                    if best is None or j<best[0]-1e-9: best=(j,x-ox,y-oy,a,z)
            t.SetTextAngleDegrees(best[3]); t.SetPosition(V(best[1],best[2])); txt[r]=best[4]; ch[r]=best[0]
    n4+=len(M); dur={r:round(j,2) for r,j in ch.items() if j>1}
    print("refs",("dessous" if dos else "dessus"),len(M),"genees :",dur)
pcbnew.SaveBoard(sys.argv[3],b,True); print(n1,"raccords,",n2,"en l'air,",n3,"freins,",n4,"references")
