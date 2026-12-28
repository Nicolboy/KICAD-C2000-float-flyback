"""version B : carte refaite depuis le schéma (empreintes et nets seulement), une face, 100 x 98 mm"""
import pcbnew,sys; from outil import *
b=pcbnew.LoadBoard("base.kicad_pcb"); X0,Y0,X1,Y1=96,40,196,138; XB=119.0
for g in list(b.Groups()):
    for i in list(g.GetItems()): g.RemoveItem(i)
    b.Delete(g)
for t in list(b.GetTracks()): b.Delete(t)
regle=[]
for z in list(b.Zones()):
    if z.GetIsRuleArea(): regle.append(z)
    else: b.Delete(z)
def contour(z,P):
    o=z.Outline(); o.RemoveAllContours(); o.NewOutline()
    for x,y in P: o.Append(U(x),U(y))
R=lambda x0,y0,x1,y1:[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
for z in regle: contour(z,R(XB-2,Y0+.6,XB+2,Y1-.6)); z.SetDoNotAllowPads(False)
for d in b.GetDrawings():
    if d.GetClass()=="PCB_SHAPE" and d.GetLayer()==pcbnew.Edge_Cuts: d.SetStart(V(X0,Y0)); d.SetEnd(V(X1,Y1))
    elif d.GetClass()=="PCB_TEXT": d.GetText() and d.SetPosition(V(187,121))
N=nets_courts(b); C={}; F=lambda r:b.FindFootprintByReference(r)
def grp(nom,avant,refs):
    g=pcbnew.PCB_GROUP(b); g.SetName(nom); b.Add(g)
    for r in refs: g.AddItem(F(r))
    for t in b.GetTracks():
        if t.m_Uuid.AsString() not in avant: g.AddItem(t)
def bloc(nom,f,x,y,rot=0):
    res=lire(f,rot); av={t.m_Uuid.AsString() for t in b.GetTracks()}; C[nom]=q=pose(b,res,x,y,N); grp(nom,av,res[0]); print("%-12s"%nom,["%.1f"%v for v in q]); return q
def voie(nom,f,u,y):
    res=lire(f); dx=XB-res[0][u][0]
    for p in res[0].values(): p[0]+=dx
    for v in res[1]: v[1]+=dx
    for t in res[2]: t[2]=[[a+dx,c] for a,c in t[2]]
    for q in res[3].values(): q[0]+=dx
    av={t.m_Uuid.AsString() for t in b.GetTracks()}; C[nom]=q=pose(b,res,None,y,N); grp(nom,av,res[0]); print("%-12s"%nom,["%.1f"%v for v in q]); return q[3]
y=40.9
for nom,f,u,e in (("Voie Vbias","R_vU11_0.txt","U11",.8),("Voie PWM_bias","R_vU10_0.txt","U10",.8),("Voie défaut","R_vU19_0.txt","U19",.8),("Voie PWM","R_vU3_0.txt","U3",.8),("PCMC consigne","co0.txt","U4",.8),("Voie I shunt","R_vU9_0.txt","U9",2.4),("Voie I sortie","R_vU22_0.txt","U22",.7),("Voie Vout","R_vU7_0.txt","U7",.7),("Voie Vht_EN","R_vU20_0.txt","U20",0)):
    y=voie(nom,f,u,y)+e
    if nom=="Voie I shunt": YS=y-1.25
print("frontière primaire/secondaire à gauche y=%.2f"%YS)
bloc("Élévateur","el1.txt",132.5,41.2); bloc("Rail polarisation","ra0.txt",163.5,41.2)
bloc("Défaut franc","de0.txt",132.5,60.5); bloc("PCMC comparateur","../pr/p0.txt",151.5,69.2)
bloc("Alimentations","R_alims_0.txt",180.6,58.0,2); bloc("Préampli","R_preamp_0.txt",163.4,87.9); bloc("Seuil","R_seuil_0.txt",176.4,88.6)
bloc("Pilote Q1","R_pilote_0.txt",175.6,97.2,2); bloc("Bascule","R_bascule_0.txt",184.7,97.4)
bloc("Synchro Q2","R_synchro_0.txt",138.0,120.6,2); bloc("3V3 secondaire","R_reg3s_0.txt",130.2,121.2)
def met(r,x,y,a=0,ref=True):
    f=F(r)
    if f.IsFlipped(): f.Flip(f.GetPosition(),pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    f.SetOrientationDegrees(a); f.SetPosition(V(x,y)); f.Reference().SetTextAngleDegrees(0); f.Value().SetTextAngleDegrees(0)
for a in (("T1",157,110,180),("C1",155.5,93.45,90),("C9",155.6,99.95,0),("Q1",170,109.8,90),("R19",167.95,101.2,90),("D1",177.3,109,90),("Q2",144.2,114,270),("D4",137.2,115.3,270),("C3",152,124,270),("C4",159.5,124,270),
 ("Q5",153,133.3,180),("Out1",144.0,135.6,270),("R25",136.6,134.9,0),("F1",173.5,81,0),("In1",193,91,0),("J2",102.3,99.5,180),("J4",99.5,121.5,0),("H1",99.7,43.7,0),("H2",99.7,134.3,0),("H3",192.3,134.3,0),("H4",192.3,43.7,0),
 ("TP10",99,111,0),("TP20",99.3,115.5,0),("TP21",182,131,0),("TP7",171.4,99.85,0),("R7",173.92,101.7,90),("TP8",163.3,99.4,0),("TP12",110.3,78.6,0),("R37",109.9,81.6,180),("TP6",146.7,124,0),("TP9",165.2,126.5,0),("TP5",143.6,131,0),("R8",139.6,131.3,180),("TP4",140.8,104,0),("R9",136.6,103,0),("R10",136.6,107.2,0),("D6",182.5,44.6,0),("R34",183.8,49.5,180)): met(*a)
L=[f for f in b.GetFootprints() if f.GetReference()=="G***"]
for f in L:
    if "cartouche" in f.GetFPIDAsString(): f.SetPosition(V(172.5,62.5))
    else: f.SetPosition(V(174.5,125))
# --- zones
def zone(net,couches,P,prio,cl=.3,plein=False,nom=""):
    for l in couches:
        z=pcbnew.ZONE(b); z.SetLayer(LAY[l]); z.SetNetCode(N[net]); contour(z,P); z.SetAssignedPriority(prio*4+l); z.SetLocalClearance(U(cl)); z.SetMinThickness(U(.25)); z.SetThermalReliefGap(U(.3)); z.SetThermalReliefSpokeWidth(U(.5)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if plein else pcbnew.ZONE_CONNECTION_THERMAL); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); nom and z.SetZoneName(nom); b.Add(z)
m=.5; xg,xd=XB-2,XB+2; haut,bas,dr=Y0+m,Y1-m,X1-m
SEC=[(xd,YS+.55),(146.6,YS+.55),(146.6,111),(160.6,111),(160.6,118.6),(167.6,118.6),(167.6,bas),(xd,bas)]
zone("GND_CTRL",(0,1,3),R(X0+m,haut,xg,bas),0); zone("3V3_ISO",(2,),R(X0+m,haut,xg,bas),0)
zone("GND",(0,1,3),R(xd,haut,dr,bas),0); zone("RAIL_3V3_PRI",(2,),R(xd,haut,dr,bas),0)
zone("VOUT_N",(0,1,2,3),SEC,3,.5)
zone("VIN",(0,),[(147.4,83.6),(171.8,83.6),(171.8,79.9),(175,79.9),(175,87.2),(153.6,87.2),(153.6,109.4),(148.3,109.4),(148.3,106),(147.4,106)],5,.4,True)
zone("VOUT_P",(0,),[(154.2,106.8),(165.7,106.8),(165.7,109.3),(159.8,109.4),(159.8,118.9),(167,118.9),(167,136.8),(151.8,136.8),(151.8,130),(163.2,130),(163.2,123.2),(150.4,123.2),(150.4,119),(154.2,119)],5,.4,True)
zone("SW_PRI",(0,),[(161,110.6),(166.9,110.6),(166.9,108.4),(173,108.4),(173,110.6),(179.1,110.6),(179.1,114.3),(173,114.3),(173,115.2),(166.9,115.2),(166.9,113.2),(161,113.2)],5,.4,True)
zone("SW_SEC",(0,),[(135.4,110.6),(141.2,110.6),(141.2,108.6),(147.2,108.6),(147.2,110.6),(153,110.6),(153,113.2),(147.2,113.2),(147.2,115.2),(141.2,115.2),(141.2,113.3),(135.4,113.3)],5,.4,True)
zone("V_HT_OUT",(0,),[(142.9,134.4),(150,134.4),(150,136.9),(142.9,136.9)],6,.4,True); zone("ISNS_P",(0,),[(137.2,133.5),(139.2,133.5),(142.4,134.4),(142.4,136.9),(137.2,136.4)],6,.4,True)
zone("Net-(In1-Pin_1)",(0,),[(190.9,79.8),(194.3,79.8),(194.3,92),(191.8,92),(191.8,87.4),(190.9,87.4)],6,.4,True)
zone("SW_PRI",(3,),R(166.4,107.8,173.6,115.8),5,.4,True); zone("SW_SEC",(3,),R(140.7,107.9,147.7,115.6),5,.4,True); zone("VOUT_P",(3,),R(151.4,129.8,158.4,136.9),5,.4,True)
def tab(r,net,mx=1.6,my=1.6):
    p=max((p for p in F(r).Pads() if p.GetNetname()==net),key=lambda p:p.GetBoundingBox().GetWidth()*p.GetBoundingBox().GetHeight()); q=p.GetBoundingBox(); return R(max(X0+.6,mm(q.GetLeft())-mx),mm(q.GetTop())-my,min(X1-.6,mm(q.GetRight())+mx),mm(q.GetBottom())+my)
zone("RAIL_3V3_BIAS",(0,),tab("Reg4","RAIL_3V3_BIAS",3.5,3),6,.3,True,"cuivre thermique Reg4"); zone("RAIL_8V25",(0,),tab("Reg1","RAIL_8V25",3.5,3),6,.3,True,"cuivre thermique Reg1")
def vias(net,P):
    for x,y in P: v=pcbnew.PCB_VIA(b); v.SetPosition(V(x,y)); v.SetWidth(600000); v.SetDrill(300000); v.SetNetCode(N[net]); b.Add(v); T.append(v)
T=[]; gr=lambda x,y,nx,ny,p:[(x+(i-(nx-1)/2)*p,y+(j-(ny-1)/2)*p) for i in range(nx) for j in range(ny)]
vias("SW_PRI",gr(170,111.9,4,4,1.3)); vias("SW_SEC",gr(144.2,111.9,4,4,1.3)); vias("VOUT_P",gr(155.1,133.3,4,4,1.3))
vias("GND",[(160.3,90.0),(158.3,90.0),(161.4,91.4),(161.4,93.4),(161.4,95.4),(157.8,98.9),(159.0,99.9),(159.0,101.0),(165.9,98.7),(166.75,98.35)]+[(175.7,103.3),(177.3,103.1),(178.9,103.3)])
vias("VOUT_N",[(147.6,118.6),(148.6,119.8),(148.4,121.4),(150.4,126),(150.4,127.4),(154,126),(154,127.4),(157.6,126),(157.6,127.4),(161.5,126),(161.5,127.4),(135.5,120.9),(137.4,121),(133.6,134),(133.6,135.6),(149.2,117.4)])
def ligne(net,P,w=.25,l=3):
    for (x0,y0),(x1,y1) in zip(P,P[1:]): t=pcbnew.PCB_TRACK(b); t.SetStart(V(x0,y0)); t.SetEnd(V(x1,y1)); t.SetWidth(U(w)); t.SetLayer(LAY[l]); t.SetNetCode(N[net]); b.Add(t); T.append(t)
S={}
for t in b.GetTracks():
    if t.GetClass()=="PCB_VIA" and t.GetNetname() in("ISNS_KP","ISNS_KN"): S.setdefault(t.GetNetname(),[]).append((mm(t.GetPosition().x),mm(t.GetPosition().y)))
print("vias shunt",S)
kn,kp=min(S["ISNS_KN"]),min(S["ISNS_KP"]); kr=max(S["ISNS_KN"]); yn,yp=97.0,97.65; xk=131.75; vias("ISNS_KP",[(164.2,yp)])
ligne("ISNS_KN",[kn,(xk,kn[1]+xk-kn[0]),(xk,yn-.8),(xk+.8,yn),(kr[0]-abs(kr[1]-yn),yn),kr]); ligne("ISNS_KP",[kp,(kp[0]+abs(yp-kp[1]),yp),(164.2,yp)])
g=pcbnew.PCB_GROUP(b); g.SetName("Puissance"); b.Add(g)
for t in T: g.AddItem(t)
b.BuildListOfNets(); pcbnew.SaveBoard("B0.kicad_pcb",b,True)
