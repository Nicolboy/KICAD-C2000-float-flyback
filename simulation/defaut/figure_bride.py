"""Démarrage et échelon de Vin : consigne libre (étape 7) contre consigne bridée."""
import json, pathlib
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
ICI = pathlib.Path(__file__).resolve().parent; T = 5e-6
CAS = [("coin", "demarrage", "démarrage, 11 V / 12,6 V"), ("coin", "vin", "saut de Vin, 11 V / 12,6 V"), ("par11_6V3", "vin", "saut de Vin, 11 V / 6,3 V")]
plt.style.use("dark_background"); f, ax = plt.subplots(2, 3, figsize=(16, 8), dpi=130, sharex="col")
for j, (p, s, ti) in enumerate(CAS):
    for d, n, c, st in ((ICI.parent / f"etape7/runs/pcmc_{p}", "libre (10,1 A)", "#ffb454", "-"), (ICI / f"runs/bride_{p}", "bridée (8,1 A)", "#7fd1ff", "--")):
        z = np.load(d / f"{s}.npz"); r = json.loads(str(z["resume"])); t, ph, v = z["t"], z["ph"], z["nout"]
        m = int(round(T / (t[1] - t[0]))); k = len(t) // m
        cy = lambda x, g: g(x[:k * m].reshape(k, m), axis=1)
        ax[0, j].plot(np.arange(k) * T * 1e3, cy(ph, np.max), c, ls=st, lw=1.3, label=n); ax[1, j].plot(np.arange(k) * T * 1e3, cy(v, np.mean), c, ls=st, lw=1.3)
        print(ti, n, "coupures", r["n_trip"], "Ipk max %.2f" % r["ipk_max"], "Vmax %.3f" % r["vout_max"], "Vmin après 1 ms %.3f" % v[t > 1e-3].min(), "Vfin %.3f" % v[-400:].mean())
    ax[0, j].axhline(8.43, color="#ff6b6b", lw=1, label="protection 8,43 A"); ax[0, j].set_title(ti); ax[1, j].set_xlabel("temps (ms)")
    for a in ax[:, j]: a.grid(alpha=.2)
ax[0, 0].set_ylabel("courant crête par cycle (A)"); ax[1, 0].set_ylabel("Vout (V)"); ax[0, 0].legend(fontsize=9)
f.tight_layout(); f.savefig(ICI / "figures/fig_bride.png")
