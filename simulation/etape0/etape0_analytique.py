"""Étape 0 du plan de simulation (doc/plan-simulation-comparaison-regulation.md).

Partie NON bloquée par les arbitrages du §9 :
  A. carte des modes (DCM/CCM, D, Ipk, Ival) sur la grille du §3 ;
  B. frontière DCM/CCM pendant la montée progressive de Vout ;
  C. procédé petit signal du VMC (commande -> Vout) sur la grille ;
  D. chaîne de mesure de Vout : retards, phase, quantification ;
  E. table des constantes de temps -> pas maximal de simulation ;
  F. valeurs attendues de chaque ajout de l'étape 4.

Aucune simulation SPICE : uniquement des formules fermées. Chaque formule
est écrite dans le compte rendu (README.md, même dossier).
Sorties : etape0_grille.csv, etape0_resultats.json, figures sur fond sombre.
"""

import csv
import json
import math
import pathlib

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ICI = pathlib.Path(__file__).resolve().parent

# ---------------------------------------------------------------- prémisses
# Source de chaque valeur : plan §2 (sourcé) ou POSÉ.
L = 10e-6            # MSD1514-103ME, p.2
FSW = 200e3          # spec
T = 1 / FSW
C_OUT = 2 * 330e-6   # 2 x 16SVPG330M
ESR_1 = 6.5e-3       # max par condensateur
ESR_MAX = ESR_1 / 2  # deux en parallèle
ESR_MIN = ESR_MAX / 2  # balayage 0,5x (POSÉ)
ETA = 0.85           # POSÉ
L_LK = 0.40e-6       # fuite typ, MSD1514 p.2
C_NODE = 2e-9        # POSÉ
VBR_CLAMP = (47.8, 52.8)   # SMCJ43A vbr min/max
I_PROT = 8.43        # V_TH 0,927 V (ATL431, R31/R32 = 5,6 k/3,3 k) / 110 mV/A, netlist 2026-12-12
I_SAT = 13.4         # MSD1514 p.2, 10 %

# Résistances de conduction (pour D réel ; le rendement global reste ETA)
RDS = 5e-3           # IPD050N10N5 rds_on max à 25 °C (p.4)
R19 = 10e-3          # WSK1206, schéma
DCR = 15e-3          # MSD1514 typ (max 18 mOhm)
R_P = RDS + R19 + DCR      # chemin primaire
R_S = RDS + DCR            # chemin secondaire (Q2 + enroulement)

# Chaîne de mesure de Vout
K_DIV = 10e3 / (51e3 + 10e3)              # R13/R14
F_DIV = 1 / (2 * math.pi * (51e3 * 10e3 / 61e3) * 100e-12)  # C23 // R14
F_RC = 1 / (2 * math.pi * 100 * 1e-9)     # R15/C24
F_AMC = 120e3        # AMC0311R bw min (145 typ)
T_AMC = 3.2e-6       # AMC0311R tpd max (2,9 typ), p.14 tbl 6.14
VREFIN = 3.3         # POSÉ pour la carte 1 : le schéma ACTUEL met REFIN à GND_CTRL
                     # (U7, U9, U11, U22), hors de VREFIN min = 2,7 V (p.4 tbl 6.3)
G_AMC = VREFIN / 2.56            # amc0311r.yaml, formule p.13 / p.4
K_FB = K_DIV * G_AMC             # V(VOUT_FBACK) / V(Vout)
VFSR = (0.077, 2.25)             # plage pleine échelle INP, p.4 tbl 6.3
ADC_LSB = 3.3 / 4096             # POSÉ : 12 bits, VREFHI = 3,3 V
T_DIG = (1.0 * T, 1.5 * T)       # POSÉ, balayé
MEP_MAX = 310e-12                # F28P550 HRPWM, SPRSP85D p.174
EPWMCLK = 150e6                  # p.100

