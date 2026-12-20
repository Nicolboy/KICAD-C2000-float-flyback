"""Reroute les 4 bascules : bloc « Défaut franc » refait entier, U18 reroutée sur place. Usage : bascules.py entree sortie"""
import sys,math,heapq
import numpy as np
import os; S=os.path.dirname(os.path.abspath(__file__))+"/"; sys.path.insert(0,S)
src,dst=sys.argv[1:3]; sys.argv=[sys.argv[0],src,dst]
import routeur as R, pcbnew
from blocs_pcb import B
b=R.b; mm=pcbnew.ToMM; F=R.F
# ---------- 1. bloc Défaut franc : on efface ses pistes et on le refait
g=[x for x in b.Groups() if x.GetName()=="Défaut franc"][0]
for it in list(g.GetItems()):
    g.RemoveItem(it)
    if it.Type() in(pcbnew.PCB_TRACE_T,pcbnew.PCB_VIA_T,pcbnew.PCB_ARC_T): b.Delete(it)
b.Remove(g)
d=dict(B["Défaut franc"]); P=dict(d["P"])
for u,c in(("U21","C25"),("U23","C26"),("U24","C27")): P[c]=(P[u][0]+0.45,-2.5,180)   # 100 nF contre la broche 8 du nouveau boîtier
d["P"]=P
_iso=R.iso; R.iso=lambda a,c:(.1999 if _iso(a,c)==.21 else _iso(a,c)); R.G=.1
_fan=R.Bloc.fanout; R.Bloc.fanout=lambda s,p,l:_fan(s,p,.25 if min(p["w"],p["h"])<.3 else l)
class Bloc2(R.Bloc):
    def __init__(s,nom,d):
        super().__init__(nom,d); ref=[p for p in s.pads if p["id"]=="U21.1"][0]; G=R.G
        s.x0-=(s.x0-ref["x"])%G; s.y0-=(s.y0-ref["y"])%G; s.nx+=2; s.ny+=2
        s.X,s.Y=np.meshgrid(s.x0+np.arange(s.nx)*G,s.y0+np.arange(s.ny)*G,indexing="ij")
s=Bloc2("Défaut franc",d); best=None
for gr in range(13):
    r=s.tout(gr)
    if best is None or r<best[0]: best=(r,gr)
    if best[0][0]==0: break
    import gc; gc.collect()
r=s.tout(best[1]); print("Défaut franc : échecs",s.echec,"vias",r[1],"pistes %.0f mm"%r[2]); s.ecrit()
# ---------- 2. U18 sur la carte
G=.1; X0,Y0,X1,Y1=124.025,102.012,141.,116.4      # fenêtre ; bord de carte à y=117 (0,5 mm de garde)
nx,ny=int((X1-X0)/G)+1,int((Y1-Y0)/G)+1; XX,YY=np.meshgrid(X0+np.arange(nx)*G,Y0+np.arange(ny)*G,indexing="ij")
LAY=(pcbnew.F_Cu,pcbnew.B_Cu); court=R.court
def iso(a,c): return .2 if R.iso(a,c)==.21 else R.iso(a,c)
U=F["U18"]
ANC={"1":(130.8,107.6),"2":(131.45,107.6),"4":(132.75,107.6),"5":(132.75,111.83),"6":(132.1,111.83),"7":(131.45,111.83),"8":(130.8,111.83)}  # pastilles 3x3 (commit 8e504e7)
dans=lambda x,y:X0-2<x<X1+2 and Y0-2<y<Y1+2
# stubs : segments qui partaient d'une ancienne pastille
retire=0
for t in list(b.GetTracks()):
    if t.Type()!=pcbnew.PCB_TRACE_T: continue
    for n,(x,y) in ANC.items():
        pad=[p for p in U.Pads() if p.GetNumber()==n][0]
        if court(t.GetNetname())==court(pad.GetNetname()) and any(abs(mm(q.x)-x)<.3 and abs(mm(q.y)-y)<.85 for q in(t.GetStart(),t.GetEnd())):
            b.Delete(t); retire+=1; break
print("U18 : segments retirés",retire)
def obstacles():
    O=[]
    for f in b.GetFootprints():
        for p in f.Pads():
            q=p.GetPosition()
            if not dans(mm(q.x),mm(q.y)): continue
            bb=p.GetBoundingBox(); O.append(("pad",court(p.GetNetname()),[i for i,l in enumerate(LAY) if p.IsOnLayer(l)],mm(q.x),mm(q.y),mm(bb.GetWidth())/2,mm(bb.GetHeight())/2,f.GetReference()+"."+p.GetNumber()))
    for t in b.GetTracks():
        a,c=t.GetStart(),t.GetEnd()
        if not(dans(mm(a.x),mm(a.y)) or dans(mm(c.x),mm(c.y))): continue
        if t.Type()==pcbnew.PCB_VIA_T: O.append(("via",court(t.GetNetname()),[0,1],mm(a.x),mm(a.y),mm(t.GetWidth(pcbnew.F_Cu))/2))
        elif t.GetLayer() in LAY: O.append(("seg",court(t.GetNetname()),[LAY.index(t.GetLayer())],mm(a.x),mm(a.y),mm(c.x),mm(c.y),mm(t.GetWidth())/2))
    return O
