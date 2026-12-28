"""Convergence du banc avec parasites : pas maximum et tolérance divisés, mêmes six périodes (ser_25V_12V6, boucle ouverte)."""
import time; from banc8 import *; from ltspice_run import lance_lot; from simcommun import lire
d = ICI / "runs/conv"; d.mkdir(parents=True, exist_ok=True); N = 5; cirs = []; u = Cuivre(True); n = u.n
CAS = {"p500_r4": (.5e-9, "1e-4"), "p250_r4": (.25e-9, "1e-4"), "p125_r4": (.125e-9, "1e-4"), "p250_r5": (.25e-9, "1e-5"), "p125_r5": (.125e-9, "1e-5")}
sv = defaut(n, protege=True) + f" v({n('U14.3')}) v({n('R28.2')}) v({n('D1.1')}) v({n('D1.2')})"
for k, (pas, rt) in CAS.items():
    s = netlist("convergence " + k, 25., 12.6, 8.4, N * T, pas, im0=.166, iin0=.78, vc0=12.605, dmax=1.6832e-6 / T, cons="2", t0=.2e-6, save=sv).replace("reltol=1e-4", "reltol=" + rt); p = d / f"{k}.cir"; p.write_text(s, encoding="utf-8"); cirs.append(p)
t0 = time.time(); r = lance_lot(cirs, procs=4, delai=200); print(f"{time.time()-t0:.0f} s")
for p in cirs:
    k = p.stem
    if not r[k]["ok"]: print(k, "ECHEC", r[k]["diagnostic"][:300]); continue
    w = lire(p.with_suffix(".raw")); t = np.asarray(w.x, float); m = t > 2 * T; f = lambda q: np.asarray(w.trace(q), float)[m]; v = lambda a: f(f"v({n(a)})"); tm = t[m]
    on = (tm % T > .2e-6) & (tm % T < 1.8e-6); q = tm % T
    print(f"{k} pas moyen {np.diff(tm).mean()*1e9:.3f} ns | Ipk {f('i(Vl1)')[on].max():.3f} A | Vds1 {(v('Q1.2')-v('Q1.3')).max():.2f} | Vds2 {(v('Q2.2')-v('Q2.3')).max():.2f} V | Vgs1 {(v('Q1.1')-v('Q1.3')).min():.2f}..{(v('Q1.1')-v('Q1.3')).max():.2f} V | pic ISNS_AMP à l'allumage {f('v(isns)')[(q>.2e-6)&(q<.6e-6)].max()*1e3:.1f} mV | ISNS_AMP max {f('v(isns)').max()*1e3:.1f} mV | shunt {f('i(Vsh)').max():.2f} A")
