"""Figure 5d : fuites explicites (schéma en T) sans et avec Rfe 477 Ω (pertes fer),
aux 4 points, sur une période. Sortie : figures/5d.png"""
import math
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt   # noqa: E402
import numpy as np                # noqa: E402

sys.path.insert(0, r"C:/Users/Nicolas/workspace_ccstheia/.claude/skills/sim-commun")
from simcommun import lire        # noqa: E402

ICI = pathlib.Path(__file__).parent
T = 5e-6
POINTS = ("R1", "R2", "par_11V_6V3", "ser_25V_12V6")
VAR = {"5d_fuite": ("fuites explicites, sans pertes fer", "#8ab4ff", 1.6),
       "5d_fer": ("+ Rfe 477 Ω (pertes fer)", "#ffb070", 1.0)}


def periode(raw, sig):
    r = lire(raw)
    t = np.asarray(r.x, float)
    k = math.floor(t[-1] / T - 1e-9) - 2
    tu = np.arange(k * T, (k + 1) * T, 0.5e-9)
    return (tu - k * T) * 1e6, [np.interp(tu, t, np.real(np.asarray(r.trace(s), float))) for s in sig]


plt.style.use("dark_background")
fig, axs = plt.subplots(3, 4, figsize=(22, 11), sharex=True)
for j, p in enumerate(POINTS):
    for v, (nom, coul, lw) in VAR.items():
        raw = ICI / f"runs/{v}_{p}/{v}_{p}.raw"
        if not raw.exists():
            continue
        tt, (vds, vg, il2, g1) = periode(raw, ("v(np)", "v(nd)", "i(L1)", "v(g)"))
        axs[0, j].plot(tt, vds, color=coul, lw=lw, label=nom)
        axs[1, j].plot(tt, vg, color=coul, lw=lw)
        axs[2, j].plot(tt, il2, color=coul, lw=lw)
    axs[0, j].set_title(p)
    axs[0, j].axhline(47.8, color="#bbbbbb", lw=0.6, ls=":")
    axs[1, j].axhline(60, color="#bbbbbb", lw=0.6, ls=":")
    axs[2, j].axhline(0, color="#bbbbbb", lw=0.6)
    axs[2, j].set_xlabel("temps dans la période (µs)")
    for a in axs[:, j]:
        a.grid(True, which="both", alpha=0.25)
        a.minorticks_on()
axs[0, 0].set_ylabel("Vds Q1 (V)\n(pointillé : BV du SMCJ43A)")
axs[1, 0].set_ylabel("Vds Q2 (V)\n(pointillé : BV du SMCJ54A)")
axs[2, 0].set_ylabel("courant primaire (A)")
axs[0, 0].legend(loc="upper right", fontsize=8)
fig.suptitle("Étape 5d : transformateur à fuites explicites, sans et avec pertes fer (Rfe 477 Ω)")
fig.tight_layout()
fig.savefig(ICI / "figures/5d.png", dpi=140)
print(ICI / "figures/5d.png")
