"""Extrait des simulations (runs/*.raw, faire tourner chaine.py avant) les fenêtres du chronogramme."""
import numpy as np
from chaine import ICI, T, T0, T2, lire

LOG = "pwm lebl reg prereg comp preocp x y z pre qt gate q1 arm".split()
ANA = "isns som cons vr".split()
# nom : (essai, début, fin en cycles)
FEN = {"regulation": ("typ", 8.94, 11.06), "isole": ("typ", 11.94, 15.06), "defaut": ("typ", 22.94, 26.06),
       "rearme": ("typ", 32.94, (T2 - T0) / T + 2.06), "alterne": ("alterne", 5.94, 10.06)}


def niveaux(y):
    """Niveau logique tenu : entre les deux seuils d'une entrée, la porte garde son état précédent."""
    s = np.where(y > .75, 1, np.where(y < .25, 0, -1)); i = np.where(s >= 0, np.arange(len(s)), 0)
    return s[np.maximum.accumulate(i)]


def simplifie(t, y, tol):
    """Ramer-Douglas-Peucker sur l'écart vertical : garde les points utiles au tracé."""
    garde = np.zeros(len(t), bool); garde[[0, -1]] = True; pile = [(0, len(t) - 1)]
    while pile:
        a, b = pile.pop()
        if b - a < 2: continue
        e = np.abs(y[a + 1:b] - np.interp(t[a + 1:b], t[[a, b]], y[[a, b]])); k = int(e.argmax())
        if e[k] > tol: garde[a + 1 + k] = True; pile += [(a, a + 1 + k), (a + 1 + k, b)]
    return garde


def donnees():
    brut, res = {}, {}
    for nom, (essai, a, b) in FEN.items():
        if essai not in brut:
            w = lire(ICI / f"runs/chaine_{essai}.raw"); t = np.asarray(w.x, float)
            brut[essai] = t, {k: np.real(np.asarray(w.trace(f"v({k})"), float)) for k in LOG + ANA + ["im"]}
        t, v = brut[essai]; m = (t >= T0 + a * T) & (t <= T0 + b * T); u = (t[m] - T0 - round(a) * T) * 1e6
        L = {}
        for k in LOG:
            n = niveaux(v[k] / (3.3 if k == "pwm" else 1))[m]; i = np.flatnonzero(np.diff(n)) + 1
            L[k] = [int(n[0])] + [round(float(q), 4) for q in u[i]]            # niveau initial, puis instants de bascule
        A = {}
        for k, y in [(k, v[k][m]) for k in ANA] + [("i", (v["im"] * v["q1"])[m])]:
            g = simplifie(u, y, .02 if k == "i" else .003); A[k] = [np.round(u[g], 4).tolist(), np.round(y[g], 3).tolist()]
        res[nom] = {"t": [round(float(u[0]), 3), round(float(u[-1]), 3)], "L": L, "A": A}
    return res


if __name__ == "__main__":
    import json
    D = donnees(); print("octets", len(json.dumps(D)))
    for n, d in D.items():
        print("\n", n, d["t"], {k: len(x[0]) for k, x in d["A"].items()}, "i max", max(d["A"]["i"][1]), "cons", set(d["A"]["cons"][1]), "isns max", max(d["A"]["isns"][1]))
        for k, x in d["L"].items(): print("  ", k, x[:22])