# Chaîne de courant (PCMC)
GAIN_I = R19 * 11.0              # V/A au comparateur : 1 + R29/R28 = 1 + 10 k/1 k, netlist 2026-12-12
T_TRIP = 46e-9 + 20e-9 + 15e-9 + 23e-9 + 20e-9   # §2.2, = 124 ns
SE = 0.63e6                      # A/s, Se = m2/2 au coin 11 V / 12,6 V (§4.6)
V_REF_CONS = 2.5                 # amplitude du PWM de consigne : tampon sur la réf. ATL431 (§9 point 10)
F_CONS = FSW                     # PWM de consigne à fsw, synchronisé (§2.3)
FP_RCRC = (5e3, 20e3)            # POSÉ : pôle de chaque cellule du RC-RC passif, cellules égales

GRILLE = [("parallèle", 2.1, v) for v in (5.5, 6.3)] + \
         [("série", 8.4, v) for v in (5.5, 9.0, 12.6)]
VINS = (11.0, 15.0, 20.0, 25.0)
POINTS_REGLAGE = {"R1": (15.0, 8.4, 12.6), "R2": (25.0, 8.4, 5.5)}


# ------------------------------------------------------------- A. les modes
def point(vin, r, vout):
    """Mode, D et courants d'un point. Pin = Pout / ETA (POSÉ).
    CCM : bilan volt-seconde avec chutes résistives, résolu par itération :
        D (Vin - Ip Rp) = (1 - D)(Vout + Is Rs)
    DCM : énergie par cycle Pin / f = ½ L Ipk²."""
    pout = vout ** 2 / r
    pin = pout / ETA
    iin = pin / vin
    iout = vout / r
    d = vout / (vin + vout)
    for _ in range(50):
        ip = iin / d
        is_ = iout / (1 - d)
        d_new = (vout + is_ * R_S) / ((vin - ip * R_P) + (vout + is_ * R_S))
        if abs(d_new - d) < 1e-9:
            break
        d = d_new
    ip = iin / d
    di = (vin - ip * R_P) * d * T / L
    ipk, ival = ip + di / 2, ip - di / 2
    d_ideal = vout / (vin + vout)
    if ival > 0:
        mode = "CCM"
    else:
        mode = "DCM"
        ipk = math.sqrt(2 * pin / (L * FSW))
        d = ipk * L / (vin * T)
        ival = 0.0
    # frontière : puissance d'entrée au mode critique
    db = d_ideal
    pin_b = 0.5 * L * FSW * (vin * db * T / L) ** 2
    return dict(vin=vin, r=r, vout=vout, pout=pout, pin=pin, mode=mode,
                d_ideal=d_ideal, d=d, ipk=ipk, ival=ival,
                ratio_frontiere=pin / pin_b,
                pente_obligatoire=(mode == "CCM" and d > 0.5))


def frontiere_vout(vin, r):
    """Vout où la charge résistive passe la frontière DCM/CCM (montée)."""
    lo, hi = 0.01, 30.0
    f = lambda vo: (vo ** 2 / r / ETA) - 0.5 * L * FSW * (vin * (vo / (vin + vo)) * T / L) ** 2
    if f(hi) < 0:
        return None
    for _ in range(80):
        mid = (lo + hi) / 2
        if f(mid) > 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def vout_min_pcmc(vin, r, t_min):
    """Vout en dessous duquel la conduction demandée (D·T) passe sous t_min :
    le PCMC ne peut plus réguler sans sauter de cycles (montée progressive)."""
    lo, hi = 0.001, 13.0
    if point(vin, r, hi)["d"] * T < t_min:
        return None
    for _ in range(80):
        mid = (lo + hi) / 2
        if point(vin, r, mid)["d"] * T < t_min:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# --------------------------------------------- C. procédé VMC petit signal
