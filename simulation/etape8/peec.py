"""Inductances, résistances et courants dans le cuivre d'une carte (PEEC magnéto-quasi-statique).

Chaque couche est découpée en carrés de côté h. Un carré appartient à un net. Entre deux carrés voisins du même net passe
un courant uniforme sur h x h. Toutes les branches parallèles sont couplées par leur inductance partielle (potentiel exact
d'un rectangle, intégré par Gauss). La grille étant régulière, le produit L.I se fait par FFT ; le système est résolu par
GMRES, préconditionné par le complément de Schur du réseau à L diagonale.
Hypothèses : cuivre mince (courant uniforme dans l'épaisseur), pas de capacité (la longueur d'onde reste grande devant la carte).
"""
import numpy as np, scipy.fft as sf, scipy.sparse as sp, scipy.sparse.linalg as sl
MU0, RHO = 4e-7 * np.pi, 1.72e-8
G4 = np.polynomial.legendre.leggauss(6)


def pot_rect(x, y, z, a, b):
    """Intégrale de 1/r sur un rectangle [-a/2,a/2]x[-b/2,b/2] dans le plan z=0, au point (x,y,z)."""
    s = 0.
    for sx, u in ((1, x + a / 2), (-1, x - a / 2)):
        for sy, v in ((1, y + b / 2), (-1, y - b / 2)):
            r = np.sqrt(u * u + v * v + z * z) + 1e-30
            t = u * np.log(np.maximum(v + r, 1e-30)) + v * np.log(np.maximum(u + r, 1e-30))
            if np.any(z): t = t - z * np.arctan2(u * v, z * r)
            s = s + sx * sy * t
    return s


def noyau(nx, ny, dz, h):
    """Inductance partielle mutuelle (H) entre branches h x h parallèles à x, décalées de (i h, j h, dz). Symétrique en x, y."""
    X, Y = np.meshgrid(np.arange(nx) * h, np.arange(ny) * h, indexing="ij"); K = np.zeros_like(X)
    g, w = G4
    for p, wp in zip(g, w):
        for q, wq in zip(g, w): K += wp * wq / 4 * pot_rect(X + p * h / 2, Y + q * h / 2, dz, h, h)
    return MU0 / (4 * np.pi) * K                      # (1/h²)∫∫ dS dS' / r, avec dS = h² et courant réparti sur h


def l_fil(l, d):
    """Mutuelle de deux fils parallèles de longueur l, même hauteur, distants de d (d = rayon : inductance propre)."""
    return MU0 / (2 * np.pi) * (l * np.log((l + np.hypot(l, d)) / d) - np.hypot(l, d) + d)


