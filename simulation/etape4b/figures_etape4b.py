"""Figures de l'étape 4b (lancer chaine_etape4b.py et hrpwm_etape4b.py d'abord).

  fig1_chaine.png   4b-1 : courant magnétisant d'un cycle (retard pur contre
                    chaîne réelle) ; dépassement et α mesurés contre attendus ;
  fig2_hrpwm.png    4b-2 : vC moyenne par période et commande sans injection
                    (30 ms), pour les trois commandes ; écart de L(f).
"""
import json
import math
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
SORTIE = ICI / "figures"
T = 5e-6
CH = json.loads((ICI / "etape4b_chaine_resultats.json").read_text(encoding="utf-8"))["cas"]
HR = json.loads((ICI / "etape4b_hrpwm_resultats.json").read_text(encoding="utf-8"))


def fig1():
    fig = plt.figure(figsize=(16, 9))
    g = fig.add_gridspec(2, 2)
    ax0 = fig.add_subplot(g[:, 0])
    for var, col, ls in (("pur", C[3], "-"), ("chaine", C[0], "--")):
        r = lire(ICI / "runs" / "chaine" / f"R1_15V_rampe_{var}_ref" / "R1_15V_rampe.raw")
        t = np.asarray(r.x, float)
        im = np.real(np.asarray(r.trace("i(l1)"))) + np.real(np.asarray(r.trace("i(l2)")))
        s = (t >= 20 * T) & (t <= 21 * T)
        ax0.plot(1e6 * (t[s] - 20 * T), im[s], color=col, ls=ls, lw=2.2 if ls == "--" else 1.4,
                 label="retard pur 124 ns" if var == "pur" else "chaîne réelle (U14 46 ns + 78 ns)")
    ax0.set_xlabel("temps dans la période  [µs]")
    ax0.set_ylabel("courant magnétisant  [A]")
    ax0.set_title("R1 15 V, avec rampe : allumage retardé de 43 ns, crête 20 mA plus basse\n(U14 ne filtre pas la rampe : retard équivalent 110 ns au lieu de 124)", fontsize=10.5)
    ax0.set_xlim(1.9, 2.6)
    ax0.set_ylim(3.6, 4.6)
    ax0.legend(fontsize=9)
    noms = sorted({c["cas"] for c in CH}, key=lambda x: ("coin" in x, "rampe" not in x))
    x = np.arange(len(noms))
    ax1, ax2 = fig.add_subplot(g[0, 1]), fig.add_subplot(g[1, 1])
    for j, (var, col, mk) in enumerate((("pur", C[3], "o"), ("chaine", C[0], "D"))):
        d = {c["cas"]: c for c in CH if c["var"] == var}
        ax1.plot(x + 0.1 * (j - 0.5), [1e3 * d[n]["depassement_A"] for n in noms], mk, color=col, ms=8,
                 label=f"mesuré, {'retard pur' if var == 'pur' else 'chaîne réelle'}")
        ax1.plot(x + 0.1 * (j - 0.5), [1e3 * d[n]["depassement_attendu_A"] for n in noms], "_", color=col,
                 ms=22, mew=2.5)
        ax2.plot(x + 0.1 * (j - 0.5), [d[n]["alpha"] for n in noms], mk, color=col, ms=8)
        ax2.plot(x + 0.1 * (j - 0.5), [d[n]["alpha_attendu"] for n in noms], "_", color=col, ms=22, mew=2.5)
    ax1.set_ylabel("dépassement  [mA]")
    ax1.set_title("dépassement du courant après le basculement (trait : attendu)", fontsize=10.5)
    ax1.legend(fontsize=8)
    ax2.set_ylabel("rapport α d'un cycle au suivant")
    ax2.set_title("α (trait : attendu, ±0,03)", fontsize=10.5)
    for a in (ax1, ax2):
        a.set_xticks(x)
        a.set_xticklabels([n.replace("_", " ") for n in noms], fontsize=8.5)
    oscillo._habille(np.array([ax0, ax1, ax2]))
    fig.suptitle("Étape 4b-1 · chaîne de coupure élément par élément (banc de l'étape 2)", fontsize=12)
    fig.tight_layout()
    fig.savefig(SORTIE / "fig1_chaine.png", dpi=150)


