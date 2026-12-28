"""tp.py plan.json sortie.json : cherche la place des points de test sur F.Cu, au plus près de l'ancre, avec une piste courte à 0, 45 ou 90°"""
import json,sys,math
import numpy as np; from scipy.ndimage import distance_transform_edt as edt; from PIL import Image,ImageDraw
K=20                                        # pixels par mm
class G:
    """forme : polygone, ou segment épais (a, b, demi-largeur)"""
    def __init__(z,poly=None,seg=None): z.p,z.s=poly,seg
    def peint(z,dr,ox,oy):
        f=lambda q:((q[0]-ox)*K,(q[1]-oy)*K)
        if z.p: dr.polygon([f(q) for q in z.p],fill=1,outline=1)
        else:
            a,b,r=z.s; A,B_=f(a),f(b); dr.line([A,B_],fill=1,width=max(1,int(round(2*r*K))))
            for q in(A,B_): dr.ellipse([q[0]-r*K,q[1]-r*K,q[0]+r*K,q[1]+r*K],fill=1)
Polygon=lambda o:G(poly=o); LineS=lambda a,b,r:G(seg=(a,b,r)); Disque=lambda x,y,r:G(seg=((x,y),(x,y),r)); box=lambda a,b,c_,d_:G(poly=[(a,b),(c_,b),(c_,d_),(a,d_)])
d=json.load(open(sys.argv[1])); W=.25
HV={"V_HT_OUT","HV_BIAS","HV80_IN","VOUT_P","VOUT_N","HV_BIAS_OUT","HV_BIAS_RECT","BIAS_SW_SEC","Net-(D13-A)","Net-(R68-Pad2)"}; c=lambda n:n.split("/")[-1]
cls={}; 
for p in d["pads"]: cls[c(p["net"])]=p["cls"]
def ecart(a,b):
    if "CTRL" in cls.get(a,"") or "CTRL" in cls.get(b,""):
        if not("CTRL" in cls.get(a,"") and "CTRL" in cls.get(b,"")): return 3.65
    return 1.15 if (a in HV)!=(b in HV) else .22
F,B=[],[]                       # (géométrie, net)
for p in d["pads"]:
    for o in p["po"]:
        g=Polygon(o[0])
        if 0 in p["L"]: F.append((g,c(p["net"])))
        if 3 in p["L"]: B.append((g,c(p["net"])))
for t in d["trk"]:
    g=LineS(t["a"],t["b"],t["w"]/2)
    if t["L"]==0: F.append((g,c(t["net"])))
    if t["L"]==3: B.append((g,c(t["net"])))
for v in d["via"]: g=Disque(v["x"],v["y"],v["d"]/2); F.append((g,c(v["net"]))); B.append((g,c(v["net"])))
for z in d["zone"]:
    if z["L"]==0 and not z["rule"] and c(z["net"]) not in("GND","GND_CTRL"):
        for o in z["fill"]: F.append((Polygon(o[0]),c(z["net"])))
    if z["rule"]:
        for o in z["out"]: F.append((Polygon(o[0]),"INTERDIT")); B.append((Polygon(o[0]),"INTERDIT"))
CY=[(box(*f["cy"]),f["r"]) for f in d["fp"] if not f["b"]]; POS={f["r"]:(f["x"],f["y"]) for f in d["fp"]}
bord=[min(min(e[0],e[2]) for e in d["edge"]),min(min(e[1],e[3]) for e in d["edge"]),max(max(e[0],e[2]) for e in d["edge"]),max(max(e[1],e[3]) for e in d["edge"])]
def champ(L,n,ox,oy,N):
    """marge restante (mm) jusqu'à la distance exigée, en chaque pixel ; négatif = interdit"""
    par={}
    for g,m in L:
        if m!=n: par.setdefault(ecart(n,m),[]).append(g)
    M=np.full((N,N),99.)
    for e,gs in par.items():
        im=Image.new("L",(N,N)); dr=ImageDraw.Draw(im)
        for g in gs: g.peint(dr,ox,oy)
        a=np.asarray(im)
        if a.any(): M=np.minimum(M,edt(a==0)/K-e-.03)
    return M
def chemins(a,q):
    dx,dy=q[0]-a[0],q[1]-a[1]; k=min(abs(dx),abs(dy)); sx,sy=(1 if dx>0 else -1),(1 if dy>0 else -1)
    if k<.02 or abs(abs(dx)-abs(dy))<.02: yield [a,q]; return
    yield [a,(a[0]+sx*k,a[1]+sy*k),q]; yield [a,(q[0]-sx*k,q[1]-sy*k),q]
