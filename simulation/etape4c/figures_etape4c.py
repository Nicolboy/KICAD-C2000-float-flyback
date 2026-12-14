"""Figures de l'étape 4c (lancer ondulation_etape4c.py et boucle_etape4c.py d'abord).

  fig1_ondulation_ipk.png   ΔIpk en régime établi contre φ : série de Fourier
                            (courbe continue) et mesure (points) ;
  fig2_alpha_dt.png         α et Δt du cycle 0 contre φ ;
  fig3_boucle.png           gain de boucle du PCMC en R1 selon fp, φ et le PWM.
"""
import json
import math
import pathlib
import sys

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
SKILLS = pathlib.Path(__file__).resolve().parents[3] / ".claude" / "skills"
sys.path.insert(0, str(SKILLS / "oscillogrammes" / "scripts"))
import oscillo                                  # noqa: E402
import matplotlib.pyplot as plt                 # noqa: E402
import ondulation_etape4c as o                  # noqa: E402

C = oscillo.CYCLE
SORTIE = ICI / "figures"
R = json.loads((ICI / "etape4c_ondulation_resultats.json").read_text(encoding="utf-8"))["cas"]
A2 = {c["cas"]: c for c in o.g2.ATT["cas"]}
COUL = {5e3: C[0], 15e3: C[1], 20e3: C[3]}


def courbe(nc, dic, fp, quoi):
    ph = np.linspace(0, 1, 97)
    return ph, np.array([o.attendu(A2[nc], dic, p, fp)[quoi] for p in ph])


def fig1():
    fig, ax = plt.subplots(2, 2, figsize=(16, 9), sharex=True)
    for i, nc in enumerate(o.CAS2):
        for j, dic in enumerate(o.D_IC):
            a = ax[i, j]
            for fp in o.FP:
                ph, y = courbe(nc, dic, fp, "dIpk")
                a.plot(ph, 1e3 * y, color=COUL[fp], lw=1.3, label=f"Fourier, fp {fp / 1e3:g} kHz")
                m = [x for x in R if x["cas"] == nc and x["dic"] == dic and x["fp"] == fp]
                a.plot([x["phi"] for x in m], [1e3 * x["dIpk"] for x in m], "o", color=COUL[fp], ms=6)
            d = m[0]["dref"]
            a.set_title(f"{'sans' if 'sans' in nc else 'avec'} rampe · d_ref = {d:.3f}", fontsize=10.5)
            a.set_ylabel("ΔIpk régime établi  [mA]")
            a.axhline(0, color=oscillo.TRAIT, lw=0.8)
            if i == 1:
                a.set_xlabel("phase φ du PWM de consigne  [T]")
            if i == 0 and j == 0:
                a.legend(fontsize=8, loc="lower left")
    oscillo._habille(ax)
    fig.suptitle("Étape 4c-1 · décalage du courant crête par l'ondulation de consigne (R1, points : simulation)",
                 fontsize=12)
    fig.tight_layout()
    fig.savefig(SORTIE / "fig1_ondulation_ipk.png", dpi=150)


def fig2():
    fig, ax = plt.subplots(2, 2, figsize=(16, 9), sharex=True)
    for j, nc in enumerate(o.CAS2):
        aa, at = ax[0, j], ax[1, j]
        dic = 0.0
        for fp in o.FP:
            m = [x for x in R if x["cas"] == nc and x["dic"] == dic and x["fp"] == fp]
            ph, y = courbe(nc, dic, fp, "alpha")
            aa.plot(ph, y, color=COUL[fp], lw=1.3, label=f"attendu, fp {fp / 1e3:g} kHz")
            aa.plot([x["phi"] for x in m], [x["alpha"] for x in m], "o", color=COUL[fp], ms=6)
            at.plot([x["phi"] for x in m], [1e9 * x["attendu"]["dt_trip_cycle0"] for x in m], "_",
                    color=COUL[fp], ms=18, mew=2.5)
            at.plot([x["phi"] for x in m], [1e9 * x["dt_trip_cycle0"] for x in m], "o", color=COUL[fp], ms=6)
        aa.axhline(m[0]["attendu"]["alpha_dc"], color=oscillo.TRAIT, lw=1, ls=":",
                   label="sans ondulation")
        aa.set_title(f"{'sans' if 'sans' in nc else 'avec'} rampe · α d'un cycle au suivant "
                     "(la pente de la consigne s'ajoute à la rampe)", fontsize=10)
        aa.set_ylabel("α")
        at.set_title("décalage de la coupure au cycle 0 (trait : attendu, point : simulation)", fontsize=10)
        at.set_ylabel("Δt_trip cycle 0  [ns]")
        at.set_xlabel("phase φ du PWM de consigne  [T]")
        aa.legend(fontsize=8)
    oscillo._habille(ax)
    fig.suptitle("Étape 4c-1 · α et décalage de coupure, d_ref de l'étape 2 (R1)", fontsize=12)
    fig.tight_layout()
    fig.savefig(SORTIE / "fig2_alpha_dt.png", dpi=150)


