"""exporte.py carte sortie.txt [fixe=groupe,...] : ecrit la carte pour le routeur"""
import sys,json,subprocess,os,re
carte,out=sys.argv[1:3]; opt=dict(a.split("=",1) for a in sys.argv[3:]); KP=r"C:\Program Files\KiCad\10.0\bin\python.exe"
subprocess.run([KP,"plan.py",carte,out+".json"],stderr=subprocess.DEVNULL,stdout=subprocess.DEVNULL); d=json.load(open(out+".json"))
FIX=set(opt.get("fixe","").split(",")); pro=json.load(open("nuit.kicad_pro",encoding="utf-8"))["net_settings"]["netclass_patterns"]; SEC={q["pattern"] for q in pro if q["netclass"]=="SEC"}; CTL={q["pattern"] for q in pro if q["netclass"]=="CTRL"}
HV={"HV_BIAS_OUT","VOUT_P","VOUT_N","V_HT_OUT","HV_BIAS","HV_BIAS_RECT","BIAS_SW_SEC","Net-(D13-A)","Net-(R68-Pad2)","SW_SEC","U15_OUTP"}
W={"VIN":.8,"RAIL_3V3_PRI":.4,"GND":.4,"GND_CTRL":.4,"3V3_ISO":.4,"RAIL_8V25":.5,"RAIL_3V3_SEC":.5,"VOUT_N":.5,"VOUT_P":.5,"RAIL_3V3_BIAS":.8,"HV_BIAS_OUT":.3,"V_HT_OUT":1.,"SW_SEC":.4,"SW_PRI":.8,"GATE_Q1":.5,"GATE_Q2":.5,"ISNS_P":.5}
PLAN={"GND","RAIL_3V3_PRI","GND_CTRL","3V3_ISO","VOUT_N","RAIL_3V3_SEC","RAIL_8V25","VOUT_P","VIN"}
nm=lambda n:n.split("/")[-1]; nets=sorted({p["net"] for p in d["pads"] if p["net"] and not p["net"].startswith("unconnected")}); I={n:i for i,n in enumerate(nets)}
pz={(z["net"],z["L"]) for z in d["zone"] if not z["rule"] and z["fill"]}; e=d["edge"][0]; x0,y0,x1,y1=min(e[0],e[2]),min(e[1],e[3]),max(e[0],e[2]),max(e[1],e[3]); L=["carte\t%.2f\t%.2f\t%.2f\t%.2f"%(x0,y0,x1,y1)]
nb={n:sum(1 for p in d["pads"] if p["net"]==n) for n in nets}; RAPIDE={"PWM_PRI_OUT","PWM_LEB","COMP","Q_TRIP","OCP_CYCLE","OCP_PREC","ISNS_AMP","ISNS_KP","ISNS_KN"}
for n in nets:
    k=nm(n); L.append("net\t%s\t%.2f\t%d\t%d\t%d\t%d"%(n,W.get(k,.25),k in HV,n in SEC,int(k in PLAN and any(q[0]==n and (q[1] in(1,2) or k not in("GND","GND_CTRL")) for q in pz)),-1 if nb[n]<2 else 0 if k in PLAN else 1 if k in RAPIDE else 2))
for p in d["pads"]:
    if not p["L"]:
        if p["h"]: L.append("obst\t15\t0\t%.4f\t%.4f\t%.4f\t%.4f\t%.4f\t%.2f"%(p["x"],p["y"],p["x"],p["y"],p["h"]/2,.3))
        continue
    m=sum(1<<l for l in p["L"]); hx,hy=(p["bb"][2]-p["bb"][0])/2,(p["bb"][3]-p["bb"][1])/2; cx,cy=(p["bb"][2]+p["bb"][0])/2,(p["bb"][3]+p["bb"][1])/2; rond=p["shape"]==0
    g=("0\t%.4f\t%.4f\t%.4f\t%.4f\t%.4f"%(cx,cy,cx,cy,hx)) if rond else ("1\t%.4f\t%.4f\t%.4f\t%.4f\t0"%(cx,cy,hx,hy))
    if p["net"] in I: L.append("pad\t%d\t%d\t%d\t%s"%(I[p["net"]],m,int(not p["h"]),g))
    else: L.append("obst\t%d\t%s\t%s"%(15 if p["h"] else m,g,"1.6" if p["r"][0]=="H" and p["h"]>2 else ".2"))
for a in ((x0-5,y0-5,x0,y1+5),(x1,y0-5,x1+5,y1+5),(x0-5,y0-5,x1+5,y0),(x0-5,y1,x1+5,y1+5)): L.append("obst\t15\t1\t%.3f\t%.3f\t%.3f\t%.3f\t0\t.5"%((a[0]+a[2])/2,(a[1]+a[3])/2,(a[2]-a[0])/2,(a[3]-a[1])/2))
vu=set()
for z in d["zone"]:
    if z["rule"]:
        if z["u"] in vu: continue
        vu.add(z["u"]); o=z["out"][0][0]; X=[q[0] for q in o]; Y=[q[1] for q in o]; L.append("obst\t15\t1\t%.3f\t%.3f\t%.3f\t%.3f\t0\t0.005"%((min(X)+max(X))/2,(min(Y)+max(Y))/2,(max(X)-min(X))/2,(max(Y)-min(Y))/2)); continue
    if z["net"] not in I: continue
    k=nm(z["net"]); ext=z["L"] in(0,3); souple=ext and k in(("GND","GND_CTRL","VOUT_N") if opt.get("carte")=="B" else ("GND","GND_CTRL")); c=0 if souple or (z["L"]==1) or (z["L"]==2 and k in("RAIL_3V3_PRI","3V3_ISO","VOUT_N")) else (25 if opt.get("carte")=="B" else 7)
    for o in z["fill"]: L.append("zone\t%d\t%d\t%.1f\t%d\t%s"%(I[z["net"]],z["L"],c,0 if souple else 1,"\t".join(" ".join("%.4f %.4f"%tuple(q) for q in r) for r in o)))
for t in d["trk"]:
    if t["net"] in I: L.append("seg\t%d\t%d\t%.5f\t%.5f\t%.5f\t%.5f\t%.3f\t%d\t%s"%(I[t["net"]],t["L"],*t["a"],*t["b"],t["w"],int(t["g"] in FIX and t["g"]!="" or t["w"]>=.8 or nm(t["net"]) in("VOUT_N","VOUT_P","SW_PRI","SW_SEC","VIN","GATE_Q1","GATE_Q2","ISENSE_P")),t["u"]))
for v in d["via"]:
    if v["net"] in I: L.append("via\t%d\t%.5f\t%.5f\t%.3f\t%d\t%s"%(I[v["net"]],v["x"],v["y"],v["d"],int(v["g"] in FIX and v["g"]!="" or nm(v["net"]) in("VOUT_N","VOUT_P","SW_PRI","SW_SEC","VIN","RAIL_8V25")),v["u"]))
open(out,"w",encoding="utf-8").write("\n".join(L)+"\n"); print(len(nets),"nets,",len(L),"lignes")
