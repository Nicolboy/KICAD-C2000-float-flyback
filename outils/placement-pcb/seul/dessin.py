"""dessin.py bloc.txt sortie.png titre=resultat.txt ... : dessin sombre, un cadre par résultat."""
import sys,math,matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt; from matplotlib.patches import Rectangle,Circle
PARTS,PADS,cur={}, [], None
for l in open(sys.argv[1],encoding="utf-8"):
    t=l.split()
    if t[0]=="part": cur=t[1]; PARTS[cur]=[float(v) for v in t[5:9]]
    elif t[0]=="pad": PADS.append((cur,t[1],t[2],*map(float,t[3:7])))
C={"GND":"#6b7280","RAIL_3V3_PRI":"#e0663c","SOMME_REG":"#3ddc84","I_CONSIGNE":"#4aa8ff","V_RAMPE":"#f2c14e","RAMPE_RAZ":"#ff5d73","REG_TRIP":"#c07bff","PWM_PRI_OUT":"#ff9f43","~{PRE_REG}":"#7fd1c7"}
col=lambda n:C.get(n,"#a9b4c4"); A=[a.split("=",1) for a in sys.argv[3:]]
fig,ax=plt.subplots(1,len(A),figsize=(float(__import__('os').environ.get('LARGE','11'))*len(A),10),squeeze=False,facecolor="#14171c")
for x,(titre,f) in zip(ax[0],A):
    x.set_facecolor("#14171c"); L=[l.split() for l in open(f,encoding="utf-8")]
    for t in L:
        if t[0]=="piste":
            P=[tuple(map(float,q.split(","))) for q in t[3:]]
            for a,b in zip(P,P[1:]):
                d=math.hypot(b[0]-a[0],b[1]-a[1]); w=float(t[2])/2
                if d: nx,ny=-(b[1]-a[1])/d*w,(b[0]-a[0])/d*w; x.fill([a[0]+nx,b[0]+nx,b[0]-nx,a[0]-nx],[a[1]+ny,b[1]+ny,b[1]-ny,a[1]-ny],color=col(t[1]),zorder=3,lw=0)
                for q in (a,b): x.add_patch(Circle(q,w,color=col(t[1]),zorder=3,lw=0))
        if t[0]=="part":
            r,px,py,an=t[1],float(t[2]),float(t[3]),int(t[4]); c,s=[(1,0),(0,1),(-1,0),(0,-1)][an//90%4]; R=lambda u,v:(px+u*c+v*s,py-u*s+v*c)
            k=PARTS[r]; p,q=R(k[0],k[1]),R(k[2],k[3]); x.add_patch(Rectangle((min(p[0],q[0]),min(p[1],q[1])),abs(p[0]-q[0]),abs(p[1]-q[1]),fill=False,ec="#4b5563",lw=.8,zorder=1))
            for z in PADS:
                if z[0]==r:
                    u,v=R(z[3],z[4]); hx,hy=(z[5],z[6]) if c else (z[6],z[5]); x.add_patch(Rectangle((u-hx,v-hy),2*hx,2*hy,color=col(z[2]),alpha=.8,zorder=2,lw=0))
                    x.text(u,v,"" if z[2].startswith("NC") else z[2].replace("RAIL_3V3_PRI","3V3").replace("_","\n",1) if len(z[2])>5 else z[2],color="#0b0d10",fontsize=5.5,ha="center",va="center",zorder=6,weight="bold")
    for t in L:
        if t[0]=="via": x.add_patch(Circle((float(t[2]),float(t[3])),.3,color="#d7dde6",zorder=5,lw=0)); x.add_patch(Circle((float(t[2]),float(t[3])),.15,color=col(t[1]),zorder=5,lw=0))
        if t[0]=="ref": x.text(float(t[2]),float(t[3]),t[1],color="#f3f4f6",fontsize=11,ha="center",va="center",zorder=7)
    x.set_aspect("equal"); x.autoscale(); x.invert_yaxis(); x.tick_params(colors="#6b7280"); x.grid(color="#222831",lw=.5); x.set_title(titre+"\n"+L[0][0].strip("#")+" ".join(L[0][1:]),color="#e5e7eb",fontsize=9)
plt.tight_layout(); plt.savefig(sys.argv[2],dpi=90,facecolor="#14171c")
