"""Banc complet de l'étape 8 (LTspice) : une seule netlist, chaque ajout s'active séparément.

  sat        None (self linéaire) ou "bas" / "nominal" / "haut" : loi de saturation d'inductance.py
  parasites  cuivre de la carte (runs/L_*.json : toutes les pastilles couplées entre elles) + inductance propre des boîtiers
  chaine     "typ" ou "max" : retards des circuits logiques
Nœuds : une pastille = un nœud (« C9_1 »). Sans parasites, toutes les pastilles d'un net se confondent.
Référence 0 : pastille 4 du shunt (masse de puissance).

Valeurs POSÉES (absentes des fiches), à déclarer avec chaque résultat :
  inductance propre : C1 5 nH, C3/C4 3 nH, céramiques 0,6 nH, SMCJ 2 nH, shunt 0,5 nH ; câble et fusible d'entrée 1 µH / 50 mΩ.
Q5, toujours passant, est réduit à 5 mΩ et 2,5 nH (le modèle Infineon passant bloque le solveur ; il reste ohmique sous 320 A).
"""
import json, pathlib, re, sys
import numpy as np
ICI = pathlib.Path(__file__).resolve().parent
SK = pathlib.Path(r"C:/Users/Nicolas/workspace_ccstheia/.claude/skills")
sys.path[:0] = [str(SK / "sim-spice/scripts"), str(SK / "sim-commun"), str(ICI)]
MODELE = "C:/Users/Nicolas/workspace_ccstheia/KICAD-HT/simulation/models/IPD050N10N5.lib"
SAT = json.loads((ICI / "inductance.json").read_text())
T, LK, DCR, RFE = 5e-6, 0.202e-6, 0.015, 477.0
RET = {"typ": (10e-9, 3e-9, 2e-9, 3e-9, 13e-9), "max": (20e-9, 6e-9, 3.6e-9, 5.9e-9, 30e-9)}     # comparateur, NAND, ET, bascule, driver (protection/chaine.py)
SOMME = 0.11 * 10 / 12.7                               # V par ampère sur SOMME_REG (R20 10 k, R36 2,7 k)
G = "Vhigh=1 Vlow=0 Trise=1n"


class Cuivre:
    """Nœud d'une pastille, et inductances couplées du cuivre."""
    ALIAS = {"R19.1": "R19_2", "R19.3": "0", "R19.4": "0"}   # le shunt est à 4 fils : prises de mesure sur l'élément résistif

    def __init__(s, actif, sans=(), prim="L_primaire_0.25_10M", rbf=False):          # rbf : résistances à 1 kHz (décharge lente, courants moyens) au lieu de 10 MHz (sonneries)
        s.actif, s.ref, s.txt, s.ports = actif, {}, [], set()
        for f in dict.fromkeys(("L_primaire_0.25_10M", prim, "L_secondaire_0.25_10M")):
            r = json.loads((ICI / f"runs/{f}.json").read_text()); P = r["ports"]; L, R = np.array(r["L"]), np.array(r["R"])
            if rbf: R = np.array(json.loads((ICI / f"runs/{f.replace('_10M', '_0.001M')}.json").read_text())["R"])
            for n, a, b in P: s.ref[b] = a; s.ref[a] = a
            if not actif or (f[2] in "pe" and f != prim): continue
            s.ports |= {x for p in P for x in p[1:]}
            k = f[2]; i = [j for j, p in enumerate(P) if p[2] not in sans]
            for j in i: s.txt.append(f"L{k}{j} {s.n(P[j][1])} {s.n(P[j][2])} {L[j, j]:.6e} Rser={R[j, j]:.4e}")
            for x, j in enumerate(i):
                for m in i[x + 1:]: s.txt.append(f"K{k}{j}_{m} L{k}{j} L{k}{m} {L[j, m] / np.sqrt(L[j, j] * L[m, m]):.7f}")

    def n(s, p):
        if not s.actif or p not in s.ports: p = s.ref.get(p, p)      # pastille sans inductance calculée : confondue avec la référence de son net
        return s.ALIAS.get(p, p.replace(".", "_"))


def flux(sat):
    if sat is None: return "Flux=9.798u*x"
    q = SAT[sat]; l0, li = 9.798e-6, max(q["linf"] - LK, 0.2e-6)
    return f"Flux={li:.5g}*x+{l0 - li:.6g}*x/(1+abs(x/{q['a']:.5g})**{q['n']:.5g})**{1 / q['n']:.6g}"


