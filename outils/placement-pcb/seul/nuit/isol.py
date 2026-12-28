"""isol.py plan.json... : distance réelle entre domaines, toutes natures de cuivre, sans passer par les règles KiCad (échantillonnage 0,08 mm + arbre KD)"""
import sys,json,math,numpy as np; from scipy.spatial import cKDTree
pro=json.load(open("base.kicad_pro",encoding="utf-8"))["net_settings"]["netclass_patterns"]; SEC={q["pattern"] for q in pro if q["netclass"]=="SEC"}; CTL={q["pattern"] for q in pro if q["netclass"]=="CTRL"}
HV={"V_HT_OUT","HV_BIAS","HV80_IN","VOUT_P","VOUT_N","HV_BIAS_OUT"}; EL={"/Polarisation/HV_BIAS_RECT","/Polarisation/BIAS_SW_SEC","Net-(D13-A)","Net-(R68-Pad2)"}
def ligne(a,e,p=.08): n=max(1,int(math.dist(a,e)/p)+1); t=np.linspace(0,1,n+1)[:,None]; return np.array(a)*(1-t)+np.array(e)*t
def lit(f):
    d=json.load(open(f)); I=[]
    for p in d["pads"]:
        if p["net"] and not p["net"].startswith("unconnected"):
            po=p["po"]; 
            while isinstance(po[0][0],list): po=po[0]
            P=np.vstack([ligne(a,e) for a,e in zip(po,po[1:]+po[:1])]); [I.append(("pastille",p["net"],p["r"],l,P,0.)) for l in p["L"]]
    for t in d["trk"]: I.append(("piste",t["net"],"",t["L"],ligne(t["a"],t["b"]),t["w"]/2))
    for v in d["via"]: [I.append(("via",v["net"],"",l,np.array([[v["x"],v["y"]]]),v["d"]/2)) for l in range(4)]
    for z in d["zone"]:
        if not z["rule"]:
            for o in z["fill"]: [I.append(("zone",z["net"],"",z["L"],np.vstack([ligne(a,e) for a,e in zip(r,r[1:]+r[:1])]),0.)) for r in o]
    return I
def test(I,nom,A,B,lim,couches):
    R={}
    for l in couches:
        for na in ("pastille","piste","via","zone"):
            a=[i for i in I if i[3]==l and i[0]==na and A(i[1])]
            if not a: continue
            Pa=np.vstack([i[4] for i in a]); ia=np.repeat(range(len(a)),[len(i[4]) for i in a]); ra=np.array([i[5] for i in a])[ia]
            for nb in ("pastille","piste","via","zone"):
                c=[i for i in I if i[3]==l and i[0]==nb and B(i[1])]
                if not c: continue
                Pc=np.vstack([i[4] for i in c]); ic=np.repeat(range(len(c)),[len(i[4]) for i in c]); rc=np.array([i[5] for i in c])
                T=cKDTree(Pc); k=min(len(Pc),200 if na==nb=="pastille" else 12); D,J=T.query(Pa,k=k,distance_upper_bound=lim+2)
                if k==1: D,J=D[:,None],J[:,None]
                ok=np.isfinite(D); J2=np.where(ok,J,0); E=np.where(ok,D-ra[:,None]-rc[ic[J2]],9)
                if na==nb=="pastille": nmA=np.array([i[2] for i in a])[ia]; nmC=np.array([i[2] for i in c]); E=np.where(nmA[:,None]==nmC[ic[J2]],9,E)
                m=E.min(); 
                if m<lim-.006:
                    q=np.unravel_index(E.argmin(),E.shape); key="-".join(sorted((na,nb)))
                    n=len({(ia[x],) for x in np.where(E.min(1)<lim-.006)[0]})
                    if key not in R or m<R[key][0]: R[key]=(round(float(m),2),n,a[ia[q[0]]][1].split("/")[-1],c[ic[J2[q]]][1].split("/")[-1],"F12B"[l],[round(float(v),1) for v in Pa[q[0]]])
    print("  %-34s %s"%(nom,"OK" if not R else "")); [print("      %-18s mini %.2f mm, %d objets, %s / %s, couche %s, %s"%((k,)+v)) for k,v in sorted(R.items())]
for f in sys.argv[1:]:
    I=lit(f); print(f)
    test(I,"90 V : 1,1 mm (faces externes)",lambda n:n in HV,lambda n:n not in SEC and n not in HV and n not in EL,1.1,(0,3))
    test(I,"élévateur : 1,1 mm",lambda n:n in EL,lambda n:n not in SEC and n not in HV and n not in EL,1.1,(0,3))
    test(I,"barrière : 3,6 mm (4 couches)",lambda n:n in CTL,lambda n:n not in CTL,3.6,(0,1,2,3))
