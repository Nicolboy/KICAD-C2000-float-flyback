"""Étape 3 bis : correcteurs discrétisés et valeurs attendues.

Séquence numérique retenue par le concepteur (2026-12-13) : l'ADC
échantillonne à mi-période (nT + T/2), l'ISR calcule, et la nouvelle commande
est chargée par shadow au début de la période suivante ((n+1)T). Latence
0,5 T, plus le bloqueur d'une période : retard continu équivalent
t_dig = 0,5 T + T/2 = 1 T.

Correcteurs : ceux de l'étape 0 réglés en R1, discrétisés par Tustin avec
précompensation à fc = 2 kHz (s → ω0/tan(ω0T/2)·(z − 1)/(z + 1)), puis mis
sous forme modale (fractions simples, pôles réels distincts) :
    x_i[n+1] = p_i x_i[n] + r_i e[n],   u[n] = Σ x_i[n] + D e[n].
À l'équilibre (e = 0), l'état du pôle z = 1 (l'intégrateur, image de s = 0
par Tustin) vaut u0 et les autres sont nuls. La forme canonique
compagnon portait des états de 620 V pour une commande de 0,46 : à la
tolérance relative de 1e-5, l'erreur sur D aurait atteint 1 %.

Valeurs attendues : modèle de l'étape 0 (procédé échantillonné exact,
correcteur continu, chaîne de mesure continue) avec t_dig = 1 T, la valeur
équivalente, et aussi 0,5 T et 1,5 T pour situer la mesure. Fréquences
d'injection : celles de l'étape 3.

Sortie : etape3bis_attendu.json.
"""
import json
import math
import pathlib
import sys

import numpy as np
from scipy import signal

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / "etape0"))
sys.path.insert(0, str(ICI.parent / "etape3"))
import etape0_analytique as e0              # noqa: E402
import etape0_pcmc_correcteurs as pc        # noqa: E402
import etape3_attendu as ea                 # noqa: E402

T = pc.T
F_PREWARP = 2e3
T_DIGS = (0.5, 1.0, 1.5)
POINTS = ("R1", "R2")


def continu(nom, c):
    """(num, den) en s du correcteur de l'étape 0."""
    k, par = c["k"], c["params"]
    if nom.startswith("vmc"):
        fz1, fz2, fp1, fp2 = par
        w = [2 * math.pi * f for f in par]
        num = k * np.polymul([1 / w[0], 1], [1 / w[1], 1])
        den = np.polymul([1, 0], np.polymul([1 / w[2], 1], [1 / w[3], 1]))
    else:
        fz, fp = par
        wz, wp = 2 * math.pi * fz, 2 * math.pi * fp
        num = k * np.array([1, wz])                 # k (s + wz) / s
        den = np.polymul([1, 0], [1 / wp, 1])
    return np.atleast_1d(num), np.atleast_1d(den)


def discret(num, den):
    w0 = 2 * math.pi * F_PREWARP
    dt_eq = 2 * math.tan(w0 * T / 2) / w0           # Tustin précompensé
    numd, dend, _ = signal.cont2discrete((num, den), dt_eq, method="bilinear")
    numd, dend = np.ravel(numd), np.ravel(dend)
    r, p, k = signal.residue(numd, dend)
    assert np.all(abs(np.imag(p)) < 1e-12) and np.all(abs(np.imag(r)) < 1e-9), (p, r)
    p, r = np.real(p), np.real(r)
    n = len(p)
    return numd, dend, np.diag(p), r, np.ones(n), float(np.real(k[0]) if len(k) else 0.0)


def equilibre(A, C, u0):
    p = np.diag(A)
    i = int(np.argmin(abs(p - 1)))
    assert abs(p[i] - 1) < 1e-9, p
    x = np.zeros(len(p))
    x[i] = u0
    return x


