"""Figure : rampe RC réelle, mesure au comparateur, amortissement de la perturbation."""
import pathlib, sys
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import verifie_rampe as vr
ICI = pathlib.Path(__file__).resolve().parent
(ICI / "figures").mkdir(exist_ok=True)
plt.style.use("dark_background")
fig, ax = plt.subplots(1, 3, figsize=(16, 5.6), dpi=130)
T = vr.T; NC = 20
c = vr.cas("coin_11V_12V6")
r = vr.lire(ICI / "runs/coin_11V_12V6_ref/coin_11V_12V6.raw")
t = np.asarray(r.x, float); tr = lambda n: np.real(np.asarray(r.trace(n), float))
s = (t >= NC * T) & (t <= (NC + 1) * T); x = (t[s] - NC * T) * 1e6
tt = np.linspace(0, 0.75 * T, 200)
k = vr.Q.k / vr.G_I
ax[0].plot(x, tr("v(vcr)")[s] * k, color="#ffb454", lw=2, label="rampe RC réelle (ngspice)")
ax[0].plot(tt * 1e6, 0.63 * tt * 1e6, "--", color="#7fd1ff", lw=1.8, label="rampe linéaire des étapes 2 à 7 (0,63 A/µs)")
ax[0].axvline(c["duty"] * 5 - 0.035, color="#888", ls=":", lw=1.2)
ax[0].text(c["duty"] * 5 - 0.08, 0.1, "coupure", rotation=90, color="#bbb", ha="right", va="bottom")
ax[0].set(title="Rampe, ramenée en ampères", xlabel="temps dans le cycle (µs)", ylabel="A")
ax[1].plot(x, tr("v(p)")[s], color="#ffb454", lw=2, label="entrée + de COMP_REG")
ax[1].axhline(c["ic_seuil_A"] * vr.Q.a * vr.G_I, color="#ff6b6b", ls="--", lw=1.6, label="consigne")
ax[1].set(title="Comparateur, 11 V / 12,6 V", xlabel="temps dans le cycle (µs)", ylabel="V")
for n, col, lab in (("coin_11V_12V6", "#ffb454", "11 V / 12,6 V"), ("R1_15V_12V6", "#7fd1ff", "15 V / 12,6 V"),
                    ("vin_25V_12V6", "#8ce99a", "25 V / 12,6 V"), ("pire_11V_13V_L08", "#ff6b6b", "pire : 11 V / 13 V, L −20 %")):
    ic = vr.cas(n)["ic_seuil_A"]
    a, b = (vr.c4.cycles(ICI / f"runs/{n}_{k}/{n}.raw", ic) for k in ("ref", "plus"))
    ax[2].plot(range(9), [100 * (b[j]["vallee"] - a[j]["vallee"]) / (b[0]["vallee"] - a[0]["vallee"]) for j in range(9)], "o-", color=col, lw=1.8, ms=5, label=lab)
ax[2].axhline(0, color="#777", lw=0.8)
ax[2].set(title="Perturbation du courant de vallée", xlabel="cycle", ylabel="écart restant (% de l'écart initial)")
for q in ax:
    q.grid(alpha=0.25); q.legend(fontsize=9, frameon=False)
fig.suptitle("Compensation de pente par rampe RC (1,8 k / 6,8 k / 5,6 k / 1,5 nF)", fontsize=13)
fig.tight_layout(); fig.savefig(ICI / "figures/fig_rampe.png")
