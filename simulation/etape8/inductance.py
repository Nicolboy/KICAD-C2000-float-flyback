"""MSD1514-103ME : loi de saturation tirée de la fiche Coilcraft (doc. 1308, p.2 et 3).

La courbe « Typical L vs Current » est vectorielle dans le PDF : on en lit les points de contrôle, sans lecture à l'œil.
L est mesurée à 0,1 Vrms autour d'un courant continu (note 2) : c'est l'inductance incrémentale dPhi/dI.
Le courant est la SOMME des deux enroulements (note 5).

Loi : L(i) = Linf + (L0 - Linf) (1 + |i/a|^n)^(-1-1/n),  donc  Phi(i) = Linf i + (L0 - Linf) i / (1 + |i/a|^n)^(1/n)
La courbe s'arrête vers 20 A : Linf (noyau saturé) n'est PAS dans la fiche, on l'encadre.
"""
import json, pathlib, sys, warnings
import numpy as np
from scipy.optimize import least_squares
warnings.filterwarnings("ignore")
import pymupdf
ICI = pathlib.Path(__file__).resolve().parent
PDF = ICI.parents[2] / "composants-datasheets/datasheets/inductors/msd1514.pdf"
TAB = {"i": [13.4, 15.0, 16.2], "baisse": [.10, .20, .30]}            # p.2, ligne MSD1514-103ME, lue sur l'image
L0 = 10e-6


def courbe():
    """Points (A, H) de la courbe 10 µH, p.3."""
    p = pymupdf.open(PDF)[2]; seg = []
    for g in p.get_drawings():
        r = g["rect"]
        if g["width"] == 1.5 and any(it[0] == "c" for it in g["items"]) and r.x0 < 85 and r.x1 < 300 and r.y1 < 280:
            seg += [it for it in g["items"]]
    X = lambda x: 10 ** ((x - 151.02) / (222.90 - 151.02)); Y = lambda y: 10 ** (1 + (234.44 - y) / (234.44 - 193.96))
    # chaque courbe commence par une droite partant du bord gauche (0,1 A), suivie de droites ou de Béziers
    out, u = {}, np.linspace(0, 1, 60)[:, None]; cur = None
    for it in seg:
        P = np.array([[q.x, q.y] for q in it[1:]])
        if P[0, 0] < 80.5: cur = []; out[round(float(Y(P[0, 1])), 1)] = cur
        cur.append(P[:1] + u * (P[1] - P[0]) if it[0] == "l" else (1 - u) ** 3 * P[0] + 3 * (1 - u) ** 2 * u * P[1] + 3 * (1 - u) * u ** 2 * P[2] + u ** 3 * P[3])
    out = {k: (X(np.vstack(z)[:, 0]), Y(np.vstack(z)[:, 1]) * 1e-6) for k, z in out.items()}
    return out


def L(i, a, n, linf, l0=L0): return linf + (l0 - linf) * (1 + np.abs(i / a) ** n) ** (-1 - 1 / n)
def phi(i, a, n, linf, l0=L0): return linf * i + (l0 - linf) * i / (1 + np.abs(i / a) ** n) ** (1 / n)


def ajuste(linf):
    """Ajuste a et n : tableau de la p.2 (poids fort) et courbe de la p.3 au-delà de 10 A, en valeur relative."""
    C = courbe(); k = min(C, key=lambda x: abs(x - 10)); ic, lc = C[k]; lc = lc / lc[0] * L0
    m = ic > 10; it, lt = np.array(TAB["i"]), L0 * (1 - np.array(TAB["baisse"]))
    f = lambda p: np.r_[3 * (L(it, *p, linf) / lt - 1), (L(ic[m], *p, linf) / lc[m] - 1) / np.sqrt(m.sum() / 3)]
    r = least_squares(f, [16, 5]); return r.x, (ic, lc)


if __name__ == "__main__":
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    res = {}
    for nom, linf in (("bas", .5e-6), ("nominal", 1e-6), ("haut", 2e-6)):
        (a, n), (ic, lc) = ajuste(linf); res[nom] = dict(a=float(a), n=float(n), linf=linf, l0=L0)
        print(nom, f"a = {a:.3f} A, n = {n:.3f}, L(13,4/15/16,2) = {L(np.array(TAB['i']), a, n, linf)*1e6} µH (fiche 9 / 8 / 7) ; fin de courbe {ic[-1]:.1f} A : {lc[-1]*1e6:.2f} fiche, {L(ic[-1],a,n,linf)*1e6:.2f} modèle ; 40 A : {L(40,a,n,linf)*1e6:.2f}")
    # contrôle de cohérence : à nombre d'ampères-tours égal, les bobinages 4,7 et 22 µH doivent se superposer
    C = courbe(); print("courbes lues (µH) :", list(C))
    json.dump(res, open(ICI / "inductance.json", "w"), indent=1)
    plt.style.use("dark_background"); f, (x, y) = plt.subplots(1, 2, figsize=(14, 5.6), dpi=130); i = np.linspace(0, 45, 900)
    for k, c in ((4.7, "#9c9c9c"), (22, "#666666")):
        q = min(C, key=lambda z: abs(z - k)); s = np.sqrt(k / 10); x.plot(C[q][0] * s, C[q][1] / C[q][1][0] * 10, color=c, lw=1.2, label=f"courbe {k:g} µH ramenée à 10 µH (mêmes ampères-tours)".replace(".", ","))
    x.plot(ic, lc * 1e6, color="#338ced", lw=3, label="fiche Coilcraft, courbe 10 µH"); x.plot(TAB["i"], [9, 8, 7], "o", color="#fbb315", ms=8, label="fiche, tableau (−10, −20, −30 %)")
    for nom, ls in (("bas", ":"), ("nominal", "-"), ("haut", "--")):
        r = res[nom]; t = f"modèle, {r['linf']*1e6:g} µH une fois saturé".replace(".", ",")
        x.plot(i, L(i, r["a"], r["n"], r["linf"]) * 1e6, color="#e76624", ls=ls, lw=1.6, label=t); y.plot(i, phi(i, r["a"], r["n"], r["linf"]) * 1e6, color="#e76624", ls=ls, lw=1.6, label=t)
    y.plot(i, 10 * i, color="#666", lw=1, label="sans saturation"); y.set_ylim(0, 260)
    for ax in (x, y): ax.axvline(8.43, color="#eb6263", ls="--", lw=1); ax.grid(alpha=.2); ax.set_xlabel("somme des courants des deux enroulements (A)"); ax.legend(fontsize=8.5)
    x.text(8.1, .4, "seuil 8,43 A", color="#eb6263", rotation=90, ha="right"); x.axvspan(20.4, 45, color="#fff", alpha=.05); x.text(33, 6.2, "au-delà de la fiche :\nextrapolé", color="#9c9c9c", ha="center")
    x.set_ylabel("inductance incrémentale (µH)"); y.set_ylabel("flux (µWb)"); x.set_title("MSD1514-103ME : l'inductance chute après 13 A"); y.set_title("Flux correspondant")
    f.tight_layout(); f.savefig(ICI / "figures/inductance.png")
