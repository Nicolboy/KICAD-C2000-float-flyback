"""Étape 5-0 : valeurs attendues, écrites avant toute netlist.

Toutes les valeurs de fiche ont une image de preuve dans
composants-datasheets/evidence/ (lecture par tools/lit_fiche.py ou relevé
de courbe par pixels, axes calibrés sur la grille).

Sous-étapes (une seule modification à la fois) :
  5a  netlist 4a « fuite » telle quelle, sous LTspice : recoupement moteurs ;
  5b  Q1 = IPD050N10N5 (modèle Infineon) ; les 2 nF POSÉS remplacés par
      Coss(V) du modèle + Cj(V) du SMCJ43A ;
  5c  secondaire réel : Q2 = IPD050N10N5, D4 = SMCJ54A, U12 sous trois
      formes (créneau complémentaire idéal, émulation UCC24612-1 et -2) ;
  5d  transformateur en modèle à fuites explicites (k = 1 + 2 × 0,2 µH),
      d'abord sans Rp (contrôle d'équivalence), puis Rp = 477 Ω.
"""
import json
import math
from pathlib import Path

ICI = Path(__file__).parent
QUATRE_A = ICI.parent / "etape4a"
L, LF, T = 10e-6, 0.4e-6, 5e-6

# --- IPD050N10N5, Coss(VDS), fiche Infineon p.8, diagramme 11 -------------
# Relevé par pixels : 10^4..10^1 pF à y = 95,5 / 318,5 / 541,5 / 764,5
# (223 px par décade), 0..100 V à x = 224,5..824,5 (6 px/V).
# Image : evidence/ipd050n10n5/coss_courbe.png. Contrôle : la courbe donne
# 576 pF à 50 V, le tableau p.4 (evidence/ipd050n10n5/coss.png) 560 pF typ
# (730 max) : relevé à +3 %.
COSS_PF = [(0.5, 3110), (4, 2150), (10, 1770), (20, 1380), (30, 1110),
           (40, 822), (50, 576), (60, 493), (80, 416), (99, 383)]
COSS_TABLEAU_50V = {"typ_pF": 560, "max_pF": 730, "src": "p.4 tableau 5"}

# --- SMCJ43A / SMCJ54A, Cj, fiche Bourns p.4 « Typical Junction Capacitance »
# Courbes « Unidirectional v-0V » et « Unidirectional @ VR », relevées sur
# evidence/smcj43a/cj_courbe_zoom.png (lecture graphique, ±15 %).
# Droites log-log : v-0V de (4,87 V ; 11,6 nF) à (406 V ; 214 pF),
# @VR de (4,87 V ; 5,4 nF) à (386 V ; 26 pF).
def cj_droite(vbr, v0, c0, v1, c1):
    a = math.log10(c1 / c0) / math.log10(v1 / v0)
    return c0 * (vbr / v0) ** a


VJ = 0.7  # POSÉ : potentiel de jonction usuel ; seul M est ajusté


def modele_cj(vbr, vr):
    cj0 = cj_droite(vbr, 4.87, 11.6e-9, 406, 214e-12)
    cvr = cj_droite(vbr, 4.87, 5.4e-9, 386, 26e-12)
    m = math.log(cj0 / cvr) / math.log(1 + vr / VJ)
    return {"cj0": cj0, "c_vr": cvr, "vr": vr, "vj": VJ, "m": m}


# Bourns p.2, ligne SMCJ43A (déjà dans data/components/smcj43a.yaml) et
# ligne SMCJ54A (evidence/smcj54a/ligne.png) : VBR min @ 1 mA, Vc @ Ipp
# 10/1000 µs. RS = (Vc − VBR) / Ipp, même construction que le D1 existant.
CLAMPS = {
    "SMCJ43A": {"bv": 47.8, "vc": 69.4, "ipp": 21.7, "vrwm": 43},
    "SMCJ54A": {"bv": 60.0, "vc": 87.1, "ipp": 17.3, "vrwm": 54},
}
for c in CLAMPS.values():
    c["rs"] = (c["vc"] - c["bv"]) / c["ipp"]
    c.update(modele_cj(c["bv"], c["vrwm"]))

# --- UCC24612, fiche TI SLUSCM3A ---------------------------------------
# p.6 (evidence/ucc24612/seuils_p6.png, pilote_p6.png),
# p.7 (evidence/ucc24612/temps_p7.png, pilote_p7.png). (min, typ, max)
UCC24612 = {
    "v_on_mV": (-300, -240, -175),     # VTHVGON, VD descendant, 25 °C
    "v_off_mV": (-20, -9, -2),         # VTHVGOFF, VD montant, 25 °C
    "v_rearm_V": (0.4, 0.5, 0.6),      # VTHARM
    "td_on_ns": {"-1": (40, 80, 120), "-2": (120, 170, 225)},
    "td_off_ns": (None, 16, 35),
    "ton_min_ns": {"-1": (245, 375, 475), "-2": (350, 540, 670)},
    "toff_absmin_ns": {"-1": (200, 400, 595), "-2": (160, 360, 545)},
    "r_source_ohm": (None, 5.7, 10),
    "r_sink_ohm": (None, 0.45, 1),
    "vg_h_V": (8.55, 9.4, 10.26),
    "variante": "non fixée par le schéma (Value = UCC24612) : -1 et -2 simulées",
}

# --- pertes fer, calculateur Coilcraft (pertes_fer.py) -------------------
RP_FER = 477.0


