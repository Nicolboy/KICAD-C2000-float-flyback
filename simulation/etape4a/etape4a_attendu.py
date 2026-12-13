"""Étape 4a : étage de puissance réaliste, à commande fixe. Valeurs attendues.

Deux ajouts, dans l'ordre du plan (§7, étape 4) :
  cn    : C_nœud 2 nF (POSÉE) et clamp SMCJ43A entre SW_PRI et GND, k = 1 ;
  fuite : en plus, la fuite de 0,40 µH (k = 0,9798, MSD1514 p.2).
La fuite n'est jamais simulée sans le clamp et la capacité (faute J5).

Commande fixe : le t_on du régime établi de l'étape 0 (modèle avec Rp, Rs,
k = 1), conditions initiales de ce régime.

Valeurs attendues, formules fermées :
  - vallée en DCM : f = 1/(2π√(L·C_nœud)) = 1,125 MHz ;
  - résonance de la fuite : f = 1/(2π√(L(1−k²)·C_nœud)) = 5,63 MHz ;
  - perte d'allumage : ½·C_nœud·V_on²·f, V_on étant la tension du nœud à
    l'allumage. L'étape 0 prenait V_on = Vin (0,125 W à 25 V). En CCM,
    V_on = Vin + Vout ; en DCM, V_on dépend de la phase de la vallée ;
  - puissance du clamp, CORRIGÉE. Le SMCJ43A est monté entre SW_PRI et GND
    (smcj43a.yaml, gen_asc.py), pas aux bornes du primaire. Pendant
    l'écrêtage, la fuite voit Vc − Vr, avec Vr = Vin + Vout, et non
    Vc − Vout comme à l'étape 0 :
        E = L_f ∫₀^{i₁} v_cl(i)·i / (v_cl(i) − Vr) di,
        i₁² = Ipk² − (C_nœud/L_f)(BV − Vr)²   (la fuite charge d'abord C_nœud
                                                de Vr à BV),
        v_cl(i) = BV + Vt·ln(1 + i/IBV) + RS·i (modèle du clamp),
    puis P = E·f. Avec Vc constant : P = ½·L_f·i₁²·f·Vc/(Vc − Vr).

Sortie : etape4a_attendu.json.
"""
import json
import math
import pathlib
import sys

import numpy as np
from scipy import integrate

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / "etape0"))
import etape0_analytique as e0              # noqa: E402
import etape0_pcmc_correcteurs as pc        # noqa: E402

T = e0.T
L = e0.L
C_NODE = e0.C_NODE
K_FUITE = math.sqrt(1 - e0.L_LK / L)       # 0,9798
L_F = L * (1 - K_FUITE ** 2)               # fuite vue du primaire, secondaire en court-circuit
CLAMP = dict(BV=47.8, IBV=1e-3, RS=1.0, N=1.0)   # gen_asc.py : 47,8 V à 1 mA, 69,4 V à 21,7 A
VT = 0.025852
ESR = e0.ESR_MAX

POINTS = [("R1", 15.0, 8.4, 12.6), ("R2", 25.0, 8.4, 5.5),
          ("par_11V_6V3", 11.0, 2.1, 6.3), ("ser_25V_12V6", 25.0, 8.4, 12.6),
          ("dcm_leger", 25.0, 33.6, 5.5)]   # DCM profond, quart de la puissance de R2 : la vallée y est visible
AJOUTS = {"cn": ("R1", "R2", "dcm_leger"), "fuite": ("R1", "R2", "par_11V_6V3", "ser_25V_12V6")}


def v_cl(i, c=CLAMP):
    return c["BV"] + c["N"] * VT * math.log1p(i / c["IBV"]) + c["RS"] * i


def p_clamp(ipk, vr, modele=True, vc=None):
    """Puissance du clamp (W) pour un Ipk et un Vr donnés."""
    bv = CLAMP["BV"] if vc is None else vc
    i1sq = ipk ** 2 - (C_NODE / L_F) * (bv - vr) ** 2
    if i1sq <= 0:
        return 0.0
    i1 = math.sqrt(i1sq)
    if not modele:
        return 0.5 * L_F * i1sq / T * bv / (bv - vr)
    e, _ = integrate.quad(lambda i: v_cl(i) * i / (v_cl(i) - vr), 0, i1)
    return L_F * e / T