TP=[(33,"PWM_PRI_OUT","U1",1.0),(34,"Q_TRIP","U1",1.0),(7,"GATE_Q1","U1",1.5),(35,"~{FAULT}","U13",1.0),(36,"~{PRE_REG}","U26",1.0),(37,"~{PRE}","U26",1.0),(32,"~{PRE_OCP}","U13",1.0),
    (29,"ISNS_AMP_P","U14",1.0),(30,"ISNS_AMP","U14",1.0),(31,"COMP","U16",1.0),(28,"I_CONSIGNE","U2",1.0),(38,"OCP_PREC","U24",1.0),(23,"BIAS_GATE","Q8",1.5),(24,"BIAS_SW_PRI","Q8",1.5),(25,"BIAS_SW_SEC","D12",1.5),(26,"BIAS_SENSE","U11",1.5),(27,"VREF_ADC","J4",1.5)]
out=[]; FIXE={33:(183.5,101.1)}
for num,net,anc,D in TP:
    ax,ay=POS[anc]; R=14; r=D/2; mc=.1 if D==1 else .5; best=None
    if num==7:   # déplacement de TP7 : sa pastille et son contour actuels s'effacent
        CY=[q for q in CY if q[1]!="TP7"]; d["pads"]=[p for p in d["pads"] if p["r"]!="TP7"]
    ox,oy=ax-R-4,ay-R-4; N=int(2*(R+4)*K); MF=champ(F,net,ox,oy,N); MV=np.minimum(MF,champ(B,net,ox,oy,N))
    im=Image.new("L",(N,N)); dr=ImageDraw.Draw(im); [g.peint(dr,ox,oy) for g,k in CY]; MC=edt(np.asarray(im)==0)/K
    px=lambda q:(min(N-1,max(0,int((q[1]-oy)*K))),min(N-1,max(0,int((q[0]-ox)*K))))
    def libre(ch):
        for a,b in zip(ch,ch[1:]):
            n=max(2,int(math.dist(a,b)*K))
            for i in range(n+1):
                if MF[px((a[0]+(b[0]-a[0])*i/n,a[1]+(b[1]-a[1])*i/n))]<W/2: return False
        return True
    CI=[(p["x"],p["y"],0) for p in d["pads"] if c(p["net"])==net and 0 in p["L"]]+[(v["x"],v["y"],0) for v in d["via"] if c(v["net"])==net]
    for t in d["trk"]:
        if c(t["net"])!=net: continue
        L=math.dist(t["a"],t["b"]); n=max(1,int(L/.5))
        for i in range(n+1):
            q=(t["a"][0]+(t["b"][0]-t["a"][0])*i/n,t["a"][1]+(t["b"][1]-t["a"][1])*i/n)
            if t["L"]==0: CI.append((*q,0))
            elif t["L"]==3 and MV[px(q)]>=.3: CI.append((*q,1))
    CI=[q for q in CI if math.dist(q[:2],(ax,ay))<R]
    cand=[]
    for i in range(int(-R*5),int(R*5)+1):
        for j in range(int(-R*5),int(R*5)+1):
            x,y=round(ax,1)+i*.2,round(ay,1)+j*.2
            if not(bord[0]+1.2+r<x<bord[2]-1.2-r and bord[1]+1.2+r<y<bord[3]-1.2-r): continue
            if num in FIXE and (i or j): continue
            if num in FIXE: x,y=FIXE[num]
            dd=math.dist((x,y),(ax,ay))
            for q in CI:
                l=math.dist((x,y),q[:2])
                if l<8 and (not q[2] or l>r+.4): cand.append((dd+1.2*l+2.5*q[2],x,y,q))
    cand.sort(key=lambda k:k[0]); vu={}
    for co,x,y,q in cand:
        if (x,y) not in vu: vu[(x,y)]=MF[px((x,y))]<r or MC[px((x,y))]<r+mc+(-.06 if num in(7,33) else .03)
        if vu[(x,y)]: continue
        for ch in chemins((x,y),(q[0],q[1])):
            if libre(ch): best=(co,x,y,q,ch); break
        if best: break
    if not best:
        print("ÉCHEC",num,net); 
        if num in FIXE: x,y=FIXE[num]; print("   marge cuivre %.2f, contour %.2f"%(MF[px((x,y))]-r,MC[px((x,y))]-r))
        else:
            q=np.argwhere((MF>=r)&(MC>=r+mc-.06)); q=sorted(((math.dist((ox+j/K,oy+i/K),(ax,ay)),round(ox+j/K,2),round(oy+i/K,2)) for i,j in q[::7])); print("   places libres les plus proches",[k for k in q[:60:12]])
        continue
    co,x,y,q,ch=best; print("TP%d %s : (%.1f, %.1f), %.1f mm de %s, piste %.1f mm%s"%(num,net,x,y,math.dist((x,y),(ax,ay)),anc,sum(math.dist(a,b) for a,b in zip(ch,ch[1:]))," + via" if q[2] else ""))
    out.append(dict(n=num,net=net,x=x,y=y,d=D,ch=ch,via=q[2])); F.append((Disque(x,y,r),net)); F.extend((LineS(a,b,W/2),net) for a,b in zip(ch,ch[1:])); CY.append((Disque(x,y,r+mc),"TP%d"%num))
    if q[2]: F.append((Disque(q[0],q[1],.3),net)); B.append((Disque(q[0],q[1],.3),net))
json.dump(out,open(sys.argv[2],"w"))
