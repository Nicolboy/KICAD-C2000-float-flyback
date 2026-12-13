"""Étape 4a : fiches du gendarme et netlists, étage de puissance réaliste.

Étage de puissance des étapes 0 et 3 (Rp, Rs, interrupteur idéal R_on 1 mΩ,
diode quasi idéale, Cout et son ESR maximale, charge R, Vin raide),
commande fixe au t_on du régime établi de l'étape 0, plus :
  cn    : C_nœud 2 nF et clamp SMCJ43A, tous deux entre SW_PRI (np) et GND ;
  fuite : en plus, k = 0,9798.

Clamp : modèle de gen_asc.py, D(BV=47.8 IBV=1m RS=1.0), cathode sur SW_PRI.
Sondes : Vcl en série avec le clamp, Vsh sous l'interrupteur.
Énergies intégrées dans ngspice (sources B dans 1 F), lues aux bornes d'une
fenêtre d'un nombre entier de périodes : clamp ∫v·i, interrupteur ∫v·i,
conduction de l'interrupteur ∫R_on·i².
"""
import json
import pathlib

ICI = pathlib.Path(__file__).resolve().parent
ATT = json.loads((ICI / "etape4a_attendu.json").read_text(encoding="utf-8"))
T = ATT["T"]
T_FRONT = 1e-12
PAS = 1.85e-9
N_FIN = 130
R_ON = 1e-3

FICHE = '''# FICHE DE BANC — étape 4a du plan de simulation (révision 4) : étage de puissance réaliste
# Point {nom}, ajout « {ajout} ». Générée par gen_etape4a.py depuis etape4a_attendu.json.

[montage]
inductance    = "MSD1514-103ME 10 µH, 1:1, k = {k:.4f}{fuite_txt}"
topologie     = "flyback 1:1"
mode          = "{mode}"
diode         = "diode quasi idéale de l'étape 1 : modèle D, N = 0,01, RS = 1 mΩ (Q2 + U12 remplacés)"
interrupteur  = "interrupteur idéal R_on 1 mΩ commandé en tension, commande fixe (Q1 remplacé)"
reseau_entree = "source de tension idéale, Vin raide"
sortie        = "Cout {c_uf:g} µF et son ESR {esr_mohm:.2f} mΩ (maximale), charge R = {r:g} Ω"
noeud         = "C_nœud 2 nF (POSÉE : Coss de Q1, SMCJ43A, U12) et clamp SMCJ43A entre SW_PRI et GND, modèle D(BV=47.8 IBV=1m RS=1.0) de gen_asc.py"
rp_rs         = "Rp = {rp_mohm:.0f} mΩ, Rs = {rs_mohm:.0f} mΩ, comme l'étape 0"

[conditions]
vin_v  = {vin}
vout_v = {vout}
fsw_hz = 200e3
commande = "rapport cyclique fixe, boucle ouverte"
duty   = {duty:.6f}          # t_on du régime établi de l'étape 0 (k = 1, sans C_nœud)
dvdt_v_ns = {dvdt:.0f}
justification_vitesse = "interrupteur idéal, comme aux étapes 1 à 3 : allumage sur un point de rupture (front de 1 ps). La décharge de C_nœud dans R_on (τ = 2 ps) est suivie par le pas automatique"
pas_max_s = {pas:.3e}
justification_pas = "dixième de la plus courte constante de la table de l'étape 0 (1,85 ns) ; la résonance de la fuite (178 ns) a 96 pas par période"
reltol = 1e-5
justification_reltol = "comme à l'étape 1 : résonance LC de sortie peu amortie"
conditions_initiales = "régime établi de l'étape 0 : vallée {ival:.4f} A, vC = {vc:.4f} V ; C_nœud à 0"
fenetre_s = {fen:.4e}
justification_fenetre = "3 fois la constante lente du modèle de l'étape 0 en boucle ouverte ({tau_ms:.2f} ms) ; mesures sur les {nfin} dernières périodes"

[mesurande]
grandeur = "{grandeur}"
{ordre}reference = "{reference}"
tolerance = 0.10
regime   = "etabli"
asservi  = false

[provenance]
inductance  = "datasheet"       # MSD1514-103ME p.2, fuite 0,40 µH typ.
c_noeud     = "POSEE"           # 2 nF
clamp       = "datasheet"       # SMCJ43A, BV 47,8 V à 1 mA, Vc 69,4 V à 21,7 A (smcj43a.yaml)
k_couplage  = "{prov_k}"
cout_esr    = "datasheet"       # 16SVPG330M, ESR maximale
'''


