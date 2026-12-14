"""Figure 5c : secondaire sur une période, trois commandes de Q2 (créneau
idéal, UCC24612-1, UCC24612-2), aux points R1 et par_11V_6V3.
Haut : Vds de Q2 ; milieu : commande de Q2 (gate) ; bas : courant secondaire.
Fond sombre. Sortie : figures/5c_secondaire.png"""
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
COUL = {"ideal": "#8ab4ff", "u1": "#ffb070", "u2": "#ff6f91"}
NOM = {"ideal": "créneau idéal (proxy gen_asc)", "u1": "UCC24612-1 émulé", "u2": "UCC24612-2 émulé"}


def periode(raw, sig):
    r = lire(raw)
    t = np.asarray(r.x, float)
    k = math.floor(t[-1] / T - 1e-9) - 2
    tu = np.arange(k * T, (k + 1) * T, 0.5e-9)
    return (tu - k * T) * 1e6, [np.interp(tu, t, np.real(np.asarray(r.trace(s), float))) for s in sig]


plt.style.use("dark_background")
fig, axs = plt.subplots(3, 2, figsize=(16, 11), sharex=True)
for j, p in enumerate(("R1", "par_11V_6V3")):
    for v in ("ideal", "u1", "u2"):
        tt, (vds, vg, il2, g1) = periode(ICI / f"runs/5c_{v}_{p}/5c_{v}_{p}.raw",
                                          ("v(nd)", "v(ngd2)", "i(L2)", "v(g)"))
        lw = 1.6 if v == "ideal" else 1.0
        axs[0, j].plot(tt, vds, color=COUL[v], lw=lw, label=NOM[v])
        axs[1, j].plot(tt, vg, color=COUL[v], lw=lw)
        axs[2, j].plot(tt, il2, color=COUL[v], lw=lw)
    axs[1, j].plot(tt, g1, color="#9be29b", lw=0.8, ls="--", label="commande de Q1")
    axs[0, j].set_title(p)
    axs[0, j].axhline(60, color="#bbbbbb", lw=0.6, ls=":")
    axs[2, j].axhline(0, color="#bbbbbb", lw=0.6)
    axs[2, j].set_xlabel("temps dans la période (µs)")
    for a in axs[:, j]:
        a.grid(True, which="both", alpha=0.25)
        a.minorticks_on()
axs[0, 0].set_ylabel("Vds Q2 (V)\n(pointillé : BV du SMCJ54A)")
axs[1, 0].set_ylabel("grille Q2 (V)")
axs[2, 0].set_ylabel("courant secondaire (A)")
axs[0, 0].legend(loc="upper right", fontsize=9)
axs[1, 0].legend(loc="upper right", fontsize=9)
fig.suptitle("Étape 5c : redresseur synchrone réel. UCC24612-2 à par_11V_6V3 : faux allumage pendant "
             "la conduction de Q1 → court-circuit")
fig.tight_layout()
fig.savefig(ICI / "figures/5c_secondaire.png", dpi=150)
print(ICI / "figures/5c_secondaire.png")
