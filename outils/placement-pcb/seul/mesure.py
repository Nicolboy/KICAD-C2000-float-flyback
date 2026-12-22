"""mesure.py carte... : mêmes mesures électriques sur le bloc de chaque carte (pistes réellement posées)."""
import sys,math,pcbnew
mm=pcbnew.ToMM; AG={"RAMPE_RAZ","PWM_PRI_OUT","REG_TRIP","~{PRE_REG}","PWM_LEB","~{PRE}"}
for c in sys.argv[1:]:
    b=pcbnew.LoadBoard(c); g=[g for g in b.Groups() if "comparateur" in g.GetName()][0]; it=[i.Cast() for i in g.GetItems()]
    FP={i.GetReference():i for i in it if i.GetClass()=="FOOTPRINT"}; n=lambda i:i.GetNetname().split("/")[-1]
    T=[i for i in it if i.GetClass()=="PCB_TRACK"]; VI=[i for i in it if i.GetClass()=="PCB_VIA"]; P={r+"."+p.GetNumber():p for r,f in FP.items() for p in f.Pads()}
    D=lambda a,k:math.hypot(mm(P[a].GetPosition().x-P[k].GetPosition().x),mm(P[a].GetPosition().y-P[k].GetPosition().y))
    L={}; 
    for t in T: L[n(t)]=L.get(n(t),0)+mm(t.GetLength())
    ls=L.get("SOMME_REG",0); eps=8.854e-3*4.5/.1                       # pF/mm² sur 0,1 mm de prépreg
    cp=sum(mm(p.GetSizeX())*mm(p.GetSizeY()) for p in P.values() if n(p)=="SOMME_REG")*eps+ls*.115   # piste 0,25 mm : ~0,115 pF/mm (50 ohms)
    ob=lambda S:[(i,i.GetEffectiveShape(i.GetLayer() if i.GetClass()=="PCB_TRACK" else pcbnew.F_Cu)) for i in T+list(P.values()) if n(i) in S]
    m=min((mm(a[1].GetClearance(v[1])),n(a[0])) for a in ob(AG) for v in ob({"SOMME_REG"}) if not(a[0].GetClass()=="PAD" and v[0].GetClass()=="PAD" and a[0].GetParentFootprint().GetReference()==v[0].GetParentFootprint().GetReference()))
    X0=min(mm(f.GetCourtyard(pcbnew.F_CrtYd).BBox().GetLeft()) for f in FP.values()); X1=max(mm(f.GetCourtyard(pcbnew.F_CrtYd).BBox().GetRight()) for f in FP.values()); Y0=min(mm(f.GetCourtyard(pcbnew.F_CrtYd).BBox().GetTop()) for f in FP.values()); Y1=max(mm(f.GetCourtyard(pcbnew.F_CrtYd).BBox().GetBottom()) for f in FP.values())
    print(c.split("/")[-1]); print("  pistes %.1f mm (signaux %.1f), %d segments, %d vias, %.1f x %.1f = %.0f mm2"%(sum(L.values()),sum(v for k,v in L.items() if k not in("GND","RAIL_3V3_PRI")),len(T),len(VI),X1-X0,Y1-Y0,(X1-X0)*(Y1-Y0)))
    print("  découplage broche-condensateur (mm) : "+", ".join("%s %.2f"%(u,D(a,k)) for u,a,k in (("U2","U2.5","C2.1"),("U6","U6.5","C12.1"),("U8","U8.5","C20.1"),("U13","U13.5","C22.1")))+" | C11-U2.4 %.2f"%D("C11.1","U2.4"))
    print("  décharge de rampe C17-R17 %.2f, R17-U6 %.2f, masse C17-U6 %.2f mm"%(D("C17.1","R17.1"),D("R17.2","U6.4"),D("C17.2","U6.3")))
    print("  SOMME_REG : %.1f mm de piste, %.1f pF vers la masse, tau %.1f ns | plus proche signal rapide : %s à %.2f mm"%(ls,cp,cp*1.423,m[1],m[0]))
