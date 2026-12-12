"""Étape 0, suite (révision 4 du plan) : procédé PCMC, correcteurs, marges.

Méthode : modèle échantillonné exact cycle par cycle (une application de
Poincaré), linéarisé autour du régime établi. Le circuit est le même que
celui de l'étape 1 : interrupteur et diode idéaux, k = 1, Rp et Rs, Cout et
son ESR, charge R, Vin raide. Sur une période, le système est affine par
morceaux, et chaque morceau est intégré exactement (exponentielle de
matrice). On obtient :
    x(n+1) = F(x(n), u(n)),   x = [courant de vallée, tension de Cout]
puis A = dF/dx, B = dF/du par différences finies, et le procédé
    G(z) = C (zI - A)^-1 B,   z = exp(jωT).
Ce modèle porte d'office l'échantillonnage du PCMC (la sous-harmonique) et
le passage CCM/DCM. Il est recoupé contre deux formules fermées :
  - la valeur propre du courant, contre α = -(m2 - Se)/(m1 + Se) (CCM) ;
  - le procédé VMC, contre le modèle moyen de etape0_analytique.py.

Commande :
  - VMC : u = rapport cyclique D ;
  - PCMC : u = consigne de courant ic (A). Q1 s'ouvre quand
    i(t) + Se·t atteint ic, après le blanking ; le retard pur t_d s'ajoute.

La boucle externe est continue. Elle comprend la chaîne de mesure de
etape0_analytique.h_mesure (AMC0311R, retard numérique) et, en PCMC, la
chaîne de consigne : d_ref × V_FS / GAIN_I, puis le filtre RC-RC.

POSÉ (plan §2) :
  - le RC-RC passif a un second étage à impédance ×10, donc deux pôles
    quasi indépendants à fp ;
  - Dmax PCMC = 0,75 ;
  - blanking 200 ns ;
  - η n'est pas modélisé (pertes Rp et Rs seulement). Ipk est donc un peu
    plus bas que dans la grille de etape0_analytique.
"""

import csv
import json
import math
import pathlib

import numpy as np
from scipy.linalg import expm
from scipy.optimize import brentq
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import etape0_analytique as e0

ICI = pathlib.Path(__file__).resolve().parent

L, T, C = e0.L, e0.T, e0.C_OUT
RP, RS, ESR = e0.R_P, e0.R_S, e0.ESR_MAX
SE = e0.SE
T_D = e0.T_TRIP
T_BLANK = 200e-9          # POSÉ (balayé 150 à 250 ns à l'étape 4)
D_MAX = 0.75              # POSÉ : largeur max du PWM en PCMC
FC = 2e3                  # concepteur, 2026-12-12 : 1 kHz tombe sur la résonance LC du VMC en CCM
PM_MIN, MG_MIN = 45.0, 6.0
PM_CIBLE = 60.0           # concepteur, 2026-12-12 : même MP pour les deux lois (§6.1)
FP_CONS = (10e3, 15e3, 20e3)
FP_REGLAGE = 15e3         # concepteur, 2026-12-12 : pôles du RC-RC pour le réglage
V_FS = None               # rempli dans main() : pleine échelle de consigne


# ----------------------------------------------------------- un cycle exact
def _mat(phase, vin, r):
    """dx/dt = M x + b, x = [i, vc]. Retourne la matrice augmentée 3x3."""
    k = r / (r + ESR)
    if phase == "on":       # primaire : Vin sur L ; Cout débite dans R
        M = np.array([[-RP / L, 0.0], [0.0, -1.0 / ((r + ESR) * C)]])
        b = np.array([vin / L, 0.0])
    elif phase == "off":    # secondaire : L se vide dans la sortie
        # vout = k (vc + i ESR) ; L di/dt = -(vout + i Rs) ; C dvc/dt = (vout - vc)/ESR
        M = np.array([[-(k * ESR + RS) / L, -k / L],
                      [k / C, -1.0 / ((r + ESR) * C)]])
        b = np.zeros(2)
    else:                   # repos DCM : i = 0
        M = np.array([[0.0, 0.0], [0.0, -1.0 / ((r + ESR) * C)]])
        b = np.zeros(2)
    A = np.zeros((3, 3))
    A[:2, :2] = M
    A[:2, 2] = b
    return A


