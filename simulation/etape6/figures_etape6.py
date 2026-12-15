"""Étape 6 : figures, une par scénario, les 8 points en vignettes, VMC contre PCMC.

Haut de chaque vignette : écart de vC (moyenne par cycle) à la consigne, en %.
Bas : courant crête de L1, cycle par cycle.
"""
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                        # noqa: E402
import numpy as np                                     # noqa: E402

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import gen_etape6 as g6                                # noqa: E402
import mesure_etape6 as m6                             # noqa: E402

plt.style.use("dark_background")
COUL = {"vmc": "#7fb8ff", "pcmc": "#ffb35c"}
TITRE = {"charge": "Échelon de charge 100 % → 50 % → 100 %", "vin": "Échelon de Vin (rampe de 10 µs)",
         "demarrage": "Démarrage filament chaud, consigne en rampe sur 5 ms",
         "vide": "Passage à vide à 0,5 ms (pont de mesure seul) ; ✕ = calcul interrompu par un blocage de ngspice"}


def figure(sc):
    cs = {(c["mode"], c["point"]): c for c in g6.cas() if c["sc"] == sc}
    fig = plt.figure(figsize=(20, 10), dpi=130)
    sg = fig.add_gridspec(2, 4, hspace=0.35, wspace=0.25)
    for j, pt in enumerate(g6.POINTS):
        sub = sg[j // 4, j % 4].subgridspec(2, 1, height_ratios=(2, 1), hspace=0.05)
        a1, a2 = fig.add_subplot(sub[0]), fig.add_subplot(sub[1])
        for mode in g6.MODES:
            c = cs[(mode, pt)]
            f, statut = m6.fichier(c)
            if f is None:
                continue
            _, _, tc, v, _, phc = m6.charge(c)
            cible = c["b"]["vc0"]
            y = 100 * (v / cible - 1) if sc != "demarrage" else v
            a1.plot(tc * 1e3, y, color=COUL[mode], lw=1.0, label=mode.upper())
            a2.plot(tc * 1e3, phc, color=COUL[mode], lw=0.6)
            if statut == "interrompu":
                a1.plot(tc[-1] * 1e3, y[-1], "x", color=COUL[mode], ms=9, mew=2)
        b = cs[("vmc", pt)]["b"]
        if sc == "demarrage":
            a1.plot([0, g6.T_RAMPE * 1e3, a1.get_xlim()[1]], [0, b["vc0"], b["vc0"]], color="0.6", lw=0.8, ls="--")
            a1.set_ylabel("vC (V)")
        else:
            for s in (-1, 1):
                a1.axhline(s * 100 * m6.BANDE, color="0.5", lw=0.6, ls=":")
            a1.set_ylabel("écart de vC (%)")
        a2.axhline(g6.I_PROT, color="#ff6b6b", lw=0.8, ls="--")
        a2.set_ylabel("Ipk (A)")
        a2.set_xlabel("t (ms)")
        a1.set_title(f"{pt} : {b['vin']:g} V / {b['vout']:g} V, {b['r']:g} Ω, {'CCM' if b['ccm'] else 'DCM'}",
                     fontsize=10)
        a1.tick_params(labelbottom=False)
        for a in (a1, a2):
            a.grid(True, which="both", alpha=0.25)
            a.minorticks_on()
        if j == 0:
            a1.legend(loc="best", fontsize=9)
    fig.suptitle(f"Étape {g6.ETAPE} — {TITRE[sc]} (correcteurs réglés en {g6.REGLAGE} ; protection 8,43 A en tireté rouge)",
                 fontsize=13)
    (ICI / "figures").mkdir(exist_ok=True)
    fig.savefig(ICI / "figures" / f"fig_{sc}.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    for sc in g6.SCENARIOS:
        figure(sc)
