"""Étape 1 : valeurs attendues du banc idéal en boucle ouverte, AVANT toute netlist.

Le banc : interrupteur et diode idéaux, transformateur 1:1 à k = 1, Cout et son
ESR, charge R, Vin raide. Pas de Rp ni de Rs : seule la résistance à l'état
passant de l'interrupteur et de la diode idéaux reste (R_ON, validée par le concepteur le 2026-12-13).

Pour chaque point de test :
  - le rapport cyclique imposé, tiré de la formule fermée du plan (§7) ;
  - Vout attendu par la formule fermée ;
  - le régime établi exact du même circuit (modèle échantillonné de l'étape 0,
    avec R_ON à la place de Rp et Rs), qui sert de conditions initiales et de
    contrôle de la formule ;
  - la constante de temps de l'enveloppe la plus lente (valeur propre de la
    linéarisation), qui fixe la fenêtre ;
  - la marge au critère de DCM, K = 2L/(RT) contre (1 - D)^2.

Sortie : etape1_attendu.json.
"""
import json
import math
import pathlib
import sys

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / "etape0"))
import etape0_analytique as e0          # noqa: E402
import etape0_pcmc_correcteurs as m     # noqa: E402

R_ON = 1e-3          # validé par le concepteur le 2026-12-13 : interrupteur et diode idéaux, à l'état passant
TOL = 0.02           # plan §7

# Points de test : aucun point frontière (étape 0, §H.1), deux modes, D > 0,5
POINTS = [
    ("R1_ser_15V_12V6", 15.0, 8.4, 12.6),    # point de réglage R1, CCM
    ("coin_ser_11V_12V6", 11.0, 8.4, 12.6),  # seul point à D > 0,5, CCM
    ("par_11V_6V3", 11.0, 2.1, 6.3),         # plus fort courant, CCM
    ("R2_ser_25V_5V5", 25.0, 8.4, 5.5),      # point de réglage R2, DCM
    ("ser_20V_5V5", 20.0, 8.4, 5.5),         # second point DCM hors frontière
]


def attendu(nom, vin, r, vout):
    L, T, f = e0.L, e0.T, e0.FSW
    K = 2 * L / (r * T)
    d_ccm = vout / (vin + vout)
    mode = "CCM" if (1 - d_ccm) ** 2 < K else "DCM"
    if mode == "CCM":
        d = d_ccm                                    # D/(1-D) = Vout/Vin
    else:
        d = vout / (vin * math.sqrt(r / (2 * L * f)))  # Vout = Vin D sqrt(R/(2Lf))
    # régime établi exact du banc, rapport cyclique imposé
    m.RP, m.RS = R_ON, R_ON
    x = m.regime(d, vin, r, "vmc", np.array([1.0, vout]))
    k = r / (r + m.ESR)
    x1, t_on = m.cycle(x, d, vin, r, "vmc")
    ipk = m._prop(x, "on", t_on, vin, r)[0]
    # vout moyen exact, intégré sur la période : vout = k (vc + i_D ESR), avec
    # i_D le courant de diode (nul pendant la conduction et le repos). Sa
    # moyenne vaut celle de vc (courant moyen nul dans Cout). Corrigé le
    # 2026-12-13 : la version précédente rendait k·<vc>, soit -0,04 % en
    # série et -0,15 % en parallèle (révélé par l'ablation de la diode).
    n = 4000
    ts = np.linspace(0, T, n, endpoint=False)
    vo = []
    for t in ts:
        if t < t_on:
            y = m._prop(x, "on", t, vin, r)
            vo.append(k * y[1])
        else:
            y = m._prop(m._prop(x, "on", t_on, vin, r), "off", t - t_on, vin, r)
            i_d = max(y[0], 0.0)
            vo.append(k * (y[1] + i_d * m.ESR))
    vo_moy = float(np.mean(vo))
    # linéarisation : enveloppe la plus lente
    lin_A = np.zeros((2, 2))
    for j in range(2):
        h = 1e-5 * max(1.0, abs(x[j]))
        dx = np.zeros(2)
        dx[j] = h
        lin_A[:, j] = (m.cycle(x + dx, d, vin, r, "vmc")[0]
                       - m.cycle(x - dx, d, vin, r, "vmc")[0]) / (2 * h)
    lam = np.linalg.eigvals(lin_A)
    mod = float(np.max(np.abs(lam)))
    tau_env = -T / math.log(mod)
    q = None
    if np.iscomplexobj(lam) and abs(lam[0].imag) > 1e-12:
        s = np.log(lam[0]) / T
        q = float(abs(s) / (-2 * s.real))
    return dict(
        nom=nom, vin=vin, r=r, vout_vise=vout, mode=mode,
        K=K, un_moins_D_carre=(1 - d) ** 2,
        marge_dcm=(1 - d) ** 2 / K,
        D_impose=d, t_on_ns=d * T * 1e9,
        vout_formule=vout,
        vout_regime_exact=vo_moy,
        ecart_formule_exact_pct=100 * (vo_moy - vout) / vout,
        ic_ival_A=float(x[0]), ic_vc_V=float(x[1]), ipk_A=float(ipk),
        delta_i_A=float(ipk - x[0]),
        delta_i_formule_A=vin * d * T / L,
        tau_enveloppe_ms=tau_env * 1e3,
        q_resonance=q,
        fenetre_3tau_ms=3 * tau_env * 1e3,
        r_boucle_equivalente_ohm=L / tau_env,
    )


def main():
    res = [attendu(*p) for p in POINTS]
    out = dict(R_ON=R_ON, ESR=m.ESR, C=m.C, L=e0.L, fsw=e0.FSW, tolerance=TOL,
               points=res)
    (ICI / "etape1_attendu.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    for p in res:
        print(f"{p['nom']:20s} {p['mode']}  D {p['D_impose']:.5f}  "
              f"Vout formule {p['vout_formule']:.3f}  exact {p['vout_regime_exact']:.4f} "
              f"({p['ecart_formule_exact_pct']:+.3f} %)  ival {p['ic_ival_A']:.3f} A  "
              f"ipk {p['ipk_A']:.3f} A  dI {p['delta_i_A']:.3f}/{p['delta_i_formule_A']:.3f}  "
              f"tau {p['tau_enveloppe_ms']:.2f} ms  Q {p['q_resonance']}  "
              f"marge DCM {p['marge_dcm']:.2f}")


if __name__ == "__main__":
    main()
