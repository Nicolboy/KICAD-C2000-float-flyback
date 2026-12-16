"""dessin.py board.json sortie.png x0 y0 x1 y1 [titre]"""
import json,sys,matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt; from matplotlib.patches import Rectangle,Circle,Polygon
o=json.load(open(sys.argv[1],encoding="utf-8")); x0,y0,x1,y1=map(float,sys.argv[3:7]); W=x1-x0; H=y1-y0; k=min(18/W,12/H); fig=plt.figure(figsize=(W*k,H*k+.5),facecolor="#14161a"); ax=fig.add_axes([0,0,1,H*k/(H*k+.5)]); ax.set_facecolor("#14161a"); ax.set_xlim(x0,x1); ax.set_ylim(y1,y0); ax.axis("off"); e=k*72
det=W<75
for l,n,p in o["zone"]:
    if l=="F.Cu" and n=="RAIL_3V3_BIAS": ax.add_patch(Polygon(p,fc="#d0605044",ec="#d06050"))
ax.add_patch(Rectangle((96,47),85,70,fill=False,ec="#e8d44d",lw=1.5))
for cou,c in(("B.Cu","#4a90d9"),("F.Cu","#e06666")):
    for a,d,f,g,w,l,n in o["seg"]:
        if l==cou: ax.plot((a,f),(d,g),color=c,lw=w*e,solid_capstyle="round",alpha=.85,zorder=2 if cou[0]=="B" else 3)
for a,d,w,h,nu,n,l in o["pads"]:
    ax.add_patch(Rectangle((a,d),w,h,fc="#c9a227" if "F.Cu" in l else "#3d6f9e",ec="none",zorder=4))
    if det and x0<a<x1 and y0<d<y1: ax.text(a+w/2,d+h/2,nu+("\n"+n[:13] if not n.startswith("unconn") else ""),ha="center",va="center",fontsize=max(3.5,e*.055),color="black",zorder=6)
for a,d,w,h,n in o["via"]: ax.add_patch(Circle((a,d),w/2,fc={"GND":"#7fbf7f","GND_CTRL":"#7fbf7f"}.get(n,"#d9d9d9"),zorder=5)); ax.add_patch(Circle((a,d),h/2,fc="#14161a",zorder=5))
for r,v,a,d,w,h,l in o["cy"]:
    if not(x0<a<x1 and y0<d<y1): continue
    ax.add_patch(Rectangle((a,d),w,h,fill=False,ec="#777",lw=.6,ls="-" if l[0]=="F" else ":",zorder=4)); ax.text(a+w/2,d-.12 if det else d+h/2,r+(" "+v if det else ""),ha="center",va="bottom" if det else "center",fontsize=max(4,e*.07),color="white",zorder=7)
if len(sys.argv)>7: fig.text(.5,.985,sys.argv[7],color="white",ha="center",va="top",fontsize=13)
fig.savefig(sys.argv[2],dpi=110,facecolor=fig.get_facecolor())
