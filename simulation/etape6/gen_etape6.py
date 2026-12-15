"""Étape 6 : grille réduite, boucle fermée en grand signal.

Plan : doc/plan-simulation-comparaison-regulation.md, §7, étape 6.

Banc : le banc cumulé de l'étape 4, sous ngspice.
  - correcteur échantillonné (3 bis), réglé en R1 ;
  - C_nœud 2 nF, clamp SMCJ43A, fuite k = 0,9798 (4a) ;
  - quantification HRPWM 310 ps (4b-2) ;
  - PCMC : U14 46 ns, chaîne de coupure 43/78 ns (4b-1), consigne PWM
    200 kHz, ISO7710, RC-RC à 15 kHz (4c-2) ;
  - interrupteur à conductance pilotée, fronts de 2 ns (4c-2), pour les
    deux lois (en VMC, grille lissée par 1 Ω / 1 nF).

Ajouts de l'étape 6, imposés par le grand signal (POSÉS, déclarés) :
  - saturation de la commande (VMC : 0 ≤ D ≤ D_MAX ; PCMC : 0 ≤ d_ref ≤ 1)
    et anti-emballement par bornage de l'état intégrateur aux mêmes bornes ;
  - protection fixe à 8,43 A dans les deux lois (§6.3) : comparateur sur la
    sortie de U14, blanking commun de 200 ns, coupure du cycle avec le retard
    de coupure de 78 ns ;
  - PCMC : saut de cycle quand la commande d_ref vaut 0 (le PWM n'ouvre pas
    le cycle) ;
  - à vide : le pont de mesure R13 + R14 = 61 kΩ, seul.

Mesures dans le circuit :
  - ph : courant crête de L1 du cycle précédent (détecteur de crête remis à
    zéro en début de cycle, échantillonné en fin de cycle) ;
  - vtr : 1 pendant le reste d'un cycle où la protection a coupé.

Scénarios (concepteur, 2026-12-14) : échelon de charge 100 % → 50 % → 100 %,
échelon de Vin (vers 25 V si Vin ≤ 15 V, sinon vers 11 V, rampe de 10 µs
POSÉE), démarrage filament chaud (consigne en rampe sur 5 ms, charge
nominale), et passage à vide.

Chaque (loi, point) part d'un régime établi, obtenu par un run d'établissement
(états du modèle de l'étape 0, puis 24 ms en VMC, 8 ms en PCMC) dont on relit
tous les états au dernier instant, multiple entier de T.
"""
import json
import math
import pathlib
import re
import sys

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
SIM = ICI.parent
for d in ("etape0", "etape3", "etape3bis", "etape4a", "etape4b", "etape4c"):
    sys.path.insert(0, str(SIM / d))
import boucle_etape4c as b4c                 # noqa: E402  (ajoute aussi les skills au chemin)
import etape0_analytique as e0               # noqa: E402
import etape0_pcmc_correcteurs as pc         # noqa: E402
import etape3bis_attendu as e3b              # noqa: E402
import etape3_attendu as ea                  # noqa: E402

h4, g3, g3b = b4c.h4, b4c.g3, b4c.g3b
A = g3b.ATT
T = A["T"]
I_PROT = e0.I_PROT
R_DIV = 61e3                                  # R13 + R14, 51 k + 10 k (étape 0)
T_VIN = 10e-6                                 # rampe de l'échelon de Vin (POSÉE)
T_RAMPE = 5e-3                                # rampe de consigne au démarrage (concepteur)
PAS = 1.85e-9
REGLAGE = "R1"                                # point de réglage des correcteurs (étape 7 : R2)
ETAPE = "6"

POINTS = {
    "R1": (15.0, 8.4, 12.6),
    "R2": (25.0, 8.4, 5.5),
    "coin": (11.0, 8.4, 12.6),
    "ser25_12V6": (25.0, 8.4, 12.6),
    "par11_6V3": (11.0, 2.1, 6.3),
    "par25_6V3": (25.0, 2.1, 6.3),
    "front_ccm": (11.0, 8.4, 5.5),
    "front_dcm": (15.0, 8.4, 5.5),
}
MODES = ("vmc", "pcmc")
SCENARIOS = ("charge", "vin", "demarrage", "vide")

