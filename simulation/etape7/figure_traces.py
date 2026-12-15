"""Étape 7 : stabilité de la VMC réglée en R2, sur la trajectoire d'établissement.

Départ : régime établi du modèle de l'étape 0 (une perturbation nulle en
principe ; le banc diffère du modèle de 1 à 5 % sur Ipk, ce qui suffit à
lancer une instabilité). Critère sur les 4 dernières ms, en moyenne par
cycle : excursion crête à crête de vC (< 0,5 %), de Ipk (< 5 % du modèle),
et aucun déclenchement.
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

import cadre7  # noqa: E402
import gen_etape6 as g6  # noqa: E402

ICI = cadre7.ICI
N = round(g6.T / 0.5e-6)


def main():
    plt.style.use("dark_background")
    fig, ax = plt.subplots(4, 4, figsize=(20, 12), dpi=130, gridspec_kw=dict(height_ratios=(2, 1, 2, 1)))
    res = {}
    cs = [c for c in g6.cas() if c["mode"] == "vmc" and c["sc"] == "etab"]
    for j, c in enumerate(cs):
        b = c["b"]
        z = np.load(c["dossier"] / "trace.npz")
        n = len(z["t"]) // N
        tc = np.arange(n) * g6.T * 1e3
        vc = z["nesr"][: n * N].reshape(n, N).mean(1)
        ph = z["ph"][: n * N].reshape(n, N)[:, -1]
        vtr = z["vtr"] > 0.5
        r = json.loads(str(z["resume"]))
        fin = tc >= tc[-1] - 4.0
        tr_fin = int(np.sum(vtr[1:] & ~vtr[:-1] & (z["t"][1:] >= z["t"][-1] - 4e-3)))
        res[b["point"]] = dict(ccm=b["ccm"], mp_attendue=b["attendu"]["1T"]["pm"],
                               vc_pp_fin_pct=float(100 * np.ptp(vc[fin]) / b["vout"]),
                               ipk_pp_fin=float(np.ptp(ph[fin])), ipk_modele=b["ipk"],
                               ipk_max=r["ipk_max"], trips=r["n_trip"], trips_4ms_fin=tr_fin)
        stable = (res[b["point"]]["vc_pp_fin_pct"] < 0.5 and tr_fin == 0
                  and res[b["point"]]["ipk_pp_fin"] < 0.05 * b["ipk"])
        res[b["point"]]["stable"] = bool(stable)
        a1, a2 = ax[2 * (j // 4), j % 4], ax[2 * (j // 4) + 1, j % 4]
        a1.plot(tc, 100 * (vc / b["vout"] - 1), color="#7fb8ff", lw=0.8)
        a2.plot(tc, ph, color="#7fb8ff", lw=0.6)
        a2.axhline(g6.I_PROT, color="#ff6b6b", lw=0.8, ls="--")
        a1.set_title(f"{b['point']} : {b['vin']:g} V / {b['vout']:g} V, {b['r']:g} Ω, "
                     f"{'CCM' if b['ccm'] else 'DCM'} — MP prévue {b['attendu']['1T']['pm']:.0f}°\n"
                     f"{'STABLE' if stable else 'INSTABLE'} : vC {res[b['point']]['vc_pp_fin_pct']:.2f} % c-c, "
                     f"{tr_fin} décl. (4 dernières ms)", fontsize=9)
        a1.set_ylabel("écart de vC (%)")
        a2.set_ylabel("Ipk (A)")
        a2.set_xlabel("t (ms)")
        for a in (a1, a2):
            a.grid(True, which="both", alpha=0.25)
            a.minorticks_on()
    fig.suptitle("Étape 7 — VMC réglée en R2 : établissement sur 24 ms depuis le régime du modèle "
                 "(protection 8,43 A en tireté rouge)")
    fig.tight_layout()
    (ICI / "figures").mkdir(exist_ok=True)
    fig.savefig(ICI / "figures" / "fig_stabilite_vmc.png", bbox_inches="tight")
    (ICI / "stabilite_vmc.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for p, v in res.items():
        print(p, v)


if __name__ == "__main__":
    main()
