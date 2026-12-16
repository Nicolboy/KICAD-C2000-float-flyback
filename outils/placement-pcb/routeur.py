"""Place les blocs autour de la carte puis route chaque bloc (grille 0,1 mm, 2 couches). Usage : routeur.py entree sortie [bloc...]"""
import pcbnew,sys,math,heapq,json,random
import numpy as np
import os; S=os.path.dirname(os.path.abspath(__file__))+"/"; sys.path.insert(0,S)
from blocs_pcb import B
src,dst=sys.argv[1:3]; choix=sys.argv[3:] or list(B)
b=pcbnew.LoadBoard(src); mm=pcbnew.ToMM; V=lambda x,y: pcbnew.VECTOR2I(pcbnew.FromMM(round(float(x),4)),pcbnew.FromMM(round(float(y),4)))
F={f.GetReference():f for f in b.GetFootprints()}; court=lambda n:n.split("/")[-1] if n.startswith("/") else n
CTRL={"3V3_ISO","GND_CTRL","PWM_consigne","VREF_ADC","REF_U7","REF_U9","REF_U11","REF_U22"}
HT={"HV_BIAS_RECT","HV_BIAS_OUT","BIAS_SW_SEC","Net-(D13-A)","Net-(R68-Pad2)"}
PLAN={"GND","GND_CTRL","RAIL_3V3_PRI","3V3_ISO"}
G=.1; VR,VD=.3,.3
def iso(a,c):
    if a==c: return 0
    if c.startswith("unconnected") or a.startswith("unconnected"): return .21
    if (a in CTRL)!=(c in CTRL): return 4.02
    if (a in HT)!=(c in HT): return 1.12
    if a in HT: return .3
    return .21
