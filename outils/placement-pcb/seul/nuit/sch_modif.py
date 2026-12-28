"""sch_modif.py : U13 (ET à 3 entrées) -> U13 + U26 (74LVC1G08), TSV791 en triangle, 16 points de test. Édition par plages de texte."""
import re,uuid,sys,glob
U=lambda:str(uuid.uuid4()); LIB="C:/Program Files/KiCad/10.0/share/kicad/symbols/74xGxx.kicad_sym"
def bal(s,i):
    k=i; d=0; q=False
    while True:
        c=s[k]
        if c=='"' and s[k-1]!="\\": q=not q
        if not q: d+=(c=="(")-(c==")")
        k+=1
        if d==0: return k
pwr=max(int(x) for f in glob.glob("*.kicad_sch") for x in re.findall(r'#PWR0*(\d+)',open(f,encoding="utf-8").read()))
class F:
    def __init__(z,f): z.f=f; z.s=open(f,encoding="utf-8",newline="").read(); z.add=[]; z.path=re.search(r'\(path "([^"]*)"\s*\(reference "[A-Z]',z.s)[1]
    def bloc(z,test,kind="symbol"):
        for m in re.finditer(r'\n\t\(%s\b'%kind,z.s):
            e=bal(z.s,m.start()+2); b=z.s[m.start()+1:e]
            if test(b): return m.start()+1,e,b
        raise KeyError(kind)
    def ref(z,r): return z.bloc(lambda b:'"Reference" "%s"'%r in b)
    def ote(z,test,kind="symbol"): i,e,b=z.bloc(test,kind); z.s=z.s[:i]+z.s[e+1:]; return b
    def fil(z,*P):
        for a,c in zip(P,P[1:]): z.add.append('\t(wire\n\t\t(pts\n\t\t\t(xy %g %g) (xy %g %g)\n\t\t)\n\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n\t\t(uuid "%s")\n\t)\n'%(*a,*c,U()))
    def noeud(z,x,y): z.add.append('\t(junction\n\t\t(at %g %g)\n\t\t(diameter 0)\n\t\t(color 0 0 0 0)\n\t\t(uuid "%s")\n\t)\n'%(x,y,U()))
    def coupe(z,x,y):
        """découpe le fil qui passe en (x,y), pose le noeud"""
        z.vide()
        for m in re.finditer(r'\t\t\t\(xy ([-\d.]+) ([-\d.]+)\) \(xy ([-\d.]+) ([-\d.]+)\)',z.s):
            a,b,c,d=map(float,m.groups())
            if (a,b)==(x,y) or (c,d)==(x,y): continue
            if (a==c==x and min(b,d)<y<max(b,d)) or (b==d==y and min(a,c)<x<max(a,c)):
                z.s=z.s[:m.start()]+"\t\t\t(xy %g %g) (xy %g %g)"%(a,b,x,y)+z.s[m.end():]; z.fil((x,y),(c,d)); break
        n=sum((float(m[1]),float(m[2]))==(x,y) or (float(m[3]),float(m[4]))==(x,y) for m in re.finditer(r'\(xy ([-\d.]+) ([-\d.]+)\) \(xy ([-\d.]+) ([-\d.]+)\)',z.s+"".join(z.add)))
        assert n>=1,("aucun fil en",x,y)
        if n>=2 and not re.search(r'\(junction\s*\(at %g %g\)'%(x,y),z.s): z.noeud(x,y)
    def otefil(z,*L):
        for a in L:
            t="(xy %g %g) (xy %g %g)"%a; z.ote(lambda b:t in b,"wire")
    def sym(z,lib,ref,val,fp,x,y,rot,tr,tv,pins,just="left",desc="",cache=False):
        """tr, tv : positions de la référence et de la valeur"""
        if rot==180: just={"left":"right","right":"left"}[just]
        def p(n,v,at,h=False,j=None): return '\t\t(property "%s" "%s"\n\t\t\t(at %g %g 0)\n%s\t\t\t(show_name no)\n\t\t\t(do_not_autoplace no)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n%s\t\t\t)\n\t\t)\n'%(n,v,*at,"\t\t\t(hide yes)\n" if h else "","\t\t\t\t(justify %s)\n"%j if j else "")
        o=(x,y); b='\t(symbol\n\t\t(lib_id "%s")\n\t\t(at %g %g %d)\n\t\t(unit 1)\n\t\t(body_style 1)\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)\n\t\t(in_pos_files yes)\n\t\t(dnp no)\n\t\t(uuid "%s")\n'%(lib,x,y,rot,U())
        b+=p("Reference",ref,tr,cache,just if not cache else None)+p("Value",val,tv,False,just if not cache else None)+p("Footprint",fp,o,True)+p("Datasheet","",o,True)+p("Description",desc,o,True)
        b+="".join('\t\t(pin "%s"\n\t\t\t(uuid "%s")\n\t\t)\n'%(n,U()) for n in pins)
        z.add.append(b+'\t\t(instances\n\t\t\t(project "KICAD-HT"\n\t\t\t\t(path "%s"\n\t\t\t\t\t(reference "%s")\n\t\t\t\t\t(unit 1)\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)\n'%(z.path,ref))
    def alim(z,kind,val,x,y):
        global pwr; pwr+=1; z.sym("power:"+kind,"#PWR%04d"%pwr,val,"",x,y,0,(x,y+3.81),(x,y-3.556 if kind=="VCC" else y+3.81),"1",cache=True)
    def glob(z,n,x,y,ang): z.add.append('\t(global_label "%s"\n\t\t(shape bidirectional)\n\t\t(at %g %g %d)\n\t\t(fields_autoplaced yes)\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify %s)\n\t\t)\n\t\t(uuid "%s")\n\t\t(property "Intersheetrefs" "${INTERSHEET_REFS}"\n\t\t\t(at %g %g 0)\n\t\t\t(hide yes)\n\t\t\t(show_name no)\n\t\t\t(do_not_autoplace no)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)\n'%(n,x,y,ang,"right" if ang==180 else "left",U(),x,y))
    def local(z,n,x,y): z.add.append('\t(label "%s"\n\t\t(at %g %g 0)\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify left bottom)\n\t\t)\n\t\t(uuid "%s")\n\t)\n'%(n,x,y,U()))
    def texte(z,t,x,y): z.add.append('\t(text "%s"\n\t\t(exclude_from_sim no)\n\t\t(at %g %g 0)\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1.6 1.6)\n\t\t\t)\n\t\t\t(justify left)\n\t\t)\n\t\t(uuid "%s")\n\t)\n'%(t,x,y,U()))
    def tp(z,n,val,x,y,sens="haut",cote="droite",d="1.0"):
        z.coupe(x,y); k=-1 if sens=="haut" else 1; dx=2.032 if cote=="droite" else -2.032
        Y=sorted((y+k*4.445,y+k*2.54)); z.sym("Connector:TestPoint","TP%d"%n,val,"TestPoint:TestPoint_Pad_D%smm"%d,x,y,0 if sens=="haut" else 180,(x+dx,Y[0]),(x+dx,Y[1]),"1","left" if cote=="droite" else "right","point de test")
    def cache(z,nom,texte):
        if '(symbol "%s"'%nom in z.s: return
        i=z.s.index("(lib_symbols"); e=bal(z.s,i); z.s=z.s[:e-2]+"\n\t\t"+texte+"\n\t"+z.s[e-1:]
    def vide(z):
        k=z.s.index("\n\t(sheet_instances") if "\n\t(sheet_instances" in z.s else z.s.rindex("\n)")
        z.s=z.s[:k+1]+"".join(z.add)+z.s[k+1:]; z.add=[]
    def fin(z): z.vide(); assert bal(z.s,0)>=len(z.s.rstrip()); open(z.f,"w",encoding="utf-8",newline="").write(z.s)
