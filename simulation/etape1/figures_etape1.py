"""Figures de contrôle de l'étape 1, à partir des .raw de runs/ et de
etape1_resultats.json (lancer lance_etape1.py d'abord).

  fig1_formes_onde.png    courant magnétisant, v(ns), Vout sur les deux
                          dernières périodes, pour les cinq points, avec les
                          valeurs de la formule et du régime exact ;
  fig2_vout_par_periode.png  moyenne exacte de Vout à chaque période, sur
                          les 200 périodes enregistrées : fronts 1 ps contre
                          fronts 10 ns ;
  fig3_ecarts.png         écart au régime exact de chaque cas du lot :
                          convergence (pas, reltol), ablation (diode),
                          témoin à 10 ns.

Fond sombre (skill oscillogrammes).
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
import oscillo                                  # noqa: E402,F401  (style sombre)
import matplotlib.pyplot as plt                 # noqa: E402

T = 5e-6
L = 10e-6
NOMS = ["R1_ser_15V_12V6", "coin_ser_11V_12V6", "par_11V_6V3",
        "R2_ser_25V_5V5", "ser_20V_5V5"]
COURT = {"R1_ser_15V_12V6": "R1 · CCM · 15 V → 12,6 V",
         "coin_ser_11V_12V6": "coin · CCM · 11 V → 12,6 V",
         "par_11V_6V3": "par · CCM · 11 V → 6,3 V",
         "R2_ser_25V_5V5": "R2 · DCM · 25 V → 5,5 V",
         "ser_20V_5V5": "ser · DCM · 20 V → 5,5 V"}
C = oscillo.CYCLE
SORTIE = ICI / "figures"


def raw(nom, cfg="base"):
    d = ICI / "runs" / nom
    if cfg != "base":
        d = d / cfg
    r = lire(d / f"{nom}.raw")
    t = np.asarray(r.x, float)
    g = {s: np.real(np.asarray(r.trace(s), float))
         for s in ("v(nout)", "v(ns)", "i(l1)", "i(l2)")}
    return t, g


def moyennes_par_periode(t, y):
    """Moyenne exacte de y sur chaque période [kT, (k+1)T] entière."""
    cum = np.concatenate(([0.0], np.cumsum(0.5 * (y[1:] + y[:-1]) * np.diff(t))))
    k0, k1 = int(np.ceil(t[0] / T - 1e-9)), int(np.floor(t[-1] / T + 1e-9))
    bornes = np.arange(k0, k1 + 1) * T
    c = np.interp(bornes, t, cum)
    return bornes[:-1] + T / 2, np.diff(c) / T


def fig1(att, res):
    fig, ax = plt.subplots(3, 5, figsize=(20, 10), sharex=True)
    for j, nom in enumerate(NOMS):
        a, m = att[nom], res[("base", nom)]
        t, g = raw(nom)
        t0 = (np.floor(t[-1] / T + 1e-9) - 2) * T
        s = t >= t0 - 1e-12
        x = (t[s] - t0) * 1e6
        im = g["i(l1)"][s] + g["i(l2)"][s]
        d = a["D_impose"]
        # courant magnétisant
        ax[0, j].plot(x, im, color=C[2], lw=1.4, label="$i_m = i_{L1}+i_{L2}$")
        ax[0, j].plot(x, g["i(l1)"][s], color=C[0], lw=.9, ls="--", label="$i_{L1}$ (primaire)")
        ax[0, j].axhline(a["ipk_A"], color=C[6], lw=.9, ls=":", label=f"Ipk exact {a['ipk_A']:.3f} A")
        ax[0, j].axhline(a["ic_ival_A"], color=C[5], lw=.9, ls=":", label=f"vallée exacte {a['ic_ival_A']:.3f} A")
        ax[0, j].set_title(COURT[nom], fontsize=11)
        ax[0, j].set_ylim(top=a["ipk_A"] * 1.35)
        ax[0, j].text(.02, .97, f"ΔI mesuré {m['delta_i']:.4f} A\n"
                      f"$V_{{in}}DT/L$ = {a['vin'] * d * T / L:.4f} A\n"
                      f"écart {m['ecart_delta_i_pct']:+.3f} %",
                      transform=ax[0, j].transAxes, va="top", fontsize=9,
                      bbox=dict(fc=oscillo.PAPIER, ec=oscillo.TRAIT, alpha=.85))
        ax[0, j].legend(fontsize=7.5, loc="lower right")
        # nœud secondaire
        ax[1, j].plot(x, g["v(ns)"][s], color=C[3], lw=1.2, label="v(ns)")
        ax[1, j].axhline(-a["vin"], color=oscillo.TRAIT, lw=.8, ls=":")
        ax[1, j].axhline(a["vout_formule"], color=oscillo.TRAIT, lw=.8, ls=":")
        ax[1, j].text(.02, .55, f"−Vin = −{a['vin']:g} V\n(interrupteur fermé)",
                      transform=ax[1, j].transAxes, fontsize=8.5)
        # sortie
        ax[2, j].plot(x, g["v(nout)"][s], color=C[1], lw=1.2, label="v(nout)")
        ax[2, j].axhline(a["vout_formule"], color=C[6], lw=1, ls="--",
                         label=f"formule {a['vout_formule']:.3f} V")
        ax[2, j].axhline(a["vout_regime_exact"], color=C[4], lw=1, ls=":",
                         label=f"régime exact {a['vout_regime_exact']:.4f} V")
        ax[2, j].axhline(m["vout_moy"], color=C[1], lw=.8, ls="-.",
                         label=f"moyenne 100 pér. {m['vout_moy']:.4f} V")
        ax[2, j].legend(fontsize=7.5, loc="lower right")
        ax[2, j].set_xlabel("temps depuis l'avant-dernier allumage  [µs]")
        oscillo.reperes(ax[:, j], 1 / T, d, 2)
        ax[2, j].set_xlim(0, 2 * T * 1e6)
    ax[0, 0].set_ylabel("courant  [A]")
    ax[1, 0].set_ylabel("v(ns)  [V]")
    ax[2, 0].set_ylabel("Vout  [V]")
    oscillo._habille(ax)
    fig.suptitle("Étape 1 · fronts 1 ps, pas 20 ns, reltol 1e-5 (fiches) · "
                 "deux dernières périodes · trait plein : allumage, tireté : coupure")
    fig.tight_layout()
    fig.savefig(SORTIE / "fig1_formes_onde.png", dpi=150)
    plt.close(fig)


def fig2(att, res):
    fig, ax = plt.subplots(5, 1, figsize=(16, 14), sharex=True)
    variantes = [("base", "fronts 1 ps (fiches : 20 ns, 1e-5)", C[1], "-", 2.2),
                 ("fronts10ns", "fronts 10 ns, 20 ns, 1e-5", C[0], "-", 1.2),
                 ("fronts10ns_pas2ns_rt1e-06", "fronts 10 ns, 2 ns, 1e-6", C[3], "-", 1.0),
                 ("pas2ns_rt1e-06", "fronts 1 ps, 2 ns, 1e-6", C[4], "--", 2.6)]
    for i, nom in enumerate(NOMS):
        ref = att[nom]["vout_regime_exact"]
        for cfg, lab, col, ls, lw in variantes:
            t, g = raw(nom, cfg)
            tc, vm = moyennes_par_periode(t, g["v(nout)"])
            ax[i].plot((tc - tc[0]) * 1e3, (vm - ref) * 1e3, color=col, ls=ls,
                       lw=lw, label=f"{lab} · {res[(cfg, nom)]['osc_pp_mV']:.2f} mV pp")
        ax[i].axhline(0, color=oscillo.TRAIT, lw=.8)
        ax[i].set_ylabel("Vout − exact  [mV]")
        ax[i].set_title(COURT[nom] + f" · régime exact {ref:.4f} V", fontsize=11)
        ax[i].legend(fontsize=8.5, loc="upper right", ncol=2)
    ax[-1].set_xlabel("temps sur la fenêtre enregistrée (200 périodes)  [ms]")
    oscillo._habille(ax)
    fig.suptitle("Moyenne exacte de Vout à chaque période, écart au régime exact "
                 "(fronts 1 ps en vert ; le tireté violet doit se superposer au vert)")
    fig.tight_layout()
    fig.savefig(SORTIE / "fig2_vout_par_periode.png", dpi=150)
    plt.close(fig)


def fig3(res):
    groupes = [
        ("convergence\nfronts 1 ps", [c for c in ("pas20ns_rt1e-05", "pas20ns_rt1e-06",
                                                 "pas5ns_rt1e-05", "pas5ns_rt1e-06",
                                                 "pas2ns_rt1e-05", "pas2ns_rt1e-06")], C[1]),
        ("ablation\nN = 0,002", ["diodeN0.002"], C[2]),
        ("ablation\nN = 0,0005", ["diodeN0.0005"], C[5]),
        ("témoin\nfronts 10 ns", ["fronts10ns"] + [f"fronts10ns_pas{p}ns_rt{r}"
                                  for p in (20, 10, 5, 2) for r in ("1e-05", "1e-06")
                                  if (p, r) != (20, "1e-05")], C[0]),
    ]
    fig, ax = plt.subplots(1, 5, figsize=(20, 6.5), sharey=True)
    for j, nom in enumerate(NOMS):
        for k, (lab, cfgs, col) in enumerate(groupes):
            for c in cfgs:
                m = res[(c, nom)]
                ok = m["conforme"]
                ax[j].plot(k + np.random.default_rng(hash(c) % 2**32).uniform(-.18, .18),
                           m["ecart_exact_pct"], "o" if ok else "x", color=col,
                           ms=6 if ok else 10, mew=2)
        ax[j].axhline(res[("base", nom)]["ecart_exact_pct"], color=C[1], lw=.8, ls="--")
        ax[j].axhline(0, color=oscillo.TRAIT, lw=.8)
        ax[j].set_xticks(range(len(groupes)), [g[0] for g in groupes], fontsize=8.5)
        ax[j].set_title(COURT[nom], fontsize=11)
    ax[0].set_ylabel("écart de Vout au régime exact  [%]")
    oscillo._habille(ax, mineure=False)
    fig.suptitle("Chaque point = un cas simulé · tireté vert : configuration des fiches · "
                 "croix : cas non conforme (R2, N = 0,0005, exclu)")
    fig.tight_layout()
    fig.savefig(SORTIE / "fig3_ecarts.png", dpi=150)
    plt.close(fig)


def fig4():
    """Zoom sur l'extinction de la diode en DCM, échantillons marqués."""
    fig, ax = plt.subplots(2, 2, figsize=(16, 8), sharex="col")
    for j, nom in enumerate(("ser_20V_5V5", "R2_ser_25V_5V5")):
        t, g = raw(nom)
        t0 = (np.floor(t[-1] / T + 1e-9) - 2) * T
        k = np.nonzero((t > t0 + 1e-6) & (t < t0 + T))[0]
        je = k[np.argmax(g["i(l2)"][k] < 1e-6)]
        s = np.abs(t - t[je]) < 6e-9
        x = (t[s] - t[je]) * 1e9
        ax[0, j].plot(x, g["v(ns)"][s], "-o", color=C[3], ms=3.5, lw=1.1)
        ax[0, j].axhline(0, color=oscillo.TRAIT, lw=.8)
        ax[0, j].set_title(COURT[nom] + " · extinction de la diode", fontsize=11)
        ax[1, j].plot(x, g["i(l2)"][s] * 1e3, "-o", color=C[2], ms=3.5, lw=1.1)
        ax[1, j].set_xlabel("temps depuis l'extinction  [ns]  (un rond = un échantillon)")
    ax[0, 0].set_ylabel("v(ns)  [V]")
    ax[1, 0].set_ylabel("$i_{L2}$ (diode)  [mA]")
    oscillo._habille(ax)
    fig.suptitle("Pointe de v(ns) : un seul échantillon, 50 ps, à courant nul · "
                 "nœud sans capacité (ni Coss ni Cj) à l'étape 1")
    fig.tight_layout()
    fig.savefig(SORTIE / "fig4_extinction_diode.png", dpi=150)
    plt.close(fig)


def main():
    SORTIE.mkdir(exist_ok=True)
    att = {p["nom"]: p for p in json.loads((ICI / "etape1_attendu.json").read_text(encoding="utf-8"))["points"]}
    res = {(m["config"], m["nom"]): m
           for m in json.loads((ICI / "etape1_resultats.json").read_text(encoding="utf-8"))}
    fig1(att, res)
    fig2(att, res)
    fig3(res)
    fig4()
    for f in sorted(SORTIE.glob("*.png")):
        print("écrit", f.relative_to(ICI))


if __name__ == "__main__":
    main()