def main():
    a3 = json.loads((ICI.parent / "etape3" / "etape3_attendu.json").read_text(encoding="utf-8"))
    pc.V_FS = a3["V_FS"]
    sortie = {k: a3[k] for k in ("T", "fp_cons", "V_FS", "GAIN_I", "K_FB", "F_DIV", "F_AMC",
                                 "F_RC", "T_AMC", "L", "C", "RP", "RS", "ESR", "SE", "T_D",
                                 "T_BLANK", "D_MAX")}
    sortie.update(sequence="échantillonnage à nT + T/2, chargement à (n+1)T",
                  t_dig_equivalent=1.0 * T, f_prewarp=F_PREWARP, correcteurs={}, boucles=[])
    for nc, c in a3["correcteurs"].items():
        num, den = continu(nc, c)
        numd, dend, A, B, C, D = discret(num, den)
        # contrôle : réponse fréquentielle discrète contre continue à 2 kHz
        z = np.exp(2j * math.pi * F_PREWARP * T)
        hd = np.polyval(numd, z) / np.polyval(dend, z)
        hc = np.polyval(num, 2j * math.pi * F_PREWARP) / np.polyval(den, 2j * math.pi * F_PREWARP)
        # contrôle de la forme modale contre la fonction de transfert discrète
        hm = sum(B[i] / (z - A[i, i]) for i in range(len(B))) + D
        assert abs(hm / hd - 1) < 1e-9, (hm, hd)
        sortie["correcteurs"][nc] = dict(
            num_s=list(map(float, num)), den_s=list(map(float, den)),
            num_z=list(map(float, numd)), den_z=list(map(float, dend)),
            A=A.tolist(), B=B.tolist(), C=C.tolist(), D=D,
            poles_z=[complex(p).__repr__() for p in np.roots(dend)],
            ecart_2kHz_db=float(20 * math.log10(abs(hd / hc))),
            ecart_2kHz_deg=float(math.degrees(np.angle(hd / hc))))
        print(nc, "pôles z", np.round(np.roots(dend), 5), " écart discret/continu à 2 kHz :",
              f"{sortie['correcteurs'][nc]['ecart_2kHz_db']:+.3f} dB",
              f"{sortie['correcteurs'][nc]['ecart_2kHz_deg']:+.2f}°")
    for b3 in a3["boucles"]:
        if b3["point"] not in POINTS:
            continue
        nc, mode = b3["correcteur"], b3["mode"]
        corr = ea.corr_fn(nc, a3["correcteurs"][nc])
        lin = pc.lineaire(e0.point(b3["vin"], b3["r"], b3["vout"]), mode)
        fp = a3["fp_cons"] if mode == "pcmc" else None
        cd = sortie["correcteurs"][nc]
        u0 = b3["u0"] if mode == "vmc" else b3["d_ref0"]
        x0 = equilibre(np.array(cd["A"]), np.array(cd["C"]), u0)
        b = {k: b3[k] for k in ("correcteur", "mode", "point", "vin", "r", "vout", "ccm", "u0",
                                "ival0", "vc0", "t_on", "ipk")}
        if mode == "pcmc":
            b["d_ref0"] = b3["d_ref0"]
        b.update(x0=x0.tolist(), injection=[dict(n=i["n"], f=i["f"]) for i in b3["injection"]],
                 attendu={})
        fs = np.array([i["f"] for i in b3["injection"]])
        for td in T_DIGS:
            m = pc.marges(pc.boucle(pc.F, lin, mode, corr, td * T, fp))
            h = pc.boucle(fs, lin, mode, corr, td * T, fp)
            b["attendu"][f"{td:g}T"] = dict(
                fc=float(m["fc"]), pm=float(m["pm"]), mg=m["mg"],
                mag_db=[float(20 * math.log10(abs(x))) for x in h],
                phase_deg=[float(math.degrees(np.angle(x))) for x in h])
        for grandeur in ("vC", "vout"):
            bb = dict(b, boucle=f"{nc}_{b3['point']}_{grandeur}", grandeur=grandeur)
            sortie["boucles"].append(bb)
        a1 = b["attendu"]["1T"]
        print(f"{nc}_{b3['point']}: x0 {np.round(x0, 5)}  1 T : fc {a1['fc']:.1f} Hz, "
              f"MP {a1['pm']:.2f}°  (0,5 T : {b['attendu']['0.5T']['pm']:.2f}°, "
              f"1,5 T : {b['attendu']['1.5T']['pm']:.2f}°)")
    (ICI / "etape3bis_attendu.json").write_text(json.dumps(sortie, indent=1, ensure_ascii=False),
                                                encoding="utf-8")


if __name__ == "__main__":
    main()
