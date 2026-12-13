"""Étape 2 : fiches du gendarme et netlists de la boucle de courant seule.

Banc : celui de l'étape 1 (interrupteur R_on 1 mΩ, diode N = 0,01, 1:1,
k = 1), Cout remplacé par une source raide de 12,6 V, commande en courant
crête :

  - fenêtre de conduction : PULSE de 0 à D_max·T, fronts de 1 ps ; l'allumage
    tombe donc sur un point de rupture (étape 1) ;
  - mesure : cs = i(Vsh) + rampe (1 V par A ; rampe en dent de scie de pente
    Se, ou nulle) ;
  - comparateur cs > Ic : pont analogique/numérique XSPICE (adc_bridge),
    qui remet à zéro une bascule SR (d_srlatch) réarmée au début de chaque
    cycle ; la sortie de la bascule passe par un retard pur de 124 ns sur le
    front descendant seulement (d_buffer), puis par un pont
    numérique/analogique (dac_bridge, fronts de 1 ps). L'allumage suit la
    fenêtre de quelques ps, l'ouverture suit le basculement de 124 ns ;
  - commande de l'interrupteur : fenêtre × bascule.

Les fronts numériques sont placés à la picoseconde (vérifié sur un essai
XSPICE) ; seul l'instant où le comparateur bascule est arrondi au pas
d'intégration, d'où une erreur sur le courant d'ouverture d'au plus
pas_max·(m₁ + Se).

Variantes par cas : perturbation de vallée δ ∈ {0, +0,2, −0,2} A (condition
initiale de L1), pas maximal 0,5 et 0,25 ns.
"""
import json
import pathlib

ICI = pathlib.Path(__file__).resolve().parent
ATT = json.loads((ICI / "etape2_attendu.json").read_text(encoding="utf-8"))
T, TD, DMAX = ATT["T"], ATT["td_s"], ATT["d_max"]
N_PER = 24
T_FRONT = 1e-12

FICHE = '''# FICHE DE BANC — étape 2 du plan de simulation (révision 4) : boucle de courant seule
# Cas : {cas}. Générée par gen_etape2.py depuis etape2_attendu.json.

[montage]
inductance    = "MSD1514-103ME 10 µH, 1:1, k = 1 (fuite au §4 seulement)"
topologie     = "flyback 1:1"
mode          = "CCM"
diode         = "diode quasi idéale de l'étape 1 : modèle D, N = 0,01, RS = 1 mΩ"
interrupteur  = "interrupteur idéal R_on 1 mΩ, commandé par la boucle de courant : comparateur (adc_bridge XSPICE), bascule SR (d_srlatch) réarmée à chaque cycle, retard pur de 124 ns sur le front de coupure (d_buffer), fenêtre D_max = 0,75"
reseau_entree = "source de tension idéale, Vin raide"
sortie        = "source de tension raide de 12,6 V à la place de Cout (plan §7, étape 2 : m₂ = Vout/L connu)"
rp_rs         = "aucune : ni Rds, ni R19, ni DCR (banc idéal)"

[conditions]
vin_v  = {vin}
vout_v = 12.6
fsw_hz = 200e3
commande = "PCMC, consigne fixe Ic = {ic:.4f} A (1 V/A), rampe Se = {se:.3g} A/s"
duty   = {duty:.6f}          # attendu, non imposé : D = Vout/(Vin + Vout)
dvdt_v_ns = {dvdt:.0f}
justification_vitesse = "interrupteur idéal ; fenêtre de conduction et sortie de la bascule à fronts de 1 ps, comme à l'étape 1 : l'allumage tombe sur un point de rupture, l'ouverture sur le front du dac_bridge, placé à la ps près"
pas_max_s = 5.0e-10
justification_pas = "l'instant de basculement du comparateur est arrondi au pas : erreur sur le courant d'ouverture ≤ pas_max·(m1 + Se) = {err:.2f} mA, contre une perturbation de 200 mA ; vérifié en refaisant le lot à 0,25 ns"
reltol = 1e-5
justification_reltol = "comme à l'étape 1 ; plus de résonance LC (Cout remplacé par une source)"
conditions_initiales = "courant de vallée du régime établi {ival:.4f} A, plus la perturbation δ (0 ou ±0,2 A) sur L1"
fenetre_s = {fen:.3e}

[mesurande]
grandeur = "rapport α de la perturbation du courant de vallée d'un cycle au suivant ; dépassement du courant au-delà du seuil pendant le retard"
reference = "α = −(m₂ − Se)/(m₁ + Se) = {alpha:+.4f} ; dépassement m₁·t_d = {dep:.4f} A"
tolerance = 0.03
controles = "α à ±0,03 ; dépassement à 10 % ; mode CCM : vallée > 0 (attendu {ival:.4f} A)"
regime   = "transitoire"
asservi  = false

[provenance]
inductance = "datasheet"       # MSD1514-103ME p.2
retard     = "spec"            # 124 ns, plan §7 (somme de la chaîne de coupure)
rampe      = "deduite"         # Se = m₂/2 au coin 11 V, plan §4.6
consigne   = "deduite"         # crête de l'étape 1 au même point
k_couplage = "POSEE"           # 1 à cette étape, 0,9798 à l'étape 4
vout_raide = "spec"            # plan §7, étape 2
'''

