from pic import *; import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.style.use("dark_background"); B, O, J, R, GR, V = "#338ced", "#e76624", "#fbb315", "#eb6263", "#9c9c9c", "#3fb27f"
def ch(k): w = lire(d / f"{k}.raw"); return np.asarray(w.x, float), lambda q: np.asarray(w.trace(q), float)
f, a = plt.subplots(2, 2, figsize=(15, 9), dpi=130); (p, q), (r, s) = a; c = 14 * T + .5e-6
for ax, k, ti in ((p, "25V_6V3", "Carte actuelle, 25 V / 6,3 V / 3 A : la fuite de T1 sonne à 7 MHz"), (q, "25V_6V3_amorti", "Avec 22 Ω + 1 nF aux bornes de Q2")):
    t, g = ch(k); x = (t - c) * 1e6; m = (x > -.1) & (x < 1.6); x = x[m]; ax.axvspan(0, .42, color="w", alpha=.08, lw=0); ax.text(.03, 9.1, "mesure masquée", color=GR, fontsize=9)
    ax.plot(x, g("i(Lm)")[m], color=V, lw=1.6, label="vrai courant de la self"); ax.plot(x, g("i(Vsh)")[m], color=GR, lw=1, label="courant du shunt"); ax.plot(x, g("v(isns)")[m] / .11, color=B, lw=1.8, label="courant vu par l'ampli U14"); ax.plot(x, g("v(som)")[m] / SOMME, color=J, lw=1, ls="--", label="mesure + rampe (vers U2)"); ax.plot(x, g("v(cons)")[m] / SOMME, color=O, lw=1.2, label="consigne : U2 coupe ici")
    ax.axhline(8.43, color=R, ls="--", lw=1); ax.text(1.58, 8.55, "protection 8,43 A", color=R, ha="right", fontsize=9); ax.set_ylim(-5, 10); ax.set_xlabel("µs après l'ordre du C2000"); ax.set_ylabel("A"); ax.set_title(ti); ax.grid(alpha=.2)
p.legend(fontsize=8.5, loc="lower center", ncol=2)
for k, c_, l in (("25V_6V3", O, "carte actuelle : 134 ns d'écart"), ("25V_6V3_filtre", GR, "R27 = 470 Ω seul : 132 ns"), ("25V_6V3_amorti", B, "22 Ω + 1 nF : 1 ns")):
    t, g = ch(k); y = g("v(drv)"); up, dn = (t[1:][z] for z in ((y[1:] > .5) & (y[:-1] <= .5), (y[1:] < .5) & (y[:-1] >= .5))); r.plot(range(1, 13), [(dn[dn > u][0] - u) * 1e9 for u in up[3:15]], "o-", color=c_, label=l, ms=5, lw=1.4)
r.set_title("Durée de conduction de Q1, cycle après cycle"); r.set_xlabel("cycle"); r.set_ylabel("ns"); r.legend(fontsize=9); r.grid(alpha=.2); r.set_ylim(900, 1250)
M = json.loads((ICI / "pic.json").read_text(encoding="utf-8")); L = [0, .5, 1, 2]; K = ["25V_6V3_shunt_0", "25V_6V3", "25V_6V3_shunt_1nH", "25V_6V3_shunt_2nH"]; y = [M[k]["pic vu par l'ampli, masqué (A)"] for k in K]
s.plot(L, y, "o-", color=B, lw=2, label="pic vu par l'ampli (masqué)"); t, g = ch("25V_6V3_shunt_5nH"); y5 = g("v(isns)")[t < 6e-6].max() / .11; print("5 nH, pic avant verrouillage :", y5); s.plot(5, y5, "x", color=R, ms=11, mew=2.5); s.text(4.9, y5, "défaut franc verrouillé\nen marche normale", ha="right", va="center", color=R, fontsize=9); s.axhline(8.43, color=R, ls="--", lw=1); s.axvline(.5, color=J, ls=":", lw=1.2); s.text(.55, .5, "valeur estimée, 0,5 nH", color=J, fontsize=9)
s.set_ylim(0, max(10, y5 * 1.1)); s.set_xlabel("inductance propre du shunt R19 (nH), absente de la fiche"); s.set_ylabel("A"); s.set_title("Le paramètre le plus sensible : l'inductance du shunt"); s.grid(alpha=.2); s.legend(fontsize=9, loc="lower right")
f.tight_layout(); f.savefig(ICI / "figures/pic_allumage.png")
