"""voir.py plan.json sortie.png [x0 y0 x1 y1] [couches 0123] : dessin sombre, une couleur par net important, une vue par couche demandée"""
import sys,json,math,colorsys,hashlib,matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt; from matplotlib.patches import Polygon,Circle,Rectangle; from matplotlib.collections import PatchCollection
d=json.load(open(sys.argv[1])); X=[float(v) for v in sys.argv[3:7]] if len(sys.argv)>6 else None; LL=sys.argv[7] if len(sys.argv)>7 else "03"; REF=len(sys.argv)<=8
K={"GND":"#5b6470","GND_CTRL":"#7a6a50","RAIL_3V3_PRI":"#e0663c","VOUT_N":"#2f6f8f","VOUT_P":"#b03a6a","VIN":"#c0392b","RAIL_8V25":"#c79a2b","3V3_ISO":"#d2694f","RAIL_3V3_SEC":"#d98a5f"}
def col(n):
    if n in K: return K[n]
    if not n: return "#444b55"
    h=int(hashlib.md5(n.encode()).hexdigest()[:6],16)/0xffffff; return colorsys.hsv_to_rgb(h,.55,.95)
if not X: xs=[v for f in d["fp"] for v in (f["cy"][0],f["cy"][2])]; ys=[v for f in d["fp"] for v in (f["cy"][1],f["cy"][3])]; X=[min(xs)-2,min(ys)-2,max(xs)+2,max(ys)+2]
W,H=X[2]-X[0],X[3]-X[1]; n=len(LL); k=min(26/(W*(n if W<H*1.6 else 1)),20/H); cols=n if W<H*1.6 else 1; rows=n//cols
fig,ax=plt.subplots(rows,cols,figsize=(max(W*k*cols,5),max(H*k*rows,4)),squeeze=False,facecolor="#14171c"); s=k
for x,l in zip(ax.flat,map(int,LL)):
    x.set_facecolor("#14171c")
    for z in d["zone"]:
        if z["L"]==l:
            for o in z["fill"]: x.add_patch(Polygon(o[0],color=col(z["net"]),alpha=.28,lw=0,zorder=1))
            if z["rule"]:
                for o in z["out"]: x.add_patch(Polygon(o[0],fill=False,ec="#d4d",ls="--",lw=.8,zorder=2))
    for t in d["trk"]:
        if t["L"]==l: x.plot([t["a"][0],t["b"][0]],[t["a"][1],t["b"][1]],color=col(t["net"]),lw=t["w"]*s*72,solid_capstyle="round",zorder=4)
    for p in d["pads"]:
        if l in p["L"]:
            for o in p["po"]: x.add_patch(Polygon(o[0],color=col(p["net"]),alpha=.9,lw=0,zorder=3))
            if s*(p["bb"][2]-p["bb"][0])*72>18 and X[0]<p["x"]<X[2] and X[1]<p["y"]<X[3]: x.text(p["x"],p["y"],p["n"]+"\n"+p["net"].split("/")[-1][:12],fontsize=max(3,min(6,s*4)),ha="center",va="center",color="#0b0d10",zorder=8)
        if p["h"]: x.add_patch(Circle((p["x"],p["y"]),p["h"]/2,color="#14171c",zorder=5))
    for v in d["via"]: x.add_patch(Circle((v["x"],v["y"]),v["d"]/2,color=col(v["net"]),ec="#fff",lw=.3,zorder=6)); x.add_patch(Circle((v["x"],v["y"]),v["h"]/2,color="#111",zorder=6))
    for f in d["fp"]:
        side=3 if f["b"] else 0
        if side==l or l in (1,2):
            c=f["cy"]; x.add_patch(Rectangle((c[0],c[1]),c[2]-c[0],c[3]-c[1],fill=False,ec="#7b8696",lw=.5,zorder=5))
            if REF and X[0]<c[0]<X[2] and X[1]<c[1]<X[3]: x.text((c[0]+c[2])/2,(c[1]+c[3])/2,f["r"],color="#fff",fontsize=max(5,min(11,s*9)),ha="center",va="center",zorder=9)
    for e in d["edge"]: x.plot([e[0],e[2]],[e[1],e[3]],color="#ffd84d",lw=1.2,zorder=7)
    x.set_xlim(X[0],X[2]); x.set_ylim(X[3],X[1]); x.set_aspect("equal"); x.tick_params(colors="#778",labelsize=7); x.set_title("F.Cu In1 In2 B.Cu".split()[l],color="#ddd",fontsize=9)
plt.tight_layout(); plt.savefig(sys.argv[2],dpi=72*1.1,facecolor="#14171c")
