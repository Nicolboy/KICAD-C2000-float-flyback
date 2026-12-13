"""Étape 3 bis : fiches du gendarme et netlists, correcteur réellement échantillonné.

Banc de l'étape 3 (gen_etape3.py), avec deux changements :

1. Le retard continu de la chaîne ne porte plus que celui de l'AMC0311R
   (3,2 µs) : le retard numérique est remplacé par la séquence réelle.
2. Le correcteur continu est remplacé par le correcteur discret de
   etape3bis_attendu.py (Tustin précompensé à 2 kHz, forme modale), réalisé
   par des échantillonneurs-bloqueurs sur horloge, à période T :
     - [nT + T/2 − 100 ns, nT + T/2] : l'échantillonneur suit x, puis le
       bloque à nT + T/2 (instant d'échantillonnage de l'ADC) ;
     - [nT + T/2 + 50 ns, +150 ns] : calcul. Les condensateurs « maîtres »
       prennent x_i[n+1] = p_i·x_i[n] + r_i·e[n] et u[n] = Σ x_i[n] + D·e[n],
       lus sur les condensateurs « esclaves » et sur l'échantillon ;
     - [nT + T/2 + 250 ns, +350 ns] : recopie maîtres → esclaves ;
     - [(n+1)T − 100 ns, (n+1)T] : chargement de la commande (shadow), qui
       s'applique à toute la période n + 1.
   Chaque échantillonneur est un interrupteur R_on = 5 Ω sur 1 nF : τ = 5 ns,
   soit 20 τ par fenêtre de 100 ns (erreur e⁻²⁰), résolu au pas de 2 ns.
   Les états partent de l'équilibre (intégrateur à u0, autres modes à 0).

Deux grandeurs mesurées : vC (comme les étapes 0 et 3 : seul le numérique
change) et vout (en plus : zéro d'ESR et repliement de l'ondulation par
l'échantillonnage à mi-période).

Projection de Fourier, fenêtre, établissement et injection : comme à
l'étape 3.
"""
import json
import math
import pathlib
import sys

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / "etape3"))
import gen_etape3 as g3                       # noqa: E402

ATT = json.loads((ICI / "etape3bis_attendu.json").read_text(encoding="utf-8"))
T = ATT["T"]
T_FRONT = g3.T_FRONT
PAS = {"p2ns": 2e-9, "p1ns": 1e-9}
AMPL_REL = g3.AMPL_REL
FENETRE_SH = 100e-9

FICHE = '''# FICHE DE BANC — étape 3 bis du plan de simulation (révision 4) : correcteur échantillonné
# Boucle : {boucle}. Générée par gen_etape3bis.py depuis etape3bis_attendu.json.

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
justification_vitesse = "interrupteur idéal, comme aux étapes 1 à 3 : allumage sur un point de rupture (front de 1 ps)"
pas_max_s = 2.0e-9
justification_pas = "comme à l'étape 3 (vérifié à 1 ns) ; les échantillonneurs ont τ = 5 ns, soit 2,5 pas, et 20 τ par fenêtre ; contrôle à 1 ns en R1"
reltol = 1e-5
justification_reltol = "comme à l'étape 1 : résonance LC de sortie peu amortie (Q ≈ 2)"
conditions_initiales = "régime établi de l'étape 0 : vallée {ival:.4f} A, vC = {vc:.4f} V ; états du correcteur discret à l'équilibre (intégrateur à u0, autres modes à 0)"
fenetre_s = {fen:.4e}

[mesurande]
grandeur = "gain de boucle L(f) par injection en série avec un correcteur ÉCHANTILLONNÉ (mesure sur {grandeur}) ; fc et MP interpolées sur 5 fréquences"
reference = "étape 0 avec retard continu équivalent 1 T : fc = {fc:.1f} Hz, MP = {pm:.2f}°"
tolerance = 0.10
controles = "MP à ±5° du modèle continu (plan, étape 3 bis) ; stationnarité ; amplitude ×0,5 au voisinage de fc"
regime   = "etabli"
asservi  = true

[provenance]
inductance  = "datasheet"       # MSD1514-103ME p.2
correcteur  = "deduite"         # étape 0, discrétisé par Tustin précompensé à 2 kHz
chaine      = "datasheet"       # AMC0311R (pôle 120 kHz, retard 3,2 µs), diviseur et RC du schéma
sequence    = "utilisateur"     # échantillonnage à mi-période, chargement à la période suivante (2026-12-13)
k_couplage  = "POSEE"           # 1 à cette étape, 0,9798 à l'étape 4
cout_esr    = "deduite"         # étape 0 (660 µF, ESR maximale)
'''


