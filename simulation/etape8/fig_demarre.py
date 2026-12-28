from mes_demarre import *; import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.style.use("dark_background"); B, O, J, R, GR, V = "#338ced", "#e76624", "#fbb315", "#eb6263", "#9c9c9c", "#3fb27f"
f, (p, q, r) = plt.subplots(1, 3, figsize=(17, 5.4), dpi=130)
for k, c, l in (("15V", B, "15 V"), ("11V", V, "11 V"), ("11V_pire", O, "11 V, pires tolérances"), ("25V_pire", J, "25 V, pires tolérances"), ("11V_froid", GR, "11 V, filament froid (1,4 Ω)")):
    z = charge(k); x = z["t"] * 1e3; p.plot(x, z["vout"], color=c, lw=1.6, label=l); q.plot(x, z["isns"], color=c, lw=.9, label=l); r.plot(x, z["im"], color=c, lw=.9, label=l)
    for d_ in z["defaut"]: q.plot(d_ * 1e3, 8.43, "v", color=R, ms=9)
z = charge("15V"); p.plot(z["t"] * 1e3, z["ref"] / (2.66368388 / 12.6), color="w", ls=":", lw=1.2, label="consigne du C2000")
q.axhspan(7.95, 8.91, color=R, alpha=.18, lw=0); q.axhline(8.43, color=R, ls="--", lw=1); q.text(.1, 9.05, "protection : 8,43 A, de 7,95 à 8,91 avec les tolérances", color=R, fontsize=9); r.axhline(13.4, color=J, ls=":", lw=1); r.text(.1, 12.7, "début de saturation 13,4 A", color=J, fontsize=9)
for ax, ti, y, m in ((p, "Tension de sortie", "V", 14), (q, "Crête vue par la protection, à chaque cycle", "A", 14), (r, "Crête du courant de la self", "A", 14)): ax.set_title(ti); ax.set_xlabel("ms"); ax.set_ylabel(y); ax.grid(alpha=.2); ax.set_xlim(0, 8); ax.set_ylim(0, m)
p.legend(fontsize=9, loc="lower right"); f.tight_layout(); f.savefig(ICI / "figures/demarrage.png")