NETLIST = '''* Étape 2, boucle de courant seule : {cas}, delta = {delta:+g} A, pas {pas:g} s
V1   vin 0 DC {vin}
L1   vin np 10u ic={il1:.6f}
L2   0 ns 10u ic=0
K1   L1 L2 1
S1   np nsw g 0 SWM
Vsh  nsw 0 DC 0
D1   ns nout DID
Vo   nout 0 DC 12.6
* commande en courant crête
Vwin win 0 PULSE(0 1 0 {tf:g} {tf:g} {pw_win:.9e} {T:.6e})
Vst  st 0 PULSE(0 1 {t_st:.9e} {tf:g} {tf:g} 1e-08 {T:.6e})
{rampe}
Bcs  cs 0 V = i(Vsh) + v(rmp)
Bd   cmpa 0 V = v(cs) - {ic:.6f}
Aadc [cmpa] [dcmp] adc0
Aads [st] [dst] adc5
Asr  dst dcmp un zero zero arm armn bascule
Adl  arm armd retard
Aun  un haut
Azer zero bas
Adac [armd] [varm] dac1
Bg   g 0 V = v(win) * v(varm)
Rvarm varm 0 1meg
.model adc0 adc_bridge(in_low=0 in_high=0 rise_delay=1e-12 fall_delay=1e-12)
.model adc5 adc_bridge(in_low=0.5 in_high=0.5 rise_delay=1e-12 fall_delay=1e-12)
.model retard d_buffer(rise_delay=1e-12 fall_delay={td:.6e})
.model bascule d_srlatch(sr_delay=1e-12 enable_delay=1e-12 set_delay=1e-12 reset_delay=1e-12 rise_delay=1e-12 fall_delay=1e-12 ic=1)
.model haut d_pullup
.model bas d_pulldown
.model dac1 dac_bridge(out_low=0 out_high=1 t_rise=1e-12 t_fall=1e-12)
.model SWM SW(Ron=1m Roff=1meg Vt=0.5 Vh=0)
.model DID D(IS=1e-14 N=0.01 RS=1m)
.options reltol=1e-5 plotwinsize=0
.save v(cs) v(g) v(ns) v(np) i(L1) i(L2) i(Vsh)
.tran {pas:g} {tstop:.6e} 0 {pas:g} uic
.end
'''

DELTAS = {"ref": 0.0, "plus": 0.2, "moins": -0.2}
PAS = {"p500ps": 5e-10, "p250ps": 2.5e-10}


def fiche(c):
    return FICHE.format(cas=c["cas"], vin=c["vin"], ic=c["ic_seuil_A"],
                        se=c["se_A_s"], duty=c["duty"],
                        dvdt=(c["vin"] + c["vout"]) / (T_FRONT * 1e9),
                        err=1e3 * 5e-10 * (c["m1_A_s"] + c["se_A_s"]),
                        ival=c["ival_A"], fen=N_PER * T, alpha=c["alpha"],
                        dep=c["depassement_A"])


def netlist(c, delta, pas):
    if c["se_A_s"]:
        rampe = (f"Vrmp rmp 0 PULSE(0 {c['se_A_s'] * T:.6f} 0 {T - 2 * T_FRONT:.9e} "
                 f"{T_FRONT:g} 1e-15 {T:.6e})")
    else:
        rampe = "Vrmp rmp 0 DC 0"
    return NETLIST.format(cas=c["cas"], delta=delta, pas=pas, vin=c["vin"],
                          il1=c["ival_A"] + delta, tf=T_FRONT,
                          pw_win=DMAX * T - T_FRONT, T=T, t_st=0.0,
                          rampe=rampe, ic=c["ic_seuil_A"], td=TD,
                          tstop=N_PER * T)


def main():
    cirs = []
    for c in ATT["cas"]:
        (ICI / f"banc_{c['cas']}.toml").write_text(fiche(c), encoding="utf-8")
        for np_, pas in PAS.items():
            for nd, d in DELTAS.items():
                dossier = ICI / "runs" / c["cas"] / f"{np_}_{nd}"
                dossier.mkdir(parents=True, exist_ok=True)
                p = dossier / f"{c['cas']}.cir"
                p.write_text(netlist(c, d, pas), encoding="utf-8")
                cirs.append(dict(cas=c["cas"], pas=np_, delta=nd, cir=p))
    return cirs


if __name__ == "__main__":
    for x in main():
        print(x["cir"].relative_to(ICI))
