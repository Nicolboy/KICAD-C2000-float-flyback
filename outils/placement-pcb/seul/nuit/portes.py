"""portes.py entrée sortie : U13 et U26 (74LVC1G08), C81, C22, R36 : pose et pistes"""
import pcbnew,sys,re
from outil import *
b=pcbnew.LoadBoard(sys.argv[1]); F=lambda r:b.FindFootprintByReference(r); mm=pcbnew.ToMM; H="C:/Users/Nicolas/workspace_ccstheia/KICAD-HT/"
def uid(ref,f="limitation-courant"):
    s=open(H+f+".kicad_sch",encoding="utf-8").read(); i=s.index('"Reference" "%s"'%ref); return re.findall(r'\(uuid "([^"]*)"\)',s[:i])[-1]
def chemin(f,modele,ref,feuille="limitation-courant"): q=F(modele).GetPath().AsString().split("/"); q[-1]=uid(ref,feuille); f.SetPath(pcbnew.KIID_PATH("/".join(q)))
N={str(n).split("/")[-1]:b.FindNet(str(n)) for n in b.GetNetsByName().keys()}
def net(court,complet=None):
    if court not in N: n=pcbnew.NETINFO_ITEM(b,complet or court); b.Add(n); N[court]=n
    return N[court]
net("~{PRE_PROT}","/Limitation_Courant/~{PRE_PROT}")
def pose(ref,mod,val,x,y,rot,nets,modsch=None):
    old=F(ref); f=F(mod).Duplicate(False); f=f.Cast() if hasattr(f,"Cast") else f
    if old: b.Delete(old)
    b.Add(f); f.SetReference(ref); f.SetValue(val); chemin(f,"U8",ref); f.SetPosition(V(x,y)); f.SetOrientationDegrees(rot)
    for p in f.Pads(): p.SetNet(net(nets[p.GetNumber()]))
    d={"U13":"Protection : depassement OU defaut franc","U26":"Coupure : regulation OU protection"}.get(ref,"")
    for c in f.GetFields():
        if c.GetName()=="Description": c.SetText(d)
    return f
# --- retraits : pistes et vias devenus faux
def seg(n,a,c=None):
    k=0
    for t in list(b.GetTracks()):
        if t.GetNetname().split("/")[-1]!=n: continue
        via=t.GetClass()=="PCB_VIA"; P=[(mm(t.GetPosition().x),mm(t.GetPosition().y))] if via else [(mm(t.GetStart().x),mm(t.GetStart().y)),(mm(t.GetEnd().x),mm(t.GetEnd().y))]
        d=lambda p,q:abs(p[0]-q[0])+abs(p[1]-q[1])<.04
        if (c is None and via and d(P[0],a)) or (c is not None and not via and ((d(P[0],a) and d(P[1],c)) or (d(P[1],a) and d(P[0],c)))): b.Delete(t); k+=1
    print("retiré" if k else "ABSENT",n,a,c or "via",k)
def zone_nets(x0,y0,x1,y1,noms):
    for t in list(b.GetTracks()):
        n=t.GetNetname().split("/")[-1]
        if n not in noms: continue
        P=[t.GetPosition()] if t.GetClass()=="PCB_VIA" else [t.GetStart(),t.GetEnd()]
        if all(x0<=mm(p.x)<=x1 and y0<=mm(p.y)<=y1 for p in P): b.Delete(t)
VF=[(mm(t.GetPosition().x),mm(t.GetPosition().y)) for t in b.GetTracks() if t.GetNetname()=="~{FAULT}" and t.GetClass()=="PCB_VIA"]; print("via FAULT",VF)
zone_nets(153,69,163.6,78.65,{"~{PRE}"}); zone_nets(151,69,157,73.2,{"RAIL_3V3_PRI"}); zone_nets(152,72,156.6,73.7,{"GND"}); zone_nets(153.9,72,155.6,75.3,{"~{PRE_REG}"})
seg("~{PRE_OCP}",(151.349,72.574),(152.299,72.574)); seg("~{PRE_OCP}",(163.55,83.6),(157.95,78.0)); seg("~{FAULT}",(151.349,70.299),(152.299,70.299))
def raccourci(n,l,a,c):
    for t in b.GetTracks():
        if t.GetNetname().split("/")[-1]==n and t.GetClass()!="PCB_VIA" and t.GetLayer()==l:
            for g,h in((t.GetStart,t.SetStart),(t.GetEnd,t.SetEnd)):
                if abs(mm(g().x)-a[0])+abs(mm(g().y)-a[1])<.04: h(V(*c)); print("raccourci",n)
raccourci("ISNS_AMP",pcbnew.B_Cu,(162.905,78.877),(162.905,80.5)); raccourci("~{PRE}",pcbnew.B_Cu,(163.55,78.588),(163.55,78.95))
zone_nets(162.8,77,163,79,{"ISNS_AMP"})
# --- composants
def bouge(n,a,c,l=None):
    k=0
    for t in b.GetTracks():
        if t.GetNetname().split("/")[-1]!=n: continue
        if t.GetClass()=="PCB_VIA":
            if abs(mm(t.GetPosition().x)-a[0])+abs(mm(t.GetPosition().y)-a[1])<.04: t.SetPosition(V(*c)); k+=1
        else:
            for g,h in((t.GetStart,t.SetStart),(t.GetEnd,t.SetEnd)):
                if abs(mm(g().x)-a[0])+abs(mm(g().y)-a[1])<.04: h(V(*c)); k+=1
    print("bouge",n,a,"->",c,k)