# Fenêtres (s). Le VMC passe en DCM dès que la charge baisse : sa boucle y
# coupe vers 70-95 Hz (étape 0), d'où des paliers de 10 ms. Le PCMC garde
# environ 2 kHz partout : paliers de 3 ms.
FEN = {
    "vmc": dict(etab=24e-3, t1=0.5e-3, palier=10e-3, demarrage=T_RAMPE + 10e-3, vide=20e-3),
    "pcmc": dict(etab=8e-3, t1=0.5e-3, palier=3e-3, demarrage=T_RAMPE + 3e-3, vide=12e-3),
}


def boucle(mode, nom):
    vin, r, vout = POINTS[nom]
    pc.V_FS = A["V_FS"]
    lin = pc.lineaire(e0.point(vin, r, vout), mode)
    nc = f"{mode}_{REGLAGE}"
    cd = A["correcteurs"][nc]
    b = dict(correcteur=nc, mode=mode, point=nom, vin=vin, r=r, vout=vout,
             ccm=bool(lin["ccm"]), u0=float(lin["u"]), ival0=float(lin["x"][0]),
             vc0=float(lin["x"][1]), t_on=float(lin["t_on"]), ipk=float(lin["ipk"]),
             boucle=f"{mode}_{REGLAGE}_{nom}_vC", grandeur="vC",
             injection=[dict(n=100, f=2000.0)])
    corr = ea.corr_fn(nc, g3.ATT["correcteurs"][nc])
    m = pc.marges(pc.boucle(pc.F, lin, mode, corr, 1.0 * T, A["fp_cons"] if mode == "pcmc" else None))
    b["attendu"] = {"1T": dict(fc=float(m["fc"]), pm=float(m["pm"]), mg=m["mg"])}
    if mode == "pcmc":
        b["d_ref0"] = b["u0"] * A["GAIN_I"] / A["V_FS"]
    u = b["u0"] if mode == "vmc" else b["d_ref0"]
    b["x0"] = e3b.equilibre(np.array(cd["A"]), np.array(cd["C"]), u).tolist()
    b["i_int"] = int(np.argmin(abs(np.diag(np.array(cd["A"])) - 1)))
    return b


def remplace(t, a, b, n=1):
    assert t.count(a) == n, (a, t.count(a))
    return t.replace(a, b)


VMC_BLOC = """B14  i14 0 V = i(Vsh)
R14  i14 cf 1
C14  cf 0 46n ic={ival0:.6f}
Vst  st 0 PULSE(0 1 0 1e-12 1e-12 1e-08 {T:.6e})
Vbl  bl 0 PULSE(0 1 {tbl:.9e} 1e-12 1e-12 {pw_bl:.9e} {T:.6e})
Aads [st] [dst] adc5
Aadb [bl] [dbl] adc5
Bpr  cmpp 0 V = v(cf) - {iprot:.6g}
Aadp [cmpp] [dprt] adc0
Atr  [dprt dbl] dtrp porte_et
Asr  dst dtrp un zero zero arm armn bascule
Adl  arm armd coupure_p
Atl  dtrp dst un zero zero trl trln bascule0
Aun  un haut
Azer zero bas
Adac [armd trl] [varm vtr] dac1
Rvarm varm 0 1meg
Rvtr vtr 0 1meg
Bg   g 0 V = u(v(dcmd) - v(saw)) * v(varm)
Rgf  g gf 1
Cgf  gf 0 1n ic=0
.model adc0 adc_bridge(in_low=0 in_high=0 rise_delay=1e-12 fall_delay=1e-12)
.model adc5 adc_bridge(in_low=0.5 in_high=0.5 rise_delay=1e-12 fall_delay=1e-12)
.model porte_et d_and(rise_delay=1e-12 fall_delay=1e-12)
.model bascule d_srlatch(sr_delay=1e-12 enable_delay=1e-12 set_delay=1e-12 reset_delay=1e-12 rise_delay=1e-12 fall_delay=1e-12 ic=1)
.model bascule0 d_srlatch(sr_delay=1e-12 enable_delay=1e-12 set_delay=1e-12 reset_delay=1e-12 rise_delay=1e-12 fall_delay=1e-12 ic=0)
.model coupure_p d_buffer(rise_delay=1e-12 fall_delay=78e-9)
.model haut d_pullup
.model bas d_pulldown
.model dac1 dac_bridge(out_low=0 out_high=1 t_rise=2e-9 t_fall=2e-9)
"""

PCMC_PROT = """Bpr  cmpp 0 V = v(cf) - {iprot:.6g}
Aadp [cmpp] [dprt] adc0
Aou  [dcmp dprt] dcp porte_ou
Aet  [dcp dbl] drst porte_et
Atr  [dprt dbl] dtrp porte_et
Atl  dtrp dst un zero zero trl trln bascule0
Bok  okv 0 V = v(uh) - 1e-6
Aok  [okv] [dok] adc0
Aset [dst dok] dset porte_et
Rvtr vtr 0 1meg"""