def fig3():
    B = json.loads((ICI / "etape4c_boucle_resultats.json").read_text(encoding="utf-8"))["variantes"]
    fig, ax = plt.subplots(2, 1, figsize=(16, 9), sharex=True)
    st = {"fp5k": (C[0], "o", "-"), "fp15k": (C[1], "o", "-"), "fp20k": (C[3], "o", "-"),
          "fp15k_phi05": (C[4], "s", "none"), "fp15k_continu": (C[5], "D", "none")}
    import boucle_etape4c as bc
    f = np.logspace(math.log10(1399), math.log10(2778), 40)   # dans la plage mesurée (L à 15 kHz interpolé)
    for var, s in B.items():
        col, mk, ls = st[var]
        p = sorted(s["points"], key=lambda x: x["f"])
        lab = {"fp5k": "PWM, fp 5 kHz", "fp15k": "PWM, fp 15 kHz", "fp20k": "PWM, fp 20 kHz",
               "fp15k_phi05": "PWM, fp 15 kHz, φ = T/2", "fp15k_continu": "consigne continue, fp 15 kHz"}[var]
        if "fc" in s and s.get("fc"):
            lab += f" : fc {s['fc']:.0f} Hz, MP {s['pm']:.1f}°"
        ax[0].semilogx([x["f"] for x in p], [x["mag_db"] for x in p], marker=mk, color=col, ls=ls if ls != "none" else "",
                       ms=7 if mk != "o" else 6, mfc="none" if mk != "o" else col, mew=1.8, label=lab)
        ax[1].semilogx([x["f"] for x in p], [x["phase_deg"] for x in p], marker=mk, color=col,
                       ls=ls if ls != "none" else "", ms=7 if mk != "o" else 6, mfc="none" if mk != "o" else col, mew=1.8)
        if var in ("fp5k", "fp15k", "fp20k"):
            ref = {x["n"]: x for x in B["fp15k"]["points"]}
            h = np.array([bc.modele(x, s["fp"]) / bc.modele(x, 15e3) for x in f])
            L15 = np.interp(np.log(f), np.log([x["f"] for x in sorted(B["fp15k"]["points"], key=lambda q: q["f"])]),
                            [x["mag_db"] for x in sorted(B["fp15k"]["points"], key=lambda q: q["f"])])
            P15 = np.interp(np.log(f), np.log([x["f"] for x in sorted(B["fp15k"]["points"], key=lambda q: q["f"])]),
                            [x["phase_deg"] for x in sorted(B["fp15k"]["points"], key=lambda q: q["f"])])
            if var != "fp15k":
                ax[0].semilogx(f, L15 + 20 * np.log10(np.abs(h)), color=col, lw=1, ls=":")
                ax[1].semilogx(f, P15 + np.degrees(np.angle(h)), color=col, lw=1, ls=":")
    ax[0].axhline(0, color=oscillo.TRAIT, lw=0.8)
    ax[0].set_ylabel("|L|  [dB]")
    ax[1].set_ylabel("phase de L  [°]")
    ax[1].set_xlabel("fréquence  [Hz]")
    ax[0].legend(fontsize=8.5)
    ax[0].set_title("PCMC · R1 · banc cumulé 3 bis + 4a + 4b ; pointillé : attendu (mesure à 15 kHz × modèle fp / 15 kHz)",
                    fontsize=10.5)
    oscillo._habille(ax)
    fig.suptitle("Étape 4c-2 · boucle fermée avec la consigne réelle (PWM, ISO7710, RC-RC)", fontsize=12)
    fig.tight_layout()
    fig.savefig(SORTIE / "fig3_boucle.png", dpi=150)


if __name__ == "__main__":
    SORTIE.mkdir(exist_ok=True)
    fig1()
    fig2()
    if (ICI / "etape4c_boucle_resultats.json").exists():
        fig3()
    print("figures écrites dans", SORTIE)
