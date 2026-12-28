"""Validation du banc de puissance contre l'étape 5d, un ajout à la fois (ser_25V_12V6, boucle ouverte)."""
import time; from banc8 import *; from ltspice_run import lance_lot; from simcommun import lire
d = ICI / "runs/valid"; d.mkdir(parents=True, exist_ok=True); N = int(sys.argv[1]) if len(sys.argv) > 1 else 12
base = dict(vin=25., vout=12.6, r=8.4, fin=N * T, pas=.5e-9, im0=.166, iin0=.78, vc0=12.605, dmax=1.6832e-6 / T, protege=False, t0=0.2e-6)
CAS = {"a_5d": dict(sat=None, parasites=False), "b_saturable": dict(parasites=False), "c_parasites": dict(pas=.25e-9)}
cirs = []
for k, q in CAS.items(): p = d / f"{k}.cir"; p.write_text(netlist("validation " + k, **{**base, **q}), encoding="utf-8"); cirs.append(p)
t0 = time.time(); r = lance_lot(cirs, procs=3, delai=float(sys.argv[2]) if len(sys.argv) > 2 else 900); print(f"{time.time()-t0:.0f} s")
for k, q in CAS.items():
    if not r[k]["ok"]: print(k, "ECHEC", r[k]["diagnostic"][:600]); continue
    u = Cuivre(q.get("parasites", True)); n = u.n; w = lire((d / f"{k}.raw")); t = np.asarray(w.x, float); m = t > (N - 3) * T; v = lambda a, b="0": np.asarray(w.trace(f"v({n(a)})"), float)[m] - (0 if n(b) == "0" else np.asarray(w.trace(f"v({n(b)})"), float)[m])
    il = np.asarray(w.trace("i(Vl1)"), float)[m]; on = t[m] % T
    print(f"{k:12s} {len(t)} points | courant T1 juste avant coupure {np.interp((N - 2) * T + 1.88e-6, t[m], il):.2f} A | Vds Q1 max {v('Q1.2','Q1.3').max():.1f} V | Vds Q2 max {(v('Q2.2','Q2.3')).max():.1f} V | Vout {np.trapezoid(v('C3.1','C3.2'), t[m])/np.ptp(t[m]):.3f} V")