def bloc_numerique(b, c):
    """Échantillonneurs-bloqueurs, calcul maître-esclave, chargement."""
    p = [c["A"][i][i] for i in range(len(c["B"]))]
    r, D, x0 = c["B"], c["D"], b["x0"]
    u0 = b["u0"] if b["mode"] == "vmc" else b["d_ref0"]
    w = FENETRE_SH
    l = [f"* correcteur discret (forme modale) : pôles z {', '.join(f'{x:.6g}' for x in p)}",
         f"Vzce ce 0 PULSE(0 1 {T / 2 - w:.9e} {T_FRONT:g} {T_FRONT:g} {w - 2 * T_FRONT:.9e} {T:.6e})",
         f"Vzcm cm 0 PULSE(0 1 {T / 2 + 50e-9:.9e} {T_FRONT:g} {T_FRONT:g} {w:.9e} {T:.6e})",
         f"Vzcs cs_ 0 PULSE(0 1 {T / 2 + 250e-9:.9e} {T_FRONT:g} {T_FRONT:g} {w:.9e} {T:.6e})",
         f"Vzcu cu 0 PULSE(0 1 {T - w:.9e} {T_FRONT:g} {T_FRONT:g} {w - 2 * T_FRONT:.9e} {T:.6e})",
         "Bzes esi 0 V = v(x)",
         "Szes esi eh ce 0 SHM",
         "Czeh eh 0 1n ic=0"]
    for i in range(len(p)):
        l += [f"Bzm{i} mi{i} 0 V = {p[i]:.12g} * v(xs{i}) + {r[i]:.12g} * v(eh)",
              f"Szm{i} mi{i} xm{i} cm 0 SHM",
              f"Czm{i} xm{i} 0 1n ic={x0[i]:.12g}",
              f"Bzs{i} si{i} 0 V = v(xm{i})",
              f"Szs{i} si{i} xs{i} cs_ 0 SHM",
              f"Czs{i} xs{i} 0 1n ic={x0[i]:.12g}"]
    somme = " + ".join(f"v(xs{i})" for i in range(len(p)))
    l += [f"Bzum umi 0 V = {somme} + {D:.12g} * v(eh)",
          "Szum umi um cm 0 SHM",
          f"Czum um 0 1n ic={u0:.12g}",
          "Bzul uli 0 V = v(um)",
          "Szul uli uh cu 0 SHM",
          f"Czuh uh 0 1n ic={u0:.12g}",
          ".model SHM SW(Ron=5 Roff=1e12 Vt=0.5 Vh=0)"]
    return "\n".join(l) + "\n"


def modulateur(b):
    a = ATT
    if b["mode"] == "vmc":
        return (f"Bu   dcmd 0 V = v(uh)\n"
                f"Vsaw saw 0 PULSE(0 1 0 {T - T_FRONT:.9e} {T_FRONT:g} 1e-15 {T:.6e})\n"
                "Bg   g 0 V = u(v(dcmd) - v(saw))\n"
                ".model SWM SW(Ron=1m Roff=1meg Vt=0.5 Vh=0)\n"
                ".model DID D(IS=1e-14 N=0.01 RS=1m)\n"
                ".options reltol=1e-5 plotwinsize=0\n"
                ".save v(x) v(y) v(nesr) v(nout) v(dcmd) v(eh) i(L1) i(L2) v(jxc) v(jxs) v(jyc) v(jys) "
                "v(kxc) v(kxs) v(kyc) v(kys)\n")
    t = g3.PCMC.split("* commande en courant crête (étape 2) + blanking\n")[1]
    t = t.format(tf=T_FRONT, pw_win=a["D_MAX"] * T - T_FRONT, T=T, tbl=a["T_BLANK"],
                 pw_bl=T - a["T_BLANK"] - 2 * T_FRONT, rmp_max=a["SE"] * T,
                 tr_rmp=T - 2 * T_FRONT, tdc=a["T_D"])
    t = t.replace(".save v(x) v(y) v(nesr) v(ic)", ".save v(x) v(y) v(nesr) v(nout) v(ic) v(uh) v(eh)")
    cons = (f"* consigne : d_ref bloqué -> V_FS/GAIN_I -> RC-RC à {a['fp_cons'] / 1e3:g} kHz\n"
            f"Bq1  q1b 0 V = {a['V_FS'] / a['GAIN_I']:.9g} * v(uh)\n"
            f"Rq2  q1b q2 1\n"
            f"Cq2  q2 0 {g3.wc(a['fp_cons']):.6e} ic={b['u0']:.9g}\n"
            f"Bq2  q2b 0 V = v(q2)\n"
            f"Rq3  q2b ic 1\n"
            f"Cq3  ic 0 {g3.wc(a['fp_cons']):.6e} ic={b['u0']:.9g}\n")
    return cons + "* commande en courant crête (étape 2) + blanking\n" + t


