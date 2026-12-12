"""Étude de rendement : instant de rallumage et fréquence de découpage.

VOUT est régulé (PI de l'étape 3) ; on ne change que la façon de fournir la
puissance, et l'opérateur lit à chaque point le courant d'entrée du montage :
  - soit (--rail-direct, montage du 12/12/2026) au multimètre en mA en série
    dans l'alimentation de laboratoire qui remplace l'OKI sur le rail primaire.
    La puissance est V_prim(t)·I : V_prim est lu au drain PWM coupé, au repos du
    début et de la fin, et interpolé dans le temps, comme la puissance de repos
    (l'alimentation a dérivé de 4,87 à 4,70 V pendant l'essai du 12/12) ;
  - soit au multimètre en mA EN SÉRIE dans l'alimentation de J3 (10,5 V) ;
  - soit (--shunt R) au multimètre en mV aux bornes d'une résistance R placée
    dans le fil + de J3, AVANT un condensateur de 1000 µF sur J3 : R·C filtre
    le courant pris par l'OKI, et le multimètre n'est plus dans le circuit.
    Constaté le 11/12/2026 : en mA, la lecture sautait de 10 à 16 mA PWM actif.
    La cause n'était pas la mesure mais le PWM : trous de plus de 500 µs dus
    aux relances du générateur numérique de l'AD2 (corrigé : PWM sur W1).
Les comparaisons sont faites à VOUT et charge égales, après soustraction du
courant de repos (PWM coupé), relevé au début et à la fin.

  A. instant de rallumage : à ~100 kHz, la période va de 9,5 à 10,5 µs, le
     rallumage fait un tour complet de la résonance du drain ;
  B. énergie par période : plusieurs fréquences de découpage, à D équivalent
     ajusté par le PI, chacune calée sur le creux de résonance le plus proche.

Toutes les limites passent par `Banc` (securite.py) : D équivalent plafonné,
D réel <= 30 %, t_on <= 4 µs, f dans [15, 200] kHz, facteur 2 au plus par
changement, arrêts sur VOUT et pic drain, homme mort. Une fréquence qui
dépasserait une limite est sautée, pas forcée.

Lancement (WaveForms FERMÉ) :
    py -3.12 banc/rendement.py --rail-direct [--charge-fixe 50]
Retraitement d'un essai déjà fait (puissances recalculées, figure refaite) :
    py -3.12 banc/rendement.py --retraite mesures/rendement-20261212-0901
Essai sans matériel :
    py -3.12 banc/rendement.py --simulation --court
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import securite as S  # noqa: E402
from securite import ArretSecurite, Banc, PlafondVout, sauve_json  # noqa: E402
from etalonnage import Clavier  # noqa: E402
from regulation import D_MIN_REGULATION, PI, Boucle, consigne_sure, modele_identifie, reglage  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
FACTEUR_PAS_F = 1.8          # pas de fréquence pendant un déplacement (< RAPPORT_F_MAX)
MARGE_LIMITES = 1.08         # une fréquence n'est tentée que si t_on et D réel prévus ont 8 % de marge
CLES_DRAIN = ("ton", "tdemag", "f_res", "v_on", "v_creux", "v_sommet", "pente", "pic", "vin", "plateau")
COLONNES = ["essai", "f_kHz", "periode_us", "d_eq", "d_reel", "ton_cmd_us", "ton_lu_us", "tdemag_us",
            "f_res_MHz", "v_on", "v_creux", "v_sommet", "position", "pic", "vout", "vout_eff", "i_mA",
            "tenu"]


# ------------------------------------------------------------------ lectures
def lit_nombre(attente, clavier, log, invite, delai, auto=None):
    """Attend un nombre tapé par l'opérateur en gardant la surveillance (ou la boucle) active.

    attente() fait un pas de surveillance et rend une liste de VOUT. Rend
    (valeur ou None, VOUT relevés pendant l'attente).
    """
    clavier.vide()
    log(f"  >>> {invite} (Entrée seule : passer ; stop : tout arrêter)")
    t0 = time.perf_counter()
    vs = []
    while time.perf_counter() - t0 < delai:
        vs += attente()
        if auto is not None and time.perf_counter() - t0 > 0.6:
            v = auto()
            log(f"      (simulation) lu : {v}")
            return v, vs
        s = clavier.ligne()
        if s is None:
            continue
        s = s.strip().lower().replace(",", ".").replace("ma", "").replace("mv", "").strip()
        if s == "stop":
            raise KeyboardInterrupt("stop demandé au clavier")
        if s == "":
            return None, vs
        try:
            return float(s), vs
        except ValueError:
            log(f"      « {s} » n'est pas un nombre, recommence")
    log("      (pas de lecture dans le délai)")
    return None, vs


def releve_drain(b, n=3):
    """Médiane de n analyses du drain (instant de rallumage, t_on, résonance)."""
    an = [b.mesure_rapide()["analyse"] for _ in range(n)]
    an = [a for a in an if a.get("ok")]
    if not an:
        return None
    return {c: float(np.nanmedian([a[c] for a in an])) for c in CLES_DRAIN}


def position(a):
    """0 : rallumage au creux de la résonance, 1 : au sommet."""
    if a is None or not a["v_sommet"] - a["v_creux"] > 0.05:
        return math.nan
    return (a["v_on"] - a["v_creux"]) / (a["v_sommet"] - a["v_creux"])


# ------------------------------------------------------------------ déplacements
def va_vers(b, boucle, f_cible, palier):
    """Rejoint f_cible par pas de facteur <= FACTEUR_PAS_F, la boucle régulant entre chaque pas."""
    # arrivé quand la période ne diffère plus que de moins d'un pas d'horloge (f est quantifiée)
    while abs(1 / f_cible - 1 / b.fsw) * b.dev.horloge_do > 0.6:
        r = f_cible / b.fsw
        f = b.fsw * (min(r, FACTEUR_PAS_F) if r > 1 else max(r, 1 / FACTEUR_PAS_F))
        b.regle_frequence(f)
        boucle.tient(palier)


def tentable(b, f):
    """t_on et D réel prévus à f (même D équivalent) avec la marge MARGE_LIMITES ?"""
    d_reel = b.d * math.sqrt(f / S.FSW)
    return d_reel * MARGE_LIMITES <= S.D_ABSOLU and d_reel / f * MARGE_LIMITES <= S.TON_MAX


def cale_creux(b, boucle, log, iterations=4):
    """Ajuste la période pour que le rallumage tombe au creux de résonance le plus proche."""
    for _ in range(iterations):
        a = releve_drain(b)
        if a is None:
            log("      drain illisible : pas de calage")
            return
        amp = (a["v_sommet"] - a["v_creux"]) / 2
        if amp < 0.3:
            log(f"      résonance éteinte au rallumage (±{amp:.2f} V) : pas de creux à viser")
            return
        c = (a["v_sommet"] + a["v_creux"]) / 2
        th = math.acos(min(1.0, max(-1.0, (a["v_on"] - c) / amp)))
        f_res = a["f_res"] if math.isfinite(a["f_res"]) else 1.0e6
        # descente : le creux est devant, on allonge ; remontée : il est passé, on raccourcit
        dt = (math.pi - th) / (2 * math.pi * f_res) * (1 if a["pente"] < 0 else -1)
        if abs(dt) < 15e-9:
            return
        periode = round((1 / b.fsw + dt) * 1e8) / 1e8
        try:
            b.regle_frequence(1 / periode)
        except PlafondVout as e:
            log(f"      calage arrêté : {e}")
            return
        boucle.tient(1.0)


def point(essai, b, boucle, clavier, log, args, auto):
    boucle.tient(args.stabilisation)
    a = releve_drain(b)
    ton_cmd = b.d_reel / b.fsw
    pos = position(a)
    resume = (f"{essai} : {b.fsw / 1e3:.2f} kHz ({1e6 / b.fsw:.2f} µs), t_on {ton_cmd * 1e6:.2f} µs"
              + (f", rallumage à {a['v_on']:.2f} V (creux {a['v_creux']:.2f}, sommet {a['v_sommet']:.2f})"
                 if a else ""))
    t_a = time.perf_counter() - b.t0
    i, vs = lit_nombre(lambda: [boucle.periode_sans_clavier()], clavier, log,
                       resume + f" -- {args.invite}", args.attente, auto)
    t_s = (t_a + time.perf_counter() - b.t0) / 2
    i = args.vers_mA(i)
    vs = np.array(vs) if vs else np.array([math.nan])
    tenu = bool(abs(np.nanmean(vs) - boucle.consigne) < 0.5)
    if not tenu:
        log(f"      !! VOUT moyen {np.nanmean(vs):.2f} V pour {boucle.consigne:.1f} V : point non tenu")
    g = (lambda k, f=1.0: a[k] * f if a else math.nan)
    return dict(essai=essai, f_kHz=b.fsw / 1e3, periode_us=1e6 / b.fsw, d_eq=b.d, d_reel=b.d_reel,
                ton_cmd_us=ton_cmd * 1e6, ton_lu_us=g("ton", 1e6), tdemag_us=g("tdemag", 1e6),
                f_res_MHz=g("f_res", 1e-6), v_on=g("v_on"), v_creux=g("v_creux"), v_sommet=g("v_sommet"),
                position=pos, pic=g("pic"), vout=float(np.nanmean(vs)), vout_eff=float(np.nanstd(vs)),
                i_mA=i, tenu=tenu, t_s=t_s)


def puissances(points, repos_i, repos_v, repos_t, rail_direct, vj3, r_sh, r_tot, log):
    """ΔP_in, P_out et rapport de chaque point, en place. Rend la description de la correction.

    rail_direct : P = V_prim(t)·I, V_prim et puissance de repos interpolées
    linéairement entre les deux relevés de repos (PWM coupé). Sinon : vj3 fixe,
    moins la chute dans le shunt éventuel."""
    rep = [(i, v, t) for i, v, t in zip(repos_i, repos_v, repos_t)
           if i is not None and v is not None and math.isfinite(v)]
    i_repos = float(np.mean([r[0] for r in rep])) if rep else math.nan
    if rail_direct and rep:
        if len(rep) == 1 or any(p.get("t_s") is None for p in points):
            (i0, v0, t0), (i1, v1, t1) = rep[0], rep[0]
            quoi = f"rail direct, V_prim {v0:.3f} V constant (un seul relevé de repos)"
        else:
            (i0, v0, t0), (i1, v1, t1) = rep[0], rep[-1]
            quoi = (f"rail direct, V_prim {v0:.3f} -> {v1:.3f} V et repos {v0 * i0:.2f} -> {v1 * i1:.2f} mW "
                    f"interpolés entre {t0:.0f} et {t1:.0f} s")

        def v_et_repos(t):
            a = 0.0 if t1 == t0 or t is None else (t - t0) / (t1 - t0)
            return v0 + a * (v1 - v0), v0 * i0 + a * (v1 * i1 - v0 * i0)
    else:
        quoi = f"tension fixe {vj3} V" + (f", shunt {r_sh:g} Ω" if r_sh else "")

        def v_et_repos(t):
            return None, (vj3 - i_repos * 1e-3 * r_sh) * i_repos
    for p in points:
        v, p_rep = v_et_repos(p.get("t_s"))
        if p["i_mA"] is None:
            p_in = math.nan
        elif v is not None:
            p_in = v * p["i_mA"]
        else:
            p_in = (vj3 - p["i_mA"] * 1e-3 * r_sh) * p["i_mA"]
        p["v_rail"] = v if v is not None else vj3
        p["p_in_mW"] = p_in
        p["dp_in_mW"] = p_in - p_rep
        p["p_out_mW"] = p["vout"] ** 2 / r_tot * 1e3
        p["rendement"] = p["p_out_mW"] / p["dp_in_mW"] if p["dp_in_mW"] > 0 else math.nan
    log(f"Puissance d'entrée : {quoi}")
    return quoi, i_repos


def tableau(points, log):
    log("essai  f (kHz)  t_on (µs)  rallumage (V, position)  VOUT (V)  ΔP_in (mW)  P_out (mW)  rapport")
    for p in points:
        log(f"  {p['essai']}   {p['f_kHz']:7.2f}   {p['ton_cmd_us']:6.2f}    {p['v_on']:5.2f} ({p['position']:4.2f})"
            f"           {p['vout']:6.2f}   {p['dp_in_mW']:8.1f}   {p['p_out_mW']:8.1f}   {p['rendement']:.3f}"
            + ("" if p["tenu"] else "  (non tenu)"))


def ecrit_points(dossier, points):
    colonnes = COLONNES + ["t_s", "v_rail", "p_in_mW", "dp_in_mW", "p_out_mW", "rendement"]
    with open(dossier / "points.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(colonnes)
        for p in points:
            w.writerow([p.get(c) for c in colonnes])


def fenetres_journal(dossier, res):
    """Fenêtres (début, fin), en temps du banc, de chaque invite « >>> » du journal :
    pour un essai antérieur au relevé des instants (avant le 12/12/2026 09:30)."""
    lignes = (dossier / "journal.txt").read_text(encoding="utf-8").splitlines()
    heure = (lambda l: datetime.strptime(l[1:9], "%H:%M:%S"))
    datees = [l for l in lignes if l[:1] == "[" and l[3:4] == ":"]
    ref = next(l for l in datees if "PI enclenché" in l)
    t_ref = next(m[0] for m in res["marques"] if m[1].startswith("PI enclench"))
    fen = []
    for k, l in enumerate(datees):
        if ">>>" in l:
            suivante = next((x for x in datees[k + 1:]), l)
            fen.append(("PWM COUPÉ" in l,
                        (heure(l) - heure(ref)).total_seconds() + t_ref,
                        (heure(suivante) - heure(ref)).total_seconds() + t_ref))
    return fen


def retraite(dossier):
    """Recalcule les puissances d'un essai rail direct déjà enregistré, refait la figure."""
    dossier = Path(dossier).resolve()
    res = json.loads((dossier / "resultats.json").read_text(encoding="utf-8"))
    z = np.load(dossier / "brut.npz", allow_pickle=True)
    h = z["historique"]
    points = res["points"]
    fen = fenetres_journal(dossier, res)
    fen_repos = [(a, b) for r, a, b in fen if r]
    fen_points = [(a, b) for r, a, b in fen if not r]
    if len(fen_points) != len(points):
        raise SystemExit(f"{len(fen_points)} invites de point dans le journal pour {len(points)} points")
    for p, (a, b) in zip(points, fen_points):
        p.setdefault("t_s", (a + b) / 2)
    repos_v, repos_t = [], []
    for a, b in fen_repos:
        s = (h[:, 0] > a) & (h[:, 0] < b)
        repos_v.append(float(np.nanmedian(h[s, 5])) if s.any() else math.nan)
        repos_t.append((a + b) / 2)
    lignes = []

    def log(m):
        print(m, flush=True)
        lignes.append(m)
    log(f"Retraitement de {dossier.name} ({datetime.now():%Y-%m-%d %H:%M})")
    log("Repos : " + ", ".join(f"{i} mA à {v:.3f} V ({t:.0f} s)"
                                for i, v, t in zip(res["repos_mA"], repos_v, repos_t)))
    quoi, _ = puissances(points, res["repos_mA"], repos_v, repos_t, True, res["vj3"], 0.0, res["r_totale"], log)
    tableau(points, log)
    res.update(points=points, repos_v=repos_v, repos_t_s=repos_t, puissance_entree=quoi,
               retraite=datetime.now().isoformat(timespec="seconds"))
    ecrit_points(dossier, points)
    sauve_json(dossier / "resultats.json", res)
    (dossier / "retraitement.txt").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    import figures_rendement
    print(f"Figure : {figures_rendement.trace(dossier)}")


# ------------------------------------------------------------------ principal
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--simulation", action="store_true", help="faux AD2 et faux multimètre, aucun matériel")
    ap.add_argument("--defaut", help="défaut injecté en simulation (voir simulateur.py)")
    ap.add_argument("--vprim", type=float, default=5.0, help="rail primaire attendu (sortie OKI), V")
    ap.add_argument("--vj3", type=float, default=10.5, help="tension de l'alimentation de J3, V")
    ap.add_argument("--rail-direct", action="store_true",
                    help="OKI retiré, rail primaire alimenté directement : P = V_prim(t)·I, V_prim lu au drain")
    ap.add_argument("--retraite", metavar="DOSSIER", help="recalcule les puissances d'un essai rail direct")
    ap.add_argument("--shunt", type=float, metavar="OHM",
                    help="lecture en mV aux bornes d'une résistance de OHM Ω dans le fil + de J3")
    ap.add_argument("--charge-fixe", type=float, metavar="KOHM",
                    help="charge branchée sur J5 pendant tout l'essai, kΩ (vérifiée au démarrage)")
    ap.add_argument("--consigne", type=float, default=80.0, help="VOUT régulé pendant l'essai, V")
    ap.add_argument("--ts", type=float, default=0.040, help="période de la boucle, s")
    ap.add_argument("--tau-bf", type=float, default=0.20, help="constante de temps visée en boucle fermée, s")
    ap.add_argument("--stabilisation", type=float, default=2.0, help="attente avant chaque relevé, s")
    ap.add_argument("--attente", type=float, default=180.0, help="délai maximal pour taper une lecture, s")
    ap.add_argument("--periode-a", type=float, nargs=3, default=[9.5, 10.5, 0.1], metavar=("DEBUT", "FIN", "PAS"),
                    help="balayage A de la période, µs")
    ap.add_argument("--frequences", type=float, nargs="*", default=[100, 70, 50, 35, 25, 18, 150],
                    help="balayage B, kHz, dans l'ordre")
    ap.add_argument("--sans-a", action="store_true")
    ap.add_argument("--sans-b", action="store_true")
    ap.add_argument("--court", action="store_true", help="scénario réduit (tests en simulation)")
    args = ap.parse_args()
    if args.retraite:
        retraite(args.retraite)
        return 0
    if args.rail_direct and args.shunt:
        ap.error("--rail-direct et --shunt ne vont pas ensemble")
    consigne_sure(args.consigne)
    if args.shunt is not None and not 0.5 <= args.shunt <= 100:
        ap.error("--shunt doit être entre 0,5 et 100 Ω")
    r_sh = args.shunt or 0.0
    unite = "mV aux bornes du shunt" if args.shunt else "mA"
    args.invite = f"tape la valeur lue au multimètre, en {unite}"
    args.vers_mA = (lambda x: None if x is None else (x / args.shunt if args.shunt else x))
    for f in args.frequences:
        if not S.F_MIN <= f * 1e3 <= S.F_MAX:
            ap.error(f"{f} kHz hors [{S.F_MIN / 1e3:.0f}, {S.F_MAX / 1e3:.0f}] kHz")
    deb, fin, pas = args.periode_a
    if not (0 < pas and 1e6 / S.F_MAX <= deb < fin <= 1e6 / S.F_MIN):
        ap.error("--periode-a incohérent")
    periodes_a = np.arange(deb, fin + pas / 2, pas)
    freqs_b = list(args.frequences)
    if args.court:
        periodes_a, freqs_b = np.array([9.7, 10.2]), [50, 150]
        args.stabilisation = min(args.stabilisation, 0.5)

    horo = datetime.now().strftime("%Y%m%d-%H%M%S" if args.simulation else "%Y%m%d-%H%M")
    dossier = RACINE / "mesures" / (("simulation-" if args.simulation else "") + f"rendement-{horo}")
    base, k = dossier, 1
    while True:
        try:
            dossier.mkdir(parents=True)
            break
        except FileExistsError:
            k += 1
            dossier = base.with_name(f"{base.name}-{k}")
    lignes_log = []

    def log(s=""):
        s = f"[{datetime.now():%H:%M:%S}] {s}" if s else s
        print(s, flush=True)
        lignes_log.append(s)

    if args.simulation:
        etalon = (S.gain_theorique(), -0.012 * S.gain_theorique())
    else:
        f_et = RACINE / "mesures" / "etalon-fb.json"
        if not f_et.exists():
            log("!! mesures/etalon-fb.json absent : lancer d'abord banc/etalonnage.py")
            return 1
        e = json.loads(f_et.read_text(encoding="utf-8"))
        etalon = (e["gain_V_par_V"], e["offset_V"])
    r_fixe = args.charge_fixe * 1e3 if args.charge_fixe else None
    r_tot = S.R_CHARGE if not r_fixe else 1 / (1 / S.R_CHARGE + 1 / r_fixe)
    mod = modele_identifie(args.simulation, r_fixe, args.vprim)
    if mod is None:
        log("!! pas d'identification à cette charge : lancer banc/identification.py"
            + (f" --charge-fixe {args.charge_fixe:g}" if r_fixe else ""))
        return 1
    kp, ti = reglage(mod[0], mod[1], args.tau_bf)
    log(f"Modèle ({mod[2]}) : K = {mod[0] / 100:.2f} V par %, tau = {mod[1] * 1e3:.0f} ms ; "
        f"PI : Kp = {kp * 100:.4f} % par V, Ti = {ti * 1e3:.0f} ms")
    log(f"VOUT régulé à {args.consigne:.0f} V sur {r_tot / 1e3:.1f} kΩ ({args.consigne ** 2 / r_tot * 1e3:.0f} mW)")
    log("A : " + ("sauté" if args.sans_a else f"période {periodes_a[0]:.2f} -> {periodes_a[-1]:.2f} µs, "
                  f"{len(periodes_a)} points"))
    log("B : " + ("sauté" if args.sans_b else ", ".join(f"{f:g}" for f in freqs_b) + " kHz, calés sur un creux"))
    log(f"Limites : D équivalent <= {S.D_MAX:.0%}" + (f" ({S.D_MAX_CHARGE:.0%} charge vérifiée)" if r_fixe else "")
        + f", D réel <= {S.D_ABSOLU:.0%}, t_on <= {S.TON_MAX * 1e6:.0f} µs, f dans [{S.F_MIN / 1e3:.0f}, "
        f"{S.F_MAX / 1e3:.0f}] kHz, arrêt si VOUT > {S.VOUT_ARRET:.0f} V ou pic drain > {S.DRAIN_ARRET:.0f} V")
    log((f"Multimètre en mV aux bornes du shunt de {args.shunt:g} Ω (fil + de J3, avant le condensateur)"
         if args.shunt else "Multimètre en mA EN SÉRIE dans l'alimentation de J3")
        + " ; VOUT est lu par FB_EXT (étalonné).")
    log("L'alimentation de J3 reste sous TON contrôle : le script ne peut pas la couper.")
    log("Arrêt à tout moment : Ctrl+C, ou taper « stop » + Entrée.")
    if not args.simulation:
        if input("Taper GO + Entrée pour ouvrir l'AD2 et démarrer : ").strip() != "GO":
            log("Abandon, rien n'a été lancé.")
            return 1
    clavier = Clavier()
    statut, boucle, historique, points, repos = "terminé", None, [], [], []
    repos_v, repos_t = [], []

    def releve_repos(b, invite):
        n0 = len(b.historique)
        t_a = time.perf_counter() - b.t0
        i, _ = lit_nombre(surveille, clavier, log, invite, args.attente, auto)
        vins = [x[5] for x in b.historique[n0:] if x[5] is not None]
        repos.append(args.vers_mA(i))
        repos_v.append(float(np.median(vins)) if vins else math.nan)
        repos_t.append((t_a + time.perf_counter() - b.t0) / 2)
        log(f"      V_prim au repos {repos_v[-1]:.3f} V")
    b = None
    try:
        with Banc(vin_attendu=args.vprim, simulation=args.simulation, defaut=args.defaut,
                  etalon=etalon, journal=log, charge_fixe=r_fixe) as b:
            auto = ((lambda: round(b.dev.courant_entree_mA(*((args.vprim, False) if args.rail_direct else ()))
                                   * (args.shunt or 1), 2)) if args.simulation
                    else None)
            surveille = (lambda: [m["vout_fb"] for m in b.attends(0.3)])
            releve_repos(b, f"PWM COUPÉ (repos) : {args.invite}")
            b.test_homme_mort()
            if r_fixe and not b.verifie_charge():
                b._arret("charge déclarée non vérifiée : essai abandonné, rien au-delà de 5 %")
            b.rampe_vers(S.D_DEMARRAGE)
            b.attends(1.0)
            pi = PI(kp, ti, args.ts, D_MIN_REGULATION, b.plafond_D(), S.PAS_D_MAX)
            boucle = Boucle(b, pi, args.ts, 5, log, clavier)
            boucle.demarre()
            boucle.rampe(50.0, 20.0, 1.0)
            boucle.rampe(args.consigne, 20.0, 2.0)

            if not args.sans_a:
                boucle.marque("A : instant de rallumage")
                for per in periodes_a:
                    b.regle_frequence(1e6 / per)
                    points.append(point("A", b, boucle, clavier, log, args, auto))
                va_vers(b, boucle, S.FSW, 1.0)
            if not args.sans_b:
                boucle.marque("B : fréquence de découpage")
                for f in freqs_b:
                    f = f * 1e3
                    if not tentable(b, f):
                        log(f"  {f / 1e3:g} kHz sauté : t_on ou D réel prévus trop près de leur limite "
                            f"(D réel {b.d * math.sqrt(f / S.FSW):.1%}, t_on "
                            f"{b.d * math.sqrt(f / S.FSW) / f * 1e6:.2f} µs)")
                        continue
                    try:
                        va_vers(b, boucle, f, 1.5)
                    except PlafondVout as e:
                        log(f"  {f / 1e3:g} kHz sauté : {e}")
                        continue
                    cale_creux(b, boucle, log)
                    points.append(point("B", b, boucle, clavier, log, args, auto))
                va_vers(b, boucle, S.FSW, 1.0)
            boucle.rampe(50.0, 20.0, 1.0)
            boucle.marque("PI arrêté")
            b.rampe_vers(0)
            releve_repos(b, f"PWM COUPÉ (repos, fin) : {args.invite}")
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
    rep = [x for x in repos if x is not None]
    if len(rep) == 2:
        log(f"Courant de repos : {rep[0]:.2f} puis {rep[1]:.2f} mA (dérive {rep[1] - rep[0]:+.2f} mA)")
    quoi, i_repos = puissances(points, repos, repos_v, repos_t, args.rail_direct, args.vj3, r_sh, r_tot, log)
    tableau(points, log)
    ecrit_points(dossier, points)
    lignes = boucle.lignes if boucle else []
    h = np.array([[x if x is not None else np.nan for x in ligne] for ligne in historique]) \
        if historique else np.zeros((0, 6))
    np.savez_compressed(dossier / "brut.npz", boucle=np.array(lignes) if lignes else np.zeros((0, 11)),
                        historique=h,
                        historique_colonnes=np.array(["t_s", "d_eq", "vout_fb", "vout_drain", "pic", "vin"]))
    sauve_json(dossier / "resultats.json", dict(
        date=datetime.now().isoformat(timespec="seconds"), simulation=args.simulation, defaut=args.defaut,
        statut=statut, consigne=args.consigne, charge_fixe=r_fixe, r_totale=r_tot, vj3=args.vj3, shunt_ohm=args.shunt,
        rail_direct=args.rail_direct, puissance_entree=quoi, repos_v=repos_v, repos_t_s=repos_t,
        repos_mA=repos, i_repos_mA=i_repos, etalon_fb=etalon,
        pi=dict(kp=kp, ti=ti, ts=args.ts, tau_bf=args.tau_bf, modele=mod[2]),
        marques=boucle.marques if boucle else [], points=points))
    (dossier / "journal.txt").write_text("\n".join(lignes_log) + "\n", encoding="utf-8")
    log(f"Données : {dossier}")
    if points:
        import figures_rendement
        log(f"Figure : {figures_rendement.trace(dossier)}")
    return 0 if statut == "terminé" else 2


if __name__ == "__main__":
    sys.exit(main())
