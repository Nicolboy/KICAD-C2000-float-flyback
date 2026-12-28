"""serig.py entree.kicad_pcb sortie.kicad_pcb : retire les références de la sérigraphie, nomme les points de test.
Chaque nom est posé au plus près de son point, hors pastilles, dessins, composants voisins et autres noms."""
import pcbnew,sys,numpy as np
b=pcbnew.LoadBoard(sys.argv[1]); S=pcbnew.F_SilkS; REN={"TP24":"BIAS_PRI","TP25":"BIAS_SEC"}; TOUS="--tous" in sys.argv
box=lambda B:(B.GetLeft()/1e6,B.GetTop()/1e6,B.GetRight()/1e6,B.GetBottom()/1e6)
F={p.GetReference():p for p in b.GetFootprints()}; nomme=[r for r in F if (r.startswith("TP") or r=="J4") and (TOUS or not F[r].Value().IsVisible())]
for r,v in REN.items(): F[r].SetValue(v)
for r,p in F.items():
    p.Reference().SetVisible(False)
    if r.startswith("TP") or r=="J4": p.Value().SetVisible(True)
dur=[]; corps=[]; vias=[]; tps={r:(F[r].GetPosition().x/1e6,F[r].GetPosition().y/1e6) for r in F if r.startswith("TP") or r=="J4"}
for r,p in F.items():
    for q in p.Pads():
        if q.IsOnLayer(pcbnew.F_Cu) or q.IsOnLayer(pcbnew.F_Mask): dur.append((*box(q.GetBoundingBox()),.15))
    for d in p.GraphicalItems():
        if d.GetLayer()==S and not hasattr(d,"GetText"): dur.append((*box(d.GetBoundingBox()),.12)) if d.GetClass()!="PCB_SHAPE" or d.GetShape()!=pcbnew.SHAPE_T_CIRCLE or d.GetRadius()<3e6 else None
        elif hasattr(d,"GetText") and d.GetLayer()==S and d.IsVisible(): dur.append((*box(d.GetBoundingBox()),.15))
    if not r.startswith("TP"):
        c=p.GetCourtyard(pcbnew.F_CrtYd)
        if c.OutlineCount(): B=c.BBox(); corps.append((*box(B),0.))
    v=p.Value()
    if v.IsVisible() and v.GetLayer()==S and r not in nomme: dur.append((*box(v.GetBoundingBox()),.2))
for d in b.GetDrawings():
    if hasattr(d,"GetText") and d.GetLayer()==S and d.GetText(): dur.append((*box(d.GetBoundingBox()),.3))
for t in b.GetTracks():
    if t.GetClass()=="PCB_VIA": q=t.GetPosition(); vias.append((q.x/1e6-.3,q.y/1e6-.3,q.x/1e6+.3,q.y/1e6+.3,0.))
E=b.GetBoardEdgesBoundingBox(); e=box(E)
dur=np.array(dur); corps=np.array(corps); vias=np.array(vias); pris={}
def dim(r,a):
    v=F[r].Value(); v.SetLayer(S); v.SetTextSize(pcbnew.VECTOR2I(800000,800000)); v.SetTextThickness(120000); v.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); v.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER); v.SetMirrored(False); v.SetKeepUpright(True)
    v.SetTextAngle(pcbnew.EDA_ANGLE(a,pcbnew.DEGREES_T)); v.SetPosition(pcbnew.VECTOR2I(0,0)); return np.array(box(v.GetBoundingBox()))
def aire(x0,y0,x1,y1,O):
    if not len(O): return np.zeros(x0.shape)
    m=O[:,4]; w=np.minimum(x1[:,None],O[:,2]+m)-np.maximum(x0[:,None],O[:,0]-m); h=np.minimum(y1[:,None],O[:,3]+m)-np.maximum(y0[:,None],O[:,1]-m); return (np.clip(w,0,None)*np.clip(h,0,None)).sum(1)
