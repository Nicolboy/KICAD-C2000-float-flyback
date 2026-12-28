"""Matrice L et R du cuivre entre les pastilles des composants : python extrait.py primaire|secondaire [pas mm] [f Hz]
Un port par pastille, mesuré depuis la pastille de référence du même net (la première de la liste). Tous les ports sont couplés."""
import json, sys, time, numpy as np
from concurrent.futures import ThreadPoolExecutor
from raster import *; from peec import Carte
COTE = {
    "primaire": dict(fen=(144, 86, 186, 118), nets={
        "VIN": "T1.1 C9.1 C1.1", "SW_PRI": "T1.3 Q1.2 D1.1", "ISENSE_P": "R19.2 Q1.3", "ISNS_KP": "R19.1 R27.1", "ISNS_KN": "R19.3 C47.2 R28.2", "ISNS_AMP_P": "R27.2 C47.1 U14.3",
        "GND": "R19.4 D1.2 C9.2 C1.2 U1.2 U14.2 {dec}.2", "GATE_Q1": "R11.2 Q1.1", "Net-(U1-OUT)": "U1.5 R11.1", "RAIL_8V25": "{dec}.1 U1.1"}),
    # l'entrée jusqu'au connecteur, avec la boucle de puissance pour garder leur couplage (grille plus large, pistes toutes larges)
    "entree": dict(fen=(143, 76, 196, 120), nets={"VIN": "T1.1 C9.1 C1.1 F1.1", "SW_PRI": "T1.3 Q1.2 D1.1", "GND": "R19.4 D1.2 C9.2 C1.2 In1.2", "Net-(In1-Pin_1)": "F1.2 In1.1"}),
    "secondaire": dict(fen=(125, 98, 172, 138), nets={
        "SW_SEC": "T1.2 Q2.2 D4.1", "VOUT_N": "Q2.3 C3.2 C4.2 C44.2 C43.1 D4.2 R25.1", "VOUT_P": "T1.4 C3.1 C4.1 C44.1 C43.2 Q5.2", "V_HT_OUT": "Q5.3 Out1.1", "ISNS_P": "R25.2 Out1.2"})}

FINS = ("ISNS_KP", "ISNS_KN", "ISNS_AMP_P", "GATE_Q1", "Net-(U1-OUT)", "RAIL_8V25", "VOUT_P")


def decouplage(d):
    u = pastille(d, "U1", "1"); c = [p for p in d["pads"] if p["net"] == "RAIL_8V25" and p["ref"].startswith("C")]; return min(c, key=lambda p: np.hypot(p["x"] - u["x"], p["y"] - u["y"]))["ref"]


def extrait(cote, pas=.25, f=10e6):
    q = COTE[cote]; d = json.load(open(ICI / "runs/cuivre.json")); dec = decouplage(d); nets = {k: v.format(dec=dec).split() for k, v in q["nets"].items()}
    x0, y0, x1, y1 = q["fen"]; garde = set(nets)
    for p in d["poly"]:                               # les autres grands cuivres comptent aussi (courants induits)
        o = np.array(p["o"]); a = abs(np.dot(o[:, 0], np.roll(o[:, 1], 1)) - np.dot(o[:, 1], np.roll(o[:, 0], 1))) / 2
        if a > 30 and o[:, 0].max() > x0 and o[:, 0].min() < x1 and o[:, 1].max() > y0 and o[:, 1].min() < y1: garde.add(p["net"])
    lab, noms, vias, org, d = carte(pas, q["fen"], garde, FINS); C = Carte(lab, Z, pas * 1e-3, vias, f=f); N = {n: i for i, n in enumerate(noms)}
    P, S = [], []
    for n, l in nets.items():
        g = [noeuds(C, d, org, pas, *a.split("."), N) for a in l]
        for a, s in zip(l[1:], g[1:]):
            m = C.cc[s] == C.cc[g[0][0]]
            assert m.any(), f"{l[0]} et {a} ({n}) ne se rejoignent pas dans la grille"
            P.append((n, l[0], a)); S.append((g[0], s[m]))
    M = np.zeros((len(P),) * 2, complex); cour = []; t = time.time()
    def un(q):
        J = np.zeros(C.nn, complex); J[q[0]] += 1 / len(q[0]); J[q[1]] -= 1 / len(q[1]); I, V = C.resout(J, tol=1e-5); return I, [V[u].mean() - V[v].mean() for u, v in S]
    with ThreadPoolExecutor(4) as ex:
        for k, (I, v) in enumerate(ex.map(un, S)): M[:, k] = v; cour.append(I)
    dis = abs(M - M.T).max() / abs(M).max(); L = (M + M.T).imag / 2 / C.w; R = (M + M.T).real / 2
    print(f"{cote} pas {pas} mm, {f/1e6:g} MHz : {C.nn} noeuds, {len(P)} ports, {time.time()-t:.0f} s ; dissymétrie {dis:.1e} ; plus petite valeur propre de L {np.linalg.eigvalsh(L).min()*1e9:.3f} nH ; hors ports : {sorted(garde - set(nets))}")
    for (n, a, b), l, r in zip(P, np.diag(L), np.diag(R)): print(f"   {n:16s} {a:6s} -> {b:6s} {l*1e9:7.2f} nH  {r*1e3:7.2f} mOhm")
    r = dict(cote=cote, pas=pas, f=f, ports=P, L=L.tolist(), R=R.tolist(), dec=dec); json.dump(r, open(ICI / f"runs/L_{cote}_{pas}_{f/1e6:g}M.json", "w"))
    return C, np.array(cour), P, r


if __name__ == "__main__": extrait(sys.argv[1], *(float(x) for x in sys.argv[2:]))