CRETE = """* courant crête de L1 par cycle : détecteur remis à zéro en début de cycle,
* échantillonné en fin de cycle (fenêtre cu du correcteur)
Bpc  0 pc I = max(i(Vl1) - v(pc), 0)
Cpc  pc 0 1n ic=0
Spc  pc 0 st 0 SRZ
Bphi phi 0 V = v(pc)
Sph  phi ph cu 0 SHM
Cph  ph 0 1n ic={ipk:.6f}
.model SRZ SW(Ron=0.01 Roff=1e12 Vt=0.5 Vh=0)
"""


def base(b):
    """Netlist du banc cumulé, au régime du modèle, sans injection ni projection."""
    if b["mode"] == "pcmc":
        b4c.B = b
        t = b4c.netlist(0, 15e3, 0.0, True)
        t = remplace(t, "Aet  [dcmp dbl] drst porte_et", PCMC_PROT.format(iprot=I_PROT))
        t = remplace(t, "Asr  dst drst un", "Asr  dset drst un")
        t = remplace(t, "Adac [armd] [varm] dac1", "Adac [armd trl] [varm vtr] dac1")
        t = remplace(t, ".model haut d_pullup",
                     ".model porte_ou d_or(rise_delay=1e-12 fall_delay=1e-12)\n"
                     ".model bascule0 d_srlatch(sr_delay=1e-12 enable_delay=1e-12 set_delay=1e-12 "
                     "reset_delay=1e-12 rise_delay=1e-12 fall_delay=1e-12 ic=0)\n.model haut d_pullup")
        hi = 1.0
    else:
        t = h4.netlist(b, 0, "q310ps")
        t = remplace(t, "S1   np nsw g 0 SWM",
                     "B1   np nsw I = v(np,nsw) * (1e-6 + 1000 * min(max(v(gf), 0), 1))")
        t = remplace(t, "Bg   g 0 V = u(v(dcmd) - v(saw))\n", VMC_BLOC.format(
            ival0=b["ival0"], T=T, tbl=A["T_BLANK"], pw_bl=T - A["T_BLANK"] - 2e-12, iprot=I_PROT))
        hi = A["D_MAX"]
    # injection et projection retirées
    t = "\n".join(l for l in t.splitlines()
                  if not re.match(r"^(B[xy][cs]1?|C[xy][cs]1?|Vg[w1])\s", l)) + "\n"
    t = re.sub(r"^Vinj x y .*$", "Vinj x y DC 0", t, flags=re.M)
    # saturation et anti-emballement
    i = b["i_int"]
    m = re.search(rf"^Bzm{i} mi{i} 0 V = (.*)$", t, re.M)
    assert m and m.group(1).startswith("1 * v(xs")
    t = t.replace(m.group(0), f"Bzm{i} mi{i} 0 V = min(max({m.group(1)}, 0), {hi:g})")
    m = re.search(r"^Bzul uli 0 V = ([0-9.e+-]+) \* floor\(v\(um\) / ([0-9.e+-]+)\)$", t, re.M)
    assert m
    t = t.replace(m.group(0), f"Bzul uli 0 V = {m.group(1)} * floor(min(max(v(um), 0), {hi:g}) / {m.group(2)})")
    # sonde de L1, crête par cycle, pont de mesure et charge pilotée
    t = remplace(t, "L1   nl np", "Vl1  nl nl1 DC 0\nL1   nl1 np")
    m = re.search(r"^Rl   nout 0 (\S+)$", t, re.M)
    assert m and abs(float(m.group(1)) - b["r"]) < 1e-9
    t = t.replace(m.group(0), f"Rdiv nout 0 {R_DIV:g}\nVld  ld 0 DC 1\n"
                              f"Bl   nout 0 I = v(nout) * v(ld) / {b['r']:g}\n" + CRETE.format(ipk=b["ipk"]))
    # sorties : refaites par scénario
    t = "\n".join(l for l in t.splitlines()
                  if not (l.startswith(".save") or l.startswith(".options interp"))) + "\n"
    # Points d'arrêt : les fronts de 1 ps des dents de scie (et leur palier de
    # 1 fs) posent au début de chaque cycle des points d'arrêt distants de
    # moins de 10 ps. ngspice s'y bloque parfois : temps figé, millions de
    # points écrits au même instant (diag_blocage.py). minbreak=1e-11 les
    # fusionne ; sans effet sur les fronts de grille (2 ns) ni sur le pas.
    t = with_minbreak(t)
    return t


