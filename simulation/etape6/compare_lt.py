"""Étape 6 : recoupement LTspice du démarrage en R1 (VMC et PCMC).

ngspice : banc des étapes 3 à 4 (interrupteur en conductance, diode idéale).
LTspice : étage de puissance de l'étape 5d (modèles constructeur, modèle en T
du transformateur), même logique de commande traduite (lance_6lt.py).
Comparaison sur la moyenne par cycle de vC et la crête de courant par cycle.
"""
import json
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ICI = pathlib.Path(__file__).resolve().parent
T, N = 5e-6, 10


def cycles(f):
    z = np.load(f)
    n = len(z["t"]) // N
    return (np.arange(n) * T, z["nesr"][: n * N].reshape(n, N).mean(1),
            z["ph"][: n * N].reshape(n, N)[:, -1], json.loads(str(z["resume"])))


def main():
    plt.style.use("dark_background")
    fig, ax = plt.subplots(2, 2, figsize=(16, 8), dpi=130, sharex="col", gridspec_kw=dict(height_ratios=(2, 1)))
    res = {}
    for j, m in enumerate(("vmc", "pcmc")):
        tn, vn, pn, rn = cycles(ICI / "runs" / f"{m}_R1" / "demarrage.npz")
        tl, vl, pl, rl = cycles(ICI / "runs_lt" / f"{m}_R1" / "demarrage_lt.npz")
        n = min(len(vn), len(vl))
        d = vl[:n] - vn[:n]
        fin = slice(n - 200, n)
        res[m] = dict(ecart_vC_max_V=float(d[np.argmax(abs(d))]), t_ecart_ms=float(tn[np.argmax(abs(d))] * 1e3),
                      ecart_vC_fin_V=float(d[fin].mean()), ipk_max_ng=rn["ipk_max"], ipk_max_lt=rl["ipk_max"],
                      ipk_fin_ng=float(pn[fin].mean()), ipk_fin_lt=float(pl[fin].mean()),
                      trips_ng=rn["n_trip"], trips_lt=rl["n_trip"])
        ax[0, j].plot(tn * 1e3, vn, color="#7fb8ff", lw=1.2, label="ngspice (banc étapes 3-4)")
        ax[0, j].plot(tl * 1e3, vl, color="#ffb35c", lw=2.2, ls="--", label="LTspice (puissance étape 5d)")
        ax[1, j].plot(tn * 1e3, pn, color="#7fb8ff", lw=0.8)
        ax[1, j].plot(tl * 1e3, pl, color="#ffb35c", lw=0.8)
        ax[1, j].axhline(8.43, color="#ff6b6b", lw=0.8, ls="--")
        ax[0, j].set_title(f"{m.upper()}, R1 : 15 V / 12,6 V, 8,4 Ω — démarrage en rampe de 5 ms")
        ax[0, j].set_ylabel("vC (V)")
        ax[1, j].set_ylabel("Ipk (A)")
        ax[1, j].set_xlabel("t (ms)")
        ax[0, j].legend(loc="lower right")
        for a in ax[:, j]:
            a.grid(True, which="both", alpha=0.25)
            a.minorticks_on()
    fig.suptitle("Étape 6 — recoupement ngspice / LTspice (protection 8,43 A en tireté rouge)")
    fig.savefig(ICI / "figures" / "fig_ltspice.png", bbox_inches="tight")
    (ICI / "recoupement_lt.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
