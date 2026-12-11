"""Diagnostic AU REPOS : V+ allumé, PWM jamais démarré.

Ce script n'appelle jamais `regle_D` : il ne peut pas démarrer le PWM. DIO 0
est seulement configuré à l'état de repos BAS (Q1 bloqué).

Il relève le drain et FB_EXT au repos, dans deux plages de l'oscilloscope
(trois acquisitions rapides et une lente par plage, après stabilisation) :
la plage fine du banc (5 V crête à crête, décalage 1,5 V) et la plage large
(±25 V, sans décalage). Si les deux plages donnent la même valeur, la
mesure est réelle ; sinon, c'est le réglage de l'oscilloscope qui est en
cause.

    py -3.12 banc/repos.py
"""
from __future__ import annotations

import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import securite as S  # noqa: E402
from securite import Banc  # noqa: E402
import style  # noqa: E402,F401
from style import CYAN, ORANGE  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent


def main():
    sim = "--simulation" in sys.argv
    dossier = RACINE / "mesures" / (("simulation-" if sim else "") + f"repos-{datetime.now():%Y%m%d-%H%M}")
    dossier.mkdir(parents=True, exist_ok=True)
    lignes = []

    def log(s):
        s = f"[{datetime.now():%H:%M:%S}] {s}"
        print(s, flush=True)
        lignes.append(s)

    log("Diagnostic au repos : V+ 3,3 V sur J1, PWM JAMAIS démarré.")
    if not sim and input("Taper GO + Entrée pour ouvrir l'AD2 (V+ seulement) : ").strip() != "GO":
        log("Abandon, rien n'a été lancé.")
        return 1
    brut = {}
    try:
        with Banc(simulation=sim, journal=log) as b:
            plages = {"fine": {0: S.PLAGE_DRAIN, 1: S.PLAGE_FB}, "large": {0: S.REPLI_PLAGE, 1: S.REPLI_PLAGE}}
            # une plage à la fois : la première acquisition applique la plage
            # et attend la stabilisation du décalage ; les suivantes, non
            for nom, pl in plages.items():
                for k in range(4):
                    lent = k == 3
                    t, d, fen = b.dev.acquiert(10e3 if lent else 100e6, 8192, pl, moyenne=lent)
                    dr, fb = d[0] * S.SONDE_C1, d[1]
                    log(f"plage {nom:5s} (entrée voie 1 {fen[0][0]:+.2f}..{fen[0][1]:+.2f} V), "
                        f"{'0,8 s à 10 kS/s moyenné' if lent else f'rapide n°{k + 1}'} : "
                        f"drain moy {dr.mean():7.3f} V [min {dr.min():7.3f}, max {dr.max():7.3f}] | "
                        f"FB_EXT moy {fb.mean():6.3f} V [min {fb.min():6.3f}, max {fb.max():6.3f}]")
                    cle = "lent" if lent else k
                    brut[f"{nom}_{cle}_t"], brut[f"{nom}_{cle}_drain"], brut[f"{nom}_{cle}_fb"] = t, dr, fb
                    time.sleep(0.3)
    finally:
        np.savez_compressed(dossier / "brut.npz", **brut)
        (dossier / "journal.txt").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    fig, axes = plt.subplots(2, 1, figsize=(10, 6))
    for nom, ls in (("fine", "-"), ("large", "--")):
        if f"{nom}_0_t" in brut:
            tu = brut[f"{nom}_0_t"] * 1e6
            axes[0].plot(tu, brut[f"{nom}_0_drain"], ls, color=ORANGE, lw=0.8, label=f"drain, plage {nom}")
            axes[0].plot(tu, brut[f"{nom}_0_fb"], ls, color=CYAN, lw=0.8, label=f"FB_EXT, plage {nom}")
    axes[0].set_xlabel("temps [µs]")
    axes[0].set_ylabel("[V]")
    axes[0].legend(fontsize=8)
    axes[0].grid(True)
    for nom, ls in (("fine", "-"), ("large", "--")):
        if f"{nom}_lent_t" in brut:
            axes[1].plot(brut[f"{nom}_lent_t"], brut[f"{nom}_lent_drain"], ls, color=ORANGE, lw=0.8, label=f"drain, plage {nom}")
            axes[1].plot(brut[f"{nom}_lent_t"], brut[f"{nom}_lent_fb"], ls, color=CYAN, lw=0.8, label=f"FB_EXT, plage {nom}")
    axes[1].set_xlabel("temps [s]")
    axes[1].set_ylabel("[V]")
    axes[1].legend(fontsize=8)
    axes[1].grid(True)
    fig.suptitle("Drain de Q1 et FB_EXT au repos (PWM jamais démarré)" + (" [SIMULATION]" if sim else ""))
    fig.tight_layout()
    fig.savefig(dossier / "repos.png")
    log(f"Données et figure : {dossier}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