def with_minbreak(t):
    """Ajoute minbreak=1e-11 à la ligne .options (idempotent)."""
    if "minbreak=" in t:
        return t
    t, n = re.subn(r"^(\.options reltol=1e-5)", r"\1 minbreak=1e-11", t, flags=re.M)
    assert n == 1, n
    return t


def tran(t, tstop, tstart, save):
    m = re.search(r"^\.tran .*$", t, re.M)
    assert m
    return t.replace(m.group(0), f".save {save}\n.tran 5e-07 {tstop + T_DECALE:.9e} {tstart:.9e} {PAS:g} uic")


# Fin de fenêtre décalée de 0,25 µs : avec minbreak, une fin de fenêtre posée
# pile sur un début de cycle fait échouer ngspice au dernier pas (« Timestep
# too small », diag_blocage2.py). Décalée, elle tombe hors des points d'arrêt.
T_DECALE = 0.25e-6


def durcit(t):
    """minbreak + fin de fenêtre décalée, sur une netlist déjà écrite (idempotent)."""
    t = with_minbreak(t)
    m = re.search(r"^\.tran 5e-07 (\S+) ", t, re.M)
    fin = float(m.group(1))
    if abs(fin / e0.T - round(fin / e0.T)) < 1e-6:
        t = t.replace(m.group(0), f".tran 5e-07 {fin + T_DECALE:.9e} ")
    return t


SAVE = "v(nout) v(nesr) v(uh) v(ph) v(vtr) v(vin) v(ld) v(ref)"


def etab(b):
    f = FEN[b["mode"]]["etab"]
    n = round(f / T)
    t = base(b)
    noeuds = sorted({x for m in re.finditer(r"^C\w*\s+(\S+)\s+(\S+)\s", t, re.M)
                     for x in m.groups() if x != "0"} | {"nout", "ph", "uh"})
    return tran(t, n * T, (n - 1) * T, " ".join(f"v({x})" for x in noeuds) + " i(L1) i(L2)")


def etats(t, x):
    """Conditions initiales de tous les condensateurs et inductances depuis le
    dernier instant d'un run d'établissement (dict nom -> valeur)."""
    def v(n):
        return 0.0 if n == "0" else float(x[f"v({n.lower()})"])

    def sub(m):
        nom, a, bb = m.group(1), m.group(2), m.group(3)
        if nom[0] in "Cc":
            val = v(a) - v(bb)
        else:
            val = float(x[f"i({nom.lower()})"])
        return f"{m.group(0).rsplit('ic=', 1)[0]}ic={val:.9g}"
    t2, n = re.subn(r"^([CL]\w*)\s+(\S+)\s+(\S+)\s+\S+\s+ic=\S+$", sub, t, flags=re.M)
    assert n >= 10, n
    return t2


def zero(t):
    return re.sub(r"^([CL]\w*\s+\S+\s+\S+\s+\S+\s+)ic=\S+$", r"\1ic=0", t, flags=re.M)


def scenario(b, sc, x):
    """Netlist d'un scénario. x : états finaux de l'établissement (None pour le démarrage)."""
    fe = FEN[b["mode"]]
    t1, p = fe["t1"], fe["palier"]
    t = base(b)
    if sc == "demarrage":
        t = zero(t)
        m = re.search(r"^Vref ref 0 DC (\S+)$", t, re.M)
        assert m
        t = t.replace(m.group(0), f"Vref ref 0 PWL(0 0 {T_RAMPE:.6e} {m.group(1)})")
        return tran(t, round(fe["demarrage"] / T) * T, 0.0, SAVE)
    t = etats(t, x)
    e = 1e-8
    if sc == "charge":
        t = remplace(t, "Vld  ld 0 DC 1",
                     f"Vld  ld 0 PWL(0 1 {t1:.6e} 1 {t1 + e:.6e} 0.5 {t1 + p:.6e} 0.5 {t1 + p + e:.6e} 1)")
        fin = t1 + 2 * p
    elif sc == "vin":
        v0 = b["vin"]
        v1 = 25.0 if v0 <= 15.0 else 11.0
        t = remplace(t, f"V1   vin 0 DC {v0}",
                     f"V1   vin 0 PWL(0 {v0:g} {t1:.6e} {v0:g} {t1 + T_VIN:.6e} {v1:g} "
                     f"{t1 + p:.6e} {v1:g} {t1 + p + T_VIN:.6e} {v0:g})")
        fin = t1 + 2 * p
    elif sc == "vide":
        t = remplace(t, "Vld  ld 0 DC 1", f"Vld  ld 0 PWL(0 1 {t1:.6e} 1 {t1 + e:.6e} 0)")
        fin = fe["vide"] + t1
    else:
        raise ValueError(sc)
    return tran(t, round(fin / T) * T, 0.0, SAVE)


