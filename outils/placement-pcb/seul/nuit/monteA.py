import sys,pcbnew,math; from outil import *
b=pcbnew.LoadBoard("base.kicad_pcb"); N=nets_courts(b); BAS=137.0
# 1. bande ajoutée en bas : contour, zones, bandes interdites
for d in b.GetDrawings():
    if d.GetLayer()==pcbnew.Edge_Cuts: d.SetEnd(V(181,BAS))
for z in list(b.Zones()):
    q=z.GetBoundingBox()
    if z.GetIsRuleArea(): z.SetDoNotAllowPads(False)
    if z.GetNetname()=="RAIL_3V3_BIAS": b.Delete(z); continue
    if abs(mm(q.GetBottom())-117)<.4:
        o=z.Outline()
        for i in range(o.TotalVertices()):
            p=o.CVertex(i)
            if abs(mm(p.y)-117)<.4: o.SetVertex(i,pcbnew.VECTOR2I(p.x,U(BAS)))
        z.SetNeedRefill(True)
# 2. cuivre des blocs refaits : retiré
G={g.GetName():g for g in b.Groups()}
for n in ("PCMC comparateur et rampe","PCMC consigne","Défaut franc","Rail 3,3 V polarisation","Élévateur polarisation","REFIN U7","REFIN U9","REFIN U11","REFIN U22"):
    for i in list(G[n].GetItems()):
        if i.GetClass()!="PCB_FOOTPRINT" and i.GetClass()!="FOOTPRINT": G[n].RemoveItem(i); b.Delete(i.Cast())
# 3. blocs
print("consigne",pose(b,lire("co0.txt"),None,119.2,N,"PCMC consigne"))
print("comparateur",pose(b,lire("../pr/p0.txt"),130.0,122.6,N,"PCMC comparateur et rampe"))
print("defaut",pose(b,lire("de0.txt"),155.3,123.4,N,"Défaut franc"))
print("elevateur",pose(b,lire("el1.txt",1),165.6,93.2,N,"Élévateur polarisation"))
print("rail",pose(b,lire("ra0.txt",1),155.1,94.2,N,"Rail 3,3 V polarisation"))
for u in ("U7","U9","U11","U22"):
    f=b.FindFootprintByReference(u); p=[p for p in f.Pads() if p.GetNumber()=="6"][0].GetPosition(); g=G["REFIN "+u]; F=[i.Cast() for i in g.GetItems()]; c=[f for f in F if f.GetReference()[0]=="C"][0]; r=[f for f in F if f.GetReference()[0]=="R"][0]
    print(u,"broche 6",round(mm(p.x),2),round(mm(p.y),2))
    for f,dy in ((c,0),(r,-2.2)): f.SetOrientationDegrees(180 if dy else 0); f.SetPosition(V(112.6,mm(p.y)+dy)); print("  ",f.GetReference(),[p.GetNumber()+":"+p.GetNetname()+"@%.2f"%mm(p.GetPosition().x) for p in f.Pads()])
def met(r,x,y,a=0): f=b.FindFootprintByReference(r); f.SetOrientationDegrees(a); f.SetPosition(V(x,y))
met("H2",99.5,133.5); met("H3",177.5,133.5); met("J4",107.0,122.0); met("TP21",160.5,115.0)

# 4. nettoyage : pistes sans net, cuivre ancien trop près d'un nouveau bloc ou en court-circuit, puis bouts en l'air
neuf=set()
for n in ("PCMC comparateur et rampe","PCMC consigne","Défaut franc","Rail 3,3 V polarisation","Élévateur polarisation","REFIN U7","REFIN U9","REFIN U11","REFIN U22"):
    for i in G[n].GetItems(): neuf.add(i.m_Uuid.AsString())
sup=[t for t in b.GetTracks() if not t.GetNetname()]
N2=[t for t in b.GetTracks() if t.GetClass()=='PCB_VIA' and t.m_Uuid.AsString() in neuf]
T=[t for t in b.GetTracks() if t.GetNetname() and t.m_Uuid.AsString() not in neuf]; PD=[(p,f.m_Uuid.AsString() in neuf) for f in b.GetFootprints() for p in f.Pads()]; TN=[t for t in b.GetTracks() if t.m_Uuid.AsString() in neuf]
CU=[pcbnew.F_Cu,pcbnew.In1_Cu,pcbnew.In2_Cu,pcbnew.B_Cu]
def ecart(a,c):
    m=9
    for l in CU:
        if a.IsOnLayer(l) and c.IsOnLayer(l): m=min(m,mm(a.GetEffectiveShape(l).GetClearance(c.GetEffectiveShape(l))))
    return m
for t in N2:
    q=t.GetBoundingBox(); q.Inflate(U(.25))
    if mm(t.GetPosition().y)>BAS-.85 or any(q.Intersects(p.GetBoundingBox()) and p.GetNetCode()!=t.GetNetCode() and ecart(t,p)<.19 for p,_ in PD): sup.append(t); print('via neuf retiré',t.GetNetname())
for t in T:
    q=t.GetBoundingBox(); q.Inflate(U(.25)); mal=None
    for p,nf in PD:
        if q.Intersects(p.GetBoundingBox()) and (p.GetNetCode()!=t.GetNetCode() or nf and t.GetClass()=="PCB_VIA") and ecart(t,p)<.19: mal=p.GetParentFootprint().GetReference()+"."+p.GetNumber(); break
    if not mal:
        for c in TN:
            if c.GetNetCode()!=t.GetNetCode() and q.Intersects(c.GetBoundingBox()) and ecart(t,c)<.19: mal="nouveau bloc"; break
    if mal: sup.append(t); print("retiré",t.GetClass(),t.GetNetname(),"contre",mal)
