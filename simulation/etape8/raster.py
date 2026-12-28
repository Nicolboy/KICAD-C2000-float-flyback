"""Met le cuivre de la carte (runs/cuivre.json) sur une grille carrée ; un carré appartient au net dont le polygone couvre son centre."""
import json, pathlib, numpy as np
from matplotlib.path import Path
ICI = pathlib.Path(__file__).resolve().parent
Z = np.array([0, -(.1 + .035), -(.1 + 1.24 + .07), -(.2 + 1.24 + .105)]) * 1e-3     # milieu de chaque couche de cuivre (empilage du .kicad_pcb)


def carte(pas, fen=None, nets=None, fins=(), fichier="runs/cuivre.json"):
    """pas (mm), fen = (x0, y0, x1, y1) en mm, nets = nets gardés (None : tous). Rend lab, liste des nets, vias, origine."""
    d = json.load(open(ICI / fichier)); x0, y0, x1, y1 = fen or d["bord"]; nx, ny = int(round((x1 - x0) / pas)), int(round((y1 - y0) / pas))
    noms = sorted({p["net"] for p in d["poly"]} if nets is None else nets); num = {n: i for i, n in enumerate(noms)}
    lab = -np.ones((4, nx, ny), int); X = x0 + (np.arange(nx) + .5) * pas; Y = y0 + (np.arange(ny) + .5) * pas
    for p in d["poly"]:
        if p["net"] not in num: continue
        o = np.array(p["o"]); i0, i1 = np.searchsorted(X, [o[:, 0].min(), o[:, 0].max()]); j0, j1 = np.searchsorted(Y, [o[:, 1].min(), o[:, 1].max()])
        if i0 >= i1 or j0 >= j1: continue
        gx, gy = np.meshgrid(X[i0:i1], Y[j0:j1], indexing="ij"); q = np.c_[gx.ravel(), gy.ravel()]
        m = Path(o).contains_points(q)
        for t in p["h"]:
            if len(t) > 2: m &= ~Path(np.array(t)).contains_points(q)
        lab[p["c"], i0:i1, j0:j1][m.reshape(gx.shape)] = num[p["net"]]
    # pistes plus étroites que la grille : le carré compte dès qu'un de ses 16 points intérieurs est couvert, s'il est encore libre
    u = (np.arange(4) - 1.5) / 4 * pas
    for p in d["poly"]:
        if p["net"] not in num or p["net"] not in fins: continue
        o = np.array(p["o"]); i0, i1 = max(int((o[:, 0].min() - x0) // pas), 0), min(int((o[:, 0].max() - x0) // pas) + 1, nx); j0, j1 = max(int((o[:, 1].min() - y0) // pas), 0), min(int((o[:, 1].max() - y0) // pas) + 1, ny)
        if i0 >= i1 or j0 >= j1: continue
        gx, gy = np.meshgrid((X[i0:i1, None] + u).ravel(), (Y[j0:j1, None] + u).ravel(), indexing="ij"); m = Path(o).contains_points(np.c_[gx.ravel(), gy.ravel()]).reshape(i1 - i0, 4, j1 - j0, 4).any(axis=(1, 3))
        z = lab[p["c"], i0:i1, j0:j1]; z[m & (z < 0)] = num[p["net"]]
    vias = [(int((v["x"] - x0) // pas), int((v["y"] - y0) // pas), num[v["net"]], v["trou"] / 2 * 1e-3) for v in d["vias"] if v["net"] in num and x0 < v["x"] < x1 and y0 < v["y"] < y1]
    return lab, noms, vias, (x0, y0), d


def pastille(d, ref, n): return next(p for p in d["pads"] if p["ref"] == ref and p["n"] == n)


def noeuds(C, d, org, pas, ref, n, nums):
    """Nœuds de grille (couche du dessus, ou toutes si traversante) sous une pastille."""
    p = pastille(d, ref, n); i0, i1 = (int(np.floor((p["x"] + s * p["w"] / 2 - org[0]) / pas + (.5 if s < 0 else -.5))) for s in (-1, 1)); j0, j1 = (int(np.floor((p["y"] + s * p["h"] / 2 - org[1]) / pas + (.5 if s < 0 else -.5))) for s in (-1, 1))
    s = C.nd[0, i0:i1 + 1, j0:j1 + 1][C.lab[0, i0:i1 + 1, j0:j1 + 1] == nums[p["net"]]]; assert len(s), (ref, n); return s