def _prop(x, phase, t, vin, r):
    if t <= 0:
        return np.array(x, float)
    E = expm(_mat(phase, vin, r) * t)
    return E[:2, :2] @ x + E[:2, 2]


def cycle(x, u, vin, r, mode):
    """Un cycle depuis l'allumage. Retourne (x_suivant, t_on)."""
    x = np.array(x, float)
    if mode == "vmc":
        t_on = min(max(u, 0.0), 0.999) * T
    else:
        f = lambda t: _prop(x, "on", t, vin, r)[0] + SE * t - u
        t_max = D_MAX * T - T_D
        if f(T_BLANK) >= 0:
            t_trip = T_BLANK
        elif f(t_max) < 0:
            t_trip = t_max
        else:
            t_trip = brentq(f, T_BLANK, t_max, xtol=1e-15)
        t_on = min(t_trip + T_D, D_MAX * T)
    x1 = _prop(x, "on", t_on, vin, r)
    t_off = T - t_on
    x2 = _prop(x1, "off", t_off, vin, r)
    if x2[0] < 0:            # DCM : le courant s'annule avant la fin
        g = lambda t: _prop(x1, "off", t, vin, r)[0]
        t0 = brentq(g, 0.0, t_off, xtol=1e-15)
        x2 = _prop(x1, "off", t0, vin, r)
        x2[0] = 0.0
        x2 = _prop(x2, "idle", t_off - t0, vin, r)
    return x2, t_on


def regime(u, vin, r, mode, x0):
    """Point fixe de F : Newton amorti (pas borné, recherche linéaire).
    Le point fixe peut être instable (PCMC sans rampe, D > 0,5) : Newton le
    trouve quand même, une simple itération ne le trouverait pas."""
    x = np.array(x0, float)
    res = lambda y: cycle(y, u, vin, r, mode)[0] - y
    fx = res(x)
    for _ in range(80):
        J = np.zeros((2, 2))
        for j in range(2):
            dx = np.zeros(2)
            dx[j] = 1e-6
            J[:, j] = (res(x + dx) - fx) / 1e-6
        step = np.linalg.lstsq(J, -fx, rcond=None)[0]
        sc = min(1.0, 1.0 / max(abs(step[0]), 1e-12), 2.0 / max(abs(step[1]), 1e-12))
        step = step * sc
        lam = 1.0
        while lam > 1e-4:
            xn = x + lam * step
            xn[0] = max(xn[0], 0.0)
            xn[1] = max(xn[1], 0.01)
            fn = res(xn)
            if np.max(np.abs(fn)) < np.max(np.abs(fx)):
                break
            lam /= 2
        x, fx = xn, fn
        if np.max(np.abs(fx)) < 1e-11:
            break
    return x


def operating_point(p, mode):
    """Cherche u qui donne Vout = p['vout'] en régime établi. Balayage
    croissant de u en amorçant chaque régime sur le précédent (continuation),
    puis dichotomie sur le premier changement de signe."""
    vin, r, vo = p["vin"], p["r"], p["vout"]
    k = r / (r + ESR)
    grille = np.linspace(0.02, 0.9, 45) if mode == "vmc" else np.linspace(0.05, 10.0, 100)
    x = np.array([0.0, 0.5], float)
    prev = None
    for u in grille:
        x = regime(u, vin, r, mode, x)
        e = x[1] * k - vo
        if prev is not None and prev[1] < 0 <= e:
            lo, hi, xs = prev[0], u, prev[2]
            for _ in range(60):
                mid = 0.5 * (lo + hi)
                xm = regime(mid, vin, r, mode, xs)
                if xm[1] * k - vo < 0:
                    lo, xs = mid, xm
                else:
                    hi = mid
                if hi - lo < 1e-10:
                    break
            u = 0.5 * (lo + hi)
            return u, regime(u, vin, r, mode, xs)
        prev = (u, e, x.copy())
    raise RuntimeError(f"aucun u ne donne Vout = {vo} V ({mode}, Vin {vin} V, R {r})")


