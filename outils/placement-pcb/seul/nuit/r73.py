"""r73.py entrée sortie schéma : pose R73 (grille-source de Q5), pastille 1 sur la piste de grille, pastille 2 vers V_HT_OUT"""
import pcbnew,sys,re
from outil import *
b=pcbnew.LoadBoard(sys.argv[1]); s=open(sys.argv[3],encoding="utf-8").read(); F=lambda r:b.FindFootprintByReference(r); mm=pcbnew.ToMM
i=s.index('"Reference" "R73"'); uid=re.findall(r'\(uuid "([^"]*)"\)',s[:i])[-1]
N={n.split("/")[-1]:c for n,c in ((str(n),b.FindNet(str(n)).GetNetCode()) for n in b.GetNetsByName().keys())}
r8=F("R8"); f=r8.Duplicate(False); f=f.Cast() if hasattr(f,"Cast") else f
b.Add(f); f.SetReference("R73"); f.SetValue("1M"); q=r8.GetPath().AsString().split("/"); q[-1]=uid; f.SetPath(pcbnew.KIID_PATH("/".join(q)))
f.SetPosition(V(146.1,131.9125)); 
for rot in(90,270):
    f.SetOrientationDegrees(rot); p={x.GetNumber():x for x in f.Pads()}
    if p["1"].GetPosition().y<p["2"].GetPosition().y: break
p["1"].SetNetCode(N["U15_OUTP"]); p["2"].SetNetCode(N["V_HT_OUT"])
a=p["2"].GetPosition(); t=pcbnew.PCB_TRACK(b); t.SetStart(a); t.SetEnd(V(mm(a.x),135.0)); t.SetWidth(U(.4)); t.SetLayer(pcbnew.F_Cu); t.SetNetCode(N["V_HT_OUT"]); b.Add(t)
print("R73",uid,{k:(mm(x.GetPosition().x),mm(x.GetPosition().y),x.GetNetname()) for k,x in p.items()}); pcbnew.SaveBoard(sys.argv[2],b,True)
