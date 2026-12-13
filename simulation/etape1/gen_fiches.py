"""Écrit une fiche banc_<point>.toml par point de test de l'étape 1.

Une fiche par point : le gendarme lit un seul Vin, un seul Vout et un seul
mode par fiche. Les valeurs viennent de etape1_attendu.json (lancer
etape1_attendu.py avant). Les choix marqués POSÉ sont à valider par le
concepteur avant la première netlist.
"""
import json
import math
import pathlib

ICI = pathlib.Path(__file__).resolve().parent
A = json.loads((ICI / "etape1_attendu.json").read_text(encoding="utf-8"))

FRONT_NS = 10.0   # POSÉ : fronts imposés de la commande de l'interrupteur idéal
PAS_MAX_NS = 20.0  # POSÉ : T/250, pour lire Ipk et ΔI (crêtes : pas imposé)

MODELE = '''# FICHE DE BANC — étape 1 du plan de simulation (révision 4)
# Point : {nom}. Préparée le 2026-12-12 depuis etape1_attendu.json.
# Les champs marqués POSÉ sont des choix du banc, à valider par le concepteur.

[montage]                 # LE MONTAGE SIMULÉ À CETTE ÉTAPE : banc idéal du plan §7
inductance    = "MSD1514-103ME 10 µH, 1:1, k = 1 (fuite au §4 seulement)"
topologie     = "flyback 1:1"
mode          = "{mode}"
diode         = "diode idéale (redressement Q2 + U12 remplacé), R_on 1 mΩ, Vf négligeable"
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
justification_vitesse = "interrupteur idéal, fronts imposés de {front:.0f} ns (POSÉ) : ni Coss ni capacité de nœud à cette étape, le mesurande (Vout moyen) n'en dépend pas"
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
asservi  = false
moyenne  = "intégrale temporelle sur un nombre entier de périodes, ou .meas AVG ; jamais la moyenne des échantillons du .raw"

[provenance]              # "datasheet" | "utilisateur" | "spec" | "POSEE"
inductance = "datasheet"       # MSD1514-103ME p.2
cout       = "datasheet"       # 16SVPG330M
esr        = "datasheet"       # max, 6,5 mΩ par condensateur
charge     = "spec"            # R à chaud, déduite de la spec (plan §2.1)
k_couplage = "POSEE"           # 1 à cette étape, 0,9798 à l'étape 4
r_on       = "POSEE"
fronts     = "POSEE"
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