def lineaire(p, mode):
    u, x = operating_point(p, mode)
    vin, r = p["vin"], p["r"]
    f0 = cycle(x, u, vin, r, mode)[0]
    A = np.zeros((2, 2))
    for j in range(2):
        h = 1e-5 * max(1.0, abs(x[j]))
        dx = np.zeros(2)
        dx[j] = h
        A[:, j] = (cycle(x + dx, u, vin, r, mode)[0] - cycle(x - dx, u, vin, r, mode)[0]) / (2 * h)
    hu = 1e-5 * max(1e-3, abs(u))
    B = (cycle(x, u + hu, vin, r, mode)[0] - cycle(x, u - hu, vin, r, mode)[0]) / (2 * hu)
    t_on = cycle(x, u, vin, r, mode)[1]
    ival = x[0]
    ccm = ival > 1e-6
    return dict(u=u, x=x, A=A, B=B, t_on=t_on, ccm=ccm, ival=ival,
                ipk=_prop(x, "on", t_on, vin, r)[0], residu=float(np.max(np.abs(f0 - x))))


def G(f, lin):
    """Procédé échantillonné u -> vc (sur la grille de fréquences f)."""
    z = np.exp(2j * math.pi * np.asarray(f, float) * T)
    a, b, c, d = lin["A"][0, 0], lin["A"][0, 1], lin["A"][1, 0], lin["A"][1, 1]
    b0, b1 = lin["B"]
    det = (z - a) * (z - d) - b * c
    # deuxième ligne de (zI - A)^-1 B
    return (c * b0 + (z - a) * b1) / det


# ---------------------------------------------------------- chaînes et boucle
def h_cons(f, fp):
    s = 2j * math.pi * np.asarray(f)
    return (V_FS / e0.GAIN_I) / (1 + s / (2 * math.pi * fp)) ** 2


def corr_typeIII(f, k, fz1, fz2, fp1, fp2):
    s = 2j * math.pi * np.asarray(f)
    return k * (1 + s / (2 * math.pi * fz1)) * (1 + s / (2 * math.pi * fz2)) / (
        s * (1 + s / (2 * math.pi * fp1)) * (1 + s / (2 * math.pi * fp2)))


def corr_pi(f, k, fz, fp):
    s = 2j * math.pi * np.asarray(f)
    return k * (1 + 2 * math.pi * fz / s) / (1 + s / (2 * math.pi * fp))


def boucle(f, lin, mode, corr, t_dig, fp=None):
    h = G(f, lin) * e0.h_mesure(f, t_dig) * corr(f)
    if mode == "pcmc":
        h = h * h_cons(f, fp)
    return h


F = np.logspace(0, math.log10(0.49 / T), 1500)


def marges(h, f=F):
    """Marges sur TOUS les croisements de |L| = 1 (gendarme, 2026-12-12) :
    fc = dernier croisement descendant ; MP = la plus petite des marges de
    phase prises à chaque croisement, montant ou descendant ; MG au premier
    passage de la phase par -180° (mod 360) au-delà de fc."""
    mag = np.abs(h)
    ph = np.unwrap(np.angle(h)) * 180 / math.pi
    desc = np.where((mag[:-1] >= 1) & (mag[1:] < 1))[0]
    tous = np.where((mag[:-1] >= 1) != (mag[1:] >= 1))[0]
    if len(desc) == 0:
        return dict(fc=None, pm=None, mg=None, n_croisements=0)
    k = desc[-1]
    fc = f[k]
    # Phase dépliée depuis 1 Hz, où l'intégrateur la met à -90° : MP = 180 + phase,
    # sans repliement (une phase de -220° donne bien -40°, une boucle instable)
    pm = min(180 + ph[j] for j in tous)
    pm_fc = 180 + ph[k]
    mg = None
    pref = ph - 360 * np.round((ph[k] + 180) / 360 - 0.5)
    j = np.where((pref[k:-1] > -180) & (pref[k + 1:] <= -180))[0]
    if len(j):
        mg = -20 * math.log10(mag[k + j[0]])
    return dict(fc=float(fc), pm=float(pm), pm_fc=float(pm_fc),
                mg=None if mg is None else float(mg), n_croisements=int(len(desc)))


