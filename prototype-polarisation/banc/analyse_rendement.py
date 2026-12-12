"""Où se perd l'énergie à chaque période, et quel instant de commutation la minimise.

Entrée : les quatre formes d'onde du drain de l'étalonnage du 11/12/2026
(mesures/etalonnage-20261211-2027, rail primaire 5 V, charge 142 kΩ).
Sorties dans etude-rendement/ :
  - rallumage.png : la résonance du drain et l'instant où Q1 se rallume ;
  - pertes-modele.png : bilan des pertes par période en fonction de la fréquence
    de découpage, à 80 V, pour la charge de 142 kΩ et celle de 37 kΩ.

Le bilan n'emploie que des grandeurs mesurées sur ces captures (fréquence et
amortissement de la résonance, capacité équivalente du drain) et deux valeurs
de fiche (DCR du LPR6235-253LMR, max). Rds(on) et Qg de Q1 ne sont pas lus sur
une fiche : SUPPOSÉS 0,1 Ω et 2,5 nC.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import find_peaks

sys.path.insert(0, str(Path(__file__).parent))
import style  # noqa: E402,F401  (mode sombre)
from style import BLEU, ENCRE, JAUNE, ORANGE, ROUGE, TRAIT, VERT, VIOLET  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
SOURCE = RACINE / "mesures" / "etalonnage-20261211-2027"
SORTIE = RACINE / "etude-rendement"

LP = 25e-6            # inductance primaire
N = 10                # rapport de transformation
VF = 0.7              # BAS20
R1 = 0.74 + 0.10      # DCR primaire max (fiche) + Rds(on) supposé
R2 = 13.7             # DCR secondaire max (fiche)
E_GRILLE = 2.5e-9 * 5 # Qg x Vgs : Qg SUPPOSÉ 2,5 nC (fiche IRLML0060 non lue)
VPRIM = 5.0


def periodes(t, v):
    """Indices (début, fin) de chaque conduction (drain < 0,3 V pendant ≥ 400 ns)."""
    bas = v < 0.3
    bords = np.nonzero(np.diff(bas.astype(int)))[0] + 1
    segs, debut = [], (0 if bas[0] else None)
    for i in bords:
        if bas[i]:
            debut = i
        elif debut is not None:
            if i - debut >= 40:
                segs.append((debut, i))
            debut = None
    return segs


def resonance(t, v, vprim):
    """Fréquence, amortissement et énergies d'une période complète."""
    dt = t[1] - t[0]
    segs = periodes(t, v)
    fin_on, debut_suiv = segs[1][1], segs[2][0]
    w = v[fin_on:debut_suiv]
    plateau = float(np.median(w[10:40]))
    k0 = int(np.nonzero(w < plateau - 1.0)[0][0])
    r = w[k0:] - vprim
    cretes, _ = find_peaks(r, distance=60)
    creux, _ = find_peaks(-r, distance=60)
    ext = np.sort(np.r_[cretes, creux])
    ext = ext[ext > 5]
    f = 1 / (2 * np.mean(np.diff(ext)) * dt)
    # amortissement : régression sur les sommets seuls (les creux sont écrêtés
    # par la diode de Q1 au début), en sautant le premier
    # demi-crête à crête par période de résonance, à partir de la deuxième
    n_p = int(round(1 / (f * dt)))
    fen = [r[i:i + n_p] for i in range(n_p, len(r) - n_p, n_p)]
    demi = np.array([(x.max() - x.min()) / 2 for x in fen])
    tc = (np.arange(len(demi)) + 1.5) * n_p * dt
    pente = np.polyfit(tc, np.log(demi), 1)[0]            # -pi f / Q
    q = -np.pi * f / pente
    amp = np.abs(r[ext])
    c = 1 / ((2 * np.pi * f) ** 2 * LP)
    return dict(dt=dt, w=w, k0=k0, plateau=plateau, f=f, q=q, c=c, v_on=float(w[-3]),
                creux1=float(np.min(r[:int(1.2 / (f * dt))]) + vprim),
                env_fin=float(amp[-1]), fin_on=fin_on, debut_suiv=debut_suiv)