bouge("CONS_PONT",(150.9,68.6),(151.75,67.75)); bouge("CONS_PONT",(159.05,68.6),(158.2,67.75))
f=F("C11"); y=mm(f.GetPosition().y)-.25; f.SetPosition(V(mm(f.GetPosition().x),y)); bouge("GND",(166.942,72.599),(166.942,72.349)); bouge("GND",(167.842,72.599),(167.842,72.349)); bouge("I_CONSIGNE",(165.042,72.599),(165.042,72.349))
for t in b.GetTracks():
    if t.GetClass()=="PCB_VIA" and t.GetNetname()=="GND" and abs(mm(t.GetPosition().x)-161)+abs(mm(t.GetPosition().y)-79.5)<.05: t.SetPosition(V(161.0,80.2)); print("via GND décalé")
G={"3":"GND","5":"RAIL_3V3_PRI"}
pose("U13","U8","74LVC1G08",153.8,71.25,0,{"1":"~{FAULT}","2":"~{PRE_OCP}","4":"~{PRE_PROT}",**G}); pose("U26","U8","74LVC1G08",160.3,77.3,270,{"1":"~{PRE_REG}","2":"~{PRE_PROT}","4":"~{PRE}",**G})
pose("C81","C20","100n",156.87,71.25,-90,{"1":"RAIL_3V3_PRI","2":"GND"}); F("C22").SetPosition(V(163.05,77.4875)); F("C22").SetOrientationDegrees(90); 
r=F("R36"); r.SetPosition(V(165.04,78.45))
P={(f,p.GetNumber()):(round(mm(p.GetPosition().x),4),round(mm(p.GetPosition().y),4),p.GetNetname().split("/")[-1]) for f in("U13","U26","C81","C22","R36","U8","R20") for p in F(f).Pads()}
for k,v in P.items(): print(k,v)
LY=dict(F=pcbnew.F_Cu,B=pcbnew.B_Cu)
def T(n,l,*pts,w=.25):
    for a,c in zip(pts,pts[1:]):
        t=pcbnew.PCB_TRACK(b); t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetWidth(U(w)); t.SetLayer(LY[l]); t.SetNet(net(n)); b.Add(t)
def VI(n,x,y):
    v=pcbnew.PCB_VIA(b); v.SetPosition(V(x,y)); v.SetWidth(U(.6)); v.SetDrill(U(.3)); v.SetNet(net(n)); b.Add(v)
p=lambda f,n:P[(f,n)][:2]
T("~{FAULT}","F",(151.35,70.3),p("U13","1")); T("~{PRE_OCP}","F",(151.35,p("U13","2")[1]),p("U13","2"))
VI("GND",153.25,73.65); T("GND","F",p("U13","3"),(p("U13","3")[0],73.15),(153.25,73.65))
VI("~{PRE_PROT}",154.5,73.6); x=p("U13","4")[0]; T("~{PRE_PROT}","F",p("U13","4"),(x,73.6-(x-154.5)),(154.5,73.6))
T("~{PRE_PROT}","B",(154.5,73.6),(156.2,75.3),(159.9,75.3),(160.3,74.9)); VI("~{PRE_PROT}",160.3,74.9); T("~{PRE_PROT}","F",(160.3,74.9),p("U26","2"))
T("RAIL_3V3_PRI","F",p("U13","5"),p("C81","1"),w=.4); VI("RAIL_3V3_PRI",156.87,69.4); T("RAIL_3V3_PRI","F",p("C81","1"),(156.87,69.4),w=.4)
VI("GND",156.87,73.1); T("GND","F",p("C81","2"),(156.87,73.1),w=.4)
a=p("U8","4"); VI("~{PRE_REG}",156.4,74.0); T("~{PRE_REG}","F",a,(155.4,a[1]),(155.4,75.0),(156.4,74.0)); T("~{PRE_REG}","B",(156.4,74.0),(156.65,73.75),(160.3,73.75),(161.25,74.7)); VI("~{PRE_REG}",161.25,74.7); T("~{PRE_REG}","F",(161.25,74.7),p("U26","1"))
VI("GND",159.35,77.2); T("GND","F",p("U26","3"),(159.35,77.2))
a=p("U26","4"); VI("~{PRE}",160.3,78.7); T("~{PRE}","F",a,(160.04,a[1]),(160.3,78.7)); T("~{PRE}","B",(160.3,78.7),(163.3,78.7),(163.55,78.95))
a=p("U26","5"); c=p("C22","1"); T("RAIL_3V3_PRI","F",a,(162.96,a[1]),c,w=.4); T("RAIL_3V3_PRI","F",(162.15,a[1]),(162.15,79.55),w=.4); VI("RAIL_3V3_PRI",162.15,79.55)
c=p("C22","2"); T("GND","F",c,(162.4,c[1]),(162.2,c[1]-.2),(162.2,75.2)); VI("GND",162.2,75.2)
T("SOMME_REG","F",p("R20",[k[1] for k,v in P.items() if k[0]=="R20" and v[2]=="SOMME_REG"][0]),[v[:2] for k,v in P.items() if k[0]=="R36" and v[2]=="SOMME_REG"][0])
a=[v[:2] for k,v in P.items() if k[0]=="R36" and v[2]=="ISNS_AMP"][0]; T("ISNS_AMP","F",a,(163.9,80.5),(162.905,80.5)) if abs(a[0]-163.9-(80.5-a[1]))<.01 else T("ISNS_AMP","F",a,(a[0]-(80.5-a[1]),80.5),(162.905,80.5)); VI("ISNS_AMP",162.905,80.5)
T("~{PRE_OCP}","F",(157.95,78.0),(157.95,79.6),(161.55,83.2),(163.15,83.2),(163.55,83.6))
pcbnew.SaveBoard(sys.argv[2],b,True)
