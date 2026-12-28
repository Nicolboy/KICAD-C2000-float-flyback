"""valeurs.py dossier carte.kicad_pcb : MLCC en décades, résistances E12 associées (schéma et carte)"""
import re,sys,pathlib
D,B=pathlib.Path(sys.argv[1]),sys.argv[2]
V={"C7":("4.7n","1n"),"C8":("8.2n","10n"),"R6":("10k","8.2k"),"C17":("1.5n","1n"),"R16":("5.6k","8.2k"),"R20":("6.8k","10k"),"R36":("1.8k","2.7k"),"C47":("22p","100p"),"R27":("1k","220"),
   "C33":("47n","100n"),"R18":("1k","470"),"C60":("47n","100n"),"R26":("1k","470"),"C76":("22u 16V X7R","10u 16V X7R")}
def fait(p,sep):
    s=open(p,encoding="utf-8",newline="").read(); m=re.split(f"({sep})",s); n=0
    for i,b in enumerate(m):
        r=re.search(r'\(property "Reference" "([^"]+)"',b)
        if r and r.group(1) in V:
            a,z=V[r.group(1)]; q=f'(property "Value" "{a}"'; assert b.count(q)==1,(p,r.group(1),b.count(q),re.findall(r'\(property "Value" "[^"]*"',b)); m[i]=b.replace(q,f'(property "Value" "{z}"'); n+=1; vu.add(r.group(1))
    if n: open(p,"w",encoding="utf-8",newline="").write("".join(m))
    return n
vu=set(); print("schéma",{f:fait(D/f,r"\n\t\(symbol\r?\n") for f in ("limitation-courant.kicad_sch","isolation.kicad_sch","polarisation.kicad_sch")}); assert vu==set(V),set(V)-vu
vu=set(); print("carte",fait(D/B,r"\n\t\(footprint ")); assert vu==set(V),set(V)-vu