if __name__=="__main__":
    lib=open(LIB,encoding="utf-8").read(); i=lib.index('(symbol "74LVC1G08"'); g08=lib[i:bal(lib,i)].replace("\n\t","\n\t\t").replace('(symbol "74LVC1G08"','(symbol "74xGxx:74LVC1G08"',1); assert "(extends" not in g08
    fb=open("flyback.kicad_sch",encoding="utf-8").read(); i=fb.index('(symbol "Connector:TestPoint"'); tpl=fb[i:bal(fb,i)]
    print([(m[2],m[3],m[4]) for m in re.finditer(r'\(pin (\w+) \w+\s*\(at ([-\d.]+) ([-\d.]+) \d+\)[\s\S]*?\(number "([^"]*)"',g08)])
    if "--voir" in sys.argv: raise SystemExit
    # ---- symbole TSV791 en triangle, extrémités de broches inchangées
    def triangle(s,ind):
        i=s.index('(symbol "TSV791_0_1"'); e=bal(s,i); t="\n"+"\t"*ind
        s=s[:i]+'(symbol "TSV791_0_1"'+t+'\t(polyline'+t+'\t\t(pts'+t+'\t\t\t(xy -5.08 5.08) (xy 5.08 0) (xy -5.08 -5.08) (xy -5.08 5.08)'+t+'\t\t)'+t+'\t\t(stroke'+t+'\t\t\t(width 0.254)'+t+'\t\t\t(type default)'+t+'\t\t)'+t+'\t\t(fill'+t+'\t\t\t(type background)'+t+'\t\t)'+t+'\t)'+t+')'+s[e:]
        i=s.index('(symbol "TSV791_1_1"'); e=bal(s,i); b=s[i:e].replace("(length 2.54)","(length 5.08)").replace('"IN+"','"+"').replace('"IN-"','"-"').replace('"VCC+"','"V+"').replace('"VCC-"','"V-"').replace('"OUT"','"~"')
        return s[:i]+b+s[e:]
    L=F("limitation-courant.kicad_sch"); i=L.s.index('(symbol "custom_parts:TSV791"'); e=bal(L.s,i); b=triangle(L.s[i:e],3)
    b=b.replace("\n\t\t\t(exclude_from_sim",'\n\t\t\t(pin_names\n\t\t\t\t(offset 0.127)\n\t\t\t)\n\t\t\t(exclude_from_sim',1); L.s=L.s[:i]+b+L.s[e:]
    p="lib/custom_parts.kicad_sym"; c=open(p,encoding="utf-8",newline="").read(); nl="\r\n" if "\r\n" in c else "\n"; c=c.replace("\r\n","\n"); i=c.index('(symbol "TSV791"'); e=bal(c,i)
    n=b.replace('"custom_parts:TSV791"','"TSV791"').replace("\n\t","\n"); c=c[:i]+n+c[e:]; open(p,"w",encoding="utf-8",newline="").write(c.replace("\n",nl))
    # ---- limitation-courant : portes
    L.cache("74xGxx:74LVC1G08",g08); L.cache("Connector:TestPoint",tpl); i=L.s.index('(symbol "74xGxx:74LVC1G11"'); e=bal(L.s,i); L.s=L.s[:i].rstrip()+L.s[e:]
    L.ote(lambda b:'"Reference" "U13"' in b); L.ote(lambda b:"(at 520.7 177.8 " in b and "power:GND" in b)
    for n in("~{FAULT}","~{PRE_OCP}"): L.ote(lambda b:'"%s"'%n in b and "(at 501.65 " in b,"global_label")
    L.ote(lambda b:'"~{PRE}"' in b and "(at 538.48 " in b,"global_label")
    L.otefil((505.46,162.56,501.65,162.56),(505.46,167.64,501.65,167.64),(520.7,157.48,520.7,148.59),(533.4,167.64,538.48,167.64))
    B=["1","2","3","4","5"]
    L.sym("74xGxx:74LVC1G08","U26","74LVC1G08","Package_TO_SOT_SMD:SOT-23-5",520.7,175.26,0,(523.24,164.465),(523.24,166.37),B,desc="Coupure : regulation OU protection")
    L.sym("74xGxx:74LVC1G08","U13","74LVC1G08","Package_TO_SOT_SMD:SOT-23-5",474.98,205.74,0,(477.52,194.945),(477.52,196.85),B,desc="Protection : depassement OU defaut franc")
    VC=[-float(m[3]) for m in re.finditer(r'\(pin (\w+) \w+\s*\(at ([-\d.]+) ([-\d.]+) \d+\)[\s\S]*?\(number "([^"]*)"',g08) if m[4]=="5"][0]
    L.fil((520.7,148.59),(520.7,175.26+VC)); L.alim("GND","GND",520.7,175.26-VC)
    L.fil((474.98,187.96),(474.98,205.74+VC)); L.alim("GND","GND",474.98,205.74-VC); L.alim("VCC","RAIL_3V3_PRI",474.98,187.96)
    L.fil((464.82,187.96),(474.98,187.96)); L.noeud(474.98,187.96); L.sym("Device:C","C81","100n","Capacitor_SMD:C_0805_2012Metric",464.82,191.77,0,(467.36,190.5),(467.36,193.04),"12"); L.alim("GND","GND",464.82,195.58)
    L.fil((459.74,203.2),(447.04,203.2)); L.glob("~{FAULT}",447.04,203.2,180); L.fil((459.74,208.28),(447.04,208.28)); L.glob("~{PRE_OCP}",447.04,208.28,180)
    L.fil((487.68,205.74),(501.65,205.74),(501.65,177.8),(505.46,177.8)); L.local("~{PRE_PROT}",488.95,205.74)
    L.fil((533.4,175.26),(543.56,175.26)); L.glob("~{PRE}",543.56,175.26,0)
    i,e,b=L.bloc(lambda b:"554.122 206.295" in b,"rectangle"); L.s=L.s[:i]+b.replace("554.122 206.295","558.8 222.25")+L.s[e:]
    L.texte("V_RAMPE et SOMME_REG sont des tensions analogiques : la logique ne commence qu'a REG_TRIP, sortie de U2.",214,202.5)
    # ---- points de test
    L.tp(28,"I_CONS",181.61,185.42); L.tp(29,"ISNS_A_P",59.69,36.83); L.tp(30,"ISNS_AMP",92.71,67.31,"bas"); L.tp(31,"COMP",214.63,52.07,"bas")
    L.tp(32,"/PRE_OCP",331.47,45.72,"bas"); L.tp(33,"PWM_PRI",38.1,111.76,"haut","gauche"); L.tp(34,"Q_TRIP",38.1,116.84,"bas","gauche")
    L.tp(35,"/FAULT",452.12,203.2); L.tp(36,"/PRE_REG",497.84,172.72); L.tp(37,"/PRE",537.21,175.26,"bas"); L.tp(38,"OCP_PREC",265.43,246.38,"bas"); L.fin()
    Q=F("polarisation.kicad_sch"); Q.cache("Connector:TestPoint",tpl)
    Q.tp(23,"BIAS_GATE",43.18,114.3,"haut","gauche","1.5"); Q.tp(24,"BIAS_SW_P",66.04,109.22,"haut","droite","1.5"); Q.tp(25,"BIAS_SW_S",114.3,109.22,"bas","droite","1.5"); Q.tp(26,"BIAS_SENS",62.23,176.53,"haut","gauche","1.5"); Q.fin()
    I=F("isolation.kicad_sch"); I.cache("Connector:TestPoint",tpl); I.tp(27,"VREF_ADC",124.46,34.29,"haut","gauche","1.5"); I.fin()
