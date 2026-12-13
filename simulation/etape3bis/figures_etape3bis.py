"""Figures de contrôle de l'étape 3 bis (lancer lance_etape3bis.py d'abord).

  fig1_bode_echantillonne.png  modèle de l'étape 0 à 0,5, 1 et 1,5 T (traits)
                               et mesures du correcteur échantillonné, sur vC
                               et sur vout (ronds, losanges), 4 boucles ;
  fig2_echantillonnage.png     R1, injection la plus proche de fc : x, l'échan-
                               tillon bloqué et la commande chargée, sur
                               quelques périodes, VMC et PCMC, vC et vout ;
  fig3_ecarts_mp.png           écart de MP au modèle 1 T, contre ±5°.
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
sys.path.insert(0, str(ICI.parent / "etape3"))
from simcommun import lire                     # noqa: E402
import oscillo                                  # noqa: E402
import matplotlib.pyplot as plt                 # noqa: E402
import etape0_analytique as e0                  # noqa: E402
import etape0_pcmc_correcteurs as pc            # noqa: E402
import etape3_attendu as ea                     # noqa: E402

C = oscillo.CYCLE
SORTIE = ICI / "figures"
ATT = json.loads((ICI / "etape3bis_attendu.json").read_text(encoding="utf-8"))
A3 = json.loads((ICI.parent / "etape3" / "etape3_attendu.json").read_text(encoding="utf-8"))
RES = json.loads((ICI / "etape3bis_resultats.json").read_text(encoding="utf-8"))
B = {b["boucle"]: b for b in ATT["boucles"]}
R = {b["boucle"]: b for b in RES["boucles"]}
T = ATT["T"]
LOI = {"vmc_R1": "VMC", "pcmc_R1": "PCMC"}
TITRE = {"R1": "R1 · 15 V / 12,6 V · CCM", "R2": "R2 · 25 V / 5,5 V · DCM"}


def courbes(b, f):
    pc.V_FS = ATT["V_FS"]
    corr = ea.corr_fn(b["correcteur"], A3["correcteurs"][b["correcteur"]])
    lin = pc.lineaire(e0.point(b["vin"], b["r"], b["vout"]), b["mode"])
    fp = ATT["fp_cons"] if b["mode"] == "pcmc" else None
    out = {}
    for td in (0.5, 1.0, 1.5):
        h = pc.boucle(f, lin, b["mode"], corr, td * T, fp)
        out[td] = (20 * np.log10(np.abs(h)), np.degrees(np.unwrap(np.angle(h))))
    return out


def fig1():
    fig, ax = plt.subplots(4, 2, figsize=(16, 13), sharex="col")
    for j, pt in enumerate(("R1", "R2")):
        for i, cor in enumerate(("vmc_R1", "pcmc_R1")):
            bc, bv = B[f"{cor}_{pt}_vC"], B[f"{cor}_{pt}_vout"]
            a1 = bc["attendu"]["1T"]
            f = np.logspace(math.log10(a1["fc"] / 3), math.log10(a1["fc"] * 3), 300)
            cs = courbes(bc, f)
            k = np.argmin(abs(f - a1["fc"]))
            off = 360 * round((-180 + a1["pm"] - cs[1.0][1][k]) / 360)
            am, ap = ax[2 * i, j], ax[2 * i + 1, j]
            for td, ls, col in ((0.5, ":", C[5]), (1.0, "-", C[2]), (1.5, "--", C[4])):
                am.semilogx(f, cs[td][0], ls=ls, color=col, lw=1.4, label=f"étape 0, retard {td:g} T")
                ap.semilogx(f, cs[td][1] + off, ls=ls, color=col, lw=1.4)
            for nb, mk, col, lab in ((bc["boucle"], "o", C[3], "échantillonné, mesure sur vC"),
                                     (bv["boucle"], "D", C[0], "échantillonné, mesure sur vout")):
                r = R[nb]
                fm = [p["f"] for p in r["points"]]
                am.plot(fm, [p["mag_db"] for p in r["points"]], mk, color=col, ms=6, label=lab)
                ap.plot(fm, [p["phase_deg"] for p in r["points"]], mk, color=col, ms=6)
            am.axhline(0, color=oscillo.TRAIT, lw=0.8)
            am.set_title(f"{LOI[cor]} · {TITRE[pt]}", fontsize=10.5)
            rc, rv = R[bc["boucle"]], R[bv["boucle"]]
            am.text(0.02, 0.05, f"MP modèle 1 T : {a1['pm']:.1f}°\n"
                    f"MP vC : {rc['pm_mesure']:.1f}°   MP vout : {rv['pm_mesure']:.1f}°",
                    transform=am.transAxes, fontsize=9, va="bottom",
                    bbox=dict(facecolor=oscillo.PAPIER, edgecolor=oscillo.TRAIT, alpha=.9))
            am.set_ylabel("|L|  [dB]")
            ap.set_ylabel("phase de L  [°]")
            if i == 1:
                ap.set_xlabel("fréquence  [Hz]")
    ax[0, 0].legend(fontsize=8, loc="upper right")
    oscillo._habille(ax)
    fig.suptitle("Étape 3 bis · correcteur échantillonné (mi-période, chargement à la période "
                 "suivante) contre le modèle continu à retard", fontsize=12)
    fig.tight_layout()
    fig.savefig(SORTIE / "fig1_bode_echantillonne.png", dpi=150)


def fig2():
    fig, ax = plt.subplots(2, 2, figsize=(16, 8.5), sharex=True)
    for j, cor in enumerate(("vmc_R1", "pcmc_R1")):
        for i, gr in enumerate(("vC", "vout")):
            nb = f"{cor}_R1_{gr}"
            b = B[nb]
            n = min(b["injection"], key=lambda q: abs(q["f"] - b["attendu"]["1T"]["fc"]))["n"]
            r = lire(ICI / "runs" / nb / f"p2ns_n{n}" / f"{nb}.raw")
            t = np.asarray(r.x, float)
            tr = lambda s: np.real(np.asarray(r.trace(s), float))   # noqa: E731
            t0 = (math.floor(t[-1] / T) - 8) * T
            s = (t >= t0) & (t <= t0 + 6 * T)
            x = (t[s] - t0) * 1e6
            a = ax[i, j]
            a.plot(x, tr("v(x)")[s] * 1e3, color=C[2], lw=1.2, label="x (écart + injection)")
            a.plot(x, tr("v(eh)")[s] * 1e3, color=C[3], lw=1.4, label="échantillon bloqué (mi-période)")
            a.set_ylabel("[mV]")
            a2 = a.twinx()
            u = tr("v(dcmd)" if cor.startswith("vmc") else "v(uh)")[s]
            a2.plot(x, u, color=C[1], lw=1.2, ls="--", label="commande chargée")
            a2.set_ylabel("D" if cor.startswith("vmc") else "d_ref")
            for k in range(7):
                a.axvline(k * T * 1e6, color=oscillo.TRAIT, lw=0.6, alpha=.6)
                a.axvline((k + 0.5) * T * 1e6, color=C[3], lw=0.6, ls=":", alpha=.6)
            a.set_title(f"{LOI[cor]} · R1 · mesure sur {gr}", fontsize=10.5)
            h1, l1 = a.get_legend_handles_labels()
            h2, l2 = a2.get_legend_handles_labels()
            a.legend(h1 + h2, l1 + l2, fontsize=8, loc="upper left")
        ax[1, j].set_xlabel("temps  [µs]  (traits : début de période ; pointillés : échantillonnage)")
    oscillo._habille(ax)
    fig.suptitle("Étape 3 bis · séquence numérique : échantillonnage à nT + T/2, chargement à (n+1)T",
                 fontsize=12)
    fig.tight_layout()
    fig.savefig(SORTIE / "fig2_echantillonnage.png", dpi=150)


def fig3():
    fig, ax = plt.subplots(figsize=(12, 5.5))
    noms = [f"{c}_{p}" for c in ("vmc_R1", "pcmc_R1") for p in ("R1", "R2")]
    xs = np.arange(len(noms))
    for k, (gr, col) in enumerate((("vC", C[3]), ("vout", C[0]))):
        e = [R[f"{n}_{gr}"]["ecart_pm_deg"] for n in noms]
        ax.bar(xs + (k - 0.5) * 0.36, e, 0.36, color=col, label=f"mesure sur {gr}")
    for td, mk in (("0.5T", "^"), ("1.5T", "v")):
        ax.plot(xs, [B[f"{n}_vC"]["attendu"][td]["pm"] - B[f"{n}_vC"]["attendu"]["1T"]["pm"] for n in noms],
                mk, color=oscillo.ENCRE, ms=8, ls="none", label=f"modèle à {td.replace('.', ',')}")
    ax.axhspan(-5, 5, color=C[1], alpha=.12, label="tolérance du plan ±5°")
    ax.axhline(0, color=oscillo.TRAIT, lw=0.8)
    ax.set_xticks(xs, [f"{LOI[n[:-3]]}\n{n[-2:]}" for n in noms])
    ax.set_ylabel("écart de MP au modèle à 1 T  [°]")
    ax.set_ylim(-8, 8)
    ax.legend(fontsize=8.5, loc="lower right")
    oscillo._habille(ax)
    fig.suptitle("Étape 3 bis · marge de phase du correcteur échantillonné, écart au modèle continu",
                 fontsize=12)
    fig.tight_layout()
    fig.savefig(SORTIE / "fig3_ecarts_mp.png", dpi=150)


if __name__ == "__main__":
    SORTIE.mkdir(exist_ok=True)
    fig1()
    fig2()
    fig3()
    print("figures écrites dans", SORTIE)
