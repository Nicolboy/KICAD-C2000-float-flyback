"""Résumé court des courts-circuits terminés : crête après masquage par cycle, défaut, courant de sortie en fin de fenêtre."""
from court import *
for k in CHOIX or CAS:
    try: t, g, v = charge(k)
    except Exception as e: print(k, "absent"); continue
    if t[-1] < FIN[k] * .999 or "v(isns)" not in [x.lower() for x in lire(d / f"{k}.raw").traces]: print(k, "incomplet ou sans protection", round(t[-1] * 1e6)); continue
    y, ok, fl = g("v(isns)") / .11, g("v(lebl)") > .5, g("v(fault)") > .5; tc = CAS[k].get("court", TC); i = np.floor((t - tc) / T).astype(int); P = {j: round(float(y[ok & (i == j)].max()), 2) for j in range(0, i.max(), 1) if (ok & (i == j)).any()}; l = list(P.values()); ich = g("i(Lcc)"); dep = np.flatnonzero((g("v(npreocp)")[1:] < .5) & (g("v(npreocp)")[:-1] >= .5)); fin = t > t[-1] - 5 * T
    print(k, "| crête max", max(l), "| 4 dernières", l[-4:], "| défaut", None if not fl.any() else f"{(t[fl.argmax()] - tc) * 1e6:.0f} µs", "| dépassements", len(dep), "| Isortie fin", round(float(np.trapezoid(ich[fin], t[fin]) / np.ptp(t[fin])), 1), "| max", round(float(ich.max())), "A", "| I2t", round(float(np.trapezoid(ich ** 2, t)), 2), "| Im max", round(float(g("i(Lm)").max()), 2))
