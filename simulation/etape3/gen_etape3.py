"""Étape 3 : fiches du gendarme et netlists des boucles externes.

Étage de puissance : celui de l'étape 0 (§H.1), commuté. Interrupteur R_on
1 mΩ et diode N = 0,01 de l'étape 1, Rp et Rs (R_on et RS de la diode
déduits), Cout et son ESR, charge R, Vin raide, k = 1.

Chaîne de retour, comme etape0_analytique.h_mesure, sur la tension de Cout
v(nesr) (prémisse de l'étape 0 : la sortie du modèle est vC, pas vout) :
  K_FB, pôles F_DIV, F_AMC et F_RC (RC tamponnés), écart à la consigne,
  retard pur T_AMC + t_dig = 3,2 + 7,5 µs (ligne de transmission sans perte,
  adaptée aux deux bouts ; elle porte l'ÉCART, nul au régime établi, pour
  que son historique initial nul soit cohérent).

Injection en série (Middlebrook) : x = y + v_inj, où y est l'écart retardé
et x l'entrée du correcteur. Avec une boucle à contre-réaction, y/x = −L,
donc L = −Y/X à la fréquence d'injection.

Correcteurs de l'étape 0 en éléments continus :
  - type III (VMC) : intégrateur, puis deux avance-retard
    (1 + s/ωz)/(1 + s/ωp) = a + (1 − a)/(1 + s/ωp), a = ωp/ωz ;
  - PI (PCMC) : k + k·ωz/s, puis le pôle à 80 kHz, puis h_cons (V_FS/GAIN_I
    et deux pôles à 15 kHz) jusqu'au seuil de courant (1 V/A).
Tous leurs états partent du régime établi de l'étape 0.

Modulateurs :
  - VMC : comparaison de la commande à une dent de scie 0…1 de période T
    (échantillonnage naturel, front arrière) ;
  - PCMC : la chaîne de l'étape 2 (comparateur XSPICE, bascule réarmée en
    début de cycle, retard pur de 124 ns sur la coupure, fenêtre D_max
    0,75), plus le blanking de 200 ns et la rampe Se = 0,63 A/µs partant de
    l'allumage, comme le modèle de l'étape 0.

Mesure : fenêtre d'un nombre entier, pair, de périodes d'injection (donc de
découpage), d'au moins 5 ms, après l'établissement. Les composantes de
Fourier de x et y à la fréquence d'injection sont intégrées DANS ngspice
(sources B en courant dans 1 F, porte sur la fenêtre), sur toute la fenêtre
et sur sa première moitié :
    n_c = (200/Tw)·∫ v·cos(ωt) dt,  n_s = (200/Tw)·∫ v·sin(ωt) dt,
soit 100 fois les coefficients de Fourier. Phaseur V = (n_c − j·n_s)/100.
(`.options interp` de ngspice-47 n'est pas exploitable en batch : il écrit
tous les pas, avec des instants répétés, sous un en-tête qui en annonce
moins.) Les cas de base n'enregistrent que les 130 dernières périodes (650 µs) ; le cas
le plus proche de fc enregistre toute la fenêtre, pour les figures.
"""
import json
import math
import pathlib

ICI = pathlib.Path(__file__).resolve().parent
ATT = json.loads((ICI / "etape3_attendu.json").read_text(encoding="utf-8"))
T = ATT["T"]
T_FRONT = 1e-12
T_PORTE = 1e-9             # front de la porte de mesure ; écrit en pleine précision : à 9
                           # décimales, t0 et t0 + 1 ps se confondaient à 10 ms (front de durée
                           # nulle, pas effondré à 45 ps, .raw de 13 Go, 2026-12-13)
TSTEP = 20e-9
N_FIN = 130                # périodes enregistrées en fin de run (cas sans figure) : 650 µs,
                           # plus de 3·L/R_boucle = 585 µs (gendarme D5), pour voir une dérive
PAS = {"p2ns": 2e-9, "p1ns": 1e-9}
AMPL_REL = 0.005           # injection : environ 0,5 % de Vout sur vC près de fc ; à 1 %, la
                           # consigne du PCMC varie de 3,7 à 7,6 A à 2 kHz (essai du 2026-12-13)
FEN_MIN = 5e-3


def fenetre(b, f):
    """Établissement puis fenêtre de mesure (nombre pair de périodes)."""
    t_etab = max(10e-3, 1.5 / b["fc"])
    m = max(2, math.ceil(FEN_MIN * f))
    m += m % 2
    return t_etab, m / f


