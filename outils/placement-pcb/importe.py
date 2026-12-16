"""Équivalent de F8 : importe la netlist dans le PCB. Usage : importe.py entree.kicad_pcb sortie.kicad_pcb"""
import pcbnew,sys,re,os,collections
import os; S=os.path.dirname(os.path.abspath(__file__))+"/"; sys.path.insert(0,S)
from compare import netlist
src,dst=sys.argv[1:3]; mm=pcbnew.ToMM; V=lambda x,y: pcbnew.VECTOR2I(pcbnew.FromMM(x),pcbnew.FromMM(y))
C,N=netlist(S+"schema.net"); b=pcbnew.LoadBoard(src); proj=os.path.dirname(os.path.abspath(src))
LIB={m[1]:m[2].replace("${KIPRJMOD}",proj) for m in re.finditer(r'\(name "([^"]+)"\).*?\(uri "([^"]+)"\)',open(proj+"/fp-lib-table",encoding="utf-8").read())}
STD="C:/Program Files/KiCad/10.0/share/kicad/footprints/"
def net(n):
    x=b.FindNet(n)
    if x is None: x=pcbnew.NETINFO_ITEM(b,n); b.Add(x); x=b.FindNet(n)
    return x
def charge(fpid):
    l,n=fpid.split(":"); p=os.path.normpath(LIB.get(l,STD+l+".pretty")); f=pcbnew.FootprintLoad(p,n); assert f,fpid
    f.SetFPID(pcbnew.LIB_ID(l,n)); return f
modele={f.GetSheetname():f.GetSheetfile() for f in b.GetFootprints() if f.GetSheetname()}
F={f.GetReference():f for f in b.GetFootprints()}
def pose(r,f,x,y,rot=0):
    c=C[r]; f.SetReference(r); f.SetValue(c["val"]); f.SetPath(pcbnew.KIID_PATH(c["path"])); f.SetSheetname(c["feuille"]); f.SetSheetfile(modele[c["feuille"]])
    f.GetField(pcbnew.FIELD_T_DESCRIPTION).SetText(c["desc"])
    b.Add(f); f.SetPosition(V(x,y)); f.SetOrientationDegrees(rot); F[r]=f
nouv=[r for r in C if r not in F]
for i,r in enumerate(sorted(nouv)): pose(r,charge(C[r]["fp"]),190+10*(i%8),150+12*(i//8))
for r in C:
    if F[r].GetFPIDAsString()!=C[r]["fp"]:
        v=F[r]; p=v.GetPosition(); print("boîtier remplacé",r,v.GetFPIDAsString(),"->",C[r]["fp"]); b.Delete(v); pose(r,charge(C[r]["fp"]),mm(p.x),mm(p.y))
    if F[r].GetValue()!=C[r]["val"]: print("valeur",r,F[r].GetValue(),"->",C[r]["val"]); F[r].SetValue(C[r]["val"])
v=F["TP12"].Value(); q=v.GetPosition(); v.SetPosition(pcbnew.VECTOR2I(q.x+pcbnew.FromMM(2.6),q.y))
# nets des pastilles
change=[]
for r in C:
    for p in F[r].Pads():
        if not p.GetNumber(): continue
        n=N.get((r,p.GetNumber()),"")
        if p.GetNetname()!=n:
            if r not in nouv: change.append((r,p.GetNumber(),p.GetNetname(),n))
            p.SetNet(net(n)) if n else p.SetNetCode(0)
restants=collections.Counter(p.GetNetname() for f in b.GetFootprints() for p in f.Pads())
# net disparu remplacé partout par un seul autre : renommer le cuivre
par=collections.defaultdict(set)
for r,q,a,n in change: par[a].add(n)
suppr=0
for a,ns in par.items():
    if not a or a.startswith("unconnected"): continue
    if restants[a]==0 and len(ns)==1:
        n=next(iter(ns)); k=0
        for t in b.GetTracks():
            if t.GetNetname()==a: t.SetNet(net(n)); k+=1
        for z in b.Zones():
            if z.GetNetname()==a: z.SetNet(net(n)); k+=1
        print("cuivre renommé",a,"->",n,k)
# sinon : retirer la piste qui part de la pastille modifiée, jusqu'au premier embranchement
cle=lambda p:(round(p.x/1000),round(p.y/1000))
for r,q,a,n in change:
    if not a or a.startswith("unconnected") or (restants[a]==0 and len(par[a])==1): continue
    pad=[p for p in F[r].Pads() if p.GetNumber()==q][0]
    tr=[t for t in b.GetTracks() if t.GetNetname()==a]; 
    autres=[p for f in b.GetFootprints() for p in f.Pads() if p.GetNetname()==a]
    file=[t for t in tr if pad.HitTest(t.GetStart()) or (t.Type()!=pcbnew.PCB_VIA_T and pad.HitTest(t.GetEnd()))]; fait=[]
    while file:
        t=file.pop()
        if any(t is x for x in fait): continue
        fait.append(t)
        for pt in ([t.GetStart()] if t.Type()==pcbnew.PCB_VIA_T else [t.GetStart(),t.GetEnd()]):
            if pad.HitTest(pt) or any(o.HitTest(pt) for o in autres): continue
            vois=[x for x in tr if not any(x is y for y in fait) and (cle(x.GetStart())==cle(pt) or cle(x.GetEnd())==cle(pt))]
            if sum(x.Type()!=pcbnew.PCB_VIA_T for x in vois)<=1: file+=vois
    print("pistes retirées",r+"."+q,a,"->",n,len(fait),[(round(mm(t.GetStart().x),1),round(mm(t.GetStart().y),1)) for t in fait][:6])
    for t in fait: b.Delete(t); suppr+=1
# groupes : le nouveau Reg4 etc. n'appartiennent à aucun groupe
pcbnew.SaveBoard(dst,b,True); print("nouveaux",len(nouv),"segments retirés",suppr)
