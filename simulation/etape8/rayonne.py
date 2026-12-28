"""Champ électrique rayonné estimé à 3 m, 30 à 200 MHz. ORDRE DE GRANDEUR, pas une mesure de conformité.
  mode différentiel : boucles de puissance = dipôles magnétiques (moments calculés sur le cuivre, boucles.py), courants du banc « pic » (pas 0,25 ns)
  mode commun       : câble d'alimentation = antenne courte, courant commun du banc CEM ; longueur utile bornée à une demi-onde
Doublé pour la réflexion du sol. Le champ de fuite de T1 n'est pas compté."""
import json, sys; from cem import *; from mes_cem import spectre
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
Zz = np.load(ICI / "runs/boucles.npz", allow_pickle=True); R0, C0 = 3., 299792458.
def raies(raw, deb, nper, sig, dt=.5e-9):
    w = lire(raw); t = np.asarray(w.x, float); t = t - t[0]; u = deb * T + np.arange(int(round(nper * T / dt))) * dt; W = np.hanning(len(u) + 1)[:-1]; f = np.fft.rfftfreq(len(u), dt); return f, [np.abs(np.fft.rfft(np.interp(u, t, s(w)) * W)) * 2 / W.sum() / np.sqrt(2) for s in sig]
def enveloppe(f, a, pas=.12e6):                                                                              # RBW 120 kHz : raies à 200 kHz non regroupées ; crête par raie
    n = int(round(T * f[1] * 0 + 1 / (T * f[1]))); k = np.arange(n, len(a) - 2, n); return f[k], np.array([a[i - 2:i + 3].max() for i in k])
g = lambda q: (lambda w: np.asarray(w.trace(q), float)); f, (ip, i2) = raies(ICI / "runs/pic/25V_6V3.raw", 8, 8, (g("i(Vl1)"), g("i(Vs2)"))); f1, ip = enveloppe(f, ip); _, i2 = enveloppe(f, i2)
mp, ms = (np.linalg.norm(np.abs(Zz[k])) for k in ("m_primaire", "m_secondaire")); k0 = 2 * np.pi * f1 / C0; Ed = 2 * 376.73 * k0 ** 2 * (mp * ip + ms * i2) / (4 * np.pi * R0)
def cable(k):                                                                                               # courant commun total sortant par les deux fils (sur les 2 x 50 ohms de la RSIL)
    f, (ic,) = raies(d / f"{k}.raw", 0, NM, (lambda w: (np.asarray(w.trace("v(mp)"), float) + np.asarray(w.trace("v(mn)"), float) - 2 * np.asarray(w.trace("v(pe)"), float)) / 50,)); f2, ic = enveloppe(f, ic); return f2, ic, 2 * 4e-7 * np.pi * f2 * ic * np.minimum(1., C0 / f2 / 2) / (2 * R0)
dB = lambda x: 20 * np.log10(np.maximum(x, 1e-12) / 1e-6)
if __name__ == "__main__":
    plt.style.use("dark_background"); F, x = plt.subplots(figsize=(11, 5.6), dpi=130); r = {}
    lot = [("câble, sur table avec la sonde", "#e76624", "15V"), ("câble, montage final (VOUT_N reliée à GND)", "#338ced", "15V_relie"), ("câble, montage final + filtre + amortisseur", "#3fb27f", "15V_relie_filtre_amorti")]
    lignes = [(*cable(k), c, l, k) for l, c, k in lot if (d / f"{k}.raw").exists()] + [(f1, None, Ed, "#fbb315", "boucles du PCB seules (25 V → 6,3 V / 3 A)", "boucles")]
    for a, ii, e, c, l, k in lignes:
        m = (a >= 30e6) & (a <= 200e6); x.plot(a[m] / 1e6, dB(e[m]), color=c, lw=1, label=l); i = np.argmax(e[m]); r[k] = {"max (dBµV/m)": round(float(dB(e[m])[i]), 1), "à (MHz)": round(float(a[m][i]) / 1e6, 1)}
        if ii is not None: r[k]["courant commun à cette raie (µA)"] = round(float(ii[m][i]) * 1e6, 1)
    x.plot([30, 200], [40, 40], color="#eb6263", ls="--", label="repère CISPR 32 classe B à 3 m (40 dBµV/m)"); x.set_xlim(30, 200); x.set_ylim(-40, 100); x.set_xlabel("MHz"); x.set_ylabel("dBµV/m à 3 m"); x.grid(alpha=.2); x.legend(fontsize=9); x.set_title("Champ rayonné estimé à 3 m (câble : 15 V → 12,6 V ; boucles : 25 V → 6,3 V)"); F.tight_layout(); F.savefig(ICI / "figures/rayonne.png")
    r["moments (mm²)"] = [round(float(mp) * 1e6, 1), round(float(ms) * 1e6, 1)]; print(r); (ICI / "rayonne.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