def bilan(p_out, t_per, vout, c, f_res, q, cas):
    """Pertes par période (J) pour une puissance et une période données.

    cas = 'vallee' : rallumage au creux de la résonance ;
          'crete'  : rallumage à son sommet (pire cas).
    Renvoie None si la période est trop courte (fin de démagnétisation après
    le rallumage : conduction continue, hors du modèle DCM).
    """
    e_sortie = p_out * t_per / (1 - VF / (vout + VF))
    di = np.sqrt(2 * e_sortie / LP)
    ton = LP * di / VPRIM
    tdem = ton * VPRIM * N / (vout + VF)
    t_res = t_per - ton - tdem
    if t_res < 0.5 / f_res:
        return None
    a0 = (vout + VF) / N                                  # amplitude initiale de la résonance
    amorti = np.exp(-np.pi * f_res * t_res / q)
    a = a0 * amorti
    e_res = 0.5 * c * a0 ** 2 * (1 - amorti ** 2)         # dissipée dans l'amortissement
    v_on = VPRIM - a if cas == "vallee" else VPRIM + a
    e_on = 0.5 * c * max(v_on, 0.0) ** 2                  # nulle si la diode de Q1 conduit
    e_cond = di ** 2 / 3 * (ton * R1 + tdem * R2 / N ** 2)
    e_diode = e_sortie * VF / (vout + VF)
    return dict(di=di, ton=ton, e_res=e_res, e_on=e_on, e_cond=e_cond, e_diode=e_diode,
                e_grille=E_GRILLE, pertes=e_res + e_on + e_cond + e_diode + E_GRILLE,
                utile=p_out * t_per)


