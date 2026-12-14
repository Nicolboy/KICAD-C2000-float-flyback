"""Figure 5b : tension de drain de Q1 sur une période, 4a (interrupteur idéal,
C_nœud 2 nF) contre 5b (IPD050N10N5 + SMCJ43A avec Cj), aux 4 points.
Fond sombre. Sortie : figures/5b_vds.png"""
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


def periode(raw):
    r = lire(raw)
    t = np.asarray(r.x, float)
    v = np.real(np.asarray(r.trace("v(np)"), float))
    k = math.floor(t[-1] / T - 1e-9) - 2
    tu = np.arange(k * T, (k + 1) * T, 0.5e-9)
    return (tu - k * T) * 1e6, np.interp(tu, t, v)


plt.style.use("dark_background")
fig, axs = plt.subplots(4, 1, figsize=(16, 13), sharex=True)
for ax, p in zip(axs, POINTS):
    t4, v4 = periode(ICI.parent / f"etape4a/runs/{p}_fuite/{p}_fuite.raw")
    t5, v5 = periode(ICI / f"runs/5b_{p}/5b_{p}.raw")
    ax.plot(t4, v4, color="#8ab4ff", lw=1.0, label="4a : interrupteur idéal, C_nœud 2 nF")
    ax.plot(t5, v5, color="#ffb070", lw=1.0, label="5b : IPD050N10N5 + SMCJ43A (Cj)")
    ax.set_ylabel(f"{p}\nVds Q1 (V)")
    ax.grid(True, which="both", alpha=0.25)
    ax.minorticks_on()
    ax.legend(loc="upper right", fontsize=9)
axs[-1].set_xlabel("temps dans la période (µs)")
fig.suptitle("Étape 5b : vrais composants au nœud de commutation — la résonance de la fuite "
             "s'amortit (Q ≈ 50 contre ≈ 270)")
fig.tight_layout()
(ICI / "figures").mkdir(exist_ok=True)
fig.savefig(ICI / "figures/5b_vds.png", dpi=150)
print(ICI / "figures/5b_vds.png")
