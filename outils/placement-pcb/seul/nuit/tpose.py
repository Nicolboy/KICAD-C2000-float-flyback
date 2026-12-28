"""tpose.py carte tp.json sortie : pose les points de test et leurs pistes"""
import pcbnew,sys,json,re
from outil import *
b=pcbnew.LoadBoard(sys.argv[1]); H="C:/Users/Nicolas/workspace_ccstheia/"; F=lambda r:b.FindFootprintByReference(r)
N={str(n).split("/")[-1]:b.FindNet(str(n)) for n in b.GetNetsByName().keys()}
SCH={f:open(H+"KICAD-HT/"+f+".kicad_sch",encoding="utf-8").read() for f in("limitation-courant","polarisation","isolation")}; MOD={"limitation-courant":"U8","polarisation":"T2","isolation":"J4"}
LIB="C:/Program Files/KiCad/10.0/share/kicad/footprints/TestPoint.pretty"
for t in json.load(open(sys.argv[2])):
    r="TP%d"%t["n"]; f=F(r)
    if f: f.Value().SetVisible(False)  # TP7val
    if f:      # TP7 : on retire son ancien raccord
        o=f.GetPosition()
        for k in list(b.GetTracks()):
            if k.GetClass()!="PCB_VIA" and k.GetNetname().split("/")[-1]==t["net"] and (k.GetStart()==o or k.GetEnd()==o): b.Delete(k)
    else:
        fe=next(k for k,s in SCH.items() if '"Reference" "%s"'%r in s); s=SCH[fe]; i=s.index('"Reference" "%s"'%r); uid=re.findall(r'\(uuid "([^"]*)"\)',s[:i])[-1]; val=re.search(r'"Value" "([^"]*)"',s[i:])[1]
        serre=t["d"]==1; f=pcbnew.FootprintLoad(H+"lib_fp_commun/TestPoint_serre.pretty" if serre else LIB,"TP_D1.0mm_serre" if serre else "TestPoint_Pad_D1.5mm"); f.SetFPID(pcbnew.LIB_ID("TestPoint_serre" if serre else "TestPoint","TP_D1.0mm_serre" if serre else "TestPoint_Pad_D1.5mm"))
        b.Add(f); f.SetReference(r); f.SetValue(val); q=F(MOD[fe]).GetPath().AsString().split("/"); q[-1]=uid; f.SetPath(pcbnew.KIID_PATH("/".join(q)))
        for c in f.GetFields():
            if c.GetName()=="Description": c.SetText("point de test"); c.SetVisible(False)
        f.Value().SetVisible(False); T=f.Reference(); T.SetTextSize(pcbnew.VECTOR2I(800000,800000)); T.SetTextThickness(120000)
    f.SetPosition(V(t["x"],t["y"])); n=N[t["net"]]
    for p in f.Pads(): p.SetNet(n)
    w=.4 if t["n"]==7 else .25
    for a,c in zip(t["ch"],t["ch"][1:]):
        if a==c: continue
        k=pcbnew.PCB_TRACK(b); k.SetStart(V(*a)); k.SetEnd(V(*c)); k.SetWidth(U(w)); k.SetLayer(pcbnew.F_Cu); k.SetNet(n); b.Add(k)
    if t["via"]: v=pcbnew.PCB_VIA(b); v.SetPosition(V(*t["ch"][-1])); v.SetWidth(U(.6)); v.SetDrill(U(.3)); v.SetNet(n); b.Add(v)
pcbnew.SaveBoard(sys.argv[3],b,True)
