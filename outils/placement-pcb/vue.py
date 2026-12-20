"""Dessin sombre d'une zone extraite par vue_extrait.py : pistes, pastilles, vias, contours, références.
Usage : vue.py zone.json image.png x0 y0 x1 y1 "titre" """
import sys, json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle

d = json.load(open(sys.argv[1])); x0, y0, x1, y1 = (float(v) for v in sys.argv[3:7])
fig, ax = plt.subplots(figsize=(16, 16 * (y1 - y0) / (x1 - x0) + .6), dpi=130)
fig.patch.set_facecolor("#16181c"); ax.set_facecolor("#16181c")
for c in d["corps"]:
    ax.add_patch(Rectangle((c[0], c[1]), c[2] - c[0], c[3] - c[1], fill=False, ec="#5a5f6a", lw=.6, ls=":"))
for p in d["pads"]:
    ax.add_patch(Rectangle((p[0], p[1]), p[2] - p[0], p[3] - p[1], color="#3d6fa5", alpha=.9))
for t in d["tracks"]:
    col = "#4a90d9" if t[5] == "B.Cu" else ("#d98c3a" if "In" in t[5] else "#c84a4a")
    ax.plot([t[0], t[2]], [t[1], t[3]], color=col, lw=t[4] * 72 / 25.4 * fig.dpi / 130 * 16 / (x1 - x0) * 4.5, solid_capstyle="round")
for v in d["vias"]:
    ax.add_patch(Circle((v[0], v[1]), .3, color="#8bc78b")); ax.add_patch(Circle((v[0], v[1]), .15, color="#16181c"))
for r in d["refs"]:
    ax.add_patch(Rectangle((r[0], r[1]), r[2] - r[0], r[3] - r[1], fill=False, ec="#e8e3a0", lw=.5))
    ax.text((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, r[4], color="#f2ecb0", ha="center", va="center", fontsize=9, family="monospace")
ax.set_xlim(x0, x1); ax.set_ylim(y1, y0); ax.set_aspect("equal")
ax.tick_params(colors="#888"); [s.set_color("#444") for s in ax.spines.values()]
ax.set_title(sys.argv[7] if len(sys.argv) > 7 else "", color="#ddd")
plt.tight_layout(); plt.savefig(sys.argv[2], facecolor=fig.get_facecolor())