for t in sup:
    for g in b.Groups():
        if t.m_Uuid.AsString() in {i.m_Uuid.AsString() for i in g.GetItems()}: g.RemoveItem(t)
    b.Delete(t)
import json
SEC={q["pattern"] for q in json.load(open("base.kicad_pro",encoding="utf-8"))["net_settings"]["netclass_patterns"] if q["netclass"]=="SEC"}; HV6={"V_HT_OUT","VOUT_P","VOUT_N","HV_BIAS_OUT"}
GARDE={"GND_FIXE","SW_PRI","SW_SEC","VIN","GATE_Q1","GATE_Q2","ISENSE_P","RAIL_8V25"}; hv=[]; sup2=[]
for t in b.GetTracks():
    if t.GetNetname() in HV6 and not (t.GetNetname()=="HV_BIAS_OUT" and t.m_Uuid.AsString() not in neuf): hv.append(t)
hv+=[p for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() in HV6]; EXT=[pcbnew.F_Cu,pcbnew.B_Cu]
for t in b.GetTracks():
    u=t.m_Uuid.AsString(); n=t.GetNetname()
    if u in neuf: continue
    if n in("HV_BIAS_OUT","U15_OUTP"): sup2.append(t); continue
    if n in SEC or n in HV6 or n in GARDE: continue
    q=t.GetBoundingBox(); q.Inflate(U(1.1))
    if any(q.Intersects(h.GetBoundingBox()) and any(t.IsOnLayer(l) and h.IsOnLayer(l) and t.GetEffectiveShape(l).Collide(h.GetEffectiveShape(l),U(1.095)) for l in EXT) for h in hv): sup2.append(t)
PF=[p for f in b.GetFootprints() for p in f.Pads()]
for t in b.GetTracks():   # vias de puissance trop près d'une pastille de l'autre domaine (le reste du réseau de vias suffit, sinon le routeur en repose)
    if t.GetClass()!="PCB_VIA" or t.m_Uuid.AsString() in neuf or t in sup2: continue
    n=t.GetNetname(); q=t.GetBoundingBox(); q.Inflate(U(1.1)); h=n in HV6
    if not h and n!="VIN": continue
    for p in PF:
        k=p.GetNetname()
        if k==n or not k or k in SEC or (k in HV6)==h or not q.Intersects(p.GetBoundingBox()): continue
        if any(p.IsOnLayer(l) and t.GetEffectiveShape(l).Collide(p.GetEffectiveShape(l),U(1.095)) for l in EXT): sup2.append(t); break
    else:
        if n=="VIN" and any(x.GetNetname() in HV6 and any(x.IsOnLayer(l) and t.GetEffectiveShape(l).Collide(x.GetEffectiveShape(l),U(1.095)) for l in EXT) for x in b.GetTracks() if q.Intersects(x.GetBoundingBox())): sup2.append(t)
from collections import Counter; print("trop près du 90 V :",Counter(t.GetNetname() for t in sup2))
for t in sup2:
    for g in b.Groups():
        if t.m_Uuid.AsString() in {i.m_Uuid.AsString() for i in g.GetItems()}: g.RemoveItem(t)
    b.Delete(t)
Z=[z for z in b.Zones() if not z.GetIsRuleArea()]; tot=0
while True:
    T=[t for t in b.GetTracks()]; par={}
    for t in T: par.setdefault(t.GetNetCode(),[]).append(t)
    PN={}
    for p,_ in PD: PN.setdefault(p.GetNetCode(),[]).append(p)
    mort=[]
    for t in T:
        if t.GetClass()=="PCB_VIA" or t.m_Uuid.AsString() in neuf: continue
        for e in (t.GetStart(),t.GetEnd()):
            l=t.GetLayer(); ok=any(p.IsOnLayer(l) and p.HitTest(e) for p in PN.get(t.GetNetCode(),[])) or any(o is not t and o.m_Uuid.AsString()!=t.m_Uuid.AsString() and (o.GetClass()=="PCB_VIA" or o.GetLayer()==l) and o.HitTest(e) for o in par[t.GetNetCode()]) or any(z.GetNetCode()==t.GetNetCode() and z.IsOnLayer(l) and z.Outline().Contains(e) for z in Z)
            if not ok: mort.append(t); break
    if not mort: break
    tot+=len(mort)
    for t in mort:
        for g in b.Groups():
            if t.m_Uuid.AsString() in {i.m_Uuid.AsString() for i in g.GetItems()}: g.RemoveItem(t)
        b.Delete(t)
print("bouts en l'air retirés :",tot)
f=b.FindFootprintByReference("Reg4"); q=max((p for p in f.Pads() if p.GetNetname()=="RAIL_3V3_BIAS"),key=lambda p:p.GetBoundingBox().GetWidth()).GetBoundingBox()
z=pcbnew.ZONE(b); z.SetLayer(pcbnew.F_Cu); z.SetNetCode(N["RAIL_3V3_BIAS"]); o=z.Outline(); o.RemoveAllContours(); o.NewOutline(); x0,y0,x1,y1=mm(q.GetLeft())-3.5,mm(q.GetTop())-1.5,mm(q.GetRight())+3.5,mm(q.GetBottom())+5
for x,y in ((x0,y0),(x1,y0),(x1,y1),(x0,y1)): o.Append(U(x),U(y))
z.SetAssignedPriority(40); z.SetLocalClearance(U(.3)); z.SetMinThickness(U(.25)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL); z.SetZoneName("cuivre thermique Reg4"); b.Add(z)
pcbnew.SaveBoard("A0.kicad_pcb",b,True)
