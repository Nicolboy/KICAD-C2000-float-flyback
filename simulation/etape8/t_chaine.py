"""Validation de la chaîne traduite pour LTspice : mêmes essais que protection/chaine.py (ngspice), même étage de puissance simplifié."""
import json, sys, time; from banc8 import *; from ltspice_run import lance_lot; from simcommun import lire
sys.path.insert(0, str(ICI.parent / "protection")); import chaine as ref
d = ICI / "runs/chaine"; d.mkdir(parents=True, exist_ok=True); cirs = []
for c in ("typ", "max", "alterne", "double"):
    cas, VIN, L, SATS, perdue = ref.ESSAIS[c]; T0 = ref.T0; deb = [T0 + k * T for k in range(ref.N1)] + [ref.T2 + k * T for k in range(ref.N2)]
    W = ref.pwl([(a, a + .75 * T) for a in deb], 3.3); S = ref.pwl([(T0 + k * T, T0 + k * T + .9 * T) for k in SATS], 15, 1); C = ref.pwl([(T0 + ref.PERTE * T - .5e-6, ref.T2 - 20e-6)] if perdue else [], 2.0, ref.ICONS)
    q1 = ref.RET[cas][5]; s = f"""* chaine seule, essai {c}
Vpwm pwmi 0 PWL({W})
Rpwm pwmi pwm 50
Vsat sat 0 PWL({S})
Vcon con 0 PWL({C})
Aq1 drv 0 0 0 0 xq q1 0 BUF Vhigh=1 Vlow=0 Trise=1n Td={q1}
Bim 0 im I=1e-9*if(v(q1)>0.5,{VIN/L:.6g}*v(sat),if(v(im)>0,{-ref.VOUT/L:.6g},0))
Cim im 0 1n ic=2.5
Bsh sh 0 V=0.01*v(im)*v(q1)
R27 sh inp 220
C47 inp 0 100p
Cd5 inp 0 {dict(typ='10p', max='20p')[cas]}
""" + chaine(cas, "v(con)", "11*v(inp)") + f""".ic v(im)=2.5
.options reltol=1e-4 plotwinsize=0
.save v(im) v(npreocp) v(fault) v(q1) v(isns) v(lebl) v(pwm)
.tran 0 {ref.FIN:.6g} 0 5n
.end
"""
    p = d / f"{c}.cir"; p.write_text(s, encoding="utf-8"); cirs.append(p)
t0 = time.time(); r = lance_lot(cirs, procs=3); print(f"{time.time()-t0:.0f} s"); ok = True
for p in cirs:
    c = p.stem
    if not r[c]["ok"]: print(c, r[c]["diagnostic"][:400]); ok = False; continue
    w = lire(p.with_suffix(".raw")); t = np.asarray(w.x, float); v = {k: np.asarray(w.trace(f"v({k})"), float) for k in ("im", "npreocp", "fault")}; cy = lambda q: [round(float((a - ref.T0) / T), 3) for a in q]
    # ngspice note 0,5 un niveau logique indéterminé : un front ne compte qu'au passage sous 0,25 (ou au-dessus de 0,75)
    g = lire(ICI.parent / f"protection/runs/chaine_{c}.raw"); tg = np.asarray(g.x, float); y = lambda k: np.real(np.asarray(g.trace(f"v({k})"), float)); bas = lambda t, u: t[1:][(u[1:] <= .25) & (u[:-1] > .25)]; haut = lambda t, u: t[1:][(u[1:] > .75) & (u[:-1] <= .75)]
    o, f, a, b = cy(bas(t, v["npreocp"])), cy(haut(t, v["fault"])), cy(bas(tg, y("preocp"))), cy(haut(tg, y("z")))
    bon = len(o) == len(a) and len(f) == len(b) and np.allclose(o, a, atol=.01) and np.allclose(f, b, atol=.01); ok &= bon; print(c, "OK" if bon else "ECART", "\n   LTspice", o, f, "\n   ngspice", a, b)
print("CHAINE VALIDEE" if ok else "CHAINE NON VALIDEE")