def fig2():
    fig, ax = plt.subplots(2, 2, figsize=(16, 9))
    lab = {"continu": "commande continue", "q310ps": "HRPWM, pas 310 ps", "q6n67": "sans HRPWM, pas 6,67 ns"}
    for j, nb in enumerate(("vmc_R1_R1_vC", "pcmc_R1_R1_vC")):
        av, au = ax[0, j], ax[1, j]
        for k, var in enumerate(("continu", "q310ps", "q6n67")):
            raw = ICI / "runs" / "hrpwm" / f"{nb}_{var}_n0" / f"{nb}.raw"
            import hrpwm_etape4b as h4
            d = h4.lit_interp(raw)
            t, x, u = d["time"], d["v(nout)"], d["v(uh)"]
            n0, n1 = math.ceil(t[0] / T - 1e-9), math.floor(t[-1] / T + 1e-9)
            tg = (np.arange(n0, n1)[:, None] * T + np.arange(40)[None, :] * T / 40).ravel()
            xm = np.interp(tg, t, x).reshape(n1 - n0, 40).mean(axis=1)
            tc = (np.arange(n0, n1) + 0.5) * T
            ls = "--" if var == "q310ps" else "-"
            # 6,67 ns dessous et estompé, pour que continu et HRPWM restent visibles
            st = dict(color=C[k], lw=2.0 if ls == "--" else 1.2, ls=ls, label=lab[var],
                      zorder={"continu": 4, "q310ps": 5, "q6n67": 2}[var], alpha=0.55 if var == "q6n67" else 1.0)
            av.plot(1e3 * tc, 1e3 * (xm - HR["boucles"][nb]["continu"]["sans_injection"]["vout_moy"]), **st)
            au.plot(1e3 * tc, np.interp(tc, t, u), **st)
        a = HR["attendu"][nb]["pas_vout_V"]
        av.set_title(f"{'VMC' if j == 0 else 'PCMC'} · R1 · sans injection · un pas de commande = "
                     f"{1e3 * a['q310ps']['avec_0p5ohm']:.1f} mV (310 ps), {1e3 * a['q6n67']['avec_0p5ohm']:.0f} mV (6,67 ns) en statique",
                     fontsize=10)
        av.set_ylabel("ΔVout moyen par période  [mV]")
        au.set_ylabel("commande u" + (" (rapport cyclique)" if j == 0 else " (d_ref)"))
        au.set_xlabel("temps  [ms]")
        av.legend(fontsize=8)
        txt = "écart de L(f) à la commande continue :\n" + "\n".join(
            f"{lab[v]} : " + ", ".join(f"{HR['boucles'][nb][v][f'n{n}']['ecart_db']:+.2f} dB "
                                       f"{HR['boucles'][nb][v][f'n{n}']['ecart_deg']:+.1f}° ({200 / n:.1f} kHz)"
                                       for n in (143, 100)) for v in ("q310ps", "q6n67"))
        au.text(0.02, 0.96, txt, transform=au.transAxes, fontsize=8.5, va="top",
                bbox=dict(facecolor=oscillo.PAPIER, edgecolor=oscillo.TRAIT, alpha=.9))
    oscillo._habille(ax)
    fig.suptitle("Étape 4b-2 · quantification de la commande (floor), banc 3 bis + 4a · ΔVout : écart à la moyenne en commande continue", fontsize=12)
    fig.tight_layout()
    fig.savefig(SORTIE / "fig2_hrpwm.png", dpi=150)


if __name__ == "__main__":
    SORTIE.mkdir(exist_ok=True)
    fig1()
    fig2()
    print("figures écrites dans", SORTIE)