def procede_vmc(p, esr=ESR_MAX):
    """Commande (rapport cyclique) -> Vout, flyback 1:1, charge R.
    CCM : Gd0 = Vin/(1-D)², double pôle f0, zéro RHP, zéro d'ESR.
          amortissement : a1 = Le/R + C (Rle + ESR), Le = L/(1-D)²,
          Rle = (D Rp + (1-D) Rs)/(1-D)² (approximation du 1er ordre).
    DCM : Gd0 = Vout/D, pôle unique 2/(R C), zéro d'ESR.
          (pôle et zéro RHP vers fsw négligés en DCM.)"""
    d, vin, vout, r = p["d"], p["vin"], p["vout"], p["r"]
    out = dict(f_esr=1 / (2 * math.pi * esr * C_OUT))
    if p["mode"] == "CCM":
        le = L / (1 - d) ** 2
        rle = (d * R_P + (1 - d) * R_S) / (1 - d) ** 2
        w0 = 1 / math.sqrt(le * C_OUT)
        a1 = le / r + C_OUT * (rle + esr)
        q = 1 / (w0 * a1)
        out.update(gd0=vin / (1 - d) ** 2, f0=w0 / (2 * math.pi), q=q,
                   f_rhp=(1 - d) ** 2 * r / (d * L) / (2 * math.pi), f_p=None)
    else:
        out.update(gd0=vout / d, f0=None, q=None, f_rhp=None,
                   f_p=2 / (r * C_OUT) / (2 * math.pi))
    return out


def h_vmc(f, p, pr, esr=ESR_MAX):
    s = 2j * math.pi * f
    z_esr = 1 + s * esr * C_OUT
    if p["mode"] == "CCM":
        w0 = 2 * math.pi * pr["f0"]
        wz = 2 * math.pi * pr["f_rhp"]
        return pr["gd0"] * (1 - s / wz) * z_esr / (1 + s / (pr["q"] * w0) + (s / w0) ** 2)
    wp = 2 * math.pi * pr["f_p"]
    return pr["gd0"] * z_esr / (1 + s / wp)


def h_mesure(f, t_dig):
    """Vout -> mot ADC : diviseur, AMC (pôle + retard), RC, retard numérique."""
    s = 2j * math.pi * f
    return (K_FB / (1 + s / (2 * math.pi * F_DIV)) / (1 + s / (2 * math.pi * F_AMC))
            / (1 + s / (2 * math.pi * F_RC)) * np.exp(-s * (T_AMC + t_dig)))


def retard_phase_deg(fc, t_dig):
    """Phase perdue par la chaîne de mesure et le numérique à fc."""
    return (360 * fc * (T_AMC + t_dig)
            + math.degrees(math.atan(fc / F_DIV) + math.atan(fc / F_AMC)
                           + math.atan(fc / F_RC)))


def fc_max_vmc(p, pr, budget_deg=30.0):
    """fc indicative : min(fRHP/5, fsw/10, fc où la chaîne coûte budget_deg).
    Règles de l'art POSÉES, pas une conception de correcteur."""
    lim = [FSW / 10]
    if pr["f_rhp"]:
        lim.append(pr["f_rhp"] / 5)
    lo, hi = 1.0, FSW
    for _ in range(60):
        mid = math.sqrt(lo * hi)
        if retard_phase_deg(mid, T_DIG[1]) > budget_deg:
            hi = mid
        else:
            lo = mid
    lim.append(lo)
    return min(lim), lo


# ------------------------------------------------------------------ figures
def style():
    plt.style.use("dark_background")
    plt.rcParams.update({"axes.grid": True, "grid.alpha": 0.25,
                         "figure.dpi": 130, "font.size": 9})