def entete(t, titre):
    lignes = t.splitlines()
    lignes[0] = f"* Étape 6, {titre} : banc cumulé de l'étape 4 (3 bis + 4a + 4b + 4c), grand signal"
    return "\n".join(lignes) + "\n"


FICHE = """# FICHE DE BANC — étape 6 du plan de simulation (révision 4) : grille réduite, {titre}
# Générée par gen_etape6.py.

[montage]
inductance    = "MSD1514-103ME 10 µH, 1:1, k = 0,9798, fuite 0,40 µH ; C_nœud 2 nF et clamp SMCJ43A entre SW_PRI et GND"
topologie     = "flyback 1:1"
mode          = "{mode_c}"
diode         = "diode quasi idéale de l'étape 1 : modèle D, N = 0,01, RS = 1 mΩ"
interrupteur  = "conductance pilotée par la grille (1 µS bloquée, R_on 1 mΩ, fronts de grille 2 ns), {inter} ; protection 8,43 A sur la sortie de U14, blanking commun 200 ns, coupure du cycle avec 78 ns de retard"
reseau_entree = "source de tension idéale, Vin raide{vin_txt}"
sortie        = "Cout 660 µF et son ESR 3 mΩ (maximale), charge R = {r:g} Ω pilotée (scénario), pont de mesure 61 kΩ en permanence"
rp_rs         = "Rp = 30 mΩ (Rds + R19 + DCR), Rs = 20 mΩ (Rds + DCR), comme l'étape 0"

[conditions]
vin_v  = {vin}
vout_v = {vout}
fsw_hz = 200e3
commande = "{commande} ; commande quantifiée q = 6,2e-5 (HRPWM 310 ps) ; correcteur numérique de l'étape 0 réglé en {reglage}, échantillonné à mi-période, chargé à la période suivante ; saturation {sat} et anti-emballement (état intégrateur borné aux mêmes bornes) POSÉS"
duty   = {duty:.6f}          # attendu, non imposé : t_on/T du régime établi de l'étape 0
dvdt_v_ns = {dvdt:.1f}               # Vin + Vout en 2 ns
justification_vitesse = "fronts de grille de 2 ns POSÉS (étape 4c-2) : l'interrupteur SW abrupt ne converge pas avec la fuite"
pas_max_s = 1.850e-09
justification_pas = "comme aux étapes 3 et 4 (vérifié à 1 ns en R1) ; les échantillonneurs ont τ = 5 ns"
reltol = 1e-5
justification_reltol = "comme à l'étape 1 : résonance LC de sortie peu amortie (Q ≈ 2)"
conditions_initiales = "{ci}"
fenetre_s = {fen:.4e}

[mesurande]
grandeur = "{grandeur}"
reference = "régime établi du modèle de l'étape 0 (Vout à la consigne, Ipk) ; ordre de grandeur du creux : ΔI/(2π·fc·Cout)"
tolerance = 0.01                # Vout final à 1 % de la consigne
controles = "Vout final à 1 % ; Ipk établi à 10 % du modèle de l'étape 0 (hors pertes de la fuite) ; déclenchements de la protection comptés"
regime   = "{regime}"
asservi  = true

[provenance]
inductance  = "datasheet"       # MSD1514-103ME p.2
correcteur  = "deduite"         # étape 0, discrétisé par Tustin précompensé à 2 kHz
chaine      = "datasheet"       # AMC0311R (pôle 120 kHz, retard 3,2 µs), diviseur et RC du schéma
sequence    = "utilisateur"     # échantillonnage à mi-période, chargement à la période suivante (2026-12-13)
k_couplage  = "datasheet"       # 0,9798, fuite 0,40 µH typ. MSD1514 p.2
commutation = "POSEE"           # fronts de grille de 2 ns
cout_esr    = "deduite"         # étape 0 (660 µF, ESR maximale)
scenarios   = "utilisateur"     # charge 100/50 %, Vin 11-25 V, démarrage chaud 5 ms, à vide (2026-12-14)
saturation  = "POSEE"           # bornes de la commande et anti-emballement
protection  = "datasheet"       # 8,43 A, netlist du schéma 2026-12-12 (§2.2)
saut_cycle  = "POSEE"           # PCMC : cycle non ouvert si d_ref = 0
"""

