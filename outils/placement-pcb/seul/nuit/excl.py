import pcbnew,json,sys
b=pcbnew.LoadBoard(sys.argv[1]); Z="00000000-0000-0000-0000-000000000000"; L=[]
M={"T2":"Contour de serigraphie coupe au droit des pastilles (carte B seulement, bibliotheque partagee inchangee)","In1":"Reglage voulu : pastilles pleines, anneaux internes inutiles retires","Out1":"Reglage voulu : pastilles pleines, anneaux internes inutiles retires","J2":"Reglage voulu : pastilles pleines, anneaux internes inutiles retires (retour GND)"}
for r,t in M.items():
    f=b.FindFootprintByReference(r); P=[f.GetPosition(),f.GetBoundingBox().GetCenter(),f.GetBoundingBox(False).GetCenter(),f.GetCenter()]
    for i,p in enumerate(P[:int(sys.argv[4])] if len(sys.argv)>4 else P): 
        e=["lib_footprint_mismatch|%d|%d|%s|%s"%(p.x,p.y,f.m_Uuid.AsString(),Z),t]
        if e not in L: L.append(e)
d=json.load(open(sys.argv[2],encoding="utf-8")); d["board"]["design_settings"]["drc_exclusions"]=L; json.dump(d,open(sys.argv[3],"w",encoding="utf-8",newline="\n"),indent=2,ensure_ascii=False); print(len(L),"candidats")
