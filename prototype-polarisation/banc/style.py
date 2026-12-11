"""Style matplotlib sombre, repris de la skill `oscillogrammes` (oscillo.py).

Mode sombre par défaut pour toutes les figures du banc.
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

CYCLE = ["#ff6b6b", "#51cf66", "#4dabf7", "#ffa94d", "#cc8fff",
         "#4ecdc4", "#ffd43b", "#f783ac"]
FOND, PAPIER, ENCRE, TRAIT = "#14171b", "#1b1f25", "#e8eaed", "#9aa4b0"
ROUGE, VERT, BLEU, ORANGE, VIOLET, CYAN, JAUNE, ROSE = CYCLE

plt.rcParams.update({
    "figure.facecolor": FOND, "savefig.facecolor": FOND,
    "axes.facecolor": PAPIER, "axes.edgecolor": TRAIT,
    "axes.labelcolor": ENCRE, "axes.titlecolor": ENCRE,
    "text.color": ENCRE, "xtick.color": TRAIT, "ytick.color": TRAIT,
    "grid.color": TRAIT, "grid.alpha": 0.25, "figure.edgecolor": FOND,
    "legend.facecolor": PAPIER, "legend.edgecolor": TRAIT,
    "legend.framealpha": .88, "legend.labelcolor": ENCRE,
    "axes.prop_cycle": plt.cycler(color=CYCLE),
    "font.size": 10, "axes.titlesize": 11, "figure.dpi": 110,
})