def coss(v):
    """Interpolation log-linéaire du relevé (F)."""
    v = max(COSS_PF[0][0], min(COSS_PF[-1][0], v))
    for (v0, c0), (v1, c1) in zip(COSS_PF, COSS_PF[1:]):
        if v0 <= v <= v1:
            return 1e-12 * c0 * (c1 / c0) ** ((v - v0) / (v1 - v0))


def cj(nom, v):
    c = CLAMPS[nom]
    return c["cj0"] / (1 + max(v, 0) / c["vj"]) ** c["m"]


def coss_modele(v):
    """Coss du modèle Infineon mesuré sous ngspice (controle_modele_q.py),
    interpolation log-linéaire ; None si le contrôle n'a pas tourné."""
    f = ICI / "resultats_5b0.json"
    if not f.exists():
        return None
    pts = [(c["vds"], c["modele_pF"]) for c in json.loads(f.read_text())["coss"]]
    v = max(pts[0][0], min(pts[-1][0], v))
    for (v0, c0), (v1, c1) in zip(pts, pts[1:]):
        if v0 <= v <= v1:
            return 1e-12 * c0 * (c1 / c0) ** ((v - v0) / (v1 - v0))


def main():
    res = json.loads((QUATRE_A / "etape4a_resultats.json").read_text())["cas"]
    att4 = json.loads((QUATRE_A / "etape4a_attendu.json").read_text())["points"]
    q4a = {c["point"]: c for c in res if c["ajout"] == "fuite"}
    points = {}
    for nom, c in q4a.items():
        p = att4[nom]
        vc = c["vr"]            # centre de la résonance : Vin + Vout
        cn = coss(vc) + cj("SMCJ43A", vc)
        # amplitude de la résonance : ±14 V environ (4a) -> bornes de C
        c_bas = coss(vc + 14) + cj("SMCJ43A", vc + 14)
        c_haut = coss(max(vc - 14, 1)) + cj("SMCJ43A", max(vc - 14, 1))
        f = lambda cc: 1 / (2 * math.pi * math.sqrt(LF * cc))
        points[nom] = {
            "vin": p["vin"], "duty": p["duty"], "ccm": p["ccm"],
            "ref_4a": {k: c[k] for k in ("vout", "ipk", "vds_max", "p_clamp",
                                         "f_fuite", "v_on_moy", "vr")},
            "c_noeud_centre_F": cn,
            "c_noeud_bornes_F": (c_bas, c_haut),
            "f_fuite_attendue_Hz": f(cn),
            "f_fuite_bornes_Hz": (f(c_haut), f(c_bas)),
            "z0_ohm": math.sqrt(LF / cn),
            "p_fer_W_5d": None,
        }
        if coss_modele(vc):
            cm = coss_modele(vc) + cj("SMCJ43A", vc)
            cmb = coss_modele(vc + 14) + cj("SMCJ43A", vc + 14)
            cmh = coss_modele(max(vc - 14, 1)) + cj("SMCJ43A", max(vc - 14, 1))
            points[nom].update(c_noeud_modele_F=cm,
                               f_fuite_modele_Hz=f(cm),
                               f_fuite_modele_bornes_Hz=(f(cmh), f(cmb)))
            print(f"{'':13s} avec le Coss du modèle : C={cm*1e9:4.2f} nF, "
                  f"f={f(cm)/1e6:4.2f} MHz [{f(cmh)/1e6:4.2f} ; {f(cmb)/1e6:4.2f}]")
        print(f"{nom:13s} Vc={vc:5.1f} V  C={cn*1e9:4.2f} nF "
              f"[{c_haut*1e9:4.2f} ; {c_bas*1e9:4.2f}]  "
              f"f={f(cn)/1e6:4.2f} MHz [{f(c_haut)/1e6:4.2f} ; {f(c_bas)/1e6:4.2f}]"
              f"  (4a : 2 nF, {c['f_fuite']/1e6:4.2f} MHz)")
    sortie = {
        "coss_pF": COSS_PF, "coss_tableau_50V": COSS_TABLEAU_50V,
        "clamps": CLAMPS, "ucc24612": UCC24612, "rp_fer_ohm": RP_FER,
        "points": points,
        "tolerances": {
            "5a": {"moyennes_pct": 0.2, "ipk_pct": 0.5, "vds_crete_pct": 2.0,
                   "f_fuite_pct": 0.5},
            "5b": {"ipk_pct_vs_4a": 5.0, "f_fuite": "dans les bornes",
                   "vds_q1_crete_pct_vs_4a": 3.0},
            "5c": {"ipk_pct_vs_4a": 5.0,
                   "vds_q2_crete": "<= BV + RS·I du SMCJ54A, et < 100 V"},
            "5d": {"equivalence_pct": 0.2, "p_fer_pct": 2.0},
        },
        "q_resonance": "aucune formule fermée : mesuré par sonnerie libre ; "
                       "borne haute = Z0 / R_série (Q ≈ 280 en 4a)",
    }
    for nom, c in CLAMPS.items():
        print(f"{nom}: BV={c['bv']} RS={c['rs']:.3f} Cj0={c['cj0']*1e12:.0f} pF "
              f"C(VR={c['vr']} V)={c['c_vr']*1e12:.0f} pF M={c['m']:.3f}")
    (ICI / "etape5_attendu.json").write_text(json.dumps(sortie, indent=1))


if __name__ == "__main__":
    main()
