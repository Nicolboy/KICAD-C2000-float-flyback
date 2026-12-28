"""Dimensionnement de la rampe RC : choix E12, tolérances, marges de boucle.

1. α et pente locale sur la grille (points CCM, sans pertes) ;
2. pire cas aux tolérances : L ±20 %, C ±5 % (C0G), R ±1 %, alim ±5 %, gain de
   mesure ±3 % (R19, R28, R29), retard de coupure 80 à 124 ns ;
3. marges de la boucle de tension : modèle échantillonné de l'étape 0, où la
   pente constante est remplacée par la rampe RC ; correcteurs inchangés.
Sortie : rampe_resultats.json.
"""
import itertools, json, math, pathlib, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / "etape0"))
import etape0_analytique as e0            # noqa: E402
import etape0_pcmc_correcteurs as ep      # noqa: E402
import rampe                              # noqa: E402
from rampe import Rampe, point, TD, T      # noqa: E402

CAND = {
    "A": dict(ra=2.7e3, rb=10e3, rr=8.2e3, cr=1e-9),      # retenu : condensateur de décade
    "E": dict(ra=1.8e3, rb=6.8e3, rr=5.6e3, cr=1.5e-9),
    "B": dict(ra=2.2e3, rb=5.6e3, rr=4.7e3, cr=3.3e-9),
    "C": dict(ra=2.2e3, rb=6.8e3, rr=3.9e3, cr=3.3e-9),
    "D": dict(ra=1.5e3, rb=5.6e3, rr=3.9e3, cr=2.2e-9),
}
GRILLE = [(v, o, r) for v in (11, 15, 20, 25) for (o, r) in
          ((5.5, 2.1), (6.3, 2.1), (9, 8.4), (12.6, 8.4), (13, 8.4))]
V_FS_A = 10.12     # pleine échelle en ampères des étapes 0 à 7 (1,1136 V / 0,11)


def pire(c):
    out = []
    for (v, o, r) in GRILLE:
        for kl, kc, kr, kv, kg, td in itertools.product((0.8, 1, 1.2), (0.95, 1.05), (0.99, 1.01), (0.95, 1.05),
                                                        (0.97, 1.03), (80e-9, TD)):
            p = point(v, o, r, 10e-6 * kl)
            if p is None:
                continue
            rampe.G_I = 0.110 * kg
            q = Rampe(c["ra"] * (2 - kr), c["rb"], c["rr"] * kr, c["cr"] * kc, vcc=3.3 * kv)
            out.append((q.alpha(p["d"] * T - td, p["ival"], p["m1"], p["m2"]), v, o, kl, kc, kr, kv, kg, td))
    rampe.G_I = 0.110
    return min(out), max(out)


def marges_boucle(ramp):
    """Marges sur la grille, correcteurs pcmc_R1 et pcmc_R2 tels quels."""
    d = json.loads((ICI.parent / "etape0" / "etape0_pcmc_correcteurs.json").read_text(encoding="utf-8"))
    ep.V_FS = d["prémisses"]["V_FS"]
    src = ep.cycle
    if ramp is not None:
        def cycle(x, u, vin, r, mode):
            x = np.array(x, float)
            f = lambda t: ep._prop(x, "on", t, vin, r)[0] + ramp.eq_A(t, x[0], vin / ep.L) - u
            tm = ep.D_MAX * ep.T - ep.T_D
            t_trip = (ep.T_BLANK if f(ep.T_BLANK) >= 0 else tm if f(tm) < 0
                      else ep.brentq(f, ep.T_BLANK, tm, xtol=1e-15))
            u0 = (min(t_trip + ep.T_D, ep.D_MAX * ep.T)) / ep.T
            return src(x, u0, vin, r, "vmc")
        ep.cycle = cycle
    res = []
    try:
        pts = [(f"{v:g}V_{o:g}V_{r:g}", e0.point(float(v), r, float(o))) for (v, o, r) in GRILLE]
        pts += [(f"{v:g}V_5.5V_8.4", e0.point(float(v), 8.4, 5.5)) for v in (11, 15, 20, 25)]
        for nom, p in pts:
            lin = ep.lineaire(p, "pcmc")
            for cn in ("pcmc_R1", "pcmc_R2"):
                c = d["correcteurs"][cn]
                corr = lambda f: ep.corr_pi(f, c["k"], *c["params"])
                m = ep.marges(ep.boucle(ep.F, lin, "pcmc", corr, 1.5 * T, 15e3))
                res.append(dict(point=nom, corr=cn, ccm=bool(lin["ccm"]), u_A=float(lin["u"]), **m))
    finally:
        ep.cycle = src
    return res


def resume(ms):
    p = min(ms, key=lambda m: m["pm"]); g = min(ms, key=lambda m: m["mg"])
    return (f"MP min {p['pm']:.1f}° ({p['point']}, {p['corr']}), MG min {g['mg']:.1f} dB ({g['point']}), "
            f"fc {min(m['fc'] for m in ms):.0f} à {max(m['fc'] for m in ms):.0f} Hz, "
            f"consigne max {max(m['u_A'] for m in ms):.2f} A")


def evalue(x):
    """Un candidat (None = pente constante) : lancé dans son propre processus."""
    n, c = x
    if c is None:
        return n, c, None, None, None, marges_boucle(None)
    q = Rampe(**c)
    return n, c, q, *pire(c), marges_boucle(q)


def main():
    rep = {}
    with ProcessPoolExecutor(6) as ex:
        res = list(ex.map(evalue, [("reference", None), *CAND.items()]))
    for n, c, q, lo, hi, ms in res:
        if c is None:
            print("pente constante 0,63 A/µs :", resume(ms))
            rep[n] = ms
            continue
        p = point(11, 12.6, 8.4)
        a = q.alpha(p["t_trip"], p["ival"], p["m1"], p["m2"])
        tau_off = (47 + 25) * c["cr"]
        rep[n] = dict(c, a=q.a, alpha_coin=a, pire_alpha=lo, marges=ms)
        print(f"\n{n} {c}\n  a = {q.a:.3f}, Se coin {q.se(p['t_trip'], p['ival'], p['m1'])/1e6:.3f} A/µs, "
              f"pente initiale {q.se(0, p['ival'], p['m1'])/1e6:.3f}, α coin {a:.3f}"
              f"\n  α pire cas {lo[0]:.3f} à {lo[1]} V / {lo[2]} V, L×{lo[3]} ; max {hi[0]:.3f}"
              f"\n  remise à zéro : {1.25e-6 / tau_off:.1f} τ sur 1,25 µs\n  " + resume(ms))
    (ICI / "rampe_resultats.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