FICHE = '''# FICHE DE BANC — étape 3 du plan de simulation (révision 4) : boucles externes
# Boucle : {boucle}. Générée par gen_etape3.py depuis etape3_attendu.json.

[montage]
inductance    = "MSD1514-103ME 10 µH, 1:1, k = 1 (fuite au §4 seulement)"
topologie     = "flyback 1:1"
mode          = "{mode_c}"
diode         = "diode quasi idéale de l'étape 1 : modèle D, N = 0,01, RS = 1 mΩ"
interrupteur  = "{interrupteur}"
reseau_entree = "source de tension idéale, Vin raide"
sortie        = "Cout {c_uf:g} µF et son ESR {esr_mohm:.0f} mΩ (maximale), charge R = {r:g} Ω"
rp_rs         = "Rp = {rp_mohm:.0f} mΩ (Rds + R19 + DCR), Rs = {rs_mohm:.0f} mΩ (Rds + DCR), comme l'étape 0"

[conditions]
vin_v  = {vin}
vout_v = {vout}
fsw_hz = 200e3
commande = "{commande}"
duty   = {duty:.6f}          # attendu, non imposé : t_on/T du régime établi de l'étape 0
dvdt_v_ns = {dvdt:.0f}
justification_vitesse = "interrupteur idéal, comme aux étapes 1 et 2 : allumage sur un point de rupture (front de 1 ps), ouverture {ouverture}"
pas_max_s = 2.0e-9
justification_pas = "{just_pas}"
reltol = 1e-5
justification_reltol = "comme à l'étape 1 : résonance LC de sortie peu amortie (Q ≈ 2)"
conditions_initiales = "régime établi de l'étape 0 : vallée {ival:.4f} A sur L1, vC = {vc:.4f} V sur Cout, états du correcteur et des filtres à leur valeur d'équilibre"
fenetre_s = {fen:.4e}

[mesurande]
grandeur = "gain de boucle L(f) par injection en série, L = −Y/X à la fréquence d'injection ; fc et MP interpolées sur 5 fréquences"
reference = "étape 0 : fc = {fc:.1f} Hz, MP = {pm:.2f}°"
tolerance = 0.10
controles = "fc à ±10 %, MP à ±5° ; stationnarité : L sur les deux moitiés de la fenêtre ; linéarité : amplitude d'injection ×0,5 et ×2 au voisinage de fc"
regime   = "etabli"
asservi  = true

[provenance]
inductance  = "datasheet"       # MSD1514-103ME p.2
correcteur  = "deduite"         # étape 0, etape0_pcmc_correcteurs.json
chaine      = "datasheet"       # AMC0311R (pôle 120 kHz, retard 3,2 µs), diviseur et RC du schéma
retard_num  = "POSEE"           # 1,5 T, plan §6.2
k_couplage  = "POSEE"           # 1 à cette étape, 0,9798 à l'étape 4
'''

