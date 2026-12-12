"""Étape 2 : identification du prototype autour de D = 10 %.

Trois essais, dans cet ordre, sous la surveillance du banc (`securite.Banc`) :

1. Balayage statique fin : D de 5 à 12,5 % par pas de 0,5 % (montée), puis
   retour à 10 % en mesurant aussi chaque pas (descente). Chaque point :
   régime établi, FB_EXT moyen (étalon de l'étape 1) et forme d'onde du
   drain (t_on, V_prim, plateau). Sert à localiser le décrochage de
   rendement vu entre 7,5 et 10 % à l'étalonnage.
2. Échelons de D autour du centre (10 % -> 10,5 % -> 10 %, deux fois) :
   VOUT(t) relevé toutes les ~16 ms, ajusté par un premier ordre. Modèle DCM
   à charge résistive : tau = R·C / 2.
3. Décharge : depuis 5 %, PWM coupé, VOUT(t) relevé. Modèle : tau = R·C.
   Le rapport des deux constantes de temps (attendu 1/2) vérifie le modèle
   sans dépendre de la valeur de C.

Au centre, après les échelons, deux lectures au multimètre peuvent être
tapées : VOUT sur J5 (recoupe l'étalon) et TAP_HT, l'entrée de l'AMC0311R
(sur R_DIV_BOT1, < 2 V). Si TAP_HT = VOUT / PONT, l'écart de gain de FB_EXT
vient de l'AMC ; sinon, du pont ou d'une charge sur son entrée.

Lancement (WaveForms FERMÉ, alimentation de J3 présente, sonde x10
compensée sur le drain, multimètre sur J5) :
    py -3.12 banc/identification.py
Essai sans matériel :
    py -3.12 banc/identification.py --simulation
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
from scipy.optimize import curve_fit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import securite as S  # noqa: E402
from securite import ArretSecurite, Banc, sauve_json  # noqa: E402
from etalonnage import Clavier, mesure_palier, stabilise  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
ARRET_MONTEE = 105.0       # V : au-delà, le balayage ne monte plus
R_NOMINALE = S.R_CHARGE    # 2x100k ∥ 490k (pont tel que monté)
R_MULTIMETRE = 10e6        # entrée du multimètre sur J5
C_NOMINALE = 2.1e-6        # WIMA 2 µF + C_HT1 100 nF
LP, T = 25e-6, 1 / S.FSW


# ------------------------------------------------------------------ modèle
def r_base(r_fixe=None):
    """Charge permanente du montage, plus la charge fixe ajoutée sur J5 s'il y en a une."""
    return R_NOMINALE if not r_fixe else 1 / (1 / R_NOMINALE + 1 / r_fixe)


def r_charge(multimetre_j5, r_fixe=None):
    r = r_base(r_fixe)
    return 1 / (1 / r + 1 / R_MULTIMETRE) if multimetre_j5 else r


def vout_dcm(d_eff, vprim, r):
    """VOUT du flyback DCM sans pertes : D·V_prim·sqrt(R·T / 2Lp)."""
    return d_eff * vprim * math.sqrt(r * T / (2 * LP))


def premier_ordre(t, v0, dv, tau, td):
    x = np.clip(t - td, 0, None)
    return v0 + dv * (1 - np.exp(-x / tau))


# td : petit décalage entre l'instant noté du changement de D et la datation des
# mesures (milieu de fenêtre) ; laissé libre des deux côtés pour ne pas biaiser tau
TD_BORNES = (-0.02, 0.05)


