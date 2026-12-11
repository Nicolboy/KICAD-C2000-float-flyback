"""Figures de l'étape 1, à partir d'un dossier mesures/etalonnage-*/ (relançable seul).

    py -3.12 banc/figures_etalonnage.py mesures/etalonnage-AAAAMMJJ-HHMM
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import style  # noqa: E402,F401  (mode sombre)
from style import BLEU, CYAN, ENCRE, JAUNE, ORANGE, ROUGE, TRAIT, VERT, VIOLET  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from analyse import analyse_drain  # noqa: E402

from securite import PONT, R_CHARGE, gain_theorique  # noqa: E402  (charge 2x100k ∥ 490k, pont tel que monté)
LP, T = 25e-6, 1e-5                     # Lp nominale, période
RACINE = Path(__file__).resolve().parent.parent


def k_dcm(vin):
    """VOUT/D du modèle DCM sans pertes : V_prim·sqrt(R·T / 2Lp)."""
    return vin * np.sqrt(R_CHARGE * T / (2 * LP))


def _serie_manuelle():
    f = RACINE / "mesures" / "serie-manuelle-2026-12-11.csv"
    if not f.exists():
        return None
    with open(f, encoding="utf-8") as fh:
        lignes = [l for l in csv.DictReader((x for x in fh if not x.startswith("#")), delimiter=";")]
    return np.array([[float(l["d"]), float(l["vout_mm"])] for l in lignes])


def trace(dossier):
    dossier = Path(dossier)
    res = json.loads((dossier / "resultats.json").read_text(encoding="utf-8"))
    brut = np.load(dossier / "brut.npz")
    paliers = res["paliers"]
    fsw = res["montage"]["FSW"]
    titre_sim = "  [SIMULATION]" if res["simulation"] else ""
    sorties = []

    # 1. formes d'onde : drain + FB_EXT, phases annotées --------------------
    n = len(paliers)
    fig, axes = plt.subplots(n, 1, figsize=(10, 2.7 * n), squeeze=False)
    for i, (p, ax) in enumerate(zip(paliers, axes[:, 0])):
        t, v, fb = brut[f"p{i}_t"], brut[f"p{i}_drain"], brut[f"p{i}_fb"]
        a = analyse_drain(t, v, fsw, p["d"])
        if a["ok"]:
            l = a["premiere"]
            i0 = max(0, l["i_on"] - 40)
            i1 = min(len(t), l["i_suivant"] + int(0.25 / fsw / (t[1] - t[0])))
        else:
            i0, i1 = 0, min(len(t), int(1.5 / fsw / (t[1] - t[0])))
        tu = (t[i0:i1] - t[i0]) * 1e6
        ax.plot(tu, v[i0:i1], color=ORANGE, lw=1.0, label="drain Q1 (sonde x10)")
        if a["ok"]:
            t_of = lambda j: (t[j] - t[i0]) * 1e6  # noqa: E731
            for (ja, jb), nom, coul, y in (((l["i_on"], l["i_off"]), "conduction", ROUGE, 0.97),
                                           ((l["i_off"], l["i_fin"]), "démagnétisation", VERT, 0.84),
                                           ((l["i_fin"], l["i_suivant"]), "résonance", BLEU, 0.97)):
                ax.axvspan(t_of(ja), t_of(jb), color=coul, alpha=0.13, lw=0)
                ax.text((t_of(ja) + t_of(jb)) / 2, y, nom, transform=ax.get_xaxis_transform(),
                        ha="center", va="top", fontsize=8, color=coul)
            ax.axhline(a["plateau"], color=VERT, lw=0.8, ls="--")
            ax.axhline(a["vin"], color=BLEU, lw=0.8, ls="--")
            ax.text(tu[-1], a["plateau"], f" plateau {a['plateau']:.2f} V", va="bottom", ha="right",
                    color=VERT, fontsize=8)
            ax.text(tu[-1], a["vin"], f" V_prim {a['vin']:.2f} V", va="top", ha="right", color=BLEU, fontsize=8)
        ax.set_ylabel("drain [V]")
        ax.grid(True)
        ax2 = ax.twinx()
        ax2.plot(tu, fb[i0:i1], color=CYAN, lw=0.8, alpha=0.8, label="FB_EXT (J2)")
        ax2.set_ylabel("FB_EXT [V]", color=CYAN)
        ax2.tick_params(axis="y", colors=CYAN)
        ax2.set_ylim(0, 3.5)
        mm = f", multimètre {p['vout_mm']:.1f} V" if p.get("vout_mm") is not None else ""
        ax.set_title(f"D = {p['d']:.1%} : t_on {p['ton'] * 1e9:.0f} ns, t_démag {p['tdemag'] * 1e9:.0f} ns, "
                     f"résonance ≈ {p['f_res'] / 1e6:.2f} MHz, pic {p['pic']:.1f} V -> "
                     f"VOUT plateau {p['vout_drain']:.1f} V{mm}", fontsize=9)
        if i == 0:
            h1, l1 = ax.get_legend_handles_labels()
            h2, l2 = ax2.get_legend_handles_labels()
            ax.legend(h1 + h2, l1 + l2, loc="lower right", fontsize=8)
    axes[-1, 0].set_xlabel("temps [µs]")
    fig.suptitle("Drain de Q1 et FB_EXT par palier de rapport cyclique" + titre_sim)
    fig.tight_layout()
    sorties.append(dossier / "etalonnage-formes-onde.png")
    fig.savefig(sorties[-1])
    plt.close(fig)

    # 2. FB_EXT -> VOUT ------------------------------------------------------
    fit = res.get("etalon")
    fb = np.array([p["fb"] for p in paliers])
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.plot(fb, [p["vout_drain"] for p in paliers], "o", color=ORANGE, label="VOUT par le plateau drain")
    mm = [(p["fb"], p["vout_mm"]) for p in paliers if p.get("vout_mm") is not None]
    if mm:
        ax.plot(*zip(*mm), "s", color=VERT, mfc="none", ms=9, label="VOUT au multimètre (J5)")
    x = np.linspace(0, max(fb.max() * 1.1, 0.1), 50)
    if fit:
        ax.plot(x, fit["gain_V_par_V"] * x + fit["offset_V"], color=VERT, lw=1,
                label=f"ajustement ({fit['reference']}) : {fit['gain_V_par_V']:.2f}·FB + {fit['offset_V']:.2f}")
        ax.plot(x, gain_theorique() * x, color=TRAIT, lw=1, ls="--",
                label=f"théorique ÷{PONT:.0f} et VREFIN/2,56 : {gain_theorique():.2f}·FB")
    ax.set_xlabel("FB_EXT moyen [V]")
    ax.set_ylabel("VOUT [V]")
    ax.grid(True)
    ax.legend(fontsize=8)
    ax.set_title("Étalonnage de la mesure isolée FB_EXT" + titre_sim)
    fig.tight_layout()
    sorties.append(dossier / "etalonnage-gain-fb.png")
    fig.savefig(sorties[-1])
    plt.close(fig)

    # 3. caractéristique statique VOUT = f(D) --------------------------------
    d = np.array([p["d"] for p in paliers])
    vin = float(np.nanmedian([p["vin"] for p in paliers]))
    fig, ax = plt.subplots(figsize=(7, 4.5))
    dd = np.linspace(0, max(0.16, d.max() * 1.1), 50)
    ax.plot(dd * 100, k_dcm(vin) * dd, color=TRAIT, ls="--", lw=1,
            label=f"modèle DCM sans pertes, V_prim = {vin:.2f} V, R = {R_CHARGE / 1e3:.0f} kΩ, Lp = 25 µH")
    ax.plot(d * 100, [p["vout_drain"] for p in paliers], "o", color=ORANGE, label="plateau drain")
    if mm:
        ax.plot([p["d"] * 100 for p in paliers if p.get("vout_mm") is not None],
                [p["vout_mm"] for p in paliers if p.get("vout_mm") is not None], "s", color=VERT,
                mfc="none", ms=9, label="multimètre J5")
    ax.plot(np.array([p["d_eff"] for p in paliers]) * 100, [p["vout_drain"] for p in paliers], "^",
            color=VIOLET, ms=5, label="plateau drain, abscisse = t_on mesuré / T")
    sm = _serie_manuelle()
    if sm is not None:
        ax.plot(sm[:, 0] * 100, sm[:, 1], "x", color=JAUNE, ms=8, label="série manuelle du 11/12 (WaveForms)")
    ax.axhline(100, color=ROUGE, lw=0.8, ls=":")
    ax.text(0.5, 101, "consigne max 100 V", color=ROUGE, fontsize=8)
    ax.set_xlabel("D [%]")
    ax.set_ylabel("VOUT [V]")
    ax.grid(True)
    ax.legend(fontsize=8)
    ax.set_title("Caractéristique statique VOUT = f(D), 100 kHz" + titre_sim)
    fig.tight_layout()
    sorties.append(dossier / "etalonnage-vout-d.png")
    fig.savefig(sorties[-1])
    plt.close(fig)

    # 4. déroulé complet : VOUT et D au cours du temps -----------------------
    h = brut["historique"]
    if len(h):
        fig, ax = plt.subplots(figsize=(10, 3.8))
        ax.plot(h[:, 0], h[:, 2], color=CYAN, lw=1, label="VOUT par FB_EXT (gain théorique)")
        ok = np.isfinite(h[:, 3])
        ax.plot(h[ok, 0], h[ok, 3], ".", color=ORANGE, ms=3, label="VOUT par le plateau drain")
        ax.set_xlabel("temps [s]")
        ax.set_ylabel("VOUT [V]")
        ax.grid(True)
        ax2 = ax.twinx()
        ax2.step(h[:, 0], h[:, 1] * 100, where="post", color=ENCRE, lw=0.8, alpha=0.7, label="D")
        ax2.set_ylabel("D [%]")
        h1, l1 = ax.get_legend_handles_labels()
        h2, l2 = ax2.get_legend_handles_labels()
        ax.legend(h1 + h2, l1 + l2, fontsize=8, loc="upper left")
        ax.set_title(f"Déroulé de l'étalonnage ({res['statut']})" + titre_sim)
        fig.tight_layout()
        sorties.append(dossier / "etalonnage-deroule.png")
        fig.savefig(sorties[-1])
        plt.close(fig)
    return sorties


if __name__ == "__main__":
    for s in trace(sys.argv[1]):
        print(s)
