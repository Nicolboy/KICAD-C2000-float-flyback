"""Courants dans le cuivre et champ magnétique 10 mm au-dessus de la carte, 25 V / 6,3 V / 3 A (courants du banc « pic »)."""
import json, sys; from banc8 import ICI, T; from raster import *; from simcommun import lire
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt; from matplotlib.colors import LogNorm
plt.style.use("dark_background"); z = np.load(ICI / "runs/boucles.npz", allow_pickle=True); D = json.load(open(ICI / "runs/cuivre.json"))
w = lire(ICI / "runs/pic/25V_6V3.raw"); t = np.asarray(w.x, float); u = np.arange(8 * T, 16 * T, 1e-9); ip, i2 = (np.interp(u, t, np.asarray(w.trace(q), float)) for q in ("i(Vl1)", "i(Vs2)")); ip -= ip.mean(); i2 -= i2.mean()
FP, FS = np.fft.rfft(ip) / len(u) * np.sqrt(2), np.fft.rfft(i2) / len(u) * np.sqrt(2); fr = np.fft.rfftfreq(len(u), 1e-9)             # efficaces par raie
def H(m): return np.sqrt(sum((np.abs(z["H_primaire"] * FP[k] + z["H_secondaire"] * FS[k]) ** 2).sum(0) for k in np.flatnonzero(m)))
print(f"efficace alternatif : primaire {ip.std():.2f} A, secondaire {i2.std():.2f} A"); tot = H((fr > 1e5) & (fr < 60e6)); son = H((fr > 5e6) & (fr < 10e6)); print("H max total", tot.max(), "A/m ; 5-10 MHz", son.max())
f, a = plt.subplots(1, 3, figsize=(17, 5.6), dpi=130); x0, y0 = z["org"]; pas = float(z["pas"]); lab = z["lab"]; ex = (x0, x0 + lab.shape[1] * pas, y0 + lab.shape[2] * pas, y0)
def fond(ax, c=0, al=.28): ax.imshow(np.where(lab[c].T >= 0, 1., np.nan), extent=ex, cmap="gray", vmin=0, vmax=2.6, alpha=al, interpolation="nearest")
def noms(ax):
    for r in "Q1 Q2 C9 C1 R19 C3 C4 D1 D4 T1".split():
        p = [q for q in D["pads"] if q["ref"] == r]; ax.text(np.mean([q["x"] for q in p]), np.mean([q["y"] for q in p]), r, color="w", fontsize=9, ha="center", va="center", weight="bold")
    ax.set_xlim(ex[0], ex[1]); ax.set_ylim(ex[2], ex[3]); ax.set_xticks([]); ax.set_yticks([])
for ax, c, ti in ((a[0], 0, "Courant sur la face du dessus"), (a[1], 1, "Courant de retour, couche interne 1")):
    J = np.sqrt(sum((np.abs(z[f"I{q}_primaire"][c]) ** 2 * ip.var() + np.abs(z[f"I{q}_secondaire"][c]) ** 2 * i2.var()) for q in "xy")) / 1e3; fond(ax, c)
    im = ax.imshow(np.where(J > .02, J, np.nan).T, extent=ex, cmap="inferno", norm=LogNorm(.02, 2), interpolation="nearest"); noms(ax); ax.set_title(ti, fontsize=11); f.colorbar(im, ax=ax, shrink=.86, pad=.02, label="A efficace par mm de large")
fond(a[2]); dB = 20 * np.log10(tot / 1e-6); im = a[2].contourf(z["gx"], z["gy"], tot.T, levels=np.arange(0, tot.max() + 2, 2), cmap="inferno", alpha=.85); noms(a[2]); a[2].set_title("Champ magnétique 10 mm au-dessus", fontsize=11); f.colorbar(im, ax=a[2], shrink=.86, pad=.02, label="A/m efficace")
f.suptitle("25 V → 6,3 V / 3 A : où passe le courant alternatif, d'après le cuivre du PCB", fontsize=13); f.tight_layout(); f.savefig(ICI / "figures/champ_proche.png")
