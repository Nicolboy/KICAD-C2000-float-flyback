"""Figures de contrôle de l'étape 3 (lancer lance_etape3.py d'abord).

  fig1_bode_boucles.png      gain de boucle L(f) de l'étape 0 (trait) et points
                             mesurés par injection (ronds), module et phase,
                             pour les 6 boucles ; fc et MP repérées ;
  fig2_injection_temps.png   run le plus proche de fc : x, y, vC et commande
                             sur deux périodes d'injection, VMC et PCMC en R1 ;
  fig3_ecarts.png            écarts fc et MP à l'étape 0, contre les
                             tolérances du plan (±10 %, ±5°).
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
sys.path.insert(0, str(ICI.parent / "etape0"))
from simcommun import lire                     # noqa: E402
import oscillo                                  # noqa: E402
import matplotlib.pyplot as plt                 # noqa: E402
import etape0_analytique as e0                  # noqa: E402
import etape0_pcmc_correcteurs as pc            # noqa: E402
import etape3_attendu as ea                     # noqa: E402

C = oscillo.CYCLE
SORTIE = ICI / "figures"
ATT = json.loads((ICI / "etape3_attendu.json").read_text(encoding="utf-8"))
RES = json.loads((ICI / "etape3_resultats.json").read_text(encoding="utf-8"))
B = {b["boucle"]: b for b in ATT["boucles"]}
R = {b["boucle"]: b for b in RES["boucles"]}
TITRE = {"R1": "R1 · 15 V / 12,6 V · CCM", "R2": "R2 · 25 V / 5,5 V · DCM",
         "coin": "coin · 11 V / 12,6 V · CCM"}
LOI = {"vmc_R1": "VMC", "pcmc_R1": "PCMC"}


def courbe(b, f):
    pc.V_FS = ATT["V_FS"]
    corr = ea.corr_fn(b["correcteur"], ATT["correcteurs"][b["correcteur"]])
    lin = pc.lineaire(e0.point(b["vin"], b["r"], b["vout"]), b["mode"])
    h = pc.boucle(f, lin, b["mode"], corr, ATT["t_dig"], ATT["fp_cons"] if b["mode"] == "pcmc" else None)
    ph = np.degrees(np.unwrap(np.angle(h)))
    return 20 * np.log10(np.abs(h)), ph


def fig1():
    fig, ax = plt.subplots(4, 3, figsize=(17, 12), sharex="col")
    for j, pt in enumerate(("R1", "R2", "coin")):
        for i, cor in enumerate(("vmc_R1", "pcmc_R1")):
            nb = f"{cor}_{pt}"
            b, r = B[nb], R[nb]
            f = np.logspace(math.log10(b["fc"] / 6), math.log10(b["fc"] * 4), 400)
            mag, ph = courbe(b, f)
            # déroulage : la phase du modèle à fc doit valoir −180 + MP
            k = np.argmin(abs(f - b["fc"]))
            ph += 360 * round((-180 + b["pm"] - ph[k]) / 360)
            am, ap = ax[2 * i, j], ax[2 * i + 1, j]
            am.semilogx(f, mag, color=C[2], lw=1.6, label="étape 0 (modèle échantillonné)")
            ap.semilogx(f, ph, color=C[2], lw=1.6)
            fm = [p["f"] for p in r["points"]]
            am.plot(fm, [p["mag_db"] for p in r["points"]], "o", color=C[3], ms=7,
                    label="étape 3 (injection, circuit commuté)")
            ap.plot(fm, [p["phase_deg"] for p in r["points"]], "o", color=C[3], ms=7)
            am.axhline(0, color=oscillo.TRAIT, lw=0.8)
            ap.axhline(-180, color=oscillo.TRAIT, lw=0.8)
            for a in (am, ap):
                a.axvline(b["fc"], color=C[2], ls=":", lw=1)
                if r["fc_mesure"]:
                    a.axvline(r["fc_mesure"], color=C[3], ls="--", lw=1)
            am.set_title(f"{LOI[cor]} · {TITRE[pt]}", fontsize=10.5)
            am.text(0.02, 0.05, f"fc {r['fc_mesure']:.0f} Hz (étape 0 : {b['fc']:.0f})\n"
                    f"MP {r['pm_mesure']:.1f}° (étape 0 : {b['pm']:.1f}°)",
                    transform=am.transAxes, fontsize=9, va="bottom",
                    bbox=dict(facecolor=oscillo.PAPIER, edgecolor=oscillo.TRAIT, alpha=.9))
            am.set_ylabel("|L|  [dB]")
            ap.set_ylabel("phase de L  [°]")
            if i == 1:
                ap.set_xlabel("fréquence  [Hz]")
    ax[0, 0].legend(fontsize=8.5, loc="upper right")
    oscillo._habille(ax)
    fig.suptitle("Étape 3 · gain de boucle : modèle de l'étape 0 et mesure par injection "
                 "(correcteurs réglés en R1, retard numérique 1,5 T)", fontsize=12)
    fig.tight_layout()
    fig.savefig(SORTIE / "fig1_bode_boucles.png", dpi=150)


def fig2():
    fig, ax = plt.subplots(3, 2, figsize=(16, 10), sharex="col")
    for j, nb in enumerate(("vmc_R1_R1", "pcmc_R1_R1")):
        b = B[nb]
        n = min(b["injection"], key=lambda i: abs(i["f"] - b["fc"]))["n"]
        f = next(i["f"] for i in b["injection"] if i["n"] == n)
        r = lire(ICI / "runs" / nb / f"p2ns_n{n}" / f"{nb}.raw")
        t = np.asarray(r.x, float)
        tr = lambda s: np.real(np.asarray(r.trace(s), float))   # noqa: E731
        s = t >= t[-1] - 2 / f
        x = (t[s] - t[s][0]) * 1e3
        ax[0, j].plot(x, tr("v(x)")[s] * 1e3, color=C[2], lw=1.2, label="x (entrée du correcteur)")
        ax[0, j].plot(x, tr("v(y)")[s] * 1e3, color=C[3], lw=1.2, label="y (écart retardé)")
        ax[0, j].plot(x, (tr("v(x)")[s] - tr("v(y)")[s]) * 1e3, color=C[1], lw=1, ls="--",
                      label="injection x − y")
        ax[0, j].set_ylabel("[mV]")
        ax[0, j].legend(fontsize=8.5, loc="upper right")
        ax[1, j].plot(x, tr("v(nesr)")[s], color=C[4], lw=0.8)
        ax[1, j].set_ylabel("vC  [V]")
        if b["mode"] == "vmc":
            ax[2, j].plot(x, tr("v(dcmd)")[s], color=C[5], lw=0.8)
            ax[2, j].set_ylabel("commande D")
        else:
            ax[2, j].plot(x, tr("v(ic)")[s], color=C[5], lw=1, label="seuil ic")
            ax[2, j].plot(x, (tr("i(l1)") + tr("i(l2)"))[s], color=C[0], lw=0.3, alpha=.6,
                          label="courant magnétisant")
            ax[2, j].legend(fontsize=8.5, loc="upper right")
            ax[2, j].set_ylabel("[A]")
        ax[2, j].set_xlabel("temps  [ms]  (deux dernières périodes d'injection)")
        ax[0, j].set_title(f"{LOI[b['correcteur']]} · R1 · injection {f:.0f} Hz (fsw/{n}), "
                           f"0,5 % de Vout", fontsize=10.5)
    oscillo._habille(ax)
    fig.suptitle("Étape 3 · injection en série dans la boucle : L = −Y/X à la fréquence d'injection",
                 fontsize=12)
    fig.tight_layout()
    fig.savefig(SORTIE / "fig2_injection_temps.png", dpi=150)


def fig3():
    fig, ax = plt.subplots(1, 2, figsize=(15, 5.5))
    noms = [b["boucle"] for b in RES["boucles"]]
    lab = [f"{LOI[B[n]['correcteur']]}\n{B[n]['point']}" for n in noms]
    xs = np.arange(len(noms))
    efc = [R[n]["ecart_fc_pct"] for n in noms]
    epm = [R[n]["ecart_pm_deg"] for n in noms]
    efc_i = [100 * (R[n]["fc_interp_etape0"] / B[n]["fc"] - 1) for n in noms]
    epm_i = [R[n]["pm_interp_etape0"] - B[n]["pm"] for n in noms]
    for a, e, ei, tol, u in ((ax[0], efc, efc_i, 10, "écart fc  [%]"),
                             (ax[1], epm, epm_i, 5, "écart MP  [°]")):
        a.axhspan(-tol, tol, color=C[1], alpha=.12, label=f"tolérance du plan ±{tol}")
        a.bar(xs - 0.18, e, 0.36, color=C[3], label="mesure par injection")
        a.bar(xs + 0.18, ei, 0.36, color=C[2], alpha=.7,
              label="même interpolation sur le modèle de l'étape 0")
        a.axhline(0, color=oscillo.TRAIT, lw=0.8)
        a.set_xticks(xs, lab)
        a.set_ylabel(u)
        a.set_ylim(-1.6 * tol, 1.6 * tol)
        a.legend(fontsize=8.5, loc="lower right")
    oscillo._habille(ax)
    fig.suptitle("Étape 3 · écarts à l'étape 0 (interpolation sur 5 fréquences d'injection)", fontsize=12)
    fig.tight_layout()
    fig.savefig(SORTIE / "fig3_ecarts.png", dpi=150)


if __name__ == "__main__":
    SORTIE.mkdir(exist_ok=True)
    fig1()
    fig2()
    fig3()
    print("figures écrites dans", SORTIE)