def main():
    SORTIE.mkdir(exist_ok=True)
    res = json.loads((SOURCE / "resultats.json").read_text(encoding="utf-8"))
    brut = np.load(SOURCE / "brut.npz")
    mesures = []
    for k, p in enumerate(res["paliers"]):
        m = resonance(brut[f"p{k}_t"], brut[f"p{k}_drain"], p["vin"])
        m.update(d=p["d"], vin=p["vin"], vout=p["vout_mm"])
        mesures.append(m)
        print(f"D {p['d']:5.1%}  VOUT {p['vout_mm']:5.1f} V  résonance {m['f']/1e6:.3f} MHz  "
              f"Q {m['q']:4.0f}  C {m['c']*1e12:4.0f} pF  1er creux {m['creux1']:+.2f} V  "
              f"V au rallumage {m['v_on']:.2f} V (creux {p['vin']-m['env_fin']:.2f}, "
              f"sommet {p['vin']+m['env_fin']:.2f})")

    # --- figure 1 : la résonance et l'instant du rallumage
    fig, axs = plt.subplots(len(mesures), 1, figsize=(9.5, 7.6), sharex=True)
    for ax, m, coul in zip(axs, mesures, [BLEU, VERT, ORANGE, VIOLET]):
        w, dt = m["w"], m["dt"]
        x = (np.arange(len(w)) - len(w)) * dt * 1e6
        ax.plot(x, w, color=coul, lw=1.1)
        ax.axhline(m["vin"], color=TRAIT, lw=.7, ls="--")
        ax.axhline(0, color=TRAIT, lw=.5)
        ax.plot(x[-3], m["v_on"], "o", color=ROUGE, ms=6, zorder=5)
        e_on = 0.5 * m["c"] * m["v_on"] ** 2
        e_res = 0.5 * m["c"] * (m["plateau"] - m["vin"]) ** 2
        ax.text(0.995, 0.92, f"D = {m['d']:.1%}, VOUT = {m['vout']:.0f} V\n"
                f"énergie de la résonance {e_res*1e9:.0f} nJ, "
                f"perdue au rallumage ½CV² = {e_on*1e9:.0f} nJ",
                transform=ax.transAxes, ha="right", va="top", fontsize=8.5, color=ENCRE)
        ax.set_ylim(-1.5, 16.5)
        ax.set_ylabel("drain (V)")
        ax.grid(True)
    qs = [m["q"] for m in mesures]
    fr = [m["f"] / 1e6 for m in mesures]
    axs[0].set_title(f"Drain de Q1 après la conduction : démagnétisation, résonance "
                     f"({min(fr):.2f} à {max(fr):.2f} MHz, Q = {min(qs):.0f} à {max(qs):.0f}), "
                     "rallumage (point rouge)", fontsize=10)
    axs[-1].set_xlabel("temps avant le rallumage (µs)")
    fig.tight_layout()
    fig.savefig(SORTIE / "rallumage.png")
    plt.close(fig)

    # --- figure 2 : bilan en fonction de la fréquence de découpage
    c = float(np.median([m["c"] for m in mesures]))
    f_res = float(np.median([m["f"] for m in mesures]))
    q = float(np.median([m["q"] for m in mesures]))
    vout = 80.0
    fsw = np.geomspace(5e3, 300e3, 400)
    fig, axs = plt.subplots(1, 2, figsize=(11, 5.3), sharey=True)
    synthese = {}
    for ax, (nom, r) in zip(axs, [("142 kΩ (sans charge ajoutée)", 142e3),
                                  ("37 kΩ (50 kΩ ajoutés)", 37e3)]):
        p_out = vout ** 2 / r
        courbes = {}
        for cas in ("vallee", "crete"):
            lig = [bilan(p_out, 1 / f, vout, c, f_res, q, cas) for f in fsw]
            courbes[cas] = lig
        ok = np.array([b is not None for b in courbes["vallee"]])
        perte = lambda cas, cle: np.array([b[cle] / b["utile"] * 100 if b else np.nan
                                           for b in courbes[cas]])
        tot_v, tot_c = perte("vallee", "pertes"), perte("crete", "pertes")
        ax.fill_between(fsw / 1e3, tot_v, tot_c, color=ROUGE, alpha=.25,
                        label="total : rallumage entre creux et sommet")
        ax.plot(fsw / 1e3, tot_v, color=ROUGE, lw=1.6, label="total, rallumage au creux")
        ax.plot(fsw / 1e3, perte("vallee", "e_res"), color=VIOLET, lw=1.1,
                label="résonance amortie")
        ax.plot(fsw / 1e3, perte("vallee", "e_on"), color=JAUNE, lw=1.1,
                label="½CV² au rallumage (creux)")
        ax.plot(fsw / 1e3, perte("vallee", "e_cond"), color=BLEU, lw=1.1,
                label="conduction (enroulements, Q1)")
        ax.plot(fsw / 1e3, perte("vallee", "e_diode"), color=VERT, lw=1.1, label="diode BAS20")
        ax.plot(fsw / 1e3, perte("vallee", "e_grille"), color=TRAIT, lw=1.1, ls="--",
                label="grille de Q1 (Qg supposé 2,5 nC)")
        i_min = int(np.nanargmin(tot_v))
        b100 = bilan(p_out, 1e-5, vout, c, f_res, q, "vallee")
        b100c = bilan(p_out, 1e-5, vout, c, f_res, q, "crete")
        bopt = courbes["vallee"][i_min]
        ax.axvline(100, color=TRAIT, ls=":", lw=1)
        ax.plot(fsw[i_min] / 1e3, tot_v[i_min], "o", color=ENCRE, ms=6)
        ax.annotate(f"optimum {fsw[i_min]/1e3:.0f} kHz\nΔI = {bopt['di']*1e3:.0f} mA, "
                    f"t_on = {bopt['ton']*1e6:.1f} µs\npertes {tot_v[i_min]:.1f} %",
                    (fsw[i_min] / 1e3, tot_v[i_min]), xytext=(0, 34), textcoords="offset points",
                    ha="center", fontsize=8.5, color=ENCRE,
                    arrowprops=dict(arrowstyle="-", color=TRAIT))
        ax.text(104, 26.5, f"aujourd'hui\n100 kHz : {b100['pertes']/b100['utile']*100:.1f} à "
                f"{b100c['pertes']/b100c['utile']*100:.1f} %", fontsize=8.5, color=TRAIT, va="bottom")
        ax.set_xscale("log")
        ax.set_xlim(5, 300)
        ax.set_ylim(0, 30)
        ax.set_title(f"VOUT 80 V, {nom} : {p_out*1e3:.0f} mW")
        ax.set_xlabel("fréquence de découpage (kHz)")
        ax.grid(True, which="both")
        synthese[nom] = dict(p_out_mW=p_out * 1e3,
                             pertes_100k_pct=[b100["pertes"] / b100["utile"] * 100,
                                              b100c["pertes"] / b100c["utile"] * 100],
                             f_opt_kHz=fsw[i_min] / 1e3, di_opt_mA=bopt["di"] * 1e3,
                             ton_opt_us=bopt["ton"] * 1e6, pertes_opt_pct=tot_v[i_min],
                             f_max_dcm_kHz=float(fsw[ok][-1] / 1e3))
    axs[0].set_ylabel("pertes / puissance de sortie (%)")
    h, l = axs[1].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=4, fontsize=8.5, frameon=False)
    fig.suptitle("Modèle de pertes par période, paramètres de résonance mesurés "
                 f"(C = {c*1e12:.0f} pF, {f_res/1e6:.2f} MHz, Q = {q:.0f}) ; Qg et Rds(on) de Q1 supposés",
                 fontsize=10)
    fig.tight_layout(rect=(0, 0.1, 1, 1))
    fig.savefig(SORTIE / "pertes-modele.png")
    plt.close(fig)

    synthese["parametres"] = dict(c_pF=c * 1e12, f_res_MHz=f_res / 1e6, q=q, r1=R1, r2=R2,
                                  source=SOURCE.name)
    (SORTIE / "synthese.json").write_text(json.dumps(synthese, indent=2, ensure_ascii=False),
                                          encoding="utf-8")
    print(json.dumps(synthese, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