def chaine(cas, cons, amp, seuil=.926966):
    """U14 aux entrées mesurées (amp = expression de sa sortie idéale), U16, U2, masquage, bascules, défaut franc. Rend le signal « drv » (0/1)."""
    c, nand, et, ff, drv = RET[cas]
    return f"""* ---- U14 (gain 11, 50 MHz / 11), U16 (seuil 0,927 V), U2 (régulation)
Bamp ao 0 V=limit({amp},0,3.25)
Rbw  ao ab 1k
Cbw  ab 0 35p
Ebw  isns 0 ab 0 1
Bc16 d16 0 V=v(isns)-{seuil:.6f}
A16  d16 0 0 0 0 0 comp 0 SCHMITT Vt=0 Vh=3.75m {G} Td={c}
R33  pwm leb 5.6k
C52  leb 0 100p
Aleb leb 0 0 0 0 0 lebl 0 SCHMITT Vt=1.355 Vh=0.515 {G}
R16  pwm vr 8.2k
C17  vr 0 1n
R17  vr raz 47
Bnp  npwm 0 V=1-v(dpwm)
Sraz raz 0 npwm 0 SOD
.model SOD SW(Vt=0.5 Vh=-0.2 Ron=12 Roff=10meg)
R20  vr som 10k
R36  isns som 2.7k
Csom som 0 5p
Bcons cons 0 V={cons}
Bc2  d2 0 V=v(som)-v(cons)
A2   d2 0 0 0 0 0 reg 0 SCHMITT Vt=0 Vh=3.75m {G} Td={c}
Apwm pwm 0 0 0 0 0 dpwm 0 BUF Ref=1.5 {G}
R39  pwm pd 470
D3   pd pr DS3
C30  pr 0 1n
R38  pr 0 100k
.model DS3 D(IS=2.5e-9 N=1.75 RS=0.5)
Aarm pr 0 0 0 0 darmn arm 0 SCHMITT Vt=1.295 Vh=0.415 {G}
A17  lebl comp 0 0 0 npreocp ocph 0 AND {G} Td={nand}
A8   lebl reg 0 0 0 nprereg x8 0 AND {G} Td={nand}
A13  nfault npreocp 0 0 0 x13 npreprot 0 AND {G} Td={et}
A26  nprereg npreprot 0 0 0 preh npre 0 AND {G} Td={et}
* U18 : la mise à 1 l'emporte ; PWM à 0 efface
A18a preh hold 0 0 0 x18 qt 0 OR {G} Td={ff}
A18b qt dpwm 0 0 0 xh hold 0 AND {G}
* U21, U23, U24 : deux dépassements de suite
Vbas bas 0 0
A21  bas 0 dpwm ocph darmn x21 ocpcyc 0 DFLOP {G} Td={ff}
A23  ocpcyc 0 dpwm 0 darmn x23 ocpprec 0 DFLOP {G} Td={ff}
A24  ocpprec 0 ocpcyc 0 darmn nfault fault 0 DFLOP {G} Td={ff}
Bdr  dri 0 V=v(dpwm)*(1-v(qt))
A1   dri 0 0 0 0 xd drv 0 BUF Vhigh=1 Vlow=0 Trise=5n Td={drv}
"""


def commande(vout, rampe, bride=0.8):
    """Correcteur échantillonné de l'étape 7 (réglage R2), repris de defaut/runs/bride_coin. Consigne en ampères : v(ic)."""
    s = (ICI.parent / "defaut/runs/bride_coin/demarrage.cir").read_text(encoding="utf-8").splitlines(); a = next(i for i, l in enumerate(s) if l.startswith("Bm0")); b = next(i for i, l in enumerate(s) if l.startswith("Vwin"))
    t = "\n".join(re.sub(r"\s+ic=\S+$", "", l).replace("Z0=", "Zo=").replace("TD=", "Td=") for l in s[a:b] if not l.startswith("*"))
    k = 2.66368388 / 12.6; assert t.count("PWL(0 0 5.000000e-03 2.66368388)") == 1 and t.count("0.8)") == 2
    assert t.count("u(v(uh) - v(sawc))") == 1; t = t.replace("u(v(uh) - v(sawc))", "u(v(uh) - v(sawc)) * u(time - 10n)")          # sinon la consigne part de son maximum au point de repos
    return t.replace("PWL(0 0 5.000000e-03 2.66368388)", f"PWL(0 0 1u 0 {rampe:g} {k * vout:.6g})").replace("0.8)", f"{bride:g})") + "\n"


