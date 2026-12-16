import pcbnew,sys,collections
import os; S=os.path.dirname(os.path.abspath(__file__))+"/"
sys.path.insert(0,S+"../../../.claude/skills/routage-schema/scripts")
from sch import parse
def netlist(p):
    r=parse(open(p,encoding="utf-8").read()); C={}; N={}
    for c in r.find("components").findall("comp"):
        sp=c.find("sheetpath"); ts=c.find("tstamps")
        C[str(c.find("ref")[1])]=dict(val=str(c.find("value")[1]),fp=str(c.find("footprint")[1]) if c.find("footprint") else "",desc=str(c.find("description")[1]) if c.find("description") and len(c.find("description"))>1 else "",feuille=str(sp.find("names")[1]),path=str(sp.find("tstamps")[1])+str(ts[1]))
    for n in r.find("nets").findall("net"):
        for x in n.findall("node"): N[(str(x.find("ref")[1]),str(x.find("pin")[1]))]=str(n.find("name")[1])
    return C,N
if __name__=="__main__":
    C,N=netlist(S+"schema.net"); b=pcbnew.LoadBoard(sys.argv[1]); F={f.GetReference():f for f in b.GetFootprints()}
    print("nouveaux",{r:(C[r]["val"],C[r]["fp"],C[r]["feuille"]) for r in sorted(C) if r not in F})
    print("en trop",[(r,f.GetValue()) for r,f in F.items() if r not in C])
    print("valeur",{r:(F[r].GetValue(),C[r]["val"]) for r in C if r in F and F[r].GetValue()!=C[r]["val"]})
    print("empreinte",{r:(F[r].GetFPIDAsString(),C[r]["fp"]) for r in C if r in F and F[r].GetFPIDAsString()!=C[r]["fp"]})
    print("chemin",{r:(F[r].GetPath().AsString(),C[r]["path"]) for r in C if r in F and F[r].GetPath().AsString()!=C[r]["path"]})
    ch=collections.defaultdict(list)
    for r in C:
        if r in F:
            for p in F[r].Pads():
                if not p.GetNumber(): continue
                a,n=p.GetNetname(),N.get((r,p.GetNumber()),"")
                if a!=n and not (a.startswith("unconnected") or n.startswith("unconnected")): ch[(a,n)].append(r+"."+p.GetNumber())
    for k,v in sorted(ch.items()): print("net",k,v)