class Bloc:
    def __init__(s,nom,d):
        s.nom=nom; s.d=d; ox,oy=d["o"]; s.pads=[]; s.seg=[]; s.via=[]; s.echec=[]
        for r,(x,y,rot) in d["P"].items():
            f=F[r]; f.SetOrientationDegrees(rot); f.SetPosition(V(ox+x,oy+y))
            for p in f.Pads():
                if p.GetNumber(): 
                    q=p.GetPosition(); bb=p.GetBoundingBox(); s.pads.append(dict(id=r+"."+p.GetNumber(),net=court(p.GetNetname()),full=p.GetNetname(),x=mm(q.x),y=mm(q.y),w=mm(bb.GetWidth())/2,h=mm(bb.GetHeight())/2,tht=p.GetAttribute()==pcbnew.PAD_ATTRIB_PTH))
        s.x0=min(p["x"]-p["w"] for p in s.pads)-3; s.y0=min(p["y"]-p["h"] for p in s.pads)-3
        s.nx=int((max(p["x"]+p["w"] for p in s.pads)+3-s.x0)/G)+1; s.ny=int((max(p["y"]+p["h"] for p in s.pads)+3-s.y0)/G)+1
        s.X,s.Y=np.meshgrid(s.x0+np.arange(s.nx)*G,s.y0+np.arange(s.ny)*G,indexing="ij")
    def dr(s,p): return np.hypot(np.maximum(abs(s.X-p["x"])-p["w"],0),np.maximum(abs(s.Y-p["y"])-p["h"],0))
    def ds(s,t):
        x1,y1,x2,y2=t[:4]; L=(x2-x1)**2+(y2-y1)**2; u=np.clip(((s.X-x1)*(x2-x1)+(s.Y-y1)*(y2-y1))/L,0,1) if L else 0
        return np.hypot(s.X-x1-u*(x2-x1),s.Y-y1-u*(y2-y1))
    def libre(s,net,hw,via=False):
        ok=[np.ones((s.nx,s.ny),bool) for _ in(0,1)]
        for p in s.pads:
            if p["net"]!=net:
                m=s.dr(p)>=iso(net,p["net"])+hw; ok[0]&=m
                if p["tht"]: ok[1]&=m
            elif via: ok[0]&=s.dr(p)>=VR+.1   # pas de via dans la pastille
        for t in s.seg:
            if t[6]!=net: ok[t[5]]&=s.ds(t)>=iso(net,t[6])+hw+t[4]/2
        for x,y,n in s.via:
            d=np.hypot(s.X-x,s.Y-y)
            m=d>=(iso(net,n)+hw+VR if n!=net else (VD+.26 if via else 0)); ok[0]&=m; ok[1]&=m
        return ok
    def cell(s,x,y): return int(round((x-s.x0)/G)),int(round((y-s.y0)/G))
    def fanout(s,p,larg):
        net=p["net"]; ok=s.libre(net,VR,True); ok=ok[0]&ok[1]; D=s.dr(p); lt=s.libre(net,larg/2)[0]
        loin=np.full_like(D,9.)
        for q in s.pads:
            if q is not p: loin=np.minimum(loin,s.dr(q))
        for i in range(s.d.get("nv",{}).get(p["id"],1)):
            c=ok&(D<=1.0); cout=D*1.5-np.minimum(loin,1.2)*.8+.15*np.minimum(abs(s.X-p["x"]),abs(s.Y-p["y"])); cout=np.where(c,cout,99)
            fait=False
            for k in np.argsort(cout,axis=None)[:600]:
                a,e=np.unravel_index(k,cout.shape)
                if cout[a,e]>=99: break
                x,y=s.X[a,e],s.Y[a,e]; px=min(max(x,p["x"]-max(p["w"]-larg/2,0)),p["x"]+max(p["w"]-larg/2,0)); py=min(max(y,p["y"]-max(p["h"]-larg/2,0)),p["y"]+max(p["h"]-larg/2,0))
                n=max(2,int(math.hypot(x-px,y-py)/.05)); 
                if all(lt[s.cell(px+(x-px)*j/n,py+(y-py)*j/n)] for j in range(n//3,n+1)):
                    s.via.append((x,y,net)); s.seg.append((px,py,x,y,larg,0,net)); ok&=np.hypot(s.X-x,s.Y-y)>=.75; fait=True; break
            if not fait: s.echec.append(("via",p["id"]))
    def astar(s,net,larg,src,but,cvia=4.):
        hw=larg/2; L=s.libre(net,hw); W=s.libre(net,VR,True); W=W[0]&W[1]
        but={c for c in but if L[c[0]][c[1],c[2]]}; src={c:v for c,v in src.items() if L[c[0]][c[1],c[2]]}
        if not but or not src: return None
        bx=[c[1] for c in but]; by=[c[2] for c in but]; x1,x2,y1,y2=min(bx),max(bx),min(by),max(by)
        h=lambda i,j:(lambda a,c:max(a,c)+.414*min(a,c))(max(x1-i,i-x2,0),max(y1-j,j-y2,0))
        g={}; par={}; Q=[]
        for c,v in src.items(): g[c]=v; heapq.heappush(Q,(v+h(c[1],c[2]),c))
        fini=set(); dirs=[(1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1),(1,-1)]; dd={}
        while Q:
            f,c=heapq.heappop(Q)
            if c in fini: continue
            fini.add(c)
            if c in but:
                ch=[c]
                while c in par: c=par[c]; ch.append(c)
                return ch[::-1]
            l,i,j=c; d=dd.get(c); gc=g[c]
            for k,(dx,dy) in enumerate(dirs):
                a,e=i+dx,j+dy
                if not(0<=a<s.nx and 0<=e<s.ny) or not L[l][a,e]: continue
                vir=0 if d is None else min((k-d)%8,(d-k)%8)
                if vir>2: continue
                n=(l,a,e); ng=gc+(1.414 if dx and dy else 1)*(1.0 if l==0 else 1.1)+(0,.8,4)[vir]
                if ng<g.get(n,1e9): g[n]=ng; par[n]=c; dd[n]=k; heapq.heappush(Q,(ng+h(a,e),n))
            if W[i,j]:
                n=(1-l,i,j); ng=gc+cvia/G
                if ng<g.get(n,1e9): g[n]=ng; par[n]=c; dd.pop(n,None); heapq.heappush(Q,(ng+h(i,j),n))
        return None
    def cellules(s,p):
        r=.04; m=(abs(s.X-p["x"])<=max(p["w"]-r-.08,.06))&(abs(s.Y-p["y"])<=max(p["h"]-r-.08,.06)); out={}
        for i,j in np.argwhere(m):
            c=3*math.hypot(s.X[i,j]-p["x"],s.Y[i,j]-p["y"])/G*.4; out[(0,int(i),int(j))]=c
            if p["tht"]: out[(1,int(i),int(j))]=c
        return out
    def pose(s,ch,net,larg):
        xy=lambda c:(s.X[c[1],c[2]],s.Y[c[1],c[2]]); k=0
        while k<len(ch)-1:
            a,c=ch[k],ch[k+1]
            if a[0]!=c[0]: s.via.append((*xy(a),net)); k+=1; continue
            d=(c[1]-a[1],c[2]-a[2]); m=k+1
            while m<len(ch)-1 and ch[m+1][0]==a[0] and (ch[m+1][1]-ch[m][1],ch[m+1][2]-ch[m][2])==d: m+=1
            s.seg.append((*xy(a),*xy(ch[m]),larg,a[0],net)); k=m
    def route(s,net,larg,ids=None):
        P=[p for p in s.pads if p["net"]==net and (ids is None or p["id"] in ids)]
        if len(P)<2: return
        fait=dict(s.cellules(P[0])); rest=P[1:]
        while rest:
            # pastille la plus proche du cuivre déjà posé
            rest.sort(key=lambda p:min(math.hypot(s.X[c[1],c[2]]-p["x"],s.Y[c[1],c[2]]-p["y"]) for c in fait))
            p=rest.pop(0); ch=None
            for w in dict.fromkeys((larg,min(larg,.5),min(larg,.4),min(larg,.25))):
                ch=s.astar(net,w,fait,s.cellules(p))
                if ch: break
            if not ch: s.echec.append((net,p["id"])); continue
            s.pose(ch,net,w); fait.update({c:0. for c in ch}); fait.update(s.cellules(p))
    def tout(s,graine=0):
        s.seg=[]; s.via=[]; s.echec=[]; rnd=random.Random(graine); ordre=list(s.d["R"])
        if graine and len(ordre)>1:
            for _ in range(graine%4+1):
                i=rnd.randrange(len(ordre)); ordre.insert(rnd.randrange(len(ordre)+1),ordre.pop(i))
        for a,c,w in s.d.get("liens",[]):
            s.route(next(p["net"] for p in s.pads if p["id"]==a),w,{a,c})
        # broche d'alimentation d'un CI reliée d'abord à son condensateur
        for net in("RAIL_3V3_PRI","3V3_ISO"):
            caps=[p for p in s.pads if p["net"]==net and p["id"][0]=="C"]; pris={}
            for q in [p for p in s.pads if p["net"]==net and p["id"][0]!="C"]:
                if caps:
                    c=min(caps,key=lambda c:math.hypot(c["x"]-q["x"],c["y"]-q["y"])); s.route(net,.4,{q["id"],c["id"]})
        for p in s.pads:
            if p["net"] in PLAN and not p["tht"] and (p["net"] in("GND","GND_CTRL") or p["id"][0]=="C"): s.fanout(p,.5 if min(p["w"],p["h"])>.29 else .4)
        for n,w in ordre: s.route(n,w)
        return (len(s.echec),len(s.via),sum(math.hypot(t[2]-t[0],t[3]-t[1]) for t in s.seg))
    def ecrit(s):
        g=pcbnew.PCB_GROUP(b); g.SetName(s.nom); b.Add(g)
        for r in s.d["P"]: g.AddItem(F[r])
        noms={p["net"]:p["full"] for p in s.pads}
        for x1,y1,x2,y2,w,l,n in s.seg:
            if math.hypot(x2-x1,y2-y1)<1e-6: continue
            t=pcbnew.PCB_TRACK(b); t.SetStart(V(x1,y1)); t.SetEnd(V(x2,y2)); t.SetWidth(pcbnew.FromMM(w)); t.SetLayer((pcbnew.F_Cu,pcbnew.B_Cu)[l]); t.SetNet(b.FindNet(noms[n])); b.Add(t); g.AddItem(t)
        for x,y,n in s.via:
            v=pcbnew.PCB_VIA(b); v.SetPosition(V(x,y)); v.SetWidth(pcbnew.FromMM(.6)); v.SetDrill(pcbnew.FromMM(.3)); v.SetNet(b.FindNet(noms[n])); b.Add(v); g.AddItem(v)
        if "zone" in s.d:
            n,x1,y1,x2,y2=s.d["zone"]; ox,oy=s.d["o"]; z=pcbnew.ZONE(b); z.SetLayer(pcbnew.F_Cu); z.SetNet(b.FindNet(n)); o=z.Outline(); o.NewOutline()
            for x,y in((x1,y1),(x2,y1),(x2,y2),(x1,y2)): o.Append(pcbnew.FromMM(ox+x),pcbnew.FromMM(oy+y))
            z.SetLocalClearance(pcbnew.FromMM(.3)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL); z.SetMinThickness(pcbnew.FromMM(.25)); z.SetZoneName("cuivre thermique Reg4"); b.Add(z); g.AddItem(z)
if __name__=="__main__":
    for nom in choix:
        if nom=='Trou': F['H3'].SetPosition(V(*B[nom]['o'])); continue
        s=Bloc(nom,B[nom]); best=None
        for gr in range(13):
            r=s.tout(gr)
            if best is None or r<best[0]: best=(r,gr)
            if gr>=4 and best[0][0]==0: break
        r=s.tout(best[1]); print(nom,"échecs",s.echec,"vias",r[1],"pistes %.0f mm"%r[2],"essai",best[1],flush=True); s.ecrit()
    pcbnew.SaveBoard(dst,b,True)
