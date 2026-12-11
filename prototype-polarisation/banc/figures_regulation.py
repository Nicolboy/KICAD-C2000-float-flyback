"""Figures de l'étape 3, à partir d'un dossier mesures/regulation-*/ (relançable seul).

    py -3.12 banc/figures_regulation.py mesures/regulation-AAAAMMJJ-HHMM
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import style  # noqa: E402,F401  (mode sombre)
from style import BLEU, CYAN, ENCRE, JAUNE, ORANGE, ROUGE, TRAIT, VERT, VIOLET  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402


def _boucle(dossier):
    b = np.load(dossier / "brut.npz")
    a = b["boucle"]
    return {c: a[:, i] for i, c in enumerate(b["boucle_colonnes"])} if a.size else None


def complet(dossier, res, x):
    t = x["t_s"] - x["t_s"][0]
    t0 = x["t_s"][0]
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(11, 6.5), sharex=True, gridspec_kw=dict(height_ratios=[2, 1]))
    ax.plot(t, x["consigne_V"], color=ORANGE, lw=1.2, label="consigne")
    ax.plot(t, x["vout_V"], color=CYAN, lw=0.9, label="VOUT (FB_EXT étalonné)")
    for tm, txt in res["marques"]:
        if "échelon" in txt or "charge" in txt:
            ax.axvline(tm - t0, color=TRAIT, lw=0.5, ls=":")
    ax.axhline(100, color=ROUGE, lw=0.7, ls=":")
    ax.set_ylabel("VOUT [V]")
    pi = res["pi"]
    ax.set_title(f"Régulation PI de VOUT : Kp = {pi['kp'] * 100:.3f} %/V, Ti = {pi['ti'] * 1e3:.0f} ms, "
                 f"Ts = {pi['ts'] * 1e3:.0f} ms ({res['statut']})")
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(True)
    ax2.step(t, x["d"] * 100, where="post", color=VERT, lw=0.9, label="D appliqué")
    ax2.plot(t, x["u_brut"] * 100, color=VIOLET, lw=0.6, alpha=0.7, label="sortie PI non bornée")
    sat = x["sature"] > 0
    if sat.any():
        ax2.plot(t[sat], x["d"][sat] * 100, ".", color=ROUGE, ms=3, label="borné (saturation / pas max)")
    ax2.set_ylim(0, max(14, float(np.nanmax(x["d"])) * 110))
    ax2.set_ylabel("D [%]")
    ax2.set_xlabel("temps [s]")
    ax2.legend(fontsize=8, loc="upper right")
    ax2.grid(True)
    fig.tight_layout()
    f = dossier / "regulation-complet.png"
    fig.savefig(f)
    plt.close(fig)
    return f


def echelons(dossier, res, x):
    perf = res["performances"]
    if not perf:
        return None
    fig, axes = plt.subplots(2, len(perf), figsize=(3.4 * len(perf), 5.5), sharex=True, squeeze=False,
                             gridspec_kw=dict(height_ratios=[2, 1]))
    for k, p in enumerate(perf):
        ax, ax2 = axes[0, k], axes[1, k]
        sel = (x["t_s"] > p["t0"] - 0.3) & (x["t_s"] < p["t0"] + 2.5)
        tt = (x["t_s"][sel] - p["t0"]) * 1e3
        ax.plot(tt, x["consigne_V"][sel], color=ORANGE, lw=1.1)
        ax.plot(tt, x["vout_V"][sel], ".-", color=CYAN, lw=0.8, ms=3)
        ax.axhspan(p["consigne"] - 1, p["consigne"] + 1, color=VERT, alpha=0.12)
        ax.set_title(f"{p['v0']:.0f} -> {p['consigne']:.0f} V\nmontée {p['montee_10_90_s'] * 1e3:.0f} ms, "
                     f"dép. {p['depassement_pct']:.1f} %", fontsize=9)
        ax.grid(True)
        ax2.step(tt, x["d"][sel] * 100, where="post", color=VERT, lw=0.9)
        ax2.set_xlabel("t − t_échelon [ms]")
        ax2.grid(True)
    axes[0, 0].set_ylabel("VOUT [V] (bande ±1 V)")
    axes[1, 0].set_ylabel("D [%]")
    fig.suptitle("Échelons de consigne en boucle fermée")
    fig.tight_layout()
    f = dossier / "regulation-echelons.png"
    fig.savefig(f)
    plt.close(fig)
    return f


def evenements_charge(res, x, seuil=0.8):
    """Instant réel de chaque geste de charge, retrouvé dans VOUT.

    La marque est l'instant où l'opérateur a tapé Entrée, APRÈS le geste. On cherche,
    entre la marque précédente et celle-ci, le premier écart à la consigne > seuil.
    """
    marques = [(t, txt) for t, txt in res["marques"] if txt.startswith("charge")]
    autres = sorted(t for t, _ in res["marques"])
    t, c, e = x["t_s"], x["consigne_V"], x["vout_V"] - x["consigne_V"]
    ev = []
    for tm, txt in marques:
        avant = max([u for u in autres if u < tm - 1e-6], default=t[0])
        # consigne fixe depuis au moins 1 s (pas pendant une rampe ou un échelon)
        im = np.searchsorted(t, tm) - 1
        fixe = c == c[im]
        debut_fixe = t[np.nonzero(~fixe & (t < tm))[0][-1]] if np.any(~fixe & (t < tm)) else t[0]
        sel = np.nonzero((t > max(avant, debut_fixe) + 1.0) & (t <= tm) & fixe)[0]
        hors = sel[np.abs(e[sel]) > seuil]
        if not len(hors):
            ev.append(dict(texte=txt, t_marque=tm, t_geste=None))
            continue
        i0 = hors[0]
        apres = np.nonzero((t >= t[i0]) & (t < t[i0] + 6.0) & fixe)[0]
        k = apres[np.argmax(np.abs(e[apres]))]
        dehors = apres[np.abs(e[apres]) > 1.0]
        ev.append(dict(texte=txt, t_marque=float(tm), t_geste=float(t[i0]), ecart_max=float(e[k]),
                       retour_1V_s=float(t[dehors[-1]] - t[i0]) if len(dehors) else 0.0))
    return ev


def charge(dossier, res, x):
    ev = [v for v in evenements_charge(res, x) if v["t_geste"] is not None]
    if not ev:
        return None
    fig, axes = plt.subplots(2, len(ev), figsize=(4.4 * len(ev), 5.5), sharex=True, squeeze=False,
                             gridspec_kw=dict(height_ratios=[2, 1]))
    for k, v in enumerate(ev):
        ax, ax2 = axes[0, k], axes[1, k]
        t0 = v["t_geste"]
        sel = (x["t_s"] > t0 - 0.5) & (x["t_s"] < t0 + 3.0)
        tt = (x["t_s"][sel] - t0) * 1e3
        ax.plot(tt, x["consigne_V"][sel], color=ORANGE, lw=1.1, label="consigne")
        ax.plot(tt, x["vout_V"][sel], ".-", color=CYAN, lw=0.8, ms=3, label="VOUT")
        ax.axhspan(x["consigne_V"][sel][0] - 1, x["consigne_V"][sel][0] + 1, color=VERT, alpha=0.12)
        ax.set_title(f"{v['texte']}\n"
                     f"écart extrême {v['ecart_max']:+.2f} V, retour à ±1 V en "
                     f"{v['retour_1V_s'] * 1e3:.0f} ms", fontsize=9)
        ax.grid(True)
        ax2.step(tt, x["d"][sel] * 100, where="post", color=VERT, lw=0.9)
        ax2.set_xlabel("t − t_geste [ms]")
        ax2.grid(True)
    axes[0, 0].set_ylabel("VOUT [V] (bande ±1 V)")
    axes[0, 0].legend(fontsize=8)
    axes[1, 0].set_ylabel("D [%]")
    fig.suptitle("Variation de charge en boucle fermée (instant du geste retrouvé dans VOUT)")
    fig.tight_layout()
    f = dossier / "regulation-charge.png"
    fig.savefig(f)
    plt.close(fig)
    return f


def trace(dossier):
    dossier = Path(dossier)
    res = json.loads((dossier / "resultats.json").read_text(encoding="utf-8"))
    x = _boucle(dossier)
    if x is None:
        return []
    return [f for f in (complet(dossier, res, x), echelons(dossier, res, x), charge(dossier, res, x)) if f]


if __name__ == "__main__":
    for f in trace(sys.argv[1]):
        print(f)
