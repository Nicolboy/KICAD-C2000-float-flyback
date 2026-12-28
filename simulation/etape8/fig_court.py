from court import *; import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.style.use("dark_background"); B, O, J, R, GR, V = "#338ced", "#e76624", "#fbb315", "#eb6263", "#9c9c9c", "#3fb27f"
f, a = plt.subplots(2, 2, figsize=(15, 9), dpi=130); (p, q), (r, s) = a; us = lambda t: (t - TC) * 1e6
t, g, v = charge("sans_prot"); p.plot(us(t), g("i(Lm)"), color=R, lw=1.4, label="cœur qui sature (modèle de la fiche)"); t, g, v = charge("sans_prot_lineaire"); p.plot(us(t), g("i(Lm)"), color=GR, lw=1.2, label="self supposée linéaire"); t, g, v = charge("15V_bride"); p.plot(us(t), g("i(Lm)"), color=B, lw=1.4, label="avec la protection de la carte")
p.axhline(13.4, color=J, ls=":", lw=1); p.text(-18, 14.2, "début de saturation, 13,4 A", color=J, fontsize=9); p.set_xlim(-20, 138); p.set_title("15 V : à quoi sert la protection"); p.legend(loc="upper left", fontsize=9)
for k, c, n_ in (("25V_bride_seuil_haut", B, "25 V"), ("15V_bride_seuil_haut", V, "15 V"), ("11V_bride_seuil_haut", O, "11 V")):
    t, g, v = charge(k); y = g("v(isns)") / .11; dep = t[(g("v(lebl)") > .5) & (y > .5)]; i = np.floor((t - TC) / T).astype(int); ok = g("v(lebl)") > .5
    cy = range(i.min(), i.max()); xx, yy = [], []
    for j in cy:
        m = ok & (i == j)
        if m.any(): xx.append(j * 5); yy.append(y[m].max())
    q.plot(xx, yy, color=c, lw=1.4, marker=".", ms=4, label=n_)
q.axhspan(7.95, 8.91, color=R, alpha=.2, lw=0); q.axhline(8.43, color=R, ls="--", lw=1); q.text(100, 9.05, "seuil : 8,43 A, de 7,95 à 8,91 avec les tolérances", color=R, fontsize=9); q.set_xlim(-20, 275); q.set_ylim(3, 10.5); q.set_title("Crête vue par la protection, consigne à sa borne de 8,1 A"); q.legend(loc="lower right", fontsize=9)
t, g, v = charge("25V_bride"); r.plot(us(t), g("i(Lcc)"), color=O, lw=1.6, label="court-circuit au ras du connecteur (5 mΩ)"); t2, g2, _ = charge("25V_bride_cable"); r.plot(us(t2), g2("i(Lcc)"), color=B, lw=1.6, label="au bout de 0,5 m de câble (15 mΩ, 0,5 µH)")
r.axhline(320, color=R, ls="--", lw=1); r.text(45, 326, "Q5 : 320 A max en impulsion (fiche)", color=R, fontsize=9); r.set_xlim(-5, 100); r.set_ylim(-15, 400); r.set_title("Courant dans le court-circuit : les 660 µF se vident d'abord"); r.legend(loc="center right", fontsize=9)
t, g, v = charge("25V_bride")
z = 44.2e-6 + TC; m = (t > z) & (t < z + 1.7e-6); s.plot(us(t[m]), g("i(Vsh)")[m], color=GR, lw=1, label="courant du shunt (A)"); s.plot(us(t[m]), g("v(isns)")[m] / .11, color=B, lw=1.6, label="courant vu par l'ampli U14 (A)"); s.axhline(8.43, color=R, ls="--", lw=1)
y = g("v(lebl)")[m]; s.fill_between(us(t[m]), 0, 10, where=y < .5, color="w", alpha=.08, lw=0); s.plot(us(t[m]), g("v(drv)")[m] * 1.2 - 2, color=J, lw=1.4, label="commande de Q1"); s.set_ylim(-2.3, 10); s.set_title("Le cycle qui dépasse (25 V) : zone claire = mesure masquée"); s.legend(loc="lower right", fontsize=9)
for x, y in ((p, "courant magnétisant (A)"), (q, "crête à chaque cycle, après masquage (A)"), (r, "courant de sortie (A)"), (s, "A")): x.grid(alpha=.2); x.set_xlabel("µs après le court-circuit"); x.set_ylabel(y)
f.tight_layout(); f.savefig(ICI / "figures/court_circuit.png")
