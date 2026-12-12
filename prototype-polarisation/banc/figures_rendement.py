"""Figure de l'étude de rendement (banc/rendement.py), retraçable :
    py -3.12 banc/figures_rendement.py mesures/rendement-AAAAMMJJ-HHMM
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import style  # noqa: E402,F401  (mode sombre)
from style import BLEU, ENCRE, JAUNE, ORANGE, ROUGE, TRAIT, VERT  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402


def trace(dossier):
    dossier = Path(dossier)
    res = json.loads((dossier / "resultats.json").read_text(encoding="utf-8"))
    pts = res["points"]
    a = [p for p in pts if p["essai"] == "A"]
    b = sorted([p for p in pts if p["essai"] == "B"], key=lambda p: p["f_kHz"])
    titre = (f"VOUT régulé à {res['consigne']:.0f} V sur {res['r_totale'] / 1e3:.0f} kΩ ; "
             + ("ΔP_in : puissance prise sur le rail primaire (alimenté directement, V_prim interpolé) "
                "au-dessus du repos" if res.get("rail_direct") or res.get("retraite")
                else f"ΔP_in : puissance prise sur J3 au-dessus du repos ({res['i_repos_mA']:.2f} mA)")
             + (" ; SIMULATION, pertes arbitraires" if res["simulation"] else ""))
    fig, axs = plt.subplots(1, 2, figsize=(11.5, 4.8))

    ax = axs[0]
    if a:
        x = [p["periode_us"] for p in a]
        ax.plot(x, [p["dp_in_mW"] for p in a], "o-", color=ROUGE, label="ΔP_in")
        ax.set_xlabel("période de découpage (µs)")
        ax.set_ylabel("ΔP_in (mW)", color=ROUGE)
        ax2 = ax.twinx()
        ax2.fill_between(x, [p["v_creux"] for p in a], [p["v_sommet"] for p in a], color=TRAIT, alpha=.2,
                         label="creux .. sommet de la résonance")
        ax2.plot(x, [p["v_on"] for p in a], "s--", color=JAUNE, ms=4, label="drain au rallumage")
        ax2.set_ylabel("drain au rallumage (V)", color=JAUNE)
        h1, l1 = ax.get_legend_handles_labels()
        h2, l2 = ax2.get_legend_handles_labels()
        ax.legend(h1 + h2, l1 + l2, fontsize=8, loc="upper right")
    ax.set_title("A : instant de rallumage dans la résonance")
    ax.grid(True)

    ax = axs[1]
    if b:
        f = [p["f_kHz"] for p in b]
        ax.plot(f, [p["dp_in_mW"] for p in b], "o-", color=ROUGE, label="ΔP_in")
        ax.plot(f, [p["p_out_mW"] for p in b], "--", color=VERT, label="P_out = VOUT²/R")
        for p in b:
            ax.annotate(f"{p['ton_cmd_us']:.1f} µs", (p["f_kHz"], p["dp_in_mW"]), xytext=(0, 7),
                        textcoords="offset points", ha="center", fontsize=7.5, color=TRAIT)
        ax.set_xscale("log")
        ax.set_xlabel("fréquence de découpage (kHz), au creux ; étiquettes : t_on")
        ax.set_ylabel("puissance (mW)")
        ax2 = ax.twinx()
        ax2.plot(f, [100 * p["rendement"] for p in b], "s-", color=BLEU, ms=4, label="P_out / ΔP_in")
        ax2.set_ylabel("P_out / ΔP_in (%)", color=BLEU)
        h1, l1 = ax.get_legend_handles_labels()
        h2, l2 = ax2.get_legend_handles_labels()
        ax.legend(h1 + h2, l1 + l2, fontsize=8, loc="best")
    ax.set_title("B : énergie par période")
    ax.grid(True, which="both")
    fig.suptitle(titre, fontsize=9.5, color=ENCRE)
    fig.tight_layout()
    sortie = dossier / "rendement.png"
    fig.savefig(sortie)
    plt.close(fig)
    return sortie


if __name__ == "__main__":
    print(trace(sys.argv[1]))