def fiche(b):
    a = ATT
    vmc = b["mode"] == "vmc"
    inter = ("interrupteur idéal R_on 1 mΩ commandé en tension : commande bloquée sur la période, "
             "comparée à une dent de scie de période T" if vmc else
             "interrupteur idéal R_on 1 mΩ commandé en courant crête : comparateur (adc_bridge), blanking "
             "200 ns, bascule SR réarmée à chaque cycle, retard pur de 124 ns, fenêtre D_max = 0,75, rampe "
             "Se = 0,63 A/µs ; consigne d_ref bloquée sur la période")
    commande = (f"{'VMC' if vmc else 'PCMC'}, boucle fermée, correcteur numérique de l'étape 0 réglé en R1, "
                "échantillonné à mi-période, chargé à la période suivante")
    t_etab, _ = g3.fenetre(dict(fc=b["attendu"]["1T"]["fc"]), b["injection"][0]["f"])
    fen = max(g3.fenetre(dict(fc=b["attendu"]["1T"]["fc"]), i["f"])[1] for i in b["injection"])
    return FICHE.format(
        boucle=b["boucle"], mode_c="CCM" if b["ccm"] else "DCM", interrupteur=inter,
        c_uf=a["C"] * 1e6, esr_mohm=a["ESR"] * 1e3, r=b["r"], rp_mohm=a["RP"] * 1e3,
        rs_mohm=a["RS"] * 1e3, vin=b["vin"], vout=b["vout"], commande=commande,
        duty=b["t_on"] / T, dvdt=(b["vin"] + b["vout"]) / (T_FRONT * 1e9), ival=b["ival0"],
        vc=b["vc0"], fen=fen, grandeur=b["grandeur"], fc=b["attendu"]["1T"]["fc"],
        pm=b["attendu"]["1T"]["pm"])


def netlist(b, inj, pas, ampl_rel=AMPL_REL):
    a = ATT
    bb = dict(fc=b["attendu"]["1T"]["fc"])
    t_etab, fen = g3.fenetre(bb, inj["f"])
    m0 = a["K_FB"] * b["vc0"]
    txt = (f"* Étape 3 bis, {b['boucle']} : injection {inj['f']:.4g} Hz (fsw/{inj['n']}), "
           f"pas {pas:g} s, correcteur échantillonné\n")
    p = g3.PUISSANCE.format(
        vin=b["vin"], rp=a["RP"] - 1e-3, L=a["L"], ival=b["ival0"], rs=a["RS"] - 1e-3,
        esr=a["ESR"], C=a["C"], vc=b["vc0"], r=b["r"], kfb=a["K_FB"],
        c_div=g3.wc(a["F_DIV"]), c_amc=g3.wc(a["F_AMC"]), c_rc=g3.wc(a["F_RC"]), m0=m0,
        td=a["T_AMC"], ampl=ampl_rel * b["vout"] * a["K_FB"], f=inj["f"],
        t0=t_etab, t0p=t_etab + g3.T_PORTE, tm=t_etab + fen / 2,
        tmp=t_etab + fen / 2 + g3.T_PORTE, w=2 * math.pi * inj["f"], kf=200 / fen, kh=400 / fen)
    if b["grandeur"] == "vout":
        p = p.replace(f"Bm0  m0 0 V = {a['K_FB']:.9g} * v(nesr)", f"Bm0  m0 0 V = {a['K_FB']:.9g} * v(nout)")
        assert "* v(nout)" in p
    txt += p
    txt += bloc_numerique(b, a["correcteurs"][b["correcteur"]])
    txt += modulateur(b)
    t_sauve = t_etab + fen - g3.N_FIN * T
    txt += f".tran {g3.TSTEP:g} {t_etab + fen:.9e} {t_sauve:.9e} {pas:g} uic\n.end\n"
    return txt


def proche(b):
    a1 = b["attendu"]["1T"]
    return min(b["injection"], key=lambda i: abs(i["f"] - a1["fc"]))


def main():
    cirs = []
    for b in ATT["boucles"]:
        (ICI / f"banc_{b['boucle']}.toml").write_text(fiche(b), encoding="utf-8")
        for inj in b["injection"]:
            d = ICI / "runs" / b["boucle"] / f"p2ns_n{inj['n']}"
            d.mkdir(parents=True, exist_ok=True)
            p = d / f"{b['boucle']}.cir"
            p.write_text(netlist(b, inj, PAS["p2ns"]), encoding="utf-8")
            cirs.append(dict(boucle=b["boucle"], var="base", n=inj["n"], f=inj["f"], cir=p))
    return cirs


def variantes():
    """Amplitude ×0,5 au voisinage de fc, partout ; pas de 1 ns en R1 (vC)."""
    cirs = []
    for b in ATT["boucles"]:
        inj = proche(b)
        vs = [("a05", PAS["p2ns"], AMPL_REL / 2)]
        if b["point"] == "R1" and b["grandeur"] == "vC":
            vs.append(("p1ns", PAS["p1ns"], AMPL_REL))
        for var, pas, ar in vs:
            d = ICI / "runs" / b["boucle"] / f"{var}_n{inj['n']}"
            d.mkdir(parents=True, exist_ok=True)
            p = d / f"{b['boucle']}.cir"
            p.write_text(netlist(b, inj, pas, ar), encoding="utf-8")
            cirs.append(dict(boucle=b["boucle"], var=var, n=inj["n"], f=inj["f"], cir=p))
    return cirs


if __name__ == "__main__":
    for x in main() + variantes():
        print(x["cir"].relative_to(ICI))
