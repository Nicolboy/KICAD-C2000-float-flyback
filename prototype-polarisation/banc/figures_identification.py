"""Figures de l'étape 2, à partir d'un dossier mesures/identification-*/ (relançable seul).

    py -3.12 banc/figures_identification.py mesures/identification-AAAAMMJJ-HHMM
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
from identification import premier_ordre, vout_dcm  # noqa: E402


def _serie(dossier):
    b = np.load(dossier / "brut.npz")
    s = b["serie"]
    if s.size == 0:
        return None
    cols = list(b["serie_colonnes"])
    return {c: s[:, i] for i, c in enumerate(cols)} | {"phase": b["serie_phase"]}


def statique(dossier, res):
    pts = res["balayage"]
    if not pts:
        return None
    r = res["synthese"]["r_charge"]
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(9, 7), sharex=True, gridspec_kw=dict(height_ratios=[2, 1]))
    for sens, coul, mk in (("montée", ORANGE, "o"), ("descente", CYAN, "s")):
        p = [x for x in pts if x["sens"] == sens]
        if not p:
            continue
        de = np.array([x["d_eff"] for x in p]) * 100
        ax.plot(de, [x["vout_fb"] for x in p], mk, color=coul, ms=6, mfc="none" if sens == "descente" else coul,
                label=f"VOUT par FB_EXT étalonné ({sens})")
        ax2.plot(de, [x["eta_apparent"] for x in p], mk, color=coul, ms=6,
                 mfc="none" if sens == "descente" else coul, label=sens)
    vp = res["synthese"].get("v_prim_moyen", res["vprim_attendu"])
    xx = np.linspace(0, max(x["d_eff"] for x in pts) * 1.05, 50)
    ax.plot(xx * 100, vout_dcm(xx, vp, r), "--", color=TRAIT,
            label=f"modèle DCM sans pertes, V_prim = {vp:.2f} V, R = {r / 1e3:.0f} kΩ")
    ax.axhline(100, color=ROUGE, lw=0.8, ls=":")
    ax.set_ylabel("VOUT [V]")
    ax.set_title("Caractéristique statique, balayage par pas de 0,5 % (abscisse : t_on mesuré / T)")
    ax.legend(fontsize=8, loc="upper left")
    ax.grid(True)
    ax2.axhline(1, color=TRAIT, ls="--", lw=0.8)
    ax2.set_ylabel(r"$\eta$ apparent = (VOUT / modèle)$^2$")
    ax2.set_xlabel("D effectif [%]")
    ax2.legend(fontsize=8)
    ax2.grid(True)
    fig.tight_layout()
    f = dossier / "identification-statique.png"
    fig.savefig(f)
    plt.close(fig)
    return f


def echelons(dossier, res, s):
    ech = res["echelons"]
    if not ech or s is None:
        return None
    sy = res["synthese"]
    lent = s["rapide"] == 0
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
    couleurs = [ORANGE, VERT, BLEU, VIOLET, JAUNE, CYAN]
    for k, (ax, charge) in enumerate(zip(axes, (True, False))):
        tau_m = sy["tau_modele_charge"] if charge else sy["tau_modele_decharge"]
        tt = np.linspace(0, 1.2 if charge else 2.0, 200)
        for i, e in enumerate(x for x in ech if (x["nom"] != "décharge") == charge):
            sel = lent & (s["tc"] > e["t0"] - 0.3) & (s["tc"] < e["t0"] + (1.2 if charge else 2.0))
            if not charge:
                # sous ~5 V, FB_EXT sort de la plage linéaire de l'AMC : points non ajustés, non tracés
                sel &= (s["vout_fb"] > 5.0) | (s["tc"] < e["t0"])
            t = s["tc"][sel] - e["t0"]
            y = (s["vout_fb"][sel] - e["v0"]) / e["dv"]
            c = couleurs[i % len(couleurs)]
            ax.plot(t * 1e3, y, ".", color=c, ms=4, label=f"{e['nom']} : τ = {e['tau'] * 1e3:.0f} ms")
            ax.plot(tt * 1e3, premier_ordre(tt, 0, 1, e["tau"], e["td"]), "-", color=c, lw=0.8)
        ax.plot(tt * 1e3, 1 - np.exp(-tt / tau_m), "--", color=ENCRE, lw=1,
                label=f"modèle {'R·C/2' if charge else 'R·C'} : τ = {tau_m * 1e3:.0f} ms")
        ax.set_xlabel("temps depuis le changement de D [ms]")
        ax.set_ylabel("réponse normalisée (VOUT − V₀) / ΔVOUT")
        ax.set_title(("Échelons de D de ±0,5 % autour de " f"{100 * res['centre']:.0f} %") if charge
                     else f"Décharge, PWM coupé depuis {100 * S_DEMARRAGE(res):.0f} % (VOUT > 5 V)")
        ax.legend(fontsize=8, loc="lower right")
        ax.grid(True)
    fig.tight_layout()
    f = dossier / "identification-echelons.png"
    fig.savefig(f)
    plt.close(fig)
    return f


def S_DEMARRAGE(res):
    d = [x["d_avant"] for x in res["echelons"] if x["nom"] == "décharge"]
    return d[0] if d else 0.05


def deroule(dossier, res, s):
    """Tout l'essai : toutes les mesures du banc (historique), échelons repérés."""
    h = np.load(dossier / "brut.npz")["historique"]
    if h.size == 0:
        return None
    t, d, vfb, vdr = h[:, 0], h[:, 1], h[:, 2], h[:, 3]
    lent = np.isnan(vdr)
    fig, ax = plt.subplots(figsize=(11, 4.2))
    ax.plot(t[lent], vfb[lent], ".", color=CYAN, ms=2, label="VOUT par FB_EXT")
    ax.set_xlabel("temps [s]")
    ax.set_ylabel("VOUT [V]")
    ax.grid(True)
    ax2 = ax.twinx()
    ax2.step(t, d * 100, where="post", color=ORANGE, lw=0.9, label="D")
    ax2.set_ylabel("D [%]", color=ORANGE)
    ax2.tick_params(axis="y", colors=ORANGE)
    for e in res["echelons"]:
        ax.axvline(e["t0"], color=TRAIT, lw=0.5, ls=":")
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=8, loc="upper left")
    ax.set_title(f"Déroulé de l'identification : balayage, échelons (pointillés), décharge ({res['statut']})")
    fig.tight_layout()
    f = dossier / "identification-deroule.png"
    fig.savefig(f)
    plt.close(fig)
    return f


def trace(dossier):
    dossier = Path(dossier)
    res = json.loads((dossier / "resultats.json").read_text(encoding="utf-8"))
    s = _serie(dossier)
    return [f for f in (statique(dossier, res), echelons(dossier, res, s), deroule(dossier, res, s)) if f]


if __name__ == "__main__":
    for f in trace(sys.argv[1]):
        print(f)