def marges_ok(m):
    """Stabilité avec marges : MP >= PM_MIN à TOUS les croisements, MG >= MG_MIN."""
    return (m["fc"] is not None and m["pm"] >= PM_MIN
            and m["mg"] is not None and m["mg"] >= MG_MIN)


def conforme(m):
    """marges_ok ET un seul croisement : fc n'est pas ambiguë."""
    return marges_ok(m) and m["n_croisements"] == 1


def regle(lin, mode, t_dig, fp=None):
    """Recherche sur grille : fc = FC (±10 %), MP = PM_CIBLE (±3°), un seul
    croisement, MG >= 6 dB ; parmi eux, la plus grande MG. Le gain est fixé
    par |L(fc)| = 1."""
    best = None
    fsel = np.array([FC])
    if mode == "vmc":
        zs = np.geomspace(30, 3e3, 13)
        cands = [(fz1, fz2, fp1, fp2)
                 for fz1 in zs for fz2 in zs if fz2 >= fz1
                 for fp1 in np.geomspace(2e3, 6e4, 8)
                 for fp2 in np.geomspace(4e3, 8e4, 6) if fp2 >= fp1]
        mk = lambda c, k: (lambda f: corr_typeIII(f, k, *c))
    else:
        cands = [(fz, fpc) for fz in np.geomspace(5, 1e3, 30)
                 for fpc in np.geomspace(2e3, 8e4, 16)]
        mk = lambda c, k: (lambda f: corr_pi(f, k, *c))
    for c in cands:
        h1 = boucle(fsel, lin, mode, mk(c, 1.0), t_dig, fp)[0]
        k = 1 / abs(h1)
        m = marges(boucle(F, lin, mode, mk(c, k), t_dig, fp))
        if m["fc"] is None or m["n_croisements"] != 1 or m["mg"] is None or m["mg"] < MG_MIN:
            continue
        if abs(math.log(m["fc"] / FC)) > math.log(1.1):   # le croisement doit être à fc
            continue
        if abs(m["pm"] - PM_CIBLE) > 3:
            continue
        if best is None or m["mg"] > best[0]["mg"]:
            best = (m, c, k)
    if best is None:
        return None
    m, c, k = best
    return dict(marges=m, params=[float(v) for v in c], k=float(k), mode=mode,
                t_dig=t_dig, fp=fp, corr=mk(c, k))