PUISSANCE = '''V1   vin 0 DC {vin}
Rp   vin nl {rp:.6g}
L1   nl np {L:.6g} ic={ival:.6f}
L2   0 ns {L:.6g} ic=0
K1   L1 L2 1
S1   np nsw g 0 SWM
Vsh  nsw 0 DC 0
Rs   ns nd {rs:.6g}
D1   nd nout DID
Rc   nout nesr {esr:.6g}
C1   nesr 0 {C:.6g} ic={vc:.6f}
Rl   nout 0 {r:g}
* chaîne de retour (vC -> écart retardé)
Bm0  m0 0 V = {kfb:.9g} * v(nesr)
Rm1  m0 m1 1
Cm1  m1 0 {c_div:.6e} ic={m0:.9g}
Bm1  m1b 0 V = v(m1)
Rm2  m1b m2 1
Cm2  m2 0 {c_amc:.6e} ic={m0:.9g}
Bm2  m2b 0 V = v(m2)
Rm3  m2b m3 1
Cm3  m3 0 {c_rc:.6e} ic={m0:.9g}
Vref ref 0 DC {m0:.9g}
Be   e 0 V = v(ref) - v(m3)
Rt1  e ta 50
Tdl  ta 0 tb 0 Z0=50 TD={td:.6e}
Rt2  tb 0 50
By   y 0 V = 2 * v(tb)
Vinj x y SIN(0 {ampl:.6g} {f:.9g})
* projection de Fourier à la fréquence d'injection, sur la fenêtre (gw)
* et sur sa première moitié (g1)
Vgw  gw 0 PWL(0 0 {t0:.15e} 0 {t0p:.15e} 1)
Vg1  g1 0 PWL(0 0 {t0:.15e} 0 {t0p:.15e} 1 {tm:.15e} 1 {tmp:.15e} 0)
Bxc  0 jxc I = {kf:.9g} * v(gw) * v(x) * cos({w:.9g} * time)
Bxs  0 jxs I = {kf:.9g} * v(gw) * v(x) * sin({w:.9g} * time)
Byc  0 jyc I = {kf:.9g} * v(gw) * v(y) * cos({w:.9g} * time)
Bys  0 jys I = {kf:.9g} * v(gw) * v(y) * sin({w:.9g} * time)
Bxc1 0 kxc I = {kh:.9g} * v(g1) * v(x) * cos({w:.9g} * time)
Bxs1 0 kxs I = {kh:.9g} * v(g1) * v(x) * sin({w:.9g} * time)
Byc1 0 kyc I = {kh:.9g} * v(g1) * v(y) * cos({w:.9g} * time)
Bys1 0 kys I = {kh:.9g} * v(g1) * v(y) * sin({w:.9g} * time)
Cxc  jxc 0 1 ic=0
Cxs  jxs 0 1 ic=0
Cyc  jyc 0 1 ic=0
Cys  jys 0 1 ic=0
Cxc1 kxc 0 1 ic=0
Cxs1 kxs 0 1 ic=0
Cyc1 kyc 0 1 ic=0
Cys1 kys 0 1 ic=0
'''

VMC = '''* correcteur type III : k (1 + s/wz1)(1 + s/wz2) / (s (1 + s/wp1)(1 + s/wp2))
Bi   0 ni I = {k:.9g} * v(x)
Ci   ni 0 1 ic={u0:.9g}
Ri   ni 0 1e12
Ba1  a1i 0 V = v(ni)
Ra1  a1i a1 1
Ca1  a1 0 {c_p1:.6e} ic={u0:.9g}
By1  y1 0 V = {a1:.9g} * v(ni) + {b1:.9g} * v(a1)
Ba2  a2i 0 V = v(y1)
Ra2  a2i a2 1
Ca2  a2 0 {c_p2:.6e} ic={u0:.9g}
Bu   dcmd 0 V = {a2:.9g} * v(y1) + {b2:.9g} * v(a2)
* modulateur : dent de scie 0..1, front arrière
Vsaw saw 0 PULSE(0 1 0 {tr_saw:.9e} {tf:g} 1e-15 {T:.6e})
Bg   g 0 V = u(v(dcmd) - v(saw))
.model SWM SW(Ron=1m Roff=1meg Vt=0.5 Vh=0)
.model DID D(IS=1e-14 N=0.01 RS=1m)
.options reltol=1e-5 plotwinsize=0
.save v(x) v(y) v(nesr) v(dcmd) i(L1) i(L2) v(jxc) v(jxs) v(jyc) v(jys) v(kxc) v(kxs) v(kyc) v(kys)
'''

