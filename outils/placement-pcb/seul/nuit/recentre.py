import pcbnew,sys
b=pcbnew.LoadBoard(sys.argv[1]); mm=lambda v:(round(v.x/1e6,2),round(v.y/1e6,2)); V=lambda x,y:pcbnew.VECTOR2I(int(round(x*1e6)),int(round(y*1e6)))
P={q.GetParentFootprint().GetReference()+"."+q.GetNumber():q.GetPosition() for q in b.GetPads()}
near=lambda p,x,y:abs(p.x/1e6-x)<.02 and abs(p.y/1e6-y)<.02
def bouge(net,x,y,X,Y):
    k=0
    for t in b.GetTracks():
        if t.GetClass()=="PCB_VIA" or t.GetNetname()!=net: continue
        if near(t.GetStart(),x,y): t.SetStart(V(X,Y)); k+=1
        if near(t.GetEnd(),x,y): t.SetEnd(V(X,Y)); k+=1
    assert k,(net,x,y); return k
def piste(net,l,w,*pts):
    for a,c in zip(pts,pts[1:]):
        t=pcbnew.PCB_TRACK(b); t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetWidth(int(w*1e6)); t.SetLayer(l); t.SetNet(b.FindNet(net)); b.Add(t)
# VIN : diagonale a 45 degres jusqu'au centre de la pastille du fusible
bouge("VIN",176.4,78.5,176.4,78.1); bouge("VIN",174.95,79.95,173.5,81.0); bouge("VIN",153.55,99.95,152.6,99.95)
# via 3V3 de C12 remonte pour laisser passer la diagonale
pr=lambda p,x,y,r=.1:abs(p.x/1e6-x)<r and abs(p.y/1e6-y)<r
C=P["C12.1"]; x0=C.x/1e6; k=0
for t in b.GetTracks():
    if t.GetNetname()!="RAIL_3V3_PRI": continue
    if t.GetClass()=="PCB_VIA":
        if pr(t.GetPosition(),175.5,78.0): t.SetPosition(V(175.45,77.5)); k+=1; print("via ok")
    elif t.GetLayer()==pcbnew.F_Cu and ((pr(t.GetStart(),175.5,78.0) and pr(t.GetEnd(),174.6,78.0)) or (pr(t.GetEnd(),175.5,78.0) and pr(t.GetStart(),174.6,78.0))): t.SetStart(V(x0,77.5)); t.SetEnd(V(175.45,77.5)); k+=1; print("piste ok")
assert k==2,k
# VREF_ADC : jusqu'au centre de R47.1
q=P["R47.1"]; qx,qy=q.x/1e6,q.y/1e6; d=qx-106.45; bouge("VREF_ADC",106.45,42.35,106.45,qy+d); piste("VREF_ADC",pcbnew.F_Cu,.25,(106.45,qy+d),(qx,qy))
bouge("VOUT_P",151.4,129.95,152.6,131.15); bouge("SW_SEC",144.644,115.556,144.644,114.6)
# J2 : bouts amenes au centre des broches
for n,x,y,r in (("I_Out_ht",102.3,85.1,"J2.13"),("I_Shunt_ht_comp",102.3,78.35,"J2.17"),("PWM_bias",102.3,91.05,"J2.7"),("I_Shunt_ht",102.3,82.55,"J2.15")):
    c=P[r]; piste(n,pcbnew.B_Cu if n in('I_Shunt_ht_comp','PWM_bias') else pcbnew.F_Cu,.25,(c.x/1e6,c.y/1e6),(x,y))
# RAIL_8V25 : bout mort et doublon sous une piste plus large
S=set()
for t in list(b.GetTracks()):
    if t.GetClass()=="PCB_VIA" or t.GetNetname()!="RAIL_8V25": continue
    if near(t.GetStart(),178.9,103.3) or near(t.GetEnd(),178.9,103.3) or (t.GetWidth()==400000 and near(t.GetStart(),180.21,100.47) and near(t.GetEnd(),180.21,102.76)): print("retire",mm(t.GetStart()),mm(t.GetEnd()),t.GetWidth()/1e6); b.Delete(t)
pcbnew.SaveBoard(sys.argv[2],b,True)
