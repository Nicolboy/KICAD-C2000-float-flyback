"""Étape 2 : boucle de courant seule. Valeurs attendues, écrites avant toute
netlist (plan §7).

Banc : flyback 1:1 idéal de l'étape 1, Vout tenue par une source raide de
12,6 V (m₂ = Vout/L connu), consigne de courant fixe, retard pur t_d = 124 ns
entre le basculement du comparateur et l'ouverture.

En CCM, le courant de vallée suit une récurrence exactement linéaire :

    δ(n+1) = α · δ(n),   α = −(m₂ − Se) / (m₁ + Se)

et le courant dépasse le seuil du comparateur de ΔI = m₁·t_d pendant le
retard. Régime établi : la conduction dure D·T avec D = Vout/(Vin + Vout),
le comparateur bascule à D·T − t_d, d'où le seuil
Ic = i_vallée + (m₁ + Se)(D·T − t_d).

Les crêtes visées sont celles de l'étape 1 (même point de fonctionnement).
Sortie : etape2_attendu.json.
"""
import json
import pathlib

ICI = pathlib.Path(__file__).resolve().parent
L = 10e-6
T = 5e-6
VOUT = 12.6
TD = 124e-9
SE = 0.63e6            # A/s : Se = m₂/2 au coin 11 V (plan §4.6)
D_MAX = 0.75
DELTA0 = 0.2           # A : perturbation de vallée injectée au cycle 0

POINTS = {             # nom : (Vin, crête visée en A, étape 1)
    "R1_15V": (15.0, 4.470),
    "coin_11V": (11.0, 4.683),
}


def attendu(nom, vin, ipk, se):
    m1, m2 = vin / L, VOUT / L
    d = VOUT / (vin + VOUT)
    ival = ipk - m1 * d * T
    t_trip = d * T - TD
    ic = ival + (m1 + se) * t_trip
    alpha = -(m2 - se) / (m1 + se)
    return dict(
        cas=f"{nom}_{'rampe' if se else 'sans_rampe'}", point=nom,
        vin=vin, vout=VOUT, se_A_s=se, rampe=bool(se),
        m1_A_s=m1, m2_A_s=m2, duty=d, t_on_s=d * T, t_trip_s=t_trip,
        ipk_A=ipk, ival_A=ival, ic_seuil_A=ic,
        i_au_basculement_A=ival + m1 * t_trip,
        depassement_A=m1 * TD, alpha=alpha,
        stable=abs(alpha) < 1,
        tolerance_alpha=0.03, tolerance_depassement=0.10,
    )


def main():
    cas = [attendu(n, vin, ipk, se) for n, (vin, ipk) in POINTS.items()
           for se in (0.0, SE)]
    out = dict(L=L, T=T, vout=VOUT, td_s=TD, se_A_s=SE, d_max=D_MAX,
               delta0_A=DELTA0, cas=cas)
    (ICI / "etape2_attendu.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    for c in cas:
        print(f"{c['cas']:22s} D {c['duty']:.5f}  vallée {c['ival_A']:.4f} A  "
              f"seuil {c['ic_seuil_A']:.4f} A  dépassement {c['depassement_A']:.4f} A  "
              f"α {c['alpha']:+.4f} ({'stable' if c['stable'] else 'INSTABLE'})")


if __name__ == "__main__":
    main()