def fig_modes(res):
    style()
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
    vin = np.linspace(11, 25, 141)
    vo = np.linspace(0.3, 13, 128)
    for ax, (cab, r) in zip(axs, (("parallèle", 2.1), ("série", 8.4))):
        M = np.zeros((len(vo), len(vin)))
        IPK = np.zeros_like(M)
        for j, v in enumerate(vin):
            for i, o in enumerate(vo):
                pt = point(v, r, o)
                M[i, j] = 1 if pt["mode"] == "CCM" else 0
                IPK[i, j] = pt["ipk"]
        ax.contourf(vin, vo, M, levels=[-0.5, 0.5, 1.5],
                    colors=["#1f4e79", "#7a3b1f"], alpha=0.75)
        cs = ax.contour(vin, vo, IPK, levels=[2, 4, 6, I_PROT],
                        colors=["#bbbbbb"] * 3 + ["#ff5555"], linewidths=0.9)
        ax.clabel(cs, fmt=lambda x: f"Ipk {x:.2g} A", fontsize=7)
        ax.plot(vin, vin, "--", color="#ffd54f", lw=1, label="D = 0,5 (Vout = Vin)")
        fb = [frontiere_vout(v, r) for v in vin]
        ax.plot(vin, fb, color="#4fc3f7", lw=1.6, label="frontière DCM/CCM")
        for pt in res:
            if pt["r"] == r:
                ax.plot(pt["vin"], pt["vout"], "o",
                        color="#ffffff" if pt["mode"] == "CCM" else "#4fc3f7", ms=5)
        for nom, (v, rr, o) in POINTS_REGLAGE.items():
            if rr == r:
                ax.annotate(nom, (v, o), xytext=(5, 5), textcoords="offset points",
                            color="#ffd54f", fontsize=9, weight="bold")
        ax.set_title(f"Câblage {cab}, R = {r} Ω (bleu DCM, brun CCM)")
        ax.set_xlabel("Vin (V)")
        ax.set_ylim(0, 13)
    axs[0].set_ylabel("Vout (V)")
    axs[1].legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(ICI / "etape0_carte_modes.png")
    plt.close(fig)


def fig_bode(res_pts):
    style()
    f = np.logspace(1, math.log10(FSW / 2), 600)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 6.4), sharex=True)
    for nom, p, coul in res_pts:
        pr = procede_vmc(p)
        for t_dig, ls in ((T_DIG[0], "-"), (T_DIG[1], ":")):
            h = h_vmc(f, p, pr) * h_mesure(f, t_dig)
            lab = f"{nom} ({p['mode']}), retard num. {t_dig / T:.1f} T"
            a1.semilogx(f, 20 * np.log10(abs(h)), ls, color=coul, lw=1.2, label=lab)
            a2.semilogx(f, np.unwrap(np.angle(h)) * 180 / math.pi, ls, color=coul, lw=1.2)
    a1.set_ylabel("|Vout_ADC / D| (dB)")
    a2.set_ylabel("phase (°)")
    a2.set_xlabel("fréquence (Hz)")
    a1.legend(fontsize=7)
    a1.set_title("VMC : rapport cyclique -> mesure de Vout (procédé + chaîne, sans correcteur)")
    fig.tight_layout()
    fig.savefig(ICI / "etape0_bode_vmc.png")
    plt.close(fig)