PCMC = '''* correcteur PI : k (1 + wz/s) / (1 + s/wp), puis h_cons
Bi   0 ni I = {kwz:.9g} * v(x)
Ci   ni 0 1 ic={dref:.9g}
Ri   ni 0 1e12
Bs   s0 0 V = {k:.9g} * v(x) + v(ni)
Rq1  s0 q1 1
Cq1  q1 0 {c_p:.6e} ic={dref:.9g}
Bq1  q1b 0 V = {gcons:.9g} * v(q1)
Rq2  q1b q2 1
Cq2  q2 0 {c_cons:.6e} ic={ic0:.9g}
Bq2  q2b 0 V = v(q2)
Rq3  q2b ic 1
Cq3  ic 0 {c_cons:.6e} ic={ic0:.9g}
* commande en courant crête (étape 2) + blanking
Vwin win 0 PULSE(0 1 0 {tf:g} {tf:g} {pw_win:.9e} {T:.6e})
Vst  st 0 PULSE(0 1 0 {tf:g} {tf:g} 1e-08 {T:.6e})
Vbl  bl 0 PULSE(0 1 {tbl:.9e} {tf:g} {tf:g} {pw_bl:.9e} {T:.6e})
Vrmp rmp 0 PULSE(0 {rmp_max:.6f} 0 {tr_rmp:.9e} {tf:g} 1e-15 {T:.6e})
Bcs  cs 0 V = i(Vsh) + v(rmp)
Bd   cmpa 0 V = v(cs) - v(ic)
Aadc [cmpa] [dcmp] adc0
Aads [st] [dst] adc5
Aadb [bl] [dbl] adc5
Aet  [dcmp dbl] drst porte_et
Asr  dst drst un zero zero arm armn bascule
Adl  arm armd retard
Aun  un haut
Azer zero bas
Adac [armd] [varm] dac1
Bg   g 0 V = v(win) * v(varm)
Rvarm varm 0 1meg
.model adc0 adc_bridge(in_low=0 in_high=0 rise_delay=1e-12 fall_delay=1e-12)
.model adc5 adc_bridge(in_low=0.5 in_high=0.5 rise_delay=1e-12 fall_delay=1e-12)
.model porte_et d_and(rise_delay=1e-12 fall_delay=1e-12)
.model retard d_buffer(rise_delay=1e-12 fall_delay={tdc:.6e})
.model bascule d_srlatch(sr_delay=1e-12 enable_delay=1e-12 set_delay=1e-12 reset_delay=1e-12 rise_delay=1e-12 fall_delay=1e-12 ic=1)
.model haut d_pullup
.model bas d_pulldown
.model dac1 dac_bridge(out_low=0 out_high=1 t_rise=1e-12 t_fall=1e-12)
.model SWM SW(Ron=1m Roff=1meg Vt=0.5 Vh=0)
.model DID D(IS=1e-14 N=0.01 RS=1m)
.options reltol=1e-5 plotwinsize=0
.save v(x) v(y) v(nesr) v(ic) i(L1) i(L2) v(jxc) v(jxs) v(jyc) v(jys) v(kxc) v(kxs) v(kyc) v(kys)
'''


def wc(f):
    return 1 / (2 * math.pi * f)


def fiche(b):
    a = ATT
    vmc = b["mode"] == "vmc"
    if vmc:
        inter = ("interrupteur idéal R_on 1 mΩ commandé en tension : comparaison de la commande du "
                 "correcteur type III à une dent de scie de période T (échantillonnage naturel)")
        commande = "VMC, boucle fermée, correcteur type III de l'étape 0 réglé en R1"
        ouv = "au croisement commande / dent de scie, arrondi au pas"
        jp = ("l'ouverture est arrondie au pas : bruit de rapport cyclique ≤ pas/T = 4e-4 par "
              "cycle, contre une modulation de l'ordre de 1e-3 près de fc, projetée sur "
              "des milliers de cycles ; vérifié à 1 ns au voisinage de fc")
    else:
        inter = ("interrupteur idéal R_on 1 mΩ commandé en courant crête : comparateur (adc_bridge), "
                 "blanking 200 ns, bascule SR réarmée à chaque cycle, retard pur de 124 ns sur la "
                 "coupure, fenêtre D_max = 0,75, rampe Se = 0,63 A/µs")
        commande = "PCMC, boucle fermée, correcteur PI de l'étape 0 réglé en R1, RC-RC de consigne à 15 kHz"
        ouv = "sur le front du dac_bridge, placé à la ps près"
        jp = ("l'instant de basculement du comparateur est arrondi au pas : erreur sur le courant "
              "d'ouverture ≤ pas·(m1 + Se) ≤ 6 mA par cycle, contre une modulation de consigne "
              "de l'ordre de 1 A près de fc ; vérifié à 1 ns au voisinage de fc")
    t_etab, _ = fenetre(b, b["injection"][0]["f"])
    fen = max(fenetre(b, i["f"])[1] for i in b["injection"])
    return FICHE.format(
        boucle=b["boucle"], mode_c="CCM" if b["ccm"] else "DCM", interrupteur=inter,
        c_uf=a["C"] * 1e6, esr_mohm=a["ESR"] * 1e3, r=b["r"], rp_mohm=a["RP"] * 1e3,
        rs_mohm=a["RS"] * 1e3, vin=b["vin"], vout=b["vout"], commande=commande,
        duty=b["t_on"] / T, dvdt=(b["vin"] + b["vout"]) / (T_FRONT * 1e9), ouverture=ouv,
        just_pas=jp, ival=b["ival0"], vc=b["vc0"], fen=fen, fc=b["fc"], pm=b["pm"])