def ajuste_echelon(tc, v, t0, avant=0.4, v_final=None):
    """Ajuste v0 + dv·(1 − exp(−(t − t0 − td)/tau)) sur les points datés tc.

    v_final imposé (décharge : 0 V) quand la fin du transitoire n'est pas lisible.
    """
    tr = tc - t0
    sel = tr > -avant
    tr, v = tr[sel], v[sel]
    pre, fin = v[tr < 0], v[tr > tr.max() - 0.3]
    if len(pre) < 3 or (v_final is None and len(fin) < 3):
        return None
    v0 = float(pre.mean())
    try:
        if v_final is None:
            p, cov = curve_fit(premier_ordre, tr, v, p0=[v0, float(fin.mean()) - v0, 0.15, 0.0],
                               bounds=([-np.inf, -np.inf, 0.005, TD_BORNES[0]],
                                       [np.inf, np.inf, 5.0, TD_BORNES[1]]))
            err = np.sqrt(np.diag(cov))
        else:
            g = lambda t, a, tau, td: premier_ordre(t, a, v_final - a, tau, td)  # noqa: E731
            q, cq = curve_fit(g, tr, v, p0=[v0, 0.3, 0.0],
                              bounds=([-np.inf, 0.005, TD_BORNES[0]], [np.inf, 5.0, TD_BORNES[1]]))
            p = [q[0], v_final - q[0], q[1], q[2]]
            err = np.r_[np.sqrt(np.diag(cq))[0], 0.0, np.sqrt(np.diag(cq))[1:]]
    except RuntimeError:
        return None
    res = v - premier_ordre(tr, *p)
    return dict(v0=float(p[0]), dv=float(p[1]), tau=float(p[2]), td=float(p[3]),
                tau_err=float(err[2]), rms=float(np.sqrt(np.mean(res ** 2))), n=int(len(tr)))


# ------------------------------------------------------------------ essais
def enregistre(b, duree, serie, phase):
    """Surveille pendant `duree` s en gardant chaque mesure datée (milieu de fenêtre)."""
    def garde(m):
        a = m.get("analyse") or {}
        serie.append(dict(tc=m["tc"], d=b.d, vout_fb=m["vout_fb"], fb=m["fb"],
                          rapide="analyse" in m, vout_drain=m.get("vout_drain"),
                          vin=a.get("vin") if a.get("ok") else None, phase=phase))
    b.attends(duree, rappel=garde)


def point_statique(b, sens, stabilisation, log):
    stabilise(b, stabilisation, log)
    p = mesure_palier(b)
    p.pop("_brut")
    p["vout_fb"] = b.vout_fb(p["fb"])
    p["sens"] = sens
    log(f"  D {b.d:6.2%} ({sens:7s}) : VOUT FB {p['vout_fb']:6.1f} V | drain {p['vout_drain']:6.1f} V | "
        f"t_on {p['ton'] * 1e9:5.0f} ns | V_prim {p['vin']:.3f} V | pic {p['pic']:.1f} V")
    return p


def balayage(b, d_bas, d_haut, d_retour, stabilisation, log):
    pas = S.PAS_D_MAX
    points = []
    log(f"=== 1. Balayage statique {d_bas:.1%} -> {d_haut:.1%} -> {d_retour:.1%}, pas {pas:.1%}")
    b.rampe_vers(d_bas)
    points.append(point_statique(b, "montée", stabilisation, log))
    while b.d < d_haut - 1e-9:
        if max(points[-1]["vout_fb"], points[-1]["vout_drain"]) > ARRET_MONTEE or \
                not b.rampe_vers(min(d_haut, b.d + pas)):
            log(f"  VOUT > {ARRET_MONTEE:.0f} V : fin de la montée à D = {b.d:.1%}")
            break
        points.append(point_statique(b, "montée", stabilisation, log))
    while b.d > d_retour + 1e-9:
        b.rampe_vers(max(d_retour, b.d - pas))
        points.append(point_statique(b, "descente", stabilisation, log))
    return points


def echelons(b, centre, ampl, n, duree, serie, log):
    log(f"=== 2. Échelons {centre:.1%} <-> {centre + ampl:.1%}, {n} aller-retour, {duree:.1f} s chacun")
    b.rampe_vers(centre)
    stabilise(b, 2.0, log)
    liste = []
    for i in range(n):
        for cible, nom in ((centre + ampl, "montée"), (centre, "descente")):
            enregistre(b, 0.5, serie, f"avant {nom} {i + 1}")
            b.regle_D(cible)
            t0 = b.t_dernier_D
            enregistre(b, duree, serie, f"échelon {nom} {i + 1}")
            liste.append(dict(nom=f"{nom} {i + 1}", t0=t0, d_avant=cible - (ampl if nom == "montée" else -ampl),
                              d_apres=cible))
            log(f"  échelon {nom} {i + 1} : D -> {cible:.2%} à t = {t0:.3f} s")
    return liste


