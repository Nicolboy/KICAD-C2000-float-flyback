"""coud.py carte.json carte sortie pas : vias de couture GND, GND_CTRL, VOUT_N sur grille, loin de tout autre cuivre"""
import sys,json,math,pcbnew; from outil import *
d=json.load(open(sys.argv[1])); b=pcbnew.LoadBoard(sys.argv[2]); pas=float(sys.argv[4]); N=nets_courts(b)
def dseg(x,y,a,e): dx,dy=e[0]-a[0],e[1]-a[1]; l=dx*dx+dy*dy; t=0 if l==0 else max(0,min(1,((x-a[0])*dx+(y-a[1])*dy)/l)); return math.hypot(x-a[0]-t*dx,y-a[1]-t*dy)
def dans(x,y,c): 
    r=False
    for (x0,y0),(x1,y1) in zip(c,c[1:]+c[:1]):
        if (y0>y)!=(y1>y) and x<(x1-x0)*(y-y0)/(y1-y0)+x0: r=not r
    return r
Z={}
for z in d["zone"]:
    if not z["rule"]:
        for o in z["fill"]: Z.setdefault((z["net"],z["L"]),[]).append(o)
k={}; tot=0
for net,co in (("GND",(0,1,3)),("GND_CTRL",(0,1,3)),("VOUT_N",(0,1,3))):
    x=96+pas/2
    while x<200:
        y=40+pas/2
        while y<142:
            bon=None
            for ddx,ddy in [(0,0)]+[(i*.5,j*.5) for i in range(-3,4) for j in range(-3,4)]:
                px,py=x+ddx,y+ddy; ok=True
                for l in co:
                    if not any(dans(px,py,o[0]) and not any(dans(px,py,h) for h in o[1:]) and min(dseg(px,py,p,q) for r in o for p,q in zip(r,r[1:]+r[:1]))>.42 for o in Z.get((net,l),[])): ok=False; break
                if not ok: continue
                if any(p["bb"][0]-.55<px<p["bb"][2]+.55 and p["bb"][1]-.55<py<p["bb"][3]+.55 for p in d["pads"]): continue
                if any(math.hypot(px-v["x"],py-v["y"])<1.1 for v in d["via"]): continue
                if any(t["net"]!=net and dseg(px,py,t["a"],t["b"])<t["w"]/2+.55 for t in d["trk"]): continue
                bon=(px,py); break
            if bon: v=pcbnew.PCB_VIA(b); v.SetPosition(V(*bon)); v.SetWidth(600000); v.SetDrill(300000); v.SetNetCode(N[net]); b.Add(v); k[net]=k.get(net,0)+1
            y+=pas
        x+=pas
pcbnew.SaveBoard(sys.argv[3],b,True); print("couture",k)
