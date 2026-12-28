"""Capacités du cuivre (électrostatique, même grille que peec.py). python capa.py [pas mm]
Deux calculs : tout dans le FR4 (er = 4,5), pour les capacités entre couches ; tout dans l'air, pour la capacité vers l'extérieur."""
import json, sys, time, numpy as np, scipy.fft as sf, scipy.sparse.linalg as sl
from raster import *; from peec import pot_rect
E0 = 8.854e-12
G = {"masse primaire": ["GND", "RAIL_3V3_PRI", "VIN", "RAIL_8V25", "RAIL_3V3_BIAS", "Net-(In1-Pin_1)"], "SW_PRI": ["SW_PRI"], "masse secondaire": ["VOUT_N", "VOUT_P", "RAIL_3V3_SEC", "V_HT_OUT", "ISNS_P"], "SW_SEC": ["SW_SEC"], "masse commande": ["GND_CTRL", "3V3_ISO"]}


def matrice(pas, er):
    lab, noms, vias, org, d = carte(pas, None, sum(G.values(), [])); grp = -np.ones(len(noms), int); K = list(G)
    for i, k in enumerate(K):
        for n in G[k]: grp[noms.index(n)] = i
    g = np.where(lab >= 0, grp[lab], -1); m = g >= 0; nl, nx, ny = g.shape; h = pas * 1e-3; F = [sf.next_fast_len(2 * n) for n in (nx, ny)]
    ix, iy = (np.minimum(np.arange(n), n - np.arange(n)) for n in F); X, Y = ix[:, None] * h, iy[None] * h; c = 1 / (4 * np.pi * E0 * er * h * h)
    k = {dz: pot_rect(X, Y, dz, h, h) * c for dz in {abs(a - b) for a in Z for b in Z}}; Kf = {dz: sf.fft2(v).real for dz, v in k.items()}
    loc = np.array([[k[abs(a - b)][0, 0] for b in Z] for a in Z]); n = m.sum()
    # préconditionneur : les 4 carrés superposés résolus exactement
    M = m.reshape(nl, -1); inv = {}
    for code in range(1, 16):
        s = [i for i in range(4) if code >> i & 1]; z = np.zeros((4, 4)); z[np.ix_(s, s)] = np.linalg.inv(loc[np.ix_(s, s)]); inv[code] = z
    T = np.zeros((16, 4, 4)); [T.__setitem__(a, b) for a, b in inv.items()]; code = (M * (1 << np.arange(4))[:, None]).sum(0); Tc = T[code]

    def A(q):
        U = np.zeros((nl, nx, ny)); U[m] = q; W = sf.fft2(U, F, workers=4); return sf.ifft2(np.array([sum(Kf[abs(Z[p] - Z[r])] * W[r] for r in range(nl)) for p in range(nl)]), workers=4).real[:, :nx, :ny][m]

    def P(v): U = np.zeros((nl, nx * ny)); U[M] = v; return np.einsum("nij,jn->in", Tc, U)[M]
    C = np.zeros((len(K),) * 2)
    for j in range(len(K)):
        q, info = sl.gmres(sl.LinearOperator((n, n), A), (g[m] == j).astype(float), M=sl.LinearOperator((n, n), P), rtol=1e-4, restart=80, maxiter=5); assert info == 0
        C[:, j] = np.bincount(g[m], q, len(K))
    return K, C


if __name__ == "__main__":
    pas = float(sys.argv[1]) if len(sys.argv) > 1 else .5; t = time.time(); out = {}
    for er in (4.5, 1.):
        K, C = matrice(pas, er); out[str(er)] = C.tolist(); print(f"er = {er}, pas {pas} mm, {time.time()-t:.0f} s, dissymétrie {abs(C-C.T).max()/abs(C).max():.1e}")
        for i in range(len(K)):
            for j in range(i + 1, len(K)): print(f"   {K[i]:18s} - {K[j]:18s} {-C[i,j]*1e12:9.2f} pF")
            print(f"   {K[i]:18s} - {'extérieur':18s} {C[i].sum()*1e12:9.3f} pF")
    json.dump(dict(groupes=K, C=out, pas=pas), open(ICI / f"runs/C_{pas}.json", "w"))
