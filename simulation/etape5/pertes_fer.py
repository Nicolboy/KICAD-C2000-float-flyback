"""Étape 5d : pertes fer du MSD1514-103, ramenées à une résistance parallèle.

Source : calculateur en ligne de Coilcraft (« Coupled Inductor Core and
Winding Loss Calculator »), saisi par le concepteur le 2026-12-14. Captures
dans sources/coilcraft_*.webp. Réglages : 200 kHz, 25 °C ambiant,
enroulement 1 seul, Ipeak et ondulation crête à crête de chaque point de la
4a (même rapport cyclique). On ne garde que la part « Core + AC winding
loss » ; la perte DCR est déjà dans le banc (Rdcr).

Conversion : une résistance Rp sur l'inductance magnétisante dissipe
V_rms² / Rp. La tension magnétisante vaut Vin pendant t_on, −Vout pendant
la conduction du secondaire, 0 ensuite (DCM). D'où
    Rp = (D·Vin² + D2·Vout²) / P_fer,
avec D2 = 1 − D en CCM, D2 = Vin·D/Vout en DCM. Vout est celle mesurée en
4a avec la fuite.

Limites, déclarées :
- la part « AC winding loss » est une perte série des enroulements à
  200 kHz ; la ranger dans Rp est une approximation ;
- Rp n'est pas fiable hors des formes d'onde où le calculateur l'a
  estimée : en particulier à 5,6 MHz (résonance de la fuite), où la
  tension n'est de toute façon pas aux bornes de l'inductance magnétisante.
"""
import json
import math
from pathlib import Path

ICI = Path(__file__).parent
QUATRE_A = ICI.parent / "etape4a"

# (Ipeak A, ondulation A, perte « Core + AC winding loss » W, total W)
COILCRAFT = {
    "R1":           (4.56, 3.44, 0.398, 0.519),
    "R2":           (1.97, 1.91, 0.122, 0.138),
    "par_11V_6V3":  (5.26, 2.04, 0.139, 0.409),
    "ser_25V_12V6": (4.49, 4.21, 0.597, 0.683),
}
# point de grille 11 V / 6,3 V du plan (§3), hors étape 5 : sert seulement
# à estimer l'exposant de l'ondulation avec par_11V_6V3.
GRILLE_11V_6V3 = (6.55, 2.18, 0.159, 0.606)


def main():
    att = json.loads((QUATRE_A / "etape4a_attendu.json").read_text())["points"]
    res = json.loads((QUATRE_A / "etape4a_resultats.json").read_text())["cas"]
    vout4a = {c["point"]: c["vout"] for c in res if c["ajout"] == "fuite"}
    sortie = {}
    for nom, (ipk, rip, pfer, ptot) in COILCRAFT.items():
        p = att[nom]
        vin, d, vout = p["vin"], p["duty"], vout4a[nom]
        d2 = (1 - d) if p["ccm"] else min(1 - d, vin * d / vout)
        v2 = d * vin ** 2 + d2 * vout ** 2
        rp = v2 / pfer
        sortie[nom] = {"vin": vin, "duty": d, "vout_4a": vout, "d2": d2,
                       "ipk": ipk, "ondulation": rip, "p_fer_W": pfer,
                       "p_total_W": ptot, "vm_rms_V": math.sqrt(v2),
                       "rp_ohm": rp}
        print(f"{nom:13s} D={d:.3f} D2={d2:.3f} Vm,rms={math.sqrt(v2):5.2f} V "
              f"P_fer={pfer*1e3:4.0f} mW  Rp={rp:5.0f} ohm")
    # Le calculateur ne demande ni Vin ni D : il ne connaît que l'ondulation.
    # Hypothèse testée : il suppose une tension carrée symétrique (D = 0,5),
    # d'amplitude V = L·ΔI / (T/2) = 2·L·ΔI·f, sur une résistance fixe.
    L, F = 10e-6, 200e3
    rps = []
    for nom, (ipk, rip, pfer, ptot) in list(COILCRAFT.items()) + [
            ("grille_11V_6V3", GRILLE_11V_6V3)]:
        v = 2 * L * rip * F
        rps.append(v * v / pfer)
        print(f"{nom:15s} carré sym. V={v:5.2f} V  Rp={v*v/pfer:5.0f} ohm")
    rp_moy = sum(rps) / len(rps)
    disp = (max(rps) - min(rps)) / rp_moy
    print(f"Rp loi du calculateur : {rp_moy:.0f} ohm, dispersion {100*disp:.1f} %")
    sortie["loi_calculateur"] = {"rp_ohm": rp_moy, "dispersion": disp,
                                 "hypothese": "tension carree symetrique 2*L*dI*f"}
    # exposant de l'ondulation, deux paires de points voisins
    for (a, b) in ((COILCRAFT["par_11V_6V3"], GRILLE_11V_6V3),
                   (COILCRAFT["R2"], COILCRAFT["par_11V_6V3"]),
                   (COILCRAFT["R1"], COILCRAFT["ser_25V_12V6"])):
        beta = math.log(b[2] / a[2]) / math.log(b[1] / a[1])
        print(f"exposant ondulation {a[1]} -> {b[1]} A : {beta:.2f}")
    (ICI / "pertes_fer.json").write_text(json.dumps(sortie, indent=1))


if __name__ == "__main__":
    main()