# -------------------------------------------------------------------- main
def main():
    global V_FS
    res0 = [e0.point(v, r, o) for (cab, r, o) in e0.GRILLE for v in e0.VINS]
    ton_max = max(p["d"] for p in res0) * T
    V_FS = e0.I_PROT * e0.GAIN_I + SE * e0.GAIN_I * ton_max

    pts = {}
    for p in res0:
        nom = f"{'par' if p['r'] == 2.1 else 'ser'}_{p['vin']:g}V_{p['vout']:g}V"
        pts[nom] = p
    reglage = {nom: e0.point(*vals) for nom, vals in e0.POINTS_REGLAGE.items()}
    coin = e0.point(11.0, 8.4, 12.6)

    rapport = {"prémisses": dict(T_BLANK=T_BLANK, D_MAX=D_MAX, SE_A_par_us=SE / 1e6,
                                 T_D_ns=T_D * 1e9, V_FS=V_FS, FC=FC,
                                 PM_MIN=PM_MIN, MG_MIN=MG_MIN)}

    # 1. Recoupement : valeur propre du courant au coin, avec et sans rampe
    global SE_SAVE
    rec = {}
    for se in (0.0, SE):
        globals()["SE"] = se
        lin = lineaire(coin, "pcmc")
        vp = np.linalg.eigvals(lin["A"])
        vi = vp[np.argmin(np.abs(np.abs(vp) - 1) * 0 + -np.abs(vp.real - 0.99))]
        m1 = (coin["vin"]) / L
        m2 = coin["vout"] / L
        alpha = -(m2 - se) / (m1 + se)
        lam = sorted(vp, key=lambda v: abs(v - 1))   # vc ≈ 1, le courant = l'autre
        rec[f"Se = {se / 1e6:.2f} A/µs"] = dict(
            valeurs_propres=[complex(v).real for v in vp],
            valeur_propre_courant=float(np.real(lam[-1])),
            alpha_formule=alpha, mode="CCM" if lin["ccm"] else "DCM",
            ipk=float(lin["ipk"]), ival=float(lin["ival"]))
    globals()["SE"] = SE
    rapport["recoupement_alpha_coin_11V_12V6"] = rec

    # 2. Recoupement VMC : modèle échantillonné contre modèle moyen
    rv = {}
    for nom, p in reglage.items():
        lin = lineaire(p, "vmc")
        pr = e0.procede_vmc(p)
        fr = np.array([10.0, 100.0, 1e3, 5e3])
        g_s = G(fr, lin)
        g_m = e0.h_vmc(fr, p, pr)
        rv[nom] = {f"{f:g} Hz": dict(
            ech_dB=20 * math.log10(abs(a)), moy_dB=20 * math.log10(abs(b)),
            ech_deg=math.degrees(np.angle(a)), moy_deg=math.degrees(np.angle(b)))
            for f, a, b in zip(fr, g_s, g_m)}
        rv[nom]["D_ech"] = lin["u"]
        rv[nom]["D_moy"] = p["d"]
    rapport["recoupement_vmc"] = rv

    # 3. Pôle basse fréquence du PCMC contre Ridley simplifié
    rp = {}
    for nom, p in reglage.items():
        lin = lineaire(p, "pcmc")
        g = G(F, lin)
        mag = np.abs(g)
        f3 = F[np.argmax(mag < mag[0] / math.sqrt(2))]
        d = lin["t_on"] / T
        # CCM : bilan de charge moyen avec iL = ic - Se·D·T - ΔI/2, D = Vout/(Vin + Vout) :
        #   ωp = (1 + D)/(R C) + (1 - D)³ T/C · (1/(2L) + Se/Vin)
        # DCM : ωp = 2/(R C)
        if lin["ccm"]:
            formule = ((1 + d) / (p["r"] * C)
                       + (1 - d) ** 3 * T / C * (1 / (2 * L) + SE / p["vin"])) / (2 * math.pi)
        else:
            formule = 2.0 / (2 * math.pi * p["r"] * C)
        gain_formule = ((1 - d) / (C * 2 * math.pi * formule)) if lin["ccm"] else None
        rp[nom] = dict(mode="CCM" if lin["ccm"] else "DCM", f_3dB_modele=float(f3),
                       gain_bf_formule_V_par_A=gain_formule, D_ton_sur_T=float(d),
                       f_pole_formule=float(formule), gain_bf_V_par_A=float(mag[0]),
                       ipk=float(lin["ipk"]), ic=float(lin["u"]))
    rapport["pole_pcmc"] = rp

    # 4. Réglage des correcteurs en R1 et R2
    correcteurs = {}
    for nom, p in reglage.items():
        for mode in ("vmc", "pcmc"):
            lin = lineaire(p, mode)
            fps = (None,) if mode == "vmc" else (FP_REGLAGE,)
            for fp in fps:
                c = regle(lin, mode, e0.T_DIG[1], fp)
                correcteurs[f"{mode}_{nom}"] = c
    rapport["correcteurs"] = {k: None if v is None else
                              dict(marges=v["marges"], params=v["params"], k=v["k"],
                                   t_dig_T=v["t_dig"] / T, fp_cons=v["fp"])
                              for k, v in correcteurs.items()}

    # 5. Carte des marges sur la grille, plus le coin
    lignes = []
    tous = dict(pts)
    tous["coin_ser_11V_12.6V"] = coin
    lins = {(nom, mode): lineaire(p, mode) for nom, p in tous.items() for mode in ("vmc", "pcmc")}
    for cname, c in correcteurs.items():
        if c is None:
            continue
        mode = c["mode"]
        fps = (None,) if mode == "vmc" else FP_CONS
        for nom in tous:
            lin = lins[(nom, mode)]
            for t_dig in e0.T_DIG:
                for fp in fps:
                    m = marges(boucle(F, lin, mode, c["corr"], t_dig, fp))
                    lignes.append(dict(correcteur=cname, point=nom,
                                       mode_conduction="CCM" if lin["ccm"] else "DCM",
                                       t_dig_T=t_dig / T, fp_cons_kHz=None if fp is None else fp / 1e3,
                                       fc_Hz=m["fc"], pm_deg=m["pm"], mg_dB=m["mg"],
                                       n_croisements=m["n_croisements"],
                                       marges_ok=marges_ok(m), conforme=conforme(m)))
    with open(ICI / "etape0_marges.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(lignes[0]))
        w.writeheader()
        w.writerows(lignes)
    pire = {}
    for cname in correcteurs:
        ls = [l for l in lignes if l["correcteur"] == cname]
        if not ls:
            continue
        ok = [l for l in ls if l["pm_deg"] is not None]
        lpm = min(ok, key=lambda l: l["pm_deg"]) if ok else None
        okg = [l for l in ls if l["mg_dB"] is not None]
        lmg = min(okg, key=lambda l: l["mg_dB"]) if okg else None
        coinl = [l for l in ls if l["point"].startswith("coin")]
        pire[cname] = dict(pm_min=lpm, mg_min=lmg,
                           sans_croisement=[l["point"] for l in ls if l["fc_Hz"] is None],
                           coin=min(coinl, key=lambda l: l["pm_deg"] or 1e9) if coinl else None,
                           conformes=sum(1 for l in ls if l["conforme"]),
                           marges_ok=sum(1 for l in ls if l["marges_ok"]),
                           total=len(ls))
    rapport["pire_cas"] = pire

    rapport["classification_modes"] = {
        nom: dict(mode_modele_sans_eta="CCM" if lins[(nom, "pcmc")]["ccm"] else "DCM",
                  ival_modele_A=float(lins[(nom, "pcmc")]["ival"]),
                  mode_grille_A=p["mode"], ival_grille_A=float(p["ival"]))
        for nom, p in tous.items()}

    with open(ICI / "etape0_pcmc_correcteurs.json", "w", encoding="utf-8") as fh:
        json.dump(rapport, fh, indent=1, ensure_ascii=False, default=float)

    # Figure : boucles en R1 et R2 avec leurs correcteurs
    e0.style()
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(9.5, 6.8), sharex=True)
    coul = {"vmc_R1": "#4fc3f7", "vmc_R2": "#ce93d8", "pcmc_R1": "#ffb74d", "pcmc_R2": "#ffe082"}
    for cname, c in correcteurs.items():
        if c is None:
            continue
        nom = cname.split("_")[1]
        lin = lineaire(reglage[nom], c["mode"])
        h = boucle(F, lin, c["mode"], c["corr"], c["t_dig"], c["fp"])
        m = c["marges"]
        lab = f"{cname} : fc {m['fc']:.0f} Hz, MP {m['pm']:.0f}°, MG {m['mg']:.1f} dB"
        a1.semilogx(F, 20 * np.log10(np.abs(h)), color=coul[cname], lw=1.2, label=lab)
        a2.semilogx(F, np.unwrap(np.angle(h)) * 180 / math.pi, color=coul[cname], lw=1.2)
    a1.axhline(0, color="#888888", lw=0.7)
    a2.axhline(-180, color="#ff5555", lw=0.7)
    a1.set_ylabel("|boucle| (dB)")
    a2.set_ylabel("phase (°)")
    a2.set_xlabel("fréquence (Hz)")
    a1.set_ylim(-60, 60)
    a1.legend(fontsize=7)
    a1.set_title("Gain de boucle au point de réglage (retard numérique 1,5 T, consigne RC-RC à 15 kHz)")
    fig.tight_layout()
    fig.savefig(ICI / "etape0_boucles.png")
    plt.close(fig)
    return rapport


if __name__ == "__main__":
    r = main()
    print(json.dumps({k: r[k] for k in ("recoupement_alpha_coin_11V_12V6", "pole_pcmc")},
                     indent=1, ensure_ascii=False, default=float))