def netlist(b, inj, pas, ampl_rel=AMPL_REL, tout=False):
    a = ATT
    t_etab, fen = fenetre(b, inj["f"])
    m0 = a["K_FB"] * b["vc0"]
    txt = f"* Étape 3, {b['boucle']} : injection {inj['f']:.4g} Hz (fsw/{inj['n']}), pas {pas:g} s\n"
    txt += PUISSANCE.format(
        vin=b["vin"], rp=a["RP"] - 1e-3, L=a["L"], ival=b["ival0"], rs=a["RS"] - 1e-3,
        esr=a["ESR"], C=a["C"], vc=b["vc0"], r=b["r"], kfb=a["K_FB"],
        c_div=wc(a["F_DIV"]), c_amc=wc(a["F_AMC"]), c_rc=wc(a["F_RC"]), m0=m0,
        td=a["T_AMC"] + a["t_dig"], ampl=ampl_rel * b["vout"] * a["K_FB"], f=inj["f"],
        t0=t_etab, t0p=t_etab + T_PORTE, tm=t_etab + fen / 2, tmp=t_etab + fen / 2 + T_PORTE,
        w=2 * math.pi * inj["f"], kf=200 / fen, kh=400 / fen)
    c = a["correcteurs"][b["correcteur"]]
    k, par = c["k"], c["params"]
    if b["mode"] == "vmc":
        fz1, fz2, fp1, fp2 = par
        a1, a2 = fp1 / fz1, fp2 / fz2
        txt += VMC.format(k=k, u0=b["u0"], c_p1=wc(fp1), c_p2=wc(fp2), a1=a1, b1=1 - a1,
                          a2=a2, b2=1 - a2, tr_saw=T - T_FRONT, tf=T_FRONT, T=T)
    else:
        fz, fp = par
        txt += PCMC.format(
            kwz=k * 2 * math.pi * fz, k=k, dref=b["d_ref0"], c_p=wc(fp),
            gcons=a["V_FS"] / a["GAIN_I"], c_cons=wc(a["fp_cons"]), ic0=b["u0"], tf=T_FRONT,
            pw_win=a["D_MAX"] * T - T_FRONT, T=T, tbl=a["T_BLANK"],
            pw_bl=T - a["T_BLANK"] - 2 * T_FRONT, rmp_max=a["SE"] * T,
            tr_rmp=T - 2 * T_FRONT, tdc=a["T_D"])
    t_sauve = t_etab if tout else t_etab + fen - N_FIN * T
    txt += f".tran {TSTEP:g} {t_etab + fen:.9e} {t_sauve:.9e} {pas:g} uic\n.end\n"
    return txt


def main():
    cirs = []
    for b in ATT["boucles"]:
        (ICI / f"banc_{b['boucle']}.toml").write_text(fiche(b), encoding="utf-8")
        proche = min(b["injection"], key=lambda i: abs(i["f"] - b["fc"]))["n"]
        for inj in b["injection"]:
            d = ICI / "runs" / b["boucle"] / f"p2ns_n{inj['n']}"
            d.mkdir(parents=True, exist_ok=True)
            p = d / f"{b['boucle']}.cir"
            p.write_text(netlist(b, inj, PAS["p2ns"], tout=inj["n"] == proche), encoding="utf-8")
            cirs.append(dict(boucle=b["boucle"], var="base", n=inj["n"], f=inj["f"], cir=p,
                             figure=inj["n"] == proche))
    return cirs


def variantes():
    """Contrôles au voisinage de fc : pas de 1 ns ; amplitude ×0,5 et ×2."""
    cirs = []
    for b in ATT["boucles"]:
        inj = min(b["injection"], key=lambda i: abs(i["f"] - b["fc"]))
        for var, pas, ar in (("p1ns", PAS["p1ns"], AMPL_REL), ("a05", PAS["p2ns"], AMPL_REL / 2),
                             ("a2", PAS["p2ns"], AMPL_REL * 2)):
            d = ICI / "runs" / b["boucle"] / f"{var}_n{inj['n']}"
            d.mkdir(parents=True, exist_ok=True)
            p = d / f"{b['boucle']}.cir"
            p.write_text(netlist(b, inj, pas, ar), encoding="utf-8")
            cirs.append(dict(boucle=b["boucle"], var=var, n=inj["n"], f=inj["f"], cir=p))
    return cirs


if __name__ == "__main__":
    for x in main() + variantes():
        print(x["cir"].relative_to(ICI))
