import json,sys,collections
d=json.load(open(sys.argv[1]+"/drc.json",encoding="utf-8")); 
for k in ("violations","unconnected_items","schematic_parity"): print(k,len(d.get(k,[])),dict(collections.Counter(v["type"] for v in d.get(k,[]))))
if len(sys.argv)>2:
    t=sys.argv[2].split(",")
    for k in ("violations","unconnected_items","schematic_parity"):
        for v in d.get(k,[]):
            if v["type"] in t: print(" ",v["type"],"|"," / ".join("%s @%.1f,%.1f"%(i["description"][:80],i["pos"]["x"],i["pos"]["y"]) for i in v["items"]))
