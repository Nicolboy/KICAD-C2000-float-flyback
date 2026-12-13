"""Figures de contrôle de l'étape 2 (lancer lance_etape2.py d'abord).

  fig1_perturbation_vallee.png  δ(n) cycle par cycle, mesurée (+δ et −δ),
                                contre α^n de la formule, pour les 4 cas ;
  fig2_courant_cycles.png       i_m et cs contre le seuil Ic sur les 6
                                premiers cycles, run +δ, pour les 4 cas ;
  fig3_retard_depassement.png   zoom sur un basculement : seuil, retard de
                                124 ns, dépassement m₁·t_d.
"""
import json
import pathlib
import sys

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
SKILLS = pathlib.Path(__file__).resolve().parents[3] / ".claude" / "skills"
sys.path.insert(0, str(SKILLS / "sim-commun"))
sys.path.insert(0, str(SKILLS / "oscillogrammes" / "scripts"))
from simcommun import lire                     # noqa: E402
import oscillo                                  # noqa: E402
import matplotlib.pyplot as plt                 # noqa: E402

C = oscillo.CYCLE
T = 5e-6
SORTIE = ICI / "figures"
CAS = ["R1_15V_sans_rampe", "R1_15V_rampe", "coin_11V_sans_rampe", "coin_11V_rampe"]
TITRE = {"R1_15V_sans_rampe": "R1 · 15 V · sans rampe",
         "R1_15V_rampe": "R1 · 15 V · rampe 0,63 A/µs",
         "coin_11V_sans_rampe": "coin · 11 V · sans rampe (instable)",
         "coin_11V_rampe": "coin · 11 V · rampe 0,63 A/µs"}


def raw(cas, var):
    r = lire(ICI / "runs" / cas / var / f"{cas}.raw")
    t = np.asarray(r.x, float)
    tr = lambda s: np.real(np.asarray(r.trace(s), float))   # noqa: E731
    return t, tr("i(l1)") + tr("i(l2)"), tr("v(cs)"), tr("v(g)")


def fig1(res):
    fig, ax = plt.subplots(2, 2, figsize=(16, 10))
    for a, cas in zip(ax.ravel(), CAS):
        m = res[(cas, "p500ps")]
        att = m["attendu"]
        n = np.arange(len(m["fit_plus"]["delta"]))
        for fit, d0, col, lab in ((m["fit_plus"], 0.2, C[1], "+0,2 A"),
                                  (m["fit_moins"], -0.2, C[2], "−0,2 A")):
            d = np.array(fit["delta"])
            a.plot(n, np.abs(d) * 1e3, "o", color=col, ms=6,
                   label=f"mesuré, δ₀ = {lab} (α = {fit['alpha']:+.4f})")
        nn = np.linspace(0, n[-1], 200)
        a.plot(n, 200 * np.abs(att["alpha"]) ** n, "--", color=C[6], lw=1.6,
               label=f"formule |α|ⁿ, α = {att['alpha']:+.4f}")
        m25 = res[(cas, "p250ps")]
        d25 = np.abs(np.array(m25["fit_plus"]["delta"]))
        a.plot(n, d25 * 1e3, "x", color=C[4], ms=7, mew=1.5,
               label=f"pas 0,25 ns, +0,2 A (α = {m25['fit_plus']['alpha']:+.4f})")
        a.axhline(20, color=oscillo.TRAIT, lw=.8, ls=":")
        a.text(n[-1], 22, "seuil d'ajustement 20 mA", ha="right", fontsize=8.5,
               color=oscillo.TRAIT)
        if m["fit_plus"]["n_sat"] < len(n):
            a.axvline(m["fit_plus"]["n_sat"], color=C[0], lw=1, ls="--")
            a.text(m["fit_plus"]["n_sat"] + .2, 3, "saturation\n(fenêtre D_max)",
                   color=C[0], fontsize=8.5)
        a.set_yscale("log")
        a.set_ylim(.1, 3e3)
        a.set_title(TITRE[cas] + f" · mesuré {m['alpha_mesure']:+.4f}, écart {m['alpha_ecart']:+.4f}",
                    fontsize=11)
        a.set_xlabel("cycle n")
        a.set_ylabel("|δ(n)| = |vallée perturbée − référence|  [mA]")
        a.legend(fontsize=8.5, loc="lower right" if att["alpha"] < -1 else "upper right")
    oscillo._habille(ax)
    fig.suptitle("Étape 2 · perturbation du courant de vallée cycle par cycle · "
                 "signe alterné (α < 0), tracé en valeur absolue · pas 0,5 ns sauf croix")
    fig.tight_layout()
    fig.savefig(SORTIE / "fig1_perturbation_vallee.png", dpi=150)
    plt.close(fig)


