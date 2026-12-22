"""pose.py carte resultat.txt sortie : pose placement, pistes, vias et références du bloc (l'ancien cuivre du bloc est retiré)."""
import sys,pcbnew
b=pcbnew.LoadBoard(sys.argv[1]); U=lambda v:int(round(float(v)*1e6)); V=lambda x,y:pcbnew.VECTOR2I(U(x),U(y))
g=[g for g in b.Groups() if "comparateur" in g.GetName()][0]; it=[i.Cast() for i in g.GetItems()]
FP={i.GetReference():i for i in it if i.GetClass()=="FOOTPRINT"}; N={}
for f in FP.values():
    for p in f.Pads(): N[p.GetNetname().split("/")[-1]]=p.GetNetCode()
for i in it:
    if i.GetClass()!="FOOTPRINT": g.RemoveItem(i); b.Delete(i)
for l in open(sys.argv[2],encoding="utf-8"):
    t=l.split()
    if t[0]=="part": f=FP[t[1]]; f.SetOrientationDegrees(float(t[4])); f.SetPosition(V(t[2],t[3]))
    elif t[0]=="via": v=pcbnew.PCB_VIA(b); v.SetPosition(V(t[2],t[3])); v.SetWidth(600000); v.SetDrill(300000); v.SetNetCode(N[t[1]]); b.Add(v); g.AddItem(v)
    elif t[0]=="piste":
        P=[q.split(",") for q in t[3:]]
        for a,c in zip(P,P[1:]):
            s=pcbnew.PCB_TRACK(b); s.SetStart(V(*a)); s.SetEnd(V(*c)); s.SetWidth(U(t[2])); s.SetLayer(pcbnew.F_Cu); s.SetNetCode(N[t[1]]); b.Add(s); g.AddItem(s)
    elif t[0]=="ref":
        r=FP[t[1]].Reference(); r.SetTextSize(pcbnew.VECTOR2I(800000,800000)); r.SetTextThickness(120000); r.SetTextAngleDegrees(0); r.SetKeepUpright(True)
        r.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); r.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER); r.SetPosition(V(t[2],t[3])); r.SetVisible(True)
pcbnew.SaveBoard(sys.argv[3],b,True)