def decharge(b, depuis, duree, serie, log):
    log(f"=== 3. Décharge : D = {depuis:.0%} stable, puis PWM coupé, {duree:.1f} s")
    b.rampe_vers(depuis)
    stabilise(b, 2.0, log)
    enregistre(b, 0.5, serie, "avant décharge")
    b.regle_D(0)
    t0 = b.t_dernier_D
    enregistre(b, duree, serie, "décharge")
    return dict(nom="décharge", t0=t0, d_avant=depuis, d_apres=0.0)


def demande_valeur(b, clavier, message, attente, log):
    clavier.vide()
    log(f"  >>> {message} : tape la valeur en volts + Entrée (Entrée seule : passer ; stop : tout arrêter)")
    fin = time.perf_counter() + attente
    vfb = []
    while time.perf_counter() < fin:
        vfb += [m["vout_fb"] for m in b.attends(0.3)]
        s = clavier.ligne()
        if s is None:
            continue
        s = s.strip().lower().replace(",", ".").rstrip("v").strip()
        if s == "stop":
            raise KeyboardInterrupt("stop demandé au clavier")
        if s == "":
            return None, vfb
        try:
            return float(s), vfb
        except ValueError:
            log(f"  « {s} » n'est pas un nombre, recommence")
    log("  (pas de lecture dans le délai)")
    return None, vfb


# ------------------------------------------------------------------ analyse
def analyse(serie, liste, decharge_, points, r, r_decharge):
    tc = np.array([x["tc"] for x in serie])
    v = np.array([x["vout_fb"] for x in serie])
    lent = ~np.array([x["rapide"] for x in serie])
    resultats = []
    for e in liste + ([decharge_] if decharge_ else []):
        fen = lent & (tc > e["t0"] - 0.6) & (tc < e["t0"] + 3.0)
        if e["nom"] == "décharge":
            # sous ~5 V, FB_EXT sort de la plage linéaire de l'AMC (VFSR min 77 mV)
            fen &= (v > 5.0) | (tc < e["t0"])
        # pas de recouvrement avec l'échelon suivant
        suivants = [x["t0"] for x in liste if x["t0"] > e["t0"]]
        if suivants:
            fen &= tc < min(suivants) - 0.05
        f = ajuste_echelon(tc[fen], v[fen], e["t0"], v_final=0.0 if e["nom"] == "décharge" else None)
        if f is None:
            continue
        dd = e["d_apres"] - e["d_avant"]
        f.update(nom=e["nom"], t0=e["t0"], d_avant=e["d_avant"], d_apres=e["d_apres"],
                 gain_V_par_D=f["dv"] / dd if dd else None)
        resultats.append(f)
    charge = [x for x in resultats if x["nom"] != "décharge"]
    dech = [x for x in resultats if x["nom"] == "décharge"]
    synth = dict(r_charge=r, c_nominale=C_NOMINALE,
                 r_decharge=r_decharge,
                 tau_modele_charge=r * C_NOMINALE / 2, tau_modele_decharge=r_decharge * C_NOMINALE)
    if charge:
        synth["tau_echelons"] = float(np.mean([x["tau"] for x in charge]))
        synth["tau_echelons_dispersion"] = float(np.std([x["tau"] for x in charge]))
        synth["pole_echelons_Hz"] = 1 / (2 * math.pi * synth["tau_echelons"])
        synth["gain_petit_signal_V_par_D"] = float(np.mean([x["gain_V_par_D"] for x in charge]))
    if dech:
        synth["tau_decharge"] = dech[0]["tau"]
        synth["c_depuis_decharge"] = dech[0]["tau"] / r_decharge
    if charge and dech:
        synth["rapport_tau"] = synth["tau_echelons"] / synth["tau_decharge"]
    # pente statique autour du centre, depuis le balayage (même grandeur que le gain petit signal)
    if points:
        x = np.array([p["d_eff"] for p in points])
        y = np.array([p["vout_fb"] for p in points])
        vp = np.array([p["vin"] for p in points])
        for p in points:
            p["vout_modele"] = vout_dcm(p["d_eff"], p["vin"], r)
            p["eta_apparent"] = (p["vout_fb"] / p["vout_modele"]) ** 2
        synth["v_prim_moyen"] = float(np.nanmean(vp))
        if charge:
            dc = 0.5 * (charge[0]["d_avant"] + charge[0]["d_apres"])
            proches = [p for p in points if abs(p["d"] - dc) <= 0.0051]
            if len(proches) >= 2:
                xs = np.array([p["d"] for p in proches])
                ys = np.array([p["vout_fb"] for p in proches])
                synth["pente_statique_V_par_D"] = float(np.polyfit(xs, ys, 1)[0])
        synth["gain_modele_V_par_D"] = vout_dcm(1.0, synth["v_prim_moyen"], r)
    return resultats, synth