TR={}      # traits de rappel
def trait(r,B,dl):
    """Segment dégagé entre le nom et l'anneau du point, ou None."""
    X,Y=tps[r]; q=next(iter(F[r].Pads())); ra=q.GetSize().x/2e6+(.35 if q.GetSize().x>1.2e6 else .2); xm,ym=(B[0]+B[2])/2,(B[1]+B[3])/2; g=.1; m=[]
    for u,w in [(xm,B[1]-g),(xm,B[3]+g),(B[0]-g,ym),(B[2]+g,ym)]+[(B[0]+k*(B[2]-B[0]),y) for k in (.1,.25,.75,.9) for y in (B[1]-g,B[3]+g)]:
        n=float(np.hypot(X-u,Y-w))
        if n<ra+.3: continue
        x2,y2=X-(X-u)/n*ra,Y-(Y-w)/n*ra; t=np.linspace(0,1,40)[:,None]; px,py=u+(x2-u)*t,w+(y2-w)*t
        O=dl[~((abs((dl[:,0]+dl[:,2])/2-X)<.05)&(abs((dl[:,1]+dl[:,3])/2-Y)<.05))]
        if ((px>O[:,0]-.18)&(px<O[:,2]+.18)&(py>O[:,1]-.18)&(py<O[:,3]+.18)).any(): continue
        if any(((px>p[0]-.15)&(px<p[2]+.15)&(py>p[1]-.15)&(py<p[3]+.15)).any() for p in pris.values()): continue
        if any(np.hypot(px-z[0],py-z[1]).min()<1.0 for k,z in tps.items() if k!=r): continue
        m.append((n,(float(u),float(w),float(x2),float(y2))))
    return min(m)[1] if m else None
def choix(r):
    X,Y=tps[r]; best=None
    pr=lambda O,m=12.:O[(O[:,2]>X-m)&(O[:,0]<X+m)&(O[:,3]>Y-m)&(O[:,1]<Y+m)] if len(O) else O
    dl,cl,vl=pr(dur),pr(corps),pr(vias); vois={q:z for q,z in tps.items() if q!=r and abs(z[0]-X)<15 and abs(z[1]-Y)<15}
    for a in (0,90):
        D=dim(r,a); g=np.arange(-6,6.01,.15); cx,cy=[z.ravel() for z in np.meshgrid(X+g,Y+g)]; x0,y0,x1,y1=cx+D[0],cy+D[1],cx+D[2],cy+D[3]
        ok=(x0>e[0]+.5)&(y0>e[1]+.5)&(x1<e[2]-.5)&(y1<e[3]-.5); cx,cy,x0,y0,x1,y1=[z[ok] for z in (cx,cy,x0,y0,x1,y1)]
        dx=np.maximum(np.maximum(x0-X,X-x1),0); dy=np.maximum(np.maximum(y0-Y,Y-y1),0); d=np.hypot(dx,dy)
        c=d*1.0+.05*np.hypot(cx-X,cy-Y)+(.4 if a else 0)+.6*aire(x0,y0,x1,y1,vl)
        for q,(u,w) in vois.items():
            dq=np.hypot(np.maximum(np.maximum(x0-u,u-x1),0),np.maximum(np.maximum(y0-w,w-y1),0)); c+=np.where(dq<d+.3,(3. if False else 1.5),0)
        c+=1e3*aire(x0,y0,x1,y1,dl)+40*aire(x0,y0,x1,y1,cl)+1e3*(aire(x0,y0,x1,y1,np.array([(*p,.25) for k,p in pris.items() if k!=r])) if pris else 0)
        for n,k in enumerate(np.argsort(c)[:1500]):
            B=(x0[k],y0[k],x1[k],y1[k]); s=None
            if best is not None and c[k]>=best[0]: break
            if d[k]<1.35 and not any(np.hypot(max(B[0]-u,u-B[2],0),max(B[1]-w,w-B[3],0))<d[k]+.3 for u,w in vois.values()): l=None
            else:
                l=trait(r,B,dl)
                if l is None: continue
            best=(float(c[k]),a,float(cx[k]),float(cy[k]),B,float(d[k]),l); break
    return best
ordre=list(nomme); P={r:choix(r) for r in ordre}; ordre.sort(key=lambda r:-(P[r][0] if P[r] else 99))
for tour in range(4):
    for r in ordre:
        pris.pop(r,None); P[r]=choix(r); assert P[r],r; pris[r]=P[r][4]
for r in ordre:
    c,a,x,y,B,d,l=P[r]; dim(r,a); F[r].Value().SetPosition(pcbnew.VECTOR2I(int(round(x*1e6)),int(round(y*1e6)))); print(f"{r:5s} {F[r].GetValue():10s} {a:3d}° coût {c:6.2f} distance {d:.2f} mm {'trait' if l else ''}")
    if l:
        g=pcbnew.PCB_SHAPE(b); g.SetShape(pcbnew.SHAPE_T_SEGMENT); g.SetLayer(S); g.SetWidth(120000); g.SetStart(pcbnew.VECTOR2I(int(l[0]*1e6),int(l[1]*1e6))); g.SetEnd(pcbnew.VECTOR2I(int(l[2]*1e6),int(l[3]*1e6))); b.Add(g)
pcbnew.SaveBoard(sys.argv[2],b,True)