def netlist(nom, ajout):
    p = ATT["points"][nom]
    k = ATT["K_FUITE"] if ajout == "fuite" else 1.0
    fen = 3 * p["tau_lent"]
    pw = p["duty"] * T - T_FRONT
    t_sauve = fen - N_FIN * T
    c = ATT["CLAMP"]
    return f"""* Étape 4a, {nom}, ajout {ajout} : C_nœud + clamp{' + fuite' if ajout == 'fuite' else ''}, commande fixe
V1   vin 0 DC {p['vin']}
Rp   vin nl {ATT['RP'] - R_ON:.6g}
L1   nl np {ATT['L']:.6g} ic={p['ival']:.6f}
L2   0 ns {ATT['L']:.6g} ic=0
K1   L1 L2 {k:.6f}
Vg   g 0 PULSE(0 1 0 {T_FRONT:g} {T_FRONT:g} {pw:.9e} {T:.6e})
S1   np nsw g 0 SWM
Vsh  nsw 0 DC 0
Cn   np 0 {ATT['C_NODE']:.6g} ic=0
Vcl  np ncl DC 0
Dcl  0 ncl DCL
Rs   ns nd {ATT['RS'] - 1e-3:.6g}
D1   nd nout DID
Rc   nout nesr {ATT['ESR']:.6g}
C1   nesr 0 {ATT['C']:.6g} ic={p['vc']:.6f}
Rl   nout 0 {p['r']:g}
* énergies intégrées (J)
Becl 0 jcl I = v(np) * i(Vcl)
Cecl jcl 0 1 ic=0
Besw 0 jsw I = v(np) * i(Vsh)
Cesw jsw 0 1 ic=0
Besr 0 jsr I = {R_ON:g} * i(Vsh) * i(Vsh)
Cesr jsr 0 1 ic=0
.model SWM SW(Ron={R_ON:g} Roff=1meg Vt=0.5 Vh=0)
.model DID D(IS=1e-14 N=0.01 RS=1m)
.model DCL D(BV={c['BV']:g} IBV={c['IBV']:g} RS={c['RS']:g})
.options reltol=1e-5 plotwinsize=0
.tran 20n {fen:.9e} {t_sauve:.9e} {PAS:g} uic
.save v(np) v(nout) v(nesr) v(g) i(L1) i(L2) i(Vcl) i(Vsh) v(jcl) v(jsw) v(jsr)
.end
"""


def fiche(nom, ajout):
    p = ATT["points"][nom]
    fuite = ajout == "fuite"
    if fuite:
        grandeur = "puissance du clamp et fréquence de résonance de la fuite"
        ordre = f"ordre_de_grandeur_w = {max(p['p_clamp_modele'], 0.05):.3f}\n"
        reference = (f"clamp {p['p_clamp_modele']:.2f} W (formule corrigée, clamp entre SW_PRI et GND) ; "
                     f"résonance {ATT['f_fuite'] / 1e6:.3f} MHz")
    else:
        grandeur = "fréquence de la vallée (DCM), tension et perte d'allumage, clamp inactif"
        ordre = ""
        reference = (f"vallée {ATT['f_vallee'] / 1e6:.4f} MHz ; perte d'allumage ½·C_nœud·V_on²·f ; "
                     "courant de clamp nul (Vds max = Vin + Vout < BV)")
    return FICHE.format(
        nom=nom, ajout=ajout, k=ATT["K_FUITE"] if fuite else 1.0,
        fuite_txt=", fuite 0,40 µH" if fuite else ", sans fuite",
        mode="CCM" if p["ccm"] else "DCM", c_uf=ATT["C"] * 1e6, esr_mohm=ATT["ESR"] * 1e3,
        r=p["r"], rp_mohm=ATT["RP"] * 1e3, rs_mohm=ATT["RS"] * 1e3, vin=p["vin"], vout=p["vout"],
        duty=p["duty"], dvdt=(p["vin"] + p["vout"]) / (T_FRONT * 1e9), pas=PAS, ival=p["ival"],
        vc=p["vc"], fen=3 * p["tau_lent"], tau_ms=p["tau_lent"] * 1e3, nfin=N_FIN,
        grandeur=grandeur, ordre=ordre, reference=reference,
        prov_k="datasheet" if fuite else "POSEE")


def main():
    cirs = []
    for ajout, noms in ATT_AJOUTS.items():
        for nom in noms:
            b = f"{nom}_{ajout}"
            (ICI / f"banc_{b}.toml").write_text(fiche(nom, ajout), encoding="utf-8")
            d = ICI / "runs" / b
            d.mkdir(parents=True, exist_ok=True)
            p = d / f"{b}.cir"
            p.write_text(netlist(nom, ajout), encoding="utf-8")
            cirs.append(dict(boucle=b, point=nom, ajout=ajout, cir=p))
    return cirs


ATT_AJOUTS = {"cn": ("R1", "R2", "dcm_leger"), "fuite": ("R1", "R2", "par_11V_6V3", "ser_25V_12V6")}

if __name__ == "__main__":
    for c in main():
        print(c["cir"].relative_to(ICI))
