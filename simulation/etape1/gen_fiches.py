"""Écrit une fiche banc_<point>.toml par point de test de l'étape 1.

Une fiche par point : le gendarme lit un seul Vin, un seul Vout et un seul
mode par fiche. Les valeurs viennent de etape1_attendu.json (lancer
etape1_attendu.py avant). Les choix du banc (R_on, fronts, pas maximal,
points de test) ont été validés par le concepteur le 2026-12-13.
"""
import json
import math
import pathlib

ICI = pathlib.Path(__file__).resolve().parent
A = json.loads((ICI / "etape1_attendu.json").read_text(encoding="utf-8"))

FRONT_NS = 1e-3   # concepteur, 2026-12-13 : 1 ps (10 ns d'abord, abandonné : voir justification_vitesse)
PAS_MAX_NS = 20.0  # validé par le concepteur le 2026-12-13 : T/250, pour lire Ipk et ΔI (crêtes : pas imposé)

MODELE = '''# FICHE DE BANC — étape 1 du plan de simulation (révision 4)
# Point : {nom}. Préparée le 2026-12-12 depuis etape1_attendu.json.
# Choix du banc (R_on, fronts, pas maximal, points de test) validés par le concepteur le 2026-12-13.

[montage]                 # LE MONTAGE SIMULÉ À CETTE ÉTAPE : banc idéal du plan §7
inductance    = "MSD1514-103ME 10 µH, 1:1, k = 1 (fuite au §4 seulement)"
topologie     = "flyback 1:1"
mode          = "{mode}"
diode         = "diode quasi idéale (redressement Q2 + U12 remplacé) : modèle D, N = 0,01, RS = 1 mΩ ; chute mesurée de 10 à 15 mV au pic, soit 0,06 à 0,24 % de Vout"
interrupteur  = "interrupteur idéal commandé (Q1 remplacé), R_on 1 mΩ"
reseau_entree = "source de tension idéale, Vin raide"
sortie        = "2 × 16SVPG330M = 660 µF, ESR {esr_mohm:.2f} mΩ (max), charge {r} Ω"
rp_rs         = "aucune : ni Rds, ni R19, ni DCR (banc idéal, plan §7)"

[conditions]              # DES PRÉMISSES, PAS DES RÉGLAGES HÉRITÉS
vin_v  = {vin}
vout_v = {vout}
fsw_hz = 200e3
duty   = {d:.6f}          # imposé, boucle ouverte : formule fermée du plan §7
dvdt_v_ns = {dvdt:.2f}
justification_vitesse = "interrupteur idéal, fronts de commande de 1 ps (concepteur, 2026-12-13). Le front n'a pas de sens physique pour un interrupteur binaire : seul compte l'instant où la commande franchit Vt. Avec 10 ns, cet instant tombait au milieu du front, hors des points de rupture, et ngspice le plaçait au pas près (erreur de 0,1 à 0,9 ns, variable dans le temps, qui relançait la résonance LC). Avec 1 ps, il tombe sur les points de rupture de la source"
pas_max_s = {pas:.1e}
justification_pas = "T/250 : Ipk et ΔI se lisent sur une crête, le pas doit être imposé"
reltol = 1e-5
justification_reltol = "Q = {q} > 10 : tolérances par défaut interdites, étude de convergence 1e-4 / 1e-5 / 1e-6"
r_boucle_ohm = {rb:.3e}   # L / τ_enveloppe : τ = {tau:.2f} ms, valeur propre la plus lente du banc (etape1_attendu.py)
conditions_initiales = "régime établi exact du banc : i_vallée = {ival:.4f} A, v_C = {vc:.4f} V (etape1_attendu.json)"
fenetre_s = {fen:.3f}      # ≥ 3 τ_enveloppe, conditions initiales exactes en plus

[mesurande]               # ce qu'on cherche, et son ordre de grandeur
grandeur = "Vout moyen"
ordre_de_grandeur_v = {vout}
reference = "{ref}"
tolerance = 0.02
controles = "ΔI = Vin·D·T/L = {di:.3f} A à 2 % ; mode {mode} : i_vallée {ctl}"
p_nom_w  = {p:.2f}
regime   = "etabli"
correction_energie_stockee = true
justification_fenetre = "le calcul dure fenetre_s (≥ 3 τ) depuis des conditions initiales exactes ; seules les 200 dernières périodes sont enregistrées (.tran tstart). Le bilan porte le terme ½L(I₁²−I₀²) + ½C(V₁²−V₀²), et la pente des moyennes de Vout par période est mesurée"
asservi  = false
moyenne  = "intégrale temporelle sur un nombre entier de périodes, ou .meas AVG ; jamais la moyenne des échantillons du .raw"

[provenance]              # "datasheet" | "utilisateur" | "spec" | "POSEE"
inductance = "datasheet"       # MSD1514-103ME p.2
cout       = "datasheet"       # 16SVPG330M
esr        = "datasheet"       # max, 6,5 mΩ par condensateur
charge     = "spec"            # R à chaud, déduite de la spec (plan §2.1)
k_couplage = "POSEE"           # 1 à cette étape, 0,9798 à l'étape 4
r_on       = "utilisateur"     # 1 mΩ, validé le 2026-12-13
fronts     = "utilisateur"     # 1 ps, décidé le 2026-12-13
pas_max    = "utilisateur"     # 20 ns, validé le 2026-12-13
points     = "utilisateur"     # cinq points hors frontière, validés le 2026-12-13
eta        = "sans objet"      # banc idéal, aucune perte modélisée hors R_on
'''


def main():
    for p in A["points"]:
        ccm = p["mode"] == "CCM"
        txt = MODELE.format(
            nom=p["nom"], mode=p["mode"], esr_mohm=A["ESR"] * 1e3, r=p["r"],
            vin=p["vin"], vout=p["vout_vise"], d=p["D_impose"],
            dvdt=(p["vin"] + p["vout_vise"]) / FRONT_NS, front=FRONT_NS,
            pas=PAS_MAX_NS * 1e-9,
            q=f"{p['q_resonance']:.1f}" if p["q_resonance"] else "sans objet (DCM, pôle réel)",
            rb=p["r_boucle_equivalente_ohm"], tau=p["tau_enveloppe_ms"],
            ival=p["ic_ival_A"], vc=p["ic_vc_V"],
            fen=math.ceil(3.15 * p["tau_enveloppe_ms"]) * 1e-3,   # 3 τ + 5 %, arrondi à la ms supérieure
            ref=("CCM : D/(1-D) = Vout/Vin" if ccm
                 else "DCM : Vout = Vin·D·sqrt(R/(2·L·f))"),
            di=p["delta_i_formule_A"],
            ctl=(f"> 0 (attendu {p['ic_ival_A']:.3f} A)" if ccm else "= 0 pendant le repos"),
            p=p["vout_vise"] ** 2 / p["r"],
        )
        if p["q_resonance"] is None:
            txt = txt.replace('reltol = 1e-5\njustification_reltol = "Q = sans objet (DCM, pôle réel) > 10 : tolérances par défaut interdites, étude de convergence 1e-4 / 1e-5 / 1e-6"',
                              'reltol = 1e-5\njustification_reltol = "DCM, pôle réel : étude de convergence 1e-4 / 1e-5 / 1e-6 tout de même, le banc CCM l\'exige"')
        (ICI / f"banc_{p['nom']}.toml").write_text(txt, encoding="utf-8")
        print("écrit", f"banc_{p['nom']}.toml")


if __name__ == "__main__":
    main()