def p_clamp_etape0(ipk, vout, vc):
    return 0.5 * e0.L_LK * ipk ** 2 / T * vc / (vc - vout)


def main():
    pc.V_FS = 1.0
    out = dict(T=T, L=L, C_NODE=C_NODE, K_FUITE=K_FUITE, L_F=L_F, CLAMP=CLAMP, ESR=ESR,
               RP=e0.R_P, RS=e0.R_S, C=e0.C_OUT,
               f_vallee=1 / (2 * math.pi * math.sqrt(L * C_NODE)),
               f_fuite=1 / (2 * math.pi * math.sqrt(L_F * C_NODE)),
               points={}, grille_clamp=[])
    for nom, vin, r, vout in POINTS:
        lin = pc.lineaire(e0.point(vin, r, vout), "vmc")
        ival, vc = map(float, lin["x"])
        t_on = float(lin["t_on"])
        ipk = ival + vin * t_on / L        # k = 1, chute Rp négligée (contrôle seul)
        lam = max(abs(np.linalg.eigvals(lin["A"])))
        tau = -T / math.log(lam)
        vr = vin + vout
        out["points"][nom] = dict(
            vin=vin, r=r, vout=vout, ccm=bool(lin["ccm"]), t_on=t_on, duty=t_on / T,
            ival=ival, vc=vc, ipk_k1=ipk, tau_lent=tau,
            v_on_ccm=vr, p_allumage_etape0=0.5 * C_NODE * vin ** 2 / T,
            p_allumage_ccm=0.5 * C_NODE * vr ** 2 / T,
            p_clamp_etape0=[p_clamp_etape0(ipk, vout, v) for v in (47.8, 52.8)],
            p_clamp_corrige_vc_cst=p_clamp(ipk, vr, modele=False),
            p_clamp_modele=p_clamp(ipk, vr))
        p = out["points"][nom]
        print(f"{nom:13s} {'CCM' if p['ccm'] else 'DCM'} D {p['duty']:.4f} Ipk {ipk:.2f} A "
              f"τ {tau * 1e3:.2f} ms | clamp : étape 0 {p['p_clamp_etape0'][0]:.2f} W, "
              f"corrigé Vc cst {p['p_clamp_corrige_vc_cst']:.2f} W, modèle {p['p_clamp_modele']:.2f} W "
              f"| allumage CCM {p['p_allumage_ccm'] * 1e3:.0f} mW")
    # grille de l'étape 0 : puissance du clamp corrigée, a priori
    import csv
    for g in csv.DictReader(open(ICI.parent / "etape0" / "etape0_grille.csv", encoding="utf-8")):
        vin, vout, ipk = float(g["vin"]), float(g["vout"]), float(g["ipk"])
        out["grille_clamp"].append(dict(
            cablage=g["cablage"], vin=vin, vout=vout, ipk=ipk,
            etape0=p_clamp_etape0(ipk, vout, 47.8),
            corrige_vc_cst=p_clamp(ipk, vin + vout, modele=False),
            modele=p_clamp(ipk, vin + vout)))
    pire = max(out["grille_clamp"], key=lambda x: x["modele"])
    print(f"f_vallée {out['f_vallee'] / 1e6:.4f} MHz, f_fuite {out['f_fuite'] / 1e6:.4f} MHz ; "
          f"pire clamp de la grille (modèle) : {pire['cablage']} {pire['vin']} V / {pire['vout']} V, "
          f"{pire['modele']:.2f} W (étape 0 : {pire['etape0']:.2f} W)")
    (ICI / "etape4a_attendu.json").write_text(json.dumps(out, indent=1, ensure_ascii=False),
                                              encoding="utf-8")


if __name__ == "__main__":
    main()