def fig2(res):
    fig, ax = plt.subplots(4, 1, figsize=(16, 14), sharex=True)
    for a, cas in zip(ax, CAS):
        att = res[(cas, "p500ps")]["attendu"]
        t, im, cs, g = raw(cas, "p500ps_plus")
        tr_, imr, _, _ = raw(cas, "p500ps_ref")
        s = t < 6 * T
        sr = tr_ < 6 * T
        a.plot(tr_[sr] * 1e6, imr[sr], color=oscillo.TRAIT, lw=1, label="$i_m$, référence (δ₀ = 0)")
        a.plot(t[s] * 1e6, im[s], color=C[2], lw=1.4, label="$i_m$, δ₀ = +0,2 A")
        a.plot(t[s] * 1e6, cs[s], color=C[3], lw=1, ls="--", label="cs = $i_{sw}$ + rampe")
        a.axhline(att["ic_seuil_A"], color=C[0], lw=1, ls=":", label=f"seuil Ic = {att['ic_seuil_A']:.3f} A")
        a.set_ylabel("courant  [A]")
        a.set_title(TITRE[cas], fontsize=11)
        a.legend(fontsize=8.5, loc="upper right", ncol=4)
        oscillo.reperes(a, 1 / T, att["duty"], 6)
    ax[-1].set_xlabel("temps  [µs]  (trait plein : début de cycle, tireté : ouverture attendue D·T)")
    oscillo._habille(ax)
    fig.suptitle("Étape 2 · six premiers cycles après la perturbation · Vout raide 12,6 V")
    fig.tight_layout()
    fig.savefig(SORTIE / "fig2_courant_cycles.png", dpi=150)
    plt.close(fig)


def fig3(res):
    fig, ax = plt.subplots(1, 2, figsize=(16, 6))
    for a, cas in zip(ax, ("R1_15V_sans_rampe", "coin_11V_sans_rampe")):
        m = res[(cas, "p500ps")]
        att = m["attendu"]
        c = m["cycles_ref"][10]
        t, im, cs, g = raw(cas, "p500ps_ref")
        tb = 10 * T + c["t_bascule"]
        s = np.abs(t - tb - 60e-9) < 160e-9
        x = (t[s] - tb) * 1e9
        a.plot(x, im[s], color=C[2], lw=1.6, label="$i_m$")
        a.plot(x, cs[s], color=C[3], lw=1, ls="--", label="cs")
        a.plot(x, att["ic_seuil_A"] - 0.3 + g[s] * 0.1, color=C[1], lw=1.2,
               label="commande v(g) (échelle arbitraire)")
        a.axhline(att["ic_seuil_A"], color=C[0], lw=.9, ls=":", label=f"seuil {att['ic_seuil_A']:.3f} A")
        a.axhline(c["crete"], color=C[6], lw=.9, ls=":", label=f"crête {c['crete']:.4f} A")
        a.axvline(0, color=oscillo.TRAIT, lw=.8)
        a.axvline(c["retard_ns"], color=oscillo.TRAIT, lw=.8, ls="--")
        a.annotate("", xy=(c["retard_ns"], c["crete"]), xytext=(c["retard_ns"], c["i_bascule"]),
                   arrowprops=dict(arrowstyle="<->", color=C[6]))
        a.text(c["retard_ns"] - 6, (c["crete"] + c["i_bascule"]) / 2,
               f"dépassement {c['crete'] - c['i_bascule']:.4f} A\n"
               f"m₁·t_d = {att['depassement_A']:.4f} A\nretard {c['retard_ns']:.2f} ns",
               fontsize=9, va="center", ha="right")
        a.set_ylim(att["ic_seuil_A"] - 0.35, c["crete"] + 0.12)
        a.set_xlabel("temps depuis le basculement du comparateur  [ns]")
        a.set_ylabel("courant  [A]")
        a.set_title(TITRE[cas] + " · cycle 10", fontsize=11)
        a.legend(fontsize=8.5, loc="upper left")
    oscillo._habille(ax)
    fig.suptitle("Étape 2 · retard pur de 124 ns entre le basculement et l'ouverture")
    fig.tight_layout()
    fig.savefig(SORTIE / "fig3_retard_depassement.png", dpi=150)
    plt.close(fig)


def main():
    SORTIE.mkdir(exist_ok=True)
    res = {(m["cas"], m["pas"]): m
           for m in json.loads((ICI / "etape2_resultats.json").read_text(encoding="utf-8"))}
    fig1(res)
    fig2(res)
    fig3(res)
    for f in sorted(SORTIE.glob("*.png")):
        print("écrit", f.relative_to(ICI))


if __name__ == "__main__":
    main()
