"""Figures du document à partir de runs/chaine.npz (lancer chaine.py avant)"""
import pathlib, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
I = pathlib.Path(__file__).resolve().parent; Z = np.load(I / "runs/chaine.npz"); (I / "figures").mkdir(exist_ok=True); T, T0 = 5e-6, 1e-6
v = lambda k: Z[k]; t = v("t"); plt.style.use("dark_background"); C = "#7fd1ff #ffb454 #8ce99a #ff6b6b #c9a0ff #e8e8e8".split()
def logique(ax, x, m, L):
    for i, (k, n, c) in enumerate(L[::-1]): ax.plot(x[m], .72 * v(k)[m] / (3.3 if k == "pwm" else 1) + i, color=c, lw=1.4)
    ax.set_yticks([i + .36 for i in range(len(L))], [n for k, n, c in L[::-1]], fontsize=10); ax.set_ylim(-.15, len(L))
# 1. séquence
f, (a, b) = plt.subplots(2, 1, figsize=(15, 8.6), dpi=130, sharex=True, height_ratios=(1, 1.35)); x = (t - T0) / T; F = x[-1]
a.plot(x, v("im"), color=C[0], lw=1); a.axhline(.92697 / .11, color=C[3], ls="--", lw=1); a.text(40, 8.75, "seuil de protection 8,43 A", color=C[3]); a.set_ylabel("courant (A)"); a.grid(alpha=.2)
for p, s in ((4.5, "régulation"), (12.6, "cœur saturé\n1 seul cycle"), (22.4, "consigne perdue")): a.text(p, 13.6, s, ha="center", va="top", fontsize=9.5, color="#ddd")
logique(b, x, slice(None), [("pwm", "PWM_PRI_OUT", C[5]), ("preocp", "/PRE_OCP", C[1]), ("x", "OCP_CYCLE", C[0]), ("y", "OCP_PREC", C[2]), ("z", "FAULT", C[3]), ("arm", "ARM", C[4]), ("gate", "GATE_Q1", C[5])]); b.grid(alpha=.2, axis="x")
b.set(xlabel="temps, en cycles de 5 µs (le PWM s'arrête au cycle 34 et repart au cycle 94)"); a.set_xlim(-.5, F); a.set_ylim(0, 14); a.set_title("Un dépassement isolé ne verrouille pas ; deux de suite verrouillent ; l'arrêt du PWM réarme")
f.tight_layout(); f.savefig(I / "figures/sequence.png"); plt.close(f)
def zoom(k0, n, L1, L2, titre, nom, repere):
    u = (t - T0 - k0 * T) * 1e6; m = (u > -.3) & (u < 5 * n + .1); f, (a, b) = plt.subplots(2, 1, figsize=(14, 9), dpi=130, sharex=True, height_ratios=(1.25, 1))
    for k, l, c, ls in L1: a.plot(u[m], v(k)[m], color=c, ls=ls, lw=1.8, label=l)
    a.legend(loc="upper left", fontsize=10, ncols=2); a.set_ylabel("tension (V)"); a.set_ylim(-.05, 1.55); a.grid(alpha=.2); a.set_title(titre); logique(b, u, m, L2); b.grid(alpha=.2, axis="x"); b.set_xlabel("temps (µs)")
    for q in repere: [z.axvline(q, color="#888", lw=.7, ls=":") for z in (a, b)]
    f.tight_layout(); f.savefig(I / f"figures/{nom}.png"); plt.close(f)
u = (t - T0 - 9 * T) * 1e6; tr = u[(u > .6) & (u < 5) & (v("reg") > .5)][0]
zoom(9, 1, [("vr", "V_RAMPE (analogique)", C[4], "-"), ("isns", "ISNS_AMP = 0,11 x courant", C[0], "-"), ("som", "SOMME_REG = 0,79 ISNS_AMP + 0,21 V_RAMPE", C[1], "-"), ("cons", "I_CONSIGNE", C[3], "--")],
     [("pwm", "PWM_PRI_OUT", C[5]), ("lebl", "PWM_LEB (lu par U8, U17)", C[4]), ("reg", "REG_TRIP", C[1]), ("prereg", "/PRE_REG", C[1]), ("pre", "/PRE", C[2]), ("qt", "Q_TRIP", C[3]), ("gate", "GATE_Q1", C[0])], "Un cycle de régulation : la somme analogique atteint la consigne, la logique coupe Q1", "cycle_regulation", [tr])
zoom(23, 2, [("isns", "ISNS_AMP", C[0], "-"), ("vth", "V_TH = 0,927 V", C[3], "--")], [("pwm", "PWM_PRI_OUT", C[5]), ("comp", "COMP", C[1]), ("preocp", "/PRE_OCP", C[1]), ("x", "OCP_CYCLE", C[0]), ("y", "OCP_PREC", C[2]), ("z", "FAULT", C[3]), ("qt", "Q_TRIP", C[4]), ("gate", "GATE_Q1", C[5])], "Deux dépassements consécutifs : coupure à chaque cycle, puis défaut franc", "defaut_franc", [])
