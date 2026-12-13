"""Figures de l'étape 4a (lancer lance_etape4a.py et boucle_etape4a.py d'abord).

  fig1_formes_onde.png   nœud SW_PRI, courants et clamp sur deux périodes :
                         DCM léger sans fuite (vallée), R1 avec fuite ;
  fig2_valeurs.png       puissance du clamp et de l'interrupteur, mesurées
                         contre attendues ;
  fig3_boucles_R1.png    gain de boucle en R1 : étape 3 contre étape 4a,
                         avec le modèle de l'étape 0 et ce modèle + pertes.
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
import boucle_etape4a as bo                     # noqa: E402

C = oscillo.CYCLE
SORTIE = ICI / "figures"
ATT = json.loads((ICI / "etape4a_attendu.json").read_text(encoding="utf-8"))
RES = {c["boucle"]: c for c in json.loads((ICI / "etape4a_resultats.json").read_text(encoding="utf-8"))["cas"]}
RB = {b["boucle"]: b for b in json.loads((ICI / "etape4a_boucle_resultats.json").read_text(encoding="utf-8"))["boucles"]}
T = ATT["T"]


def fig1():
    fig, ax = plt.subplots(3, 2, figsize=(16, 10), sharex="col")
    for j, (b, titre) in enumerate((("dcm_leger_cn", "DCM léger (25 V / 5,5 V, 33,6 Ω), C_nœud + clamp, sans fuite"),
                                     ("R1_fuite", "R1 (15 V / 12,6 V), C_nœud + clamp + fuite"))):
        r = lire(ICI / "runs" / b / f"{b}.raw")
        t = np.asarray(r.x, float)
        g = lambda s: np.real(np.asarray(r.trace(s), float))       # noqa: E731
        n1 = math.floor(t[-1] / T) - 1
        s = (t >= (n1 - 2) * T) & (t <= n1 * T)
        x = (t[s] - (n1 - 2) * T) * 1e6
        ax[0, j].plot(x, g("v(np)")[s], color=C[2], lw=1.1)
        ax[0, j].axhline(ATT["CLAMP"]["BV"], color=C[3], ls="--", lw=1, label="BV du clamp, 47,8 V")
        ax[0, j].set_ylabel("V(SW_PRI)  [V]")
        ax[0, j].set_title(titre, fontsize=10.5)
        ax[0, j].legend(fontsize=8, loc="center right")
        ax[1, j].plot(x, g("i(L1)")[s], color=C[0], lw=1.1, label="primaire i(L1)")
        ax[1, j].plot(x, g("i(L2)")[s], color=C[4], lw=1.1, label="secondaire i(L2)")
        ax[1, j].set_ylabel("[A]")
        ax[1, j].legend(fontsize=8, loc="upper right")
        ax[2, j].plot(x, g("i(Vcl)")[s], color=C[3], lw=1.1)
        ax[2, j].set_ylabel("courant du clamp  [A]")
        ax[2, j].set_xlabel("temps  [µs]")
    m = RES["dcm_leger_cn"]
    ax[0, 0].text(0.02, 0.05, f"vallée : {m['f_vallee'] / 1e6:.3f} MHz (attendu {ATT['f_vallee'] / 1e6:.3f})",
                  transform=ax[0, 0].transAxes, fontsize=9,
                  bbox=dict(facecolor=oscillo.PAPIER, edgecolor=oscillo.TRAIT, alpha=.9))
    m = RES["R1_fuite"]
    ax[0, 1].text(0.02, 0.05, f"résonance de la fuite : {m['f_fuite'] / 1e6:.3f} MHz (attendu "
                  f"{ATT['f_fuite'] / 1e6:.3f})\nclamp : {m['p_clamp']:.2f} W (attendu {m['p_clamp_attendu']:.2f})",
                  transform=ax[0, 1].transAxes, fontsize=9,
                  bbox=dict(facecolor=oscillo.PAPIER, edgecolor=oscillo.TRAIT, alpha=.9))
    oscillo._habille(ax)
    fig.suptitle("Étape 4a · nœud de commutation avec C_nœud, clamp et fuite (commande fixe)", fontsize=12)
    fig.tight_layout()
    fig.savefig(SORTIE / "fig1_formes_onde.png", dpi=150)


def fig2():
    fig, ax = plt.subplots(1, 2, figsize=(16, 5.8))
    noms = ["R2_fuite", "par_11V_6V3_fuite", "R1_fuite", "ser_25V_12V6_fuite"]
    lab = ["R2\n25 V / 5,5 V", "11 V / 6,3 V\nparallèle", "R1\n15 V / 12,6 V", "25 V / 12,6 V\nsérie"]
    xs = np.arange(len(noms))
    w = 0.27
    ax[0].bar(xs - w, [RES[n]["p_clamp"] for n in noms], w, color=C[2], label="mesuré")
    ax[0].bar(xs, [RES[n]["p_clamp_attendu"] for n in noms], w, color=C[1],
              label="attendu, clamp entre SW_PRI et GND (corrigé)")
    ax[0].bar(xs + w, [RES[n]["p_clamp_etape0"] for n in noms], w, color=C[4],
              label="formule de l'étape 0 (clamp aux bornes du primaire)")
    ax[0].set_xticks(xs, lab)
    ax[0].set_ylabel("puissance du clamp  [W]")
    ax[0].set_title("Clamp SMCJ43A, avec la fuite", fontsize=10.5)
    ax[0].legend(fontsize=8.5, loc="upper left")
    noms2 = ["R1_cn", "R2_cn", "dcm_leger_cn", "R1_fuite", "R2_fuite", "par_11V_6V3_fuite", "ser_25V_12V6_fuite"]
    lab2 = ["R1", "R2", "DCM\nléger", "R1\nfuite", "R2\nfuite", "11/6,3\nfuite", "25/12,6\nfuite"]
    xs = np.arange(len(noms2))
    ax[1].bar(xs - w / 2, [RES[n]["p_sw"] * 1e3 for n in noms2], w, color=C[2], label="mesuré")
    ax[1].bar(xs + w / 2, [RES[n]["p_sw_attendu"] * 1e3 for n in noms2], w, color=C[1],
              label="attendu : ½·C_nœud·V_on²·f + conduction")
    ax[1].plot(xs, [0.5 * ATT["C_NODE"] * ATT["points"][n.rsplit("_", 1)[0]]["vin"] ** 2 / T * 1e3
                    for n in noms2], "D", color=C[4], ms=7, ls="none", label="étape 0 : ½·C_nœud·Vin²·f")
    for x, n in zip(xs, noms2):
        ax[1].text(x, RES[n]["p_sw"] * 1e3 + 6, f"{RES[n]['v_on_moy']:.0f} V", ha="center", fontsize=8,
                   color=oscillo.ENCRE)
    ax[1].set_xticks(xs, lab2)
    ax[1].set_ylabel("dissipation de l'interrupteur  [mW]")
    ax[1].set_title("Perte d'allumage (au-dessus des barres : V_on mesurée)", fontsize=10.5)
    ax[1].legend(fontsize=8.5, loc="upper left")
    oscillo._habille(ax)
    fig.suptitle("Étape 4a · puissances mesurées contre valeurs attendues", fontsize=12)
    fig.tight_layout()
    fig.savefig(SORTIE / "fig2_valeurs.png", dpi=150)


def fig3():
    fig, ax = plt.subplots(2, 2, figsize=(16, 9), sharex="col")
    for j, nb in enumerate(("vmc_R1_R1", "pcmc_R1_R1")):
        rb, r3 = RB[nb], bo.R3[nb]
        drp = rb.get("r_pertes_ajustee", 0.5)
        f = np.logspace(math.log10(100), math.log10(4000), 80)
        m0 = np.array([bo.modele(nb, x) for x in f])
        m1 = np.array([bo.modele(nb, x, drp) for x in f])
        am, ap = ax[0, j], ax[1, j]
        am.semilogx(f, m0[:, 0], color=C[5], lw=1.4, label="modèle étape 0")
        ap.semilogx(f, m0[:, 1], color=C[5], lw=1.4)
        lab = (f"modèle étape 0 + {drp:.2f} Ω (ajustée sur les mesures 4a)" if "r_pertes_ajustee" in rb
               else f"modèle étape 0 + {drp:.2f} Ω (posée, non ajustée)")
        am.semilogx(f, m1[:, 0], color=C[1], lw=1.4, ls="--", label=lab)
        ap.semilogx(f, m1[:, 1], color=C[1], lw=1.4, ls="--")
        p3 = sorted(r3["points"], key=lambda p: p["f"])
        am.plot([p["f"] for p in p3], [p["mag_db"] for p in p3], "o", color=C[3], ms=6, label="étape 3 (sans les ajouts)")
        ap.plot([p["f"] for p in p3], [p["phase_deg"] for p in p3], "o", color=C[3], ms=6)
        p4 = sorted(rb["points"], key=lambda p: p["f"])
        am.plot([p["f"] for p in p4], [p["mag_db"] for p in p4], "D", color=C[0], ms=6, label="étape 4a (C_nœud + clamp + fuite)")
        ap.plot([p["f"] for p in p4], [p["phase_deg"] for p in p4], "D", color=C[0], ms=6)
        am.axhline(0, color=oscillo.TRAIT, lw=0.8)
        am.set_ylabel("|L|  [dB]")
        ap.set_ylabel("phase de L  [°]")
        ap.set_xlabel("fréquence  [Hz]")
        if rb["fc"] is not None and "fc_modele_ajuste" in rb:
            txt = (f"étape 3 : fc {r3['fc_mesure']:.0f} Hz, MP {r3['pm_mesure']:.1f}°\n"
                   f"4a : fc {rb['fc']:.0f} Hz, MP {rb['pm']:.0f}°\n"
                   f"modèle + {drp:.2f} Ω ajustée (repère) : fc ≈ {rb['fc_modele_ajuste']:.0f} Hz, "
                   f"MP ≈ {rb['pm_modele_ajuste']:.0f}°")
        elif rb["fc"] is None:
            txt = (f"étape 3 : fc {r3['fc_mesure']:.0f} Hz, MP {r3['pm_mesure']:.1f}°\n"
                   f"4a : |L| < 0 dB de {rb['f_min']:.0f} à 2 778 Hz\n"
                   f"modèle + pertes : fc ≈ {rb['fc_modele_ajuste']:.0f} Hz, MP ≈ {rb['pm_modele_ajuste']:.0f}°")
        else:
            txt = (f"étape 3 : fc {r3['fc_mesure']:.0f} Hz, MP {r3['pm_mesure']:.1f}°\n"
                   f"4a : fc {rb['fc']:.0f} Hz, MP {rb['pm']:.1f}°")
        am.text(0.02, 0.05, txt, transform=am.transAxes, fontsize=9,
                bbox=dict(facecolor=oscillo.PAPIER, edgecolor=oscillo.TRAIT, alpha=.9))
        am.set_title(("VMC" if j == 0 else "PCMC") + " · R1 · correcteur réglé en R1", fontsize=10.5)
        am.legend(fontsize=8, loc="upper right")
    oscillo._habille(ax)
    fig.suptitle("Étape 4a · gain de boucle en R1 avec C_nœud, clamp et fuite", fontsize=12)
    fig.tight_layout()
    fig.savefig(SORTIE / "fig3_boucles_R1.png", dpi=150)


if __name__ == "__main__":
    SORTIE.mkdir(exist_ok=True)
    fig1()
    fig2()
    fig3()
    print("figures écrites dans", SORTIE)