def compte_rendu(resultats, synth, lectures, log):
    for x in resultats:
        log(f"  {x['nom']:12s} : tau = {x['tau'] * 1e3:6.1f} ± {x['tau_err'] * 1e3:.1f} ms, "
            f"ΔVOUT = {x['dv']:+7.2f} V, retard {x['td'] * 1e3:.1f} ms, résidu {x['rms']:.2f} V eff.")
    if "tau_echelons" in synth:
        log(f"Échelons : tau = {synth['tau_echelons'] * 1e3:.1f} ms (modèle R·C/2 : "
            f"{synth['tau_modele_charge'] * 1e3:.1f} ms), pôle {synth['pole_echelons_Hz']:.2f} Hz ; "
            f"gain petit signal {synth['gain_petit_signal_V_par_D'] / 100:.2f} V par % de D")
    if "tau_decharge" in synth:
        log(f"Décharge : tau = {synth['tau_decharge'] * 1e3:.1f} ms (modèle R·C : "
            f"{synth['tau_modele_decharge'] * 1e3:.1f} ms) -> C = {synth['c_depuis_decharge'] * 1e6:.2f} µF")
    if "rapport_tau" in synth:
        log(f"Rapport tau échelon / tau décharge = {synth['rapport_tau']:.3f} (modèle DCM : 0,5 ; "
            f"corrigé des charges R : {synth['rapport_tau'] * synth['r_decharge'] / synth['r_charge']:.3f})")
    if "pente_statique_V_par_D" in synth:
        log(f"Pente statique au centre (balayage) : {synth['pente_statique_V_par_D'] / 100:.2f} V par % ; "
            f"modèle sans pertes : {synth['gain_modele_V_par_D'] / 100:.2f} V par %")
    if (lectures.get("tap_ht") or {}).get("valeur") and lectures["tap_ht"]["vout_fb"]:
        tap = lectures["tap_ht"]
        log(f"TAP_HT = {tap['valeur']} V pour VOUT FB = {tap['vout_fb']:.2f} V : rapport "
            f"{tap['vout_fb'] / tap['valeur']:.2f} (pont {S.PONT:.1f})")


