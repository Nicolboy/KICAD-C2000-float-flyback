"""proto.py entrée sortie : version prototype de la carte B. Vias thermiques à côté des semelles (plus dans les pastilles),
sérigraphie de T2 coupée au droit des pastilles, étoile en double de U20 retirée, logos décalés."""
import pcbnew,sys
from outil import *
b=pcbnew.LoadBoard(sys.argv[1]); F=lambda r:b.FindFootprintByReference(r); mm=pcbnew.ToMM; n=0
def boite(p): q=p.GetBoundingBox(); return mm(q.GetLeft()),mm(q.GetTop()),mm(q.GetRight()),mm(q.GetBottom())
NV={"SW_PRI":("Q1",[(173.7,111.2),(174.9,111.2),(173.7,112.45),(174.9,112.45),(173.7,113.7),(174.9,113.7),(166.4,111.3),(166.4,112.5)]),
    "SW_SEC":("Q2",[(140.4,111.3),(140.4,112.5),(147.75,111.3),(147.75,112.5)]),
    "VOUT_P":("Q5",[(159.2,131.4),(160.4,131.4),(159.2,133.3),(160.4,133.3),(159.2,135.2),(160.4,135.2)])}
CU={"SW_PRI":(165.9,107.8,175.4,115.8),"SW_SEC":(139.9,107.9,148.25,115.6),"VOUT_P":(151.4,129.8,166.5,136.9)}
for net,(q,P) in NV.items():
    p=max(F(q).Pads(),key=lambda p:p.GetBoundingBox().GetWidth()); x0,y0,x1,y1=boite(p); code=p.GetNetCode()
    for v in [t for t in b.GetTracks() if t.GetClass()=="PCB_VIA" and t.GetNetCode()==code and x0<mm(t.GetPosition().x)<x1 and y0<mm(t.GetPosition().y)<y1]: b.Delete(v); n+=1
    for x,y in P: v=pcbnew.PCB_VIA(b); v.SetPosition(V(x,y)); v.SetWidth(U(.6)); v.SetDrill(U(.3)); v.SetNetCode(code); b.Add(v)
    for z in b.Zones():
        if z.GetNetCode()==code and z.GetLayer()==pcbnew.B_Cu:
            a,h,c,d=CU[net]; o=z.Outline(); o.RemoveAllContours(); o.NewOutline()
            for x,y in((a,h),(c,h),(c,d),(a,d)): o.Append(U(x),U(y))
            z.SetNeedRefill(True)
print("vias retirés sous les semelles",n,"| posés à côté",sum(len(P) for _,P in NV.values()))
T=F("T2"); k=0
for g in list(T.GraphicalItems()):
    if g.GetLayer()==pcbnew.F_SilkS and g.GetClass()=="PCB_SHAPE" and g.GetShape()==pcbnew.SHAPE_T_SEGMENT:
        A,B=g.GetStart(),g.GetEnd(); cx,cy=(A.x+B.x)//2,(A.y+B.y)//2; f=.85/3.0
        g.SetStart(pcbnew.VECTOR2I(int(cx+(A.x-cx)*f),int(cy+(A.y-cy)*f))); g.SetEnd(pcbnew.VECTOR2I(int(cx+(B.x-cx)*f),int(cy+(B.y-cy)*f))); k+=1
E8=[g for g in F("U20").GraphicalItems() if g.GetClass()=="PCB_TEXT" and g.GetText()=="*"]
vu=set()
for g in E8:
    c=(g.GetLayer(),g.GetPosition().x,g.GetPosition().y)
    if c in vu: F("U20").Delete(g); k+=1
    vu.add(c)
for f in b.GetFootprints():
    if f.GetReference()=="G***": print("logo",f.GetFPIDAsString(),mm(f.GetPosition().x),mm(f.GetPosition().y),[round(x,1) for x in boite(f)]); f.Move(V(.8,-.3) if "pcbway" in f.GetFPIDAsString().lower() else V(.8,0))
print("sérigraphie : éléments corrigés",k); pcbnew.SaveBoard(sys.argv[2],b,True)