GRANDEUR = {
    "etab": "états du régime établi au dernier instant (multiple de T), pour initialiser les scénarios",
    "charge": "Vout et Ipk sous échelon de charge 100 % → 50 % → 100 % : creux, dépassement, temps d'établissement à 1 %",
    "vin": "Vout et Ipk sous échelon de Vin (rampe de 10 µs) : écart de Vout, temps d'établissement à 1 %",
    "demarrage": "démarrage filament chaud, consigne en rampe sur 5 ms : Ipk max, déclenchements de la protection, dépassement, temps d'établissement",
    "vide": "passage à vide (pont de mesure seul) : crête transitoire de vC après la perte de charge, déclenchements",
}


def fiche(b, sc, fen):
    vmc = b["mode"] == "vmc"
    inter = ("commandée en tension : commande comparée à une dent de scie de période T" if vmc else
             "commandée en courant crête : comparateur, blanking 200 ns, bascule SR réarmée à chaque cycle, "
             "U14 46 ns puis retards 43 ns (allumage) / 78 ns (coupure), fenêtre D_max = 0,75, rampe Se = 0,63 A/µs ; "
             "saut de cycle si d_ref = 0")
    commande = ("VMC, boucle fermée" if vmc else
                "PCMC, boucle fermée ; consigne PWM 200 kHz phase 0, ISO7710 18,5 ns, 2 pôles à 15 kHz")
    if sc == "demarrage":
        ci = "tout à zéro (Vout = 0, courants nuls, correcteur à 0), consigne en rampe de 0 à Vout sur 5 ms"
    elif sc == "etab":
        ci = (f"régime établi de l'étape 0 : vallée {b['ival0']:.4f} A, vC = {b['vc0']:.4f} V ; "
              "états du correcteur à l'équilibre")
    else:
        ci = "états du run d'établissement de la même loi au même point, relus au dernier instant (multiple de T)"
    vin_txt = ", échelon vers 25 V (≤ 15 V) ou 11 V (sinon) en 10 µs (POSÉ)" if sc == "vin" else ""
    return FICHE.format(titre=f"{b['mode'].upper()}, point {b['point']}, {sc}", mode_c="CCM" if b["ccm"] else "DCM",
                        inter=inter, vin_txt=vin_txt, r=b["r"], vin=b["vin"], vout=b["vout"], commande=commande, reglage=REGLAGE,
                        sat="0 ≤ D ≤ 0,75" if vmc else "0 ≤ d_ref ≤ 1", duty=b["t_on"] / T,
                        dvdt=(b["vin"] + b["vout"]) / 2, ci=ci, fen=fen, grandeur=GRANDEUR[sc],
                        regime="transitoire")


def cas():
    """Liste des cas : établissements, puis scénarios."""
    l = []
    for mode in MODES:
        for nom in POINTS:
            b = boucle(mode, nom)
            d = ICI / "runs" / f"{mode}_{nom}"
            d.mkdir(parents=True, exist_ok=True)
            for sc in ("etab",) + SCENARIOS:
                fp = d / f"banc_{sc}.toml"
                l.append(dict(mode=mode, point=nom, sc=sc, b=b, dossier=d, fiche=fp,
                              cir=d / f"{sc}.cir"))
    return l


def ecrit(c, txt):
    """Écrit la netlist d'un cas et sa fiche (fenêtre lue sur le .tran)."""
    txt = entete(txt, f"{c['mode']} {c['point']} {c['sc']}")
    fen = float(re.search(r"^\.tran \S+ (\S+)", txt, re.M).group(1))
    c["cir"].write_text(txt, encoding="utf-8")
    c["fiche"].write_text(fiche(c["b"], c["sc"], fen), encoding="utf-8")


if __name__ == "__main__":
    for c in cas():
        if c["sc"] == "etab":
            ecrit(c, etab(c["b"]))
        elif c["sc"] == "demarrage":
            ecrit(c, scenario(c["b"], "demarrage", None))
        else:
            continue
        a1 = c["b"]["attendu"]["1T"]
        print(c["mode"], c["point"], c["sc"], "CCM" if c["b"]["ccm"] else "DCM",
              f"Ipk {c['b']['ipk']:.3f} A  fc {a1['fc']:.0f} Hz  MP {a1['pm']:.1f}°")