def netlist(titre, vin, vout, r, fin, pas, sat="nominal", parasites=True, cas="typ", cons="0.5", boucle=None, im0=0., iin0=None, vc0=None, court=None, rsc=5e-3, lsc=20e-9, l=1.0,
            protege=True, dmax=0.75, debut=0., save="", lsh=.5e-9, vf=.05, r27=220, snub=None, extra="", masse_sec="Rsec Q2_3 0 1m", t0=0.5e-6, lisn=None, seuil=.926966, rbf=False, esl=None, cuivre_primaire="L_primaire_0.25_10M", ports_retires=()):
    """Départ juste avant l'allumage : im0 circule au secondaire, condensateurs chargés (sinon le point de repos est contradictoire).
    court = instant du court-circuit au connecteur Out1 ; l = facteur sur l'inductance ; cons = tension I_CONSIGNE (expression)."""
    u = Cuivre(parasites, ports_retires, cuivre_primaire, rbf); n = u.n; e = 1 if (parasites if esl is None else esl) else 0; vc0 = vout if vc0 is None else vc0; iin0 = 0 if iin0 is None else iin0
    esl = lambda v: f" Lser={v}" if e else ""
    fx = flux(sat); fx = fx if l == 1 else "Flux=" + str(l) + "*(" + fx[5:] + ")"
    t = [f"* {titre}", f'.include "{MODELE}"', "* ---- entrée"]
    if lisn: t.append(lisn)
    else: t += [f"V1   vin 0 DC {vin}", f"Lcab vin vc 1u Rser=50m ic={iin0:.4f}", f"Vin  vc {n('C1.1')} 0"]
    t += [f"C1   {n('C1.1')} {n('C1.2')} 470u Rser=10m{esl('5n')} ic={vin - .05 * iin0:.5g}", f"C9   {n('C9.1')} {n('C9.2')} 0.8u Rser=5m{esl('0.6n')} ic={vin - .05 * iin0:.5g}",
          "* ---- T1 : fuites constantes, coeur saturable, transformateur idéal 1:1", f"Vl1  {n('T1.1')} w1 0", f"L1   w1 n1 {LK*l:.4g} Rser={DCR} ic=0", f"Lm   n1 {n('T1.3')} {fx} Rser=0 ic={im0}", f"Rfe  n1 {n('T1.3')} {RFE:g}",
          f"Cw   {n('T1.1')} {n('T1.3')} 9.3p Rser=5", f"E2   {n('T1.2')} x2 n1 {n('T1.3')} 1", "Vs2  x2 n2 0", f"F1   n1 {n('T1.3')} Vs2 -1", f"L2   n2 {n('T1.4')} {LK*l:.4g} Rser={DCR} ic={im0}",
          "* ---- Q1, écrêteur, shunt", f"X1   {n('Q1.2')} {n('Q1.1')} {n('Q1.3')} IPD050N10N5", f"Vcl  {n('D1.1')} kcl 0", f"Dcl  {'acl' if e else n('D1.2')} kcl DCL", *([f"Lcl  acl {n('D1.2')} 2n Rser=1m"] if e else []),
          ".model DCL D(BV=47.8 IBV=0.001 RS=1 CJO=1.476e-09 VJ=0.7 M=0.3604)", f"Rsh  {n('R19.2')} shm 10m", f"Lsh  shm shv {lsh:g} Rser=0" if lsh else "Rlsh shm shv 1u", "Vsh  shv 0 0",
          "* ---- U1 (5 ohms à la charge, 0,55 ohm à la décharge), R11, R7, C19", f"V8   v8 0 8.25", f"R8   v8 {n('C19.1')} 0.2", f"C19  {n('C19.1')} {n('C19.2')} 100n Rser=20m{esl('0.6n')}",
          f"Bh   {n('U1.1')} {n('U1.5')} I=v({n('U1.1')},{n('U1.5')})*v(drv)/5", f"Bl   {n('U1.5')} {n('U1.2')} I=v({n('U1.5')},{n('U1.2')})*(1-v(drv))/0.55", f"R11  {n('R11.1')} {n('R11.2')} 1", f"R7   {n('Q1.1')} 0 100k",
          "* ---- mesure : R27, C47, D5", f"R27  {n('R27.1')} {n('R27.2')} {r27}", f"C47  {n('C47.1')} {n('C47.2')} 100p", f"Cd5  {n('R27.2')} 0 {dict(typ='10p', max='20p')[cas]}",
          "* ---- secondaire : Q2 bloqué + diode idéale (décision du concepteur, étape 5)", f"X2   {n('Q2.2')} {n('Q2.3')} {n('Q2.3')} IPD050N10N5", f"Dsr  {n('Q2.3')} dsr DSR", f"Lsr  dsr {n('Q2.2')} 2.5n Rser=1m" if e else f"Rlsr dsr {n('Q2.2')} 1m", ".model DSR D(Ron=5m Roff=1Meg Vfwd=" + f"{vf} Epsilon=0.02)",
          f"Rd4  {n('D4.1')} nd4 1.566", f"Dd4  {n('D4.2')} nd4 D54", ".model D54 D(BV=60.0 IBV=0.001 CJO=1.2022e-09 VJ=0.7 M=0.3584)"]
    ic = f" ic={vc0:.4f}" if vc0 else ""
    t += [f"C3   {n('C3.1')} {n('C3.2')} 330u Rser=6.5m{esl('3n')}{ic}", f"C4   {n('C4.1')} {n('C4.2')} 330u Rser=6.5m{esl('3n')}{ic}", f"C44  {n('C44.1')} {n('C44.2')} 1u Rser=10m{esl('0.6n')}{ic}", f"R25  {n('R25.1')} {n('R25.2')} 10m", f"Rdiv {n('C3.1')} {n('C3.2')} 66k", masse_sec]
    if snub: t.append(f"Csn  {n('Q2.2')} snb {snub[1]:g}\nRsn  snb {n('Q2.3')} {snub[0]:g}")                     # amortisseur RC aux bornes de Q2
    t += [f"R5   {n('Q5.2')} q5s 5m", f"L5   q5s {n('Q5.3')} 2.5n Rser=0" if e else f"Rl5 q5s {n('Q5.3')} 1u"]
    t += [f"Vch  {n('Out1.1')} och 0", f"Rl   och {n('Out1.2')} {r}"]
    if court is not None: t += ["Vcc  ccc 0 1" if court == 0 else f"Vcc  ccc 0 PWL(0 0 {court:.8g} 0 {court + 1e-7:.8g} 1)", f"Scc  och oc2 ccc 0 SCC", f"Lcc  oc2 {n('Out1.2')} {lsc:g} Rser=0", f".model SCC SW(Vt=0.5 Vh=-0.4 Ron={rsc} Roff=10meg)"]
    t += ["* ---- cuivre : nœuds de commutation vers leur masse (capa.py), puis inductances couplées", f"Csw1 {n('T1.3')} 0 45p", f"Csw2 {n('T1.2')} {n('Q2.3')} 40p", *u.txt]
    t += [f"Vpwm pwmv 0 PULSE(0 3.3 {t0:g} 3n 3n {dmax * T:.6g} {T:g})", f"Bpwm pwmi 0 V=v(pwmv){'*u(v(uh)-1u)' if boucle else ''}", "Rpwm pwmi pwm 50"]      # boucle fermée : pas de PWM quand la consigne est nulle
    amp = f"11*v({n('U14.3')})-10*v({n('R28.2')})" if n('R28.2') != "0" else f"11*v({n('U14.3')})"
    t.append(chaine(cas, cons if boucle is None else f"{SOMME:.6g}*v(ic)", amp, seuil) if protege else f"Bdr dri 0 V=v(pwm)/3.3\nA1 dri 0 0 0 0 xd drv 0 BUF Vhigh=1 Vlow=0 Trise=5n Td=13n\n")
    if boucle: t.append(commande(vout, *boucle).replace("v(nesr)", f"v({n('C3.1')},{n('C3.2')})"))
    t += [extra, ".options reltol=1e-4 plotwinsize=0", f".save {save or defaut(n, court, protege, boucle)}", f".tran 0 {fin:.9g} {debut:.9g} {pas:g}", ".end"]
    return "\n".join(x for x in t if x) + "\n"


def defaut(n, court=None, protege=True, boucle=None):
    s = f"v({n('Q1.2')}) v({n('Q1.1')}) v({n('Q1.3')}) v({n('Q2.2')}) v({n('Q2.3')}) v({n('C3.1')}) v({n('C3.2')}) i(Lm) i(Vl1) i(Vs2) i(Vsh) i(Vcl) i(Vch) v(drv)"
    if protege: s += " v(isns) v(som) v(cons) v(comp) v(lebl) v(npreocp) v(nprereg) v(qt) v(ocpcyc) v(ocpprec) v(fault) v(pwm)"
    if court is not None: s += " i(Lcc)"
    if boucle: s += " v(ic) v(ref)"
    return " ".join(dict.fromkeys(s.split()))