class Carte:
    def __init__(s, lab, z, h, vias=(), f=10e6, ep=35e-6):
        """lab[couche, i, j] = numéro de net ou -1 ; z = hauteurs (m) ; vias = [(i, j, net, rayon)]."""
        s.lab, s.z, s.h, s.f = lab, np.array(z), h, f; nl, nx, ny = s.dim = lab.shape
        s.nd = -np.ones(lab.shape, int); m = lab >= 0; s.nd[m] = np.arange(m.sum()); s.nn = m.sum()
        s.mx = m[:, :-1] & (lab[:, :-1] == lab[:, 1:]); s.my = m[:, :, :-1] & (lab[:, :, :-1] == lab[:, :, 1:])
        ax, bx = s.nd[:, :-1][s.mx], s.nd[:, 1:][s.mx]; ay, by = s.nd[:, :, :-1][s.my], s.nd[:, :, 1:][s.my]
        va, vb, vl, vxy, vr, vz = [], [], [], [], [], []
        for i, j, n, r in vias:                       # un via relie les couches où son net est présent sous lui
            c = [k for k in range(nl) if lab[k, i, j] == n]
            for p, q in zip(c, c[1:]): va.append(s.nd[p, i, j]); vb.append(s.nd[q, i, j]); vl.append(s.z[p] - s.z[q]); vxy.append((i * h, j * h)); vr.append(r); vz.append((s.z[q], s.z[p]))
        s.nbx, s.nby, s.nbv = len(ax), len(ay), len(va); nb = s.nbx + s.nby + s.nbv
        a, b = np.r_[ax, ay, np.array(va, int)], np.r_[bx, by, np.array(vb, int)]
        s.A = sp.csr_matrix((np.r_[np.ones(nb), -np.ones(nb)], (np.r_[a, b], np.r_[np.arange(nb), np.arange(nb)])), shape=(s.nn, nb))
        d = np.sqrt(RHO / (np.pi * f * MU0)); rs = RHO / (d * (1 - np.exp(-ep / d)))
        s.vl, s.vz = np.array(vl), vz; vr = np.array(vr)
        s.R = np.r_[np.full(s.nbx + s.nby, rs), RHO * s.vl / (2 * np.pi * vr * min(25e-6, d)) if s.nbv else []]
        F = (sf.next_fast_len(2 * nx), sf.next_fast_len(2 * ny)); s.F = F; s.Kf = {}
        for p in range(nl):
            for q in range(p, nl):
                k = noyau(nx, ny, abs(s.z[p] - s.z[q]), h); ix, iy = (np.minimum(np.arange(n), n - np.arange(n)) for n in F)
                P = k[np.minimum(ix, nx - 1)][:, np.minimum(iy, ny - 1)] * np.outer(ix < nx, iy < ny)
                s.Kf[p, q] = s.Kf[q, p] = sf.rfft2(P, workers=3).real
                if p == q == 0: s.L0 = k[0, 0]
        if s.nbv:                                     # vias entre eux : formule de Neumann, segments verticaux quelconques
            xy = np.array(vxy); D = np.hypot(*(xy[:, None] - xy[None]).transpose(2, 0, 1)); np.fill_diagonal(D, vr); D = np.maximum(D, vr[:, None])
            z0, z1 = np.array(vz).T; g = lambda u: u * np.arcsinh(u / D) - np.sqrt(u * u + D * D)
            s.Lv = MU0 / (4 * np.pi) * (g(z1[:, None] - z0[None]) + g(z0[:, None] - z1[None]) - g(z1[:, None] - z1[None]) - g(z0[:, None] - z0[None]))
        s.w = 2 * np.pi * f; Ld = np.r_[np.full(s.nbx + s.nby, s.L0), np.diag(s.Lv) if s.nbv else []]
        s.D = s.R + 1j * s.w * Ld; s.comp, s.cc = sp.csgraph.connected_components(s.A @ s.A.T, directed=False)
        ref = np.unique(s.cc, return_index=True)[1]; s.libre = np.ones(s.nn, bool); s.libre[ref] = False; s.Al = s.A[s.libre]
        s.lu = sl.splu((s.Al @ sp.diags(1 / s.D) @ s.Al.T).tocsc(), permc_spec="MMD_AT_PLUS_A", options=dict(SymmetricMode=True))

    def LI(s, I):
        """Produit L.I (Wb) par FFT."""
        nl, nx, ny = s.dim; out = np.empty(len(I), complex)
        for m, a, b in ((s.mx, 0, s.nbx), (s.my, s.nbx, s.nbx + s.nby)):
            U = np.zeros((nl, nx, ny), complex); V = U[:, :m.shape[1], :m.shape[2]]; V[m] = I[a:b]
            W = sf.fft2(U, s.F, workers=3); Y = np.empty_like(W); nf = s.F[1]
            for p in range(nl):
                y = 0
                for q in range(nl):
                    k = s.Kf[p, q]; y = y + s._plein(p, q) * W[q]
                Y[p] = y
            out[a:b] = sf.ifft2(Y, workers=3)[:, :m.shape[1], :m.shape[2]][m]
        if s.nbv: out[s.nbx + s.nby:] = s.Lv @ I[s.nbx + s.nby:]
        return out

    def _plein(s, p, q):
        c = s.__dict__.setdefault("_pl", {}); k = (min(p, q), max(p, q))
        if k not in c:
            h = s.Kf[k]; n0, n1 = s.F; f = np.empty((n0, n1)); f[:, :h.shape[1]] = h; i = np.arange(h.shape[1], n1); f[:, i] = h[:, n1 - i]; c[k] = f    # noyau pair : spectre réel et pair
        return c[k]

    def resout(s, J, tol=1e-5, bavard=False):
        """J[nœud] = courant injecté (A), somme nulle par morceau de cuivre. Rend courants de branche et potentiels."""
        nb = len(s.D); nl_ = s.Al.shape[0]; it = [0]

        def Af(x): I, V = x[:nb], x[nb:]; return np.r_[s.R * I + 1j * s.w * s.LI(I) - s.Al.T @ V, s.Al @ I]

        def Pf(r):                                    # inverse exact du système à L diagonale
            a, b = r[:nb], r[nb:]; V = s.lu.solve(b - s.Al @ (a / s.D)); return np.r_[(a + s.Al.T @ V) / s.D, V]
        b = np.r_[np.zeros(nb, complex), J[s.libre]]
        def cb(_): it[0] += 1
        x, info = sl.gmres(sl.LinearOperator((nb + nl_,) * 2, Af, dtype=complex), b, M=sl.LinearOperator((nb + nl_,) * 2, Pf, dtype=complex), rtol=tol, restart=120, maxiter=4, callback=cb, callback_type="pr_norm")
        assert info == 0, f"GMRES non convergé ({it[0]} itérations)"
        s.iterations = it[0]; V = np.zeros(s.nn, complex); V[s.libre] = x[nb:]; return x[:nb], V


