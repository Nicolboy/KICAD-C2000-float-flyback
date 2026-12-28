"""Courants dans le cuivre pour 1 A dans chaque boucle de puissance (10 MHz), et champ magnétique 10 mm au-dessus de la carte.
Entre deux pastilles, le courant traverse le composant en ligne droite, 1 mm au-dessus de la carte (T1 : 5 mm, chemin POSÉ, son propre champ de fuite n'est PAS compté)."""
import json, sys, time, numpy as np
from raster import *; from peec import Carte, MU0
FEN, PAS, F = (128, 86, 186, 138), .4, 10e6
BOUCLES = {"primaire": [("C9.1", "T1.1"), ("T1.3", "Q1.2"), ("Q1.3", "R19.2"), ("R19.4", "C9.2")], "secondaire": [("Q2.2", "T1.2"), ("T1.4", "C3.1"), ("C3.2", "Q2.3")]}


def main():
    nets = ["VIN", "SW_PRI", "ISENSE_P", "GND", "SW_SEC", "VOUT_N", "VOUT_P", "RAIL_3V3_PRI", "RAIL_8V25"]; t = time.time()
    lab, noms, vias, org, d = carte(PAS, FEN, nets, ("ISENSE_P",)); C = Carte(lab, Z, PAS * 1e-3, vias, f=F); N = {n: i for i, n in enumerate(noms)}; nl, nx, ny = C.dim; h = PAS * 1e-3
    I_, J_ = np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij"); X0, Y0 = (org[0] + (I_ + .5) * PAS) * 1e-3, (org[1] + (J_ + .5) * PAS) * 1e-3
    gx, gy = np.arange(FEN[0], FEN[2] + .1, 1.), np.arange(FEN[1], FEN[3] + .1, 1.); OX, OY = np.meshgrid(gx * 1e-3, gy * 1e-3, indexing="ij"); out = dict(gx=gx, gy=gy)
    for nom, ch in BOUCLES.items():
        J = np.zeros(C.nn, complex)
        for a, b in ch:
            for q, s in ((a, 1), (b, -1)): k = noeuds(C, d, org, PAS, *q.split("."), N); J[k] += s / len(k)
        for c in np.unique(C.cc): assert abs(J[C.cc == c].sum()) < 1e-9, "courant qui ne se referme pas"
        I, V = C.resout(J, tol=1e-4); seg = []                                                        # milieu, longueur orientée x courant
        for m, a, b, ax in ((C.mx, 0, C.nbx, 0), (C.my, C.nbx, C.nbx + C.nby, 1)):
            k, i, j = np.nonzero(m); P = np.c_[X0[i, j], Y0[i, j], C.z[k]]; P[:, ax] += h / 2; D = np.zeros_like(P); D[:, ax] = h; seg.append((P, D, I[a:b]))
        comp = [(ch[k][1], ch[(k + 1) % len(ch)][0]) for k in range(len(ch))]
        for a, b in comp:                                                                             # traversée des composants
            pa, pb = (pastille(d, *q.split(".")) for q in (a, b)); z = 5e-3 if a[:2] == "T1" else 1e-3; p, q = np.array([pa["x"], pa["y"]]) * 1e-3, np.array([pb["x"], pb["y"]]) * 1e-3; u = (np.arange(40) + .5) / 40
            seg.append((np.c_[p + u[:, None] * (q - p), np.full(40, z)], np.tile(np.r_[(q - p) / 40, 0], (40, 1)), np.ones(40, complex)))
        P, D, A = (np.concatenate([s[k] for s in seg]) for k in range(3)); H = np.zeros((3,) + OX.shape, complex)
        for i in range(OX.shape[0]):
            R = np.stack([OX[i][:, None] - P[:, 0], OY[i][:, None] - P[:, 1], 10e-3 - P[:, 2][None].repeat(OX.shape[1], 0)], -1); r3 = (R ** 2).sum(-1) ** 1.5; H[:, i] = (np.cross(D[None], R) * (A / (4 * np.pi))[None, :, None] / r3[..., None]).sum(1).T
        c = P.mean(0); m = .5 * (np.cross(P - c, D) * A[:, None]).sum(0); out[f"H_{nom}"] = H; out[f"m_{nom}"] = m                    # moment magnétique (m²)
        for q, a, b in (("x", 0, C.nbx), ("y", C.nbx, C.nbx + C.nby)): U = np.zeros((nl, nx, ny), complex); U[:, :C.mx.shape[1] if q == "x" else nx, :ny if q == "x" else C.my.shape[2]][C.mx if q == "x" else C.my] = I[a:b]; out[f"I{q}_{nom}"] = U / h
        print(f"{nom} : L boucle (cuivre) {(J @ V).imag / C.w * 1e9:.2f} nH ; moment {np.abs(m).round(9)*1e6} mm² ; H max {np.abs(np.sqrt((np.abs(H)**2).sum(0))).max():.2f} A/m par ampère ; {time.time()-t:.0f} s")
    np.savez_compressed(ICI / "runs/boucles.npz", lab=lab, noms=noms, org=org, pas=PAS, **out)


if __name__ == "__main__": main()