# -------------------------------------------------------------------- main
def main():
    res = [point(v, r, o) for (cab, r, o) in GRILLE for v in VINS]
    for p in res:
        p["cablage"] = "parallèle" if p["r"] == 2.1 else "série"
        pr = procede_vmc(p)
        p.update({k: pr[k] for k in ("gd0", "f0", "q", "f_rhp", "f_p", "f_esr")})
        p["fc_max_vmc"], p["fc_chaine_30deg"] = fc_max_vmc(p, pr)
        p["dvout_hrpwm_mV"] = pr["gd0"] * MEP_MAX / T * 1e3
        p["dvout_pwm_brut_mV"] = pr["gd0"] * (1 / EPWMCLK) / T * 1e3
        p["ovs_pcmc_A"] = (p["vin"] / L) * T_TRIP

    reglage = {}
    for nom, (v, r, o) in POINTS_REGLAGE.items():
        p = point(v, r, o)
        pr = procede_vmc(p)
        p.update(pr)
        p["fc_max_vmc"], p["fc_chaine_30deg"] = fc_max_vmc(p, pr)
        reglage[nom] = p

    frontieres = {f"{cab}_{v:g}V": frontiere_vout(v, r)
                  for (cab, r) in (("parallèle", 2.1), ("série", 8.4)) for v in VINS}

    plancher_pcmc = {f"{cab}_{v:g}V_tmin{int(tm * 1e9)}ns": vout_min_pcmc(v, r, tm)
                     for (cab, r) in (("parallèle", 2.1), ("série", 8.4))
                     for v in VINS for tm in (150e-9 + T_TRIP, 250e-9 + T_TRIP)}

    vout_lsb_adc = ADC_LSB / K_FB
    # Pleine échelle de consigne : le courant de protection plus la rampe au t_on
    # le plus long de la grille (gendarme, révision 4, P1)
    ton_max = max(p["d"] for p in res) * T
    v_fs = I_PROT * GAIN_I + SE * GAIN_I * ton_max
    # Linéarité basse : marge de 150 mV du tampon de sortie, éq. (2) p.20 :
    # VINP,min = 150 mV x VClipping / VREFIN (0,077 V de la p.4 vaut pour REFIN = 5 V)
    vinp_min = 0.150 * 2.56 / VREFIN
    lin = (vinp_min / K_DIV, VFSR[1] / K_DIV)

    # E. constantes de temps
    tau = {
        "résonance fuite / C_nœud (période)": 2 * math.pi * math.sqrt(L_LK * C_NODE),
        "résonance L / C_nœud, vallée (période)": 2 * math.pi * math.sqrt(L * C_NODE),
        "commutation Q1 (POSÉ)": 20e-9,
        "comparateur LMV7219": 20e-9,
        "ISO7710 (non vérifié)": 18.5e-9,
        "pilote UCC27517": 23e-9,
        "U14 (τ boucle fermée)": 46e-9,
        "blanking (POSÉ, min)": 150e-9,
        "période de découpage": T,
        "AMC0311R (retard)": T_AMC,
        "R·Cout parallèle": 2.1 * C_OUT,
        "R·Cout série": 8.4 * C_OUT,
    }
    pas_max = min(v for k, v in tau.items() if "période de découpage" not in k
                  and "R·Cout" not in k) / 10

    # F. valeurs attendues de l'étape 4
    r1 = reglage["R1"]
    fc_ref = 5e3   # fréquence d'évaluation commune, POSÉE en attendant les correcteurs
    p_clamp = lambda ipk, vc, vo: 0.5 * L_LK * ipk ** 2 * FSW * vc / (vc - vo)
    pire = max(res, key=lambda p: p["ipk"])
    attendu = {
        "C_nœud seule : fréquence de la vallée (Hz)": 1 / tau["résonance L / C_nœud, vallée (période)"],
        "fuite + C_nœud : fréquence de résonance à la coupure (Hz)": 1 / tau["résonance fuite / C_nœud (période)"],
        "clamp : puissance dissipée au pire Ipk, Vc = vbr_min (W)": p_clamp(pire["ipk"], VBR_CLAMP[0], pire["vout"]),
        "clamp : puissance dissipée au pire Ipk, Vc = vbr_max (W)": p_clamp(pire["ipk"], VBR_CLAMP[1], pire["vout"]),
        "perte ½·C_nœud·Vin²·f à 25 V (W)": 0.5 * C_NODE * 25 ** 2 * FSW,
        f"AMC0311R : phase à {fc_ref:g} Hz, pôle seul (°)": math.degrees(math.atan(fc_ref / F_AMC)),
        f"AMC0311R : phase à {fc_ref:g} Hz, retard 3,2 µs (°)": 360 * fc_ref * T_AMC,
        f"retard numérique 1 T : phase à {fc_ref:g} Hz (°)": 360 * fc_ref * T_DIG[0],
        f"retard numérique 1,5 T : phase à {fc_ref:g} Hz (°)": 360 * fc_ref * T_DIG[1],
        "HRPWM : pas de Vout au point R1 (mV)": procede_vmc(r1)["gd0"] * MEP_MAX / T * 1e3,
        "PWM sans HRPWM : pas de Vout au point R1 (mV)": procede_vmc(r1)["gd0"] / EPWMCLK / T * 1e3,
        "ADC : 1 LSB ramené à Vout (mV)": vout_lsb_adc * 1e3,
        "dépassement PCMC m1·t_d à 11 V (A)": 11 / L * T_TRIP,
        "dépassement PCMC m1·t_d à 25 V (A)": 25 / L * T_TRIP,
        "pleine échelle de consigne nécessaire, rampe comprise (V)": v_fs,
        "dont rampe Se·t_on,max (V)": SE * GAIN_I * ton_max,
        "t_on max de la grille (µs)": ton_max * 1e6,
        **{f"ondulation de consigne RC-RC, pôles à {fp / 1e3:g} kHz, d_ref = 0,5 (mA crête)":
           2 * v_fs / math.pi * (fp / F_CONS) ** 2 / GAIN_I * 1e3 for fp in FP_RCRC},
        **{f"retard de groupe RC-RC, pôles à {fp / 1e3:g} kHz, en BF (µs)":
           2 / (2 * math.pi * fp) * 1e6 for fp in FP_RCRC},
        **{f"phase du RC-RC à 1 kHz, pôles à {fp / 1e3:g} kHz (°)":
           2 * math.degrees(math.atan(1e3 / fp)) for fp in FP_RCRC},
        "zéro d'ESR, ESR max (Hz)": 1 / (2 * math.pi * ESR_MAX * C_OUT),
        "zéro d'ESR, 0,5 × ESR max (Hz)": 1 / (2 * math.pi * ESR_MIN * C_OUT),
    }

    with open(ICI / "etape0_grille.csv", "w", newline="", encoding="utf-8") as fh:
        cols = ["cablage", "vin", "vout", "pout", "mode", "d_ideal", "d", "ipk", "ival",
                "ratio_frontiere", "pente_obligatoire", "gd0", "f0", "q", "f_rhp", "f_p",
                "f_esr", "fc_max_vmc", "fc_chaine_30deg", "dvout_hrpwm_mV",
                "dvout_pwm_brut_mV", "ovs_pcmc_A"]
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for p in res:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v)
                        for k, v in p.items()})

    out = dict(grille=res, reglage=reglage, frontieres_vout=frontieres,
               vout_min_pcmc=plancher_pcmc,
               mesure=dict(k_div=K_DIV, f_div=F_DIV, f_rc=F_RC, g_amc=G_AMC, k_fb=K_FB,
                           vout_lsb_adc=vout_lsb_adc, vout_lineaire=lin),
               constantes_temps=tau, pas_max=pas_max, attendu_etape4=attendu)
    (ICI / "etape0_resultats.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False, default=float), encoding="utf-8")

    fig_modes(res)
    fig_bode([("R1 15 V / 12,6 V", reglage["R1"], "#ffb74d"),
              ("R2 25 V / 5,5 V", reglage["R2"], "#4fc3f7")])

    # résumé console
    print("A. Grille")
    for p in res:
        print(f"  {p['cablage']:9s} {p['vin']:4.0f} V {p['vout']:5.1f} V {p['pout']:5.1f} W "
              f"{p['mode']}  D={p['d']:.3f} (idéal {p['d_ideal']:.3f})  Ipk={p['ipk']:.2f}  "
              f"Ival={p['ival']:.2f}  Pin/Pb={p['ratio_frontiere']:.2f}"
              f"{'  PENTE' if p['pente_obligatoire'] else ''}")
    print("B. Frontière (Vout de bascule en montée) :",
          {k: round(v, 2) for k, v in frontieres.items()})
    print("B'. Vout minimal régulable en PCMC (t_on min = blanking + retard) :")
    for k, v in plancher_pcmc.items():
        print(f"   {k:28s} {v if v is None else round(v, 2)}")
    print("C. Points de réglage")
    for nom, p in reglage.items():
        print(f"  {nom}: {p['mode']} D={p['d']:.3f} Gd0={p['gd0']:.1f} "
              f"f0={p['f0']} Q={p['q']} fRHP={p['f_rhp']} fp={p['f_p']} "
              f"fESR={p['f_esr']:.0f}  fc_max={p['fc_max_vmc']:.0f} "
              f"(chaîne 30° à {p['fc_chaine_30deg']:.0f} Hz)")
    print("D. Mesure : K_fb =", round(K_FB, 4), " LSB Vout =",
          round(vout_lsb_adc * 1e3, 2), "mV  plage linéaire Vout =",
          [round(x, 2) for x in lin], "V  f_div =", round(F_DIV), " f_rc =", round(F_RC))
    print("E. Pas maximal :", pas_max)
    for k, v in tau.items():
        print(f"   {k:45s} {v:.3g} s")
    print("F. Attendus étape 4")
    for k, v in attendu.items():
        print(f"   {k:62s} {v:.4g}")


if __name__ == "__main__":
    main()