def tests():
    ok = True

    def dit(nom, v, ref, tol):
        nonlocal ok; e = v / ref - 1; ok &= abs(e) < tol; print(f"{nom:62s} {v*1e9:8.3f} nH   formule {ref*1e9:8.3f} nH   écart {100*e:+.1f} %  {'ok' if abs(e) < tol else 'ECHEC'}")
    # 1. ruban isolé : inductance partielle d'un ruban mince parcouru par un courant uniforme (h = largeur : une seule file)
    h = 1e-3; n = 41; C = Carte(np.zeros((1, n, 1), int), [0], h, f=1e6); J = np.zeros(C.nn, complex); J[0], J[-1] = 1, -1; I, V = C.resout(J)
    l, w = (n - 1) * h, h; u = l / w; ref = MU0 * l / (2 * np.pi) * (np.log(u + np.sqrt(u * u + 1)) + u * np.log(1 / u + np.sqrt(1 / u ** 2 + 1)) + u * u / 3 + 1 / (3 * u) - (u * u + 1) ** 1.5 / (3 * u))
    dit("ruban 40 x 1 mm, courant uniforme (Hoer et Love)", ((V[0] - V[-1]) / 1j / C.w).real, ref, .005)
    # 2. ligne ruban au-dessus d'un plan large, fermée au bout : L' = Z0/c (Hammerstad, er = 1)
    for w, hd in ((3, 1.41), (2, .5)):
        def ligne(nc):
            h = .25e-3; nx, ny = nc, 121; lab = -np.ones((2, nx, ny), int); k = int(w / .25); j0 = 60 - k // 2; lab[0, :, j0:j0 + k] = 0; lab[1] = 0
            C = Carte(lab, [0, -hd * 1e-3], h, vias=[(nx - 1, j, 0, .1e-3) for j in range(j0, j0 + k)], f=1e9); J = np.zeros(C.nn, complex); a, b = C.nd[0, 0, j0:j0 + k], C.nd[1, 0, j0:j0 + k]; J[a], J[b] = 1 / k, -1 / k; I, V = C.resout(J)
            return ((V[a].mean() - V[b].mean()) / 1j / C.w).real, C.iterations
        (L1, _), (L2, it) = ligne(81), ligne(161); u = w / hd; z0 = 376.73 / (2 * np.pi) * np.log(8 / u + u / 4) if u <= 1 else 376.73 / (u + 1.393 + .667 * np.log(u + 1.444))
        dit(f"ruban {w} mm à {hd} mm d'un plan, 20 mm de ligne ({it} itérations)", L2 - L1, z0 / 299792458 * 80 * .25e-3, .03)
    # 3. boucle carrée en ruban : fil équivalent de rayon w/4 (Grover)
    h = .5e-3; n = 81; w = 4; lab = np.zeros((1, n, n), int); lab[0, w:-w, w:-w] = -1; lab[0, n // 2, :w] = -1; C = Carte(lab, [0], h, f=1e9); J = np.zeros(C.nn, complex); a, b = C.nd[0, n // 2 - 1, :w], C.nd[0, n // 2 + 1, :w]; J[a], J[b] = 1 / w, -1 / w; I, V = C.resout(J)
    c = (n - w) * h; r = w * h / 4; dit(f"boucle carrée de {c*1e3:.1f} mm, ruban de 2 mm ({C.iterations} itérations)", ((V[a].mean() - V[b].mean()) / 1j / C.w).real, 2 * MU0 * c / np.pi * (np.log(c / r) - .774), .04)
    print("TESTS OK" if ok else "TESTS EN ECHEC"); return ok


if __name__ == "__main__":
    import time; t = time.time(); r = tests(); print(f"{time.time()-t:.1f} s"); raise SystemExit(not r)