def dist(o):
    if o[0]=="pad": return np.hypot(np.maximum(abs(XX-o[3])-o[5],0),np.maximum(abs(YY-o[4])-o[6],0))
    if o[0]=="via": return np.maximum(np.hypot(XX-o[3],YY-o[4])-o[5],0)
    x1,y1,x2,y2,h=o[3:8]; L=(x2-x1)**2+(y2-y1)**2; u=np.clip(((XX-x1)*(x2-x1)+(YY-y1)*(y2-y1))/L,0,1) if L else 0
    return np.maximum(np.hypot(XX-x1-u*(x2-x1),YY-y1-u*(y2-y1))-h,0)
def relie(pad,larg,seul=None):
    net=court(pad.GetNetname()); O=obstacles(); hw=larg/2; eps=1e-4
    L=[np.ones((nx,ny),bool) for _ in(0,1)]; Wv=np.ones((nx,ny),bool); srcs={}
    for o in O:
        D=dist(o)
        if o[1]!=net:
            for l in o[2]: L[l]&=D>=iso(net,o[1])+hw-eps
            Wv&=D>=iso(net,o[1])+.3-eps
        else:
            if o[0]=="pad" and o[7].startswith("U18."): continue
            if seul and not(o[0]=="pad" and o[7]==seul): continue
            for l in o[2]:
                for i,j in np.argwhere(D<=1e-9): srcs[(l,int(i),int(j))]=0.
            if o[0]=="pad": Wv&=D>=.4        # pas de via dans une pastille
    Wv&=YY<=116.4-.3
    q=pad.GetPosition(); px,py=mm(q.x),mm(q.y); bb=pad.GetBoundingBox(); w,h=mm(bb.GetWidth())/2,mm(bb.GetHeight())/2
    but={(1,int(i),int(j)) for i,j in np.argwhere((abs(XX-px)<=max(w-hw,0)+eps)&(abs(YY-py)<=max(h-hw,0)+eps)) if L[1][i,j]}
    srcs={c:v for c,v in srcs.items() if L[c[0]][c[1],c[2]]}
    if not srcs or not but: return "rien à relier" if not srcs else "pastille inaccessible"
    bx=[c[1] for c in but]; by=[c[2] for c in but]; x1,x2,y1,y2=min(bx),max(bx),min(by),max(by)
    hh=lambda i,j:(lambda a,c:max(a,c)+.414*min(a,c))(max(x1-i,i-x2,0),max(y1-j,j-y2,0))
    gg=dict(srcs); par={}; dd={}; Q=[(v+hh(c[1],c[2]),c) for c,v in srcs.items()]; heapq.heapify(Q); fini=set()
    dirs=[(1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1),(1,-1)]
    while Q:
        f,c=heapq.heappop(Q)
        if c in fini: continue
        fini.add(c)
        if c in but:
            ch=[c]
            while c in par: c=par[c]; ch.append(c)
            break
        l,i,j=c; d0=dd.get(c); gc=gg[c]
        for k,(dx,dy) in enumerate(dirs):
            a,e=i+dx,j+dy
            if not(0<=a<nx and 0<=e<ny) or not L[l][a,e]: continue
            vir=0 if d0 is None else min((k-d0)%8,(d0-k)%8)
            if vir>2: continue
            n=(l,a,e); ng=gc+(1.414 if dx and dy else 1)+(0,1.5,8)[vir]
            if ng<gg.get(n,1e9): gg[n]=ng; par[n]=c; dd[n]=k; heapq.heappush(Q,(ng+hh(a,e),n))
        if Wv[i,j]:
            n=(1-l,i,j); ng=gc+4/G
            if ng<gg.get(n,1e9): gg[n]=ng; par[n]=c; dd.pop(n,None); heapq.heappush(Q,(ng+hh(i,j),n))
    else: return "pas de chemin"
    ch=ch[::-1]; xy=lambda c:(float(XX[c[1],c[2]]),float(YY[c[1],c[2]])); k=0; nb=0
    V=lambda x,y:pcbnew.VECTOR2I(pcbnew.FromMM(round(x,4)),pcbnew.FromMM(round(y,4)))
    while k<len(ch)-1:
        a,c=ch[k],ch[k+1]
        if a[0]!=c[0]:
            v=pcbnew.PCB_VIA(b); v.SetPosition(V(*xy(a))); v.SetWidth(pcbnew.FromMM(.6)); v.SetDrill(pcbnew.FromMM(.3)); v.SetNet(pad.GetNet()); b.Add(v); k+=1; nb+=1; continue
        dv=(c[1]-a[1],c[2]-a[2]); m=k+1
        while m<len(ch)-1 and ch[m+1][0]==a[0] and (ch[m+1][1]-ch[m][1],ch[m+1][2]-ch[m][2])==dv: m+=1
        t=pcbnew.PCB_TRACK(b); t.SetStart(V(*xy(a))); t.SetEnd(V(*xy(ch[m]))); t.SetWidth(pcbnew.FromMM(larg)); t.SetLayer(LAY[a[0]]); t.SetNet(pad.GetNet()); b.Add(t); k=m; nb+=1
    return "ok (%d objets, %.2f mm)"%(nb,larg)
for n in("6","5","8","1","2","4"):
    pad=[p for p in U.Pads() if p.GetNumber()==n][0]
    for larg in((.4,.25) if court(pad.GetNetname()) in("GND","RAIL_3V3_PRI") else (.25,)):
        r=relie(pad,larg,"C53.1" if n=="8" else None)
        if r.startswith("ok"): break
    print("U18 broche",n,pad.GetNetname(),":",r)
pcbnew.SaveBoard(dst,b,True)