def reanalyse(dossier):
    """Recalcule synthèse et figures d'un essai déjà mesuré (constantes du montage mises à jour)."""
    dossier = Path(dossier)
    res = json.loads((dossier / "resultats.json").read_text(encoding="utf-8"))
    brut = np.load(dossier / "brut.npz")
    cols = list(brut["serie_colonnes"])
    serie = [dict({c: float(l[i]) for i, c in enumerate(cols)}, phase=str(ph))
             for l, ph in zip(brut["serie"], brut["serie_phase"])]
    for x in serie:
        x["rapide"] = bool(x["rapide"])
    liste = [dict(nom=e["nom"], t0=e["t0"], d_avant=e["d_avant"], d_apres=e["d_apres"])
             for e in res["echelons"] if e["nom"] != "décharge"]
    dech = next((dict(nom="décharge", t0=e["t0"], d_avant=e["d_avant"], d_apres=0.0)
                 for e in res["echelons"] if e["nom"] == "décharge"), None)
    r_fixe = res.get("charge_fixe")
    r = r_charge(res["multimetre_j5"] == "oui", r_fixe)
    lectures = res.get("lectures", {})
    r_dech = r_base(r_fixe) if (lectures.get("tap_ht") or {}).get("valeur") is not None else r
    resultats, synth = analyse(serie, liste, dech, res["balayage"], r, r_dech)
    lignes = []

    def log(s):
        print(s)
        lignes.append(s)
    log(f"Ré-analyse {datetime.now():%Y-%m-%d %H:%M} : pont {S.PONT:.1f}, R = {r / 1e3:.1f} kΩ "
        f"(échelons), {r_dech / 1e3:.1f} kΩ (décharge)")
    compte_rendu(resultats, synth, lectures, log)
    res.update(synthese=synth, echelons=resultats,
               modele=dict(res["modele"], R_nominale=R_NOMINALE, pont=S.PONT))
    sauve_json(dossier / "resultats.json", res)
    with open(dossier / "journal.txt", "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(lignes) + "\n")
    import figures_identification
    return figures_identification.trace(dossier)


# ------------------------------------------------------------------ principal
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--simulation", action="store_true", help="faux AD2, aucun matériel")
    ap.add_argument("--defaut", help="défaut injecté en simulation (voir simulateur.py)")
    ap.add_argument("--vprim", type=float, default=5.0, help="rail primaire attendu (sortie OKI), V")
    ap.add_argument("--centre", type=float, default=10.0, help="D central des échelons, %%")
    ap.add_argument("--amplitude", type=float, default=0.5, help="échelon de D, %% (au plus 0,5)")
    ap.add_argument("--repetitions", type=int, default=2)
    ap.add_argument("--duree-echelon", type=float, default=2.0, help="s")
    ap.add_argument("--balayage", type=float, nargs=2, default=[5.0, 12.5], help="D bas et haut, %%")
    ap.add_argument("--stabilisation", type=float, default=1.5, help="s minimum par point")
    ap.add_argument("--sans-balayage", action="store_true")
    ap.add_argument("--sans-decharge", action="store_true")
    ap.add_argument("--sans-multimetre", action="store_true", help="pas de lectures tapées")
    ap.add_argument("--multimetre-j5", choices=["oui", "non"], default="oui",
                    help="multimètre branché sur J5 pendant l'essai (10 MΩ en parallèle sur la charge)")
    ap.add_argument("--attente-multimetre", type=float, default=90.0)
    ap.add_argument("--charge-fixe", type=float, metavar="kOHM",
                    help="charge branchée sur J5 pendant tout l'essai, kΩ (vérifiée au démarrage, "
                         f"autorise alors D jusqu'à {S.D_MAX_CHARGE:.0%})")
    ap.add_argument("--reanalyse", metavar="DOSSIER", help="recalcule un essai existant, sans matériel")
    args = ap.parse_args()
    if args.reanalyse:
        for fig in reanalyse(args.reanalyse):
            print(f"Figure : {fig}")
        return 0
    if not 0 < args.amplitude <= 100 * S.PAS_D_MAX + 1e-9:
        ap.error(f"--amplitude doit être dans ]0, {100 * S.PAS_D_MAX}] %")

    horo = datetime.now().strftime("%Y%m%d-%H%M%S" if args.simulation else "%Y%m%d-%H%M")
    dossier = RACINE / "mesures" / (("simulation-" if args.simulation else "") + f"identification-{horo}")
    base, k = dossier, 1
    while True:      # deux essais dans la même minute (ou seconde) : jamais le même dossier
        try:
            dossier.mkdir(parents=True)
            break
        except FileExistsError:
            k += 1
            dossier = base.with_name(f"{base.name}-{k}")
    lignes = []

    def log(s=""):
        s = f"[{datetime.now():%H:%M:%S}] {s}" if s else s
        print(s, flush=True)
        lignes.append(s)

    etalon = None
    f_etalon = RACINE / "mesures" / "etalon-fb.json"
    if args.simulation:
        # étalon simulé : le faux AD2 ajoute 12 mV à FB_EXT (comme un offset réel
        # que l'étape 1 aurait mesuré), sinon la décharge ajustée vers 0 V est biaisée
        etalon = (S.gain_theorique(), -0.012 * S.gain_theorique())
        log("Simulation : étalon simulé (gain théorique, offset du faux AD2)")
    elif f_etalon.exists():
        e = json.loads(f_etalon.read_text(encoding="utf-8"))
        etalon = (e["gain_V_par_V"], e["offset_V"])
        log(f"Étalon FB_EXT ({e['source']}) : VOUT = {etalon[0]:.3f} x FB_EXT + {etalon[1]:.2f} V")
    else:
        log("!! mesures/etalon-fb.json absent : lancer d'abord banc/etalonnage.py")
        return 1
    r_fixe = args.charge_fixe * 1e3 if args.charge_fixe else None
    r = r_charge(args.multimetre_j5 == "oui", r_fixe)
    if r_fixe:
        log(f"Charge fixe déclarée sur J5 : {r_fixe / 1e3:.0f} kΩ (à brancher AVANT GO, pour tout l'essai)")
    log(f"Identification autour de D = {args.centre} % -- charge modèle R = {r / 1e3:.1f} kΩ "
        f"(multimètre sur J5 : {args.multimetre_j5}), C = {C_NOMINALE * 1e6:.1f} µF")
    log(f"Modèle : tau échelon = R·C/2 = {r * C_NOMINALE / 2 * 1e3:.0f} ms ; "
        f"tau décharge = R·C = {r * C_NOMINALE * 1e3:.0f} ms")
    log(f"Plafond D {S.D_MAX:.0%}"
        + (f" ({S.D_MAX_CHARGE:.0%} une fois la charge vérifiée)" if r_fixe else "") + f" ; arrêt si VOUT > {S.VOUT_ARRET:.0f} V ou pic drain > {S.DRAIN_ARRET:.0f} V")
    log("L'alimentation de J3 (VIN, entrée OKI) reste sous TON contrôle : le script ne peut pas la couper.")
    log("Arrêt à tout moment : Ctrl+C, ou taper « stop » + Entrée.")
    if not args.simulation:
        if input("Taper GO + Entrée pour ouvrir l'AD2 et démarrer : ").strip() != "GO":
            log("Abandon, rien n'a été lancé.")
            return 1
    clavier = Clavier()
    centre, ampl = args.centre / 100, args.amplitude / 100
    serie, points, liste, dech, lectures = [], [], [], None, {}
    statut, historique = "terminé", []
    b = None
    try:
        with Banc(vin_attendu=args.vprim, simulation=args.simulation, defaut=args.defaut,
                  etalon=etalon, journal=log, charge_fixe=r_fixe) as b:
            b.test_homme_mort()
            if r_fixe and not b.verifie_charge():
                b._arret("charge déclarée non vérifiée : essai abandonné, rien au-delà de 5 %")
            if not args.sans_balayage:
                points = balayage(b, args.balayage[0] / 100, args.balayage[1] / 100, centre,
                                  args.stabilisation, log)
            liste = echelons(b, centre, ampl, args.repetitions, args.duree_echelon, serie, log)
            if not args.sans_multimetre:
                if args.simulation:
                    log("  (lectures multimètre non simulées)")
                else:
                    stabilise(b, 1.0, log)
                    for cle, msg in (("vout_j5", f"D = {b.d:.1%} stable. Lis VOUT sur J5"),
                                     ("tap_ht", "Déplace le multimètre sur TAP_HT (entrée de l'AMC, "
                                                "R_DIV_BOT1, < 2 V) et lis la tension ; "
                                                "laisse-le ensuite sur TAP_HT")):
                        val, vfb = demande_valeur(b, clavier, msg, args.attente_multimetre, log)
                        lectures[cle] = dict(valeur=val, vout_fb=float(np.mean(vfb)) if vfb else None)
                        if val is not None and vfb:
                            log(f"  {cle} = {val} V ; VOUT FB pendant la lecture = {np.mean(vfb):.2f} V")
            if not args.sans_decharge:
                b.rampe_vers(S.D_DEMARRAGE)
                dech = decharge(b, S.D_DEMARRAGE, 2.0, serie, log)
            else:
                b.rampe_vers(0)
    except ArretSecurite as e:
        statut = f"arrêt de sécurité : {e}"
        log(f"!! {statut}")
    except KeyboardInterrupt as e:
        statut = f"interrompu : {e}"
        log(f"!! {statut}")
    finally:
        if b is not None:
            historique = b.historique

    # ------------------------------------------------------------ résultats
    # multimètre déplacé de J5 vers TAP_HT avant la décharge : la charge n'est plus que R nominale
    r_dech = r_base(r_fixe) if (lectures.get("tap_ht") or {}).get("valeur") is not None else r
    if not serie:  # arrêt avant la première mesure : rien à analyser, mais le journal est gardé
        log(f"Aucune mesure ; journal : {dossier}")
        (dossier / "resultats.json").write_text(
            json.dumps({"date": datetime.now().isoformat(timespec="seconds"), "statut": statut},
                       ensure_ascii=False, indent=1), encoding="utf-8")
        (dossier / "journal.txt").write_text("\n".join(lignes) + "\n", encoding="utf-8")
        return 1
    resultats, synth = analyse(serie, liste, dech, points, r, r_dech)
    compte_rendu(resultats, synth, lectures, log)

    h = np.array([[x if x is not None else np.nan for x in ligne] for ligne in historique]) \
        if historique else np.zeros((0, 6))
    cle_num = ["tc", "d", "vout_fb", "fb", "rapide", "vout_drain", "vin"]
    np.savez_compressed(
        dossier / "brut.npz", historique=h,
        historique_colonnes=np.array(["t_s", "d", "vout_fb", "vout_drain", "pic", "vin"]),
        serie=np.array([[np.nan if x[c] is None else float(x[c]) for c in cle_num] for x in serie]),
        serie_colonnes=np.array(cle_num), serie_phase=np.array([x["phase"] for x in serie]))
    colonnes = ["sens", "d", "d_eff", "ton", "tdemag", "f_res", "vin", "plateau", "vout_drain",
                "fb", "fb_ecart", "vout_fb", "vout_modele", "eta_apparent", "pic", "n_formes"]
    with open(dossier / "balayage.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(colonnes)
        for p in points:
            w.writerow(["" if p.get(c) is None else p.get(c) for c in colonnes])
    sauve_json(dossier / "resultats.json", dict(
        date=datetime.now().isoformat(timespec="seconds"), simulation=args.simulation,
        defaut=args.defaut, statut=statut, vprim_attendu=args.vprim, etalon_fb=etalon,
        multimetre_j5=args.multimetre_j5, charge_fixe=r_fixe, centre=centre, amplitude=ampl,
        modele=dict(R_nominale=R_NOMINALE, R_base=r_base(r_fixe), R_multimetre=R_MULTIMETRE, C=C_NOMINALE, Lp=LP, T=T),
        synthese=synth, echelons=resultats, lectures=lectures, balayage=points))
    (dossier / "journal.txt").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    log(f"Données : {dossier}")
    if serie or points:
        import figures_identification
        for fig in figures_identification.trace(dossier):
            log(f"Figure : {fig}")
    return 0 if statut == "terminé" else 2


if __name__ == "__main__":
    sys.exit(main())
