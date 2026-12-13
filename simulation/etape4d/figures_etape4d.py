"""Figure de l'étape 4d : effet de l'ESR à 0,5× sur le gain de boucle.

  fig1_esr.png   écart L(ESR/2)/L(ESR) mesuré, VMC et PCMC, contre le
                 modèle de l'étape 0 (sans pertes et +0,55 Ω), et le
                 contrôle « C_nœud seul » (k = 1) en VMC.
"""
import json
import math
import pathlib
import sys

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, r"C:/Users/Nicolas/workspace_ccstheia/.claude/skills/oscillogrammes/scripts")
import oscillo                                   # noqa: E402
import matplotlib                                 # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt                   # noqa: E402

oscillo.style_sombre()
C = oscillo.CYCLE
SORTIE = ICI / "figures"


def fig1():
    import boucle_etape4d as b4d
    J = json.loads((ICI / "etape4d_resultats.json").read_text(encoding="utf-8"))
    fig, ax = plt.subplots(2, 2, figsize=(16, 9), sharex="col")
    for j, nb in enumerate(("vmc_R1_R1", "pcmc_R1_R1")):
        pts = sorted([p for p in J["points"] if p["boucle"] == nb], key=lambda p: p["f"])
        f = np.logspace(math.log10(min(p["f"] for p in pts) * 0.8), math.log10(max(p["f"] for p in pts) * 1.25), 60)
        h0 = np.array([b4d.modele(nb, x, b4d.ESR_D) / b4d.modele(nb, x, b4d.ESR) for x in f])
        hp = np.array([b4d.modele(nb, x, b4d.ESR_D, b4d.R_PERTES) / b4d.modele(nb, x, b4d.ESR, b4d.R_PERTES) for x in f])
        for k, (q, conv) in enumerate((("db", lambda h: 20 * np.log10(np.abs(h))), ("deg", lambda h: np.degrees(np.angle(h))))):
            a = ax[k, j]
            tol = J["tol_db"] if q == "db" else J["tol_deg"]
            a.semilogx(f, conv(h0), color=C[1], lw=1.4, label="modèle étape 0, sans pertes")
            a.semilogx(f, conv(hp), color=C[2], lw=1.4, ls="--", label="modèle étape 0 + 0,55 Ω (pertes de 4a)")
            a.fill_between(f, conv(h0) - tol, conv(h0) + tol, color=C[1], alpha=0.12, lw=0)
            a.semilogx([p["f"] for p in pts], [p[f"ecart_{q}"] for p in pts], "o", color=C[0], ms=8,
                       label="mesure, banc 4a complet (fuite)")
            if nb.startswith("vmc") and "controle_cn_seul" in J:
                cs = J["controle_cn_seul"]
                a.semilogx([p["f"] for p in cs], [p[f"ecart_{q}"] for p in cs], "D", color=C[3], ms=8, mfc="none",
                           mew=2, label="mesure, C_nœud seul (k = 1, sans fuite)")
            a.axhline(0, color=oscillo.TRAIT, lw=0.8)
            a.set_ylabel("écart de |L|  [dB]" if q == "db" else "écart de phase  [°]")
        ax[0, j].set_title(f"{'VMC' if j == 0 else 'PCMC'} · R1 · L(ESR/2) / L(ESR), bande : tolérance ±{J['tol_db']} dB / ±{J['tol_deg']}°",
                           fontsize=10.5)
        ax[1, j].set_xlabel("fréquence  [Hz]")
        ax[0, j].legend(fontsize=8.5)
    oscillo._habille(ax)
    fig.suptitle(f"Étape 4d · ESR de Cout à 0,5× ({1e3 * J['esr']:.2f} → {1e3 * J['esr_4d']:.3f} mΩ), banc 4a en boucle fermée",
                 fontsize=12)
    fig.tight_layout()
    fig.savefig(SORTIE / "fig1_esr.png", dpi=150)


if __name__ == "__main__":
    SORTIE.mkdir(exist_ok=True)
    fig1()
    print("figures écrites dans", SORTIE)
