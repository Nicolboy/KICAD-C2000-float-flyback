"""Étape 3 : régulation PI discrète de VOUT, calculée en Python, appliquée par l'AD2.

Boucle cadencée à Ts (40 ms par défaut) :
  mesure lente de FB_EXT (16 ms, filtrée) -> VOUT étalonné -> PI -> D,
  une forme d'onde du drain toutes les N périodes (surveillance du banc).
Le rapport cyclique ne passe QUE par `Banc.regle_D` : plafond D, pas maximal
de 0,5 % par période, refus de monter au-delà de 105 V, homme mort, arrêts
de sécurité restent actifs. La consigne est plafonnée à 100 V dans le code.

Réglage par compensation du pôle (modèle de l'étape 2, G(s) = K / (1 + tau·s)) :
  Ti = tau,  Kp = tau / (K·tau_bf)  ->  boucle fermée du premier ordre tau_bf.
Anti-emballement de l'intégrale : l'intégrale est recalée sur le D réellement
appliqué (saturation, pas maximal, refus de montée), donc jamais de dépassement
dû à une intégrale chargée pendant une saturation.

Scénario par défaut :
  1. démarrage à 5 % (seul démarrage autorisé), PI enclenché sans à-coup ;
  2. rampe de consigne jusqu'à 50 V, palier ;
  3. rampe 50 -> 100 V, palier ;
  4. échelons de consigne 100 -> 80 -> 90 -> 70 -> 80 V ;
  5. (--charge) variation de charge faite à la main par l'opérateur à 80 V ;
  6. rampe vers 50 V, PI arrêté, D ramené à 0.

Lancement (WaveForms FERMÉ, alimentation de J3 présente, sonde x10 compensée) :
    py -3.12 banc/regulation.py
Essai sans matériel :
    py -3.12 banc/regulation.py --simulation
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

RACINE = Path(__file__).resolve().parent.parent
D_MIN_REGULATION = 0.02     # sous ce D, la conduction n'est plus surveillée : on n'y descend pas


# ------------------------------------------------------------------ PI
class PI:
    """PI discret, intégrale recalée sur la commande réellement appliquée."""

    def __init__(self, kp, ti, ts, d_min, d_max, pas_max):
        self.kp, self.ti, self.ts = kp, ti, ts
        self.d_min, self.d_max, self.pas_max = d_min, d_max, pas_max
        self.i = 0.0

    def amorce(self, d_actuel, erreur):
        """Enclenchement sans à-coup : la sortie vaut le D actuel."""
        self.i = d_actuel - self.kp * erreur

    def calcule(self, erreur, d_actuel):
        """Rend (D demandé borné, P, I, D non borné, saturé ?)."""
        self.i += self.kp * self.ts / self.ti * erreur
        brut = self.kp * erreur + self.i
        borne = min(max(brut, self.d_min), self.d_max)
        borne = min(max(borne, d_actuel - self.pas_max), d_actuel + self.pas_max)
        return borne, self.kp * erreur, self.i, brut, abs(borne - brut) > 1e-12

    def recale(self, d_applique, erreur):
        """Anti-emballement : intégrale = ce qu'il faut pour sortir d_applique."""
        self.i = d_applique - self.kp * erreur


def reglage(k_v_par_d, tau, tau_bf):
    """Compensation de pôle : Kp [1/V] et Ti [s]."""
    return tau / (k_v_par_d * tau_bf), tau


def consigne_sure(v):
    if not (math.isfinite(v) and 0 <= v <= S.VOUT_CONSIGNE_MAX):
        raise ArretSecurite(f"consigne {v!r} V refusée (0..{S.VOUT_CONSIGNE_MAX:.0f} V)")
    return v


# ------------------------------------------------------------------ boucle
class Boucle:
    def __init__(self, b, pi, ts, rapide_toutes, journal, clavier=None):
        self.b, self.pi, self.ts = b, pi, ts
        self.rapide_toutes = rapide_toutes
        self.log = journal
        self.clavier = clavier
        self.consigne = None
        self.lignes = []          # une par période
        self.marques = []         # (t, texte) : changements de consigne, charge...
        self.n = 0
        self.depassements = 0

    def marque(self, texte):
        t = time.perf_counter() - self.b.t0
        self.marques.append((t, texte))
        self.log(f"  [{t:7.2f} s] {texte}")

    def demarre(self):
        m = self.b.mesure_lente()
        self.consigne = consigne_sure(round(m["vout_fb"], 1))
        self.pi.amorce(self.b.d, 0.0)
        self.t_suivant = time.perf_counter()
        self.marque(f"PI enclenché à D = {self.b.d:.2%}, VOUT = {m['vout_fb']:.1f} V (consigne = VOUT)")

    def periode(self):
        """Une période de la boucle : mesure, calcul, application, attente de l'échéance."""
        self.t_suivant += self.ts
        b = self.b
        t_debut = time.perf_counter() - b.t0
        m = b.mesure_lente()
        v = m["vout_fb"]
        if self.n % self.rapide_toutes == 0:
            b.mesure_rapide()             # surveillance du drain (pic, conduction, V_prim)
        e = self.consigne - v
        d_dem, p, i, brut, sat = self.pi.calcule(e, b.d)
        n_dem = b.code_borne(d_dem)
        refus = False
        if n_dem != b.code(b.d):
            try:
                b.regle_D(b.d_du_code(n_dem))
            except PlafondVout:
                refus = True
        # recalage dès que la sortie diffère de la sortie non bornée (bornes, pas max, refus
        # de montée). Pas sur la quantification de D (0,1 %) : l'intégrale doit pouvoir
        # accumuler une erreur plus petite qu'un pas pour faire alterner deux codes voisins.
        if sat or refus:
            self.pi.recale(b.d if refus else d_dem, e)
        self.lignes.append((m["tc"], self.consigne, v, e, p, self.pi.i, brut, b.d, int(sat), int(refus), t_debut))
        self.n += 1
        if self.clavier and (s := self.clavier.ligne()) is not None and s.strip().lower() == "stop":
            raise KeyboardInterrupt("stop demandé au clavier")
        reste = self.t_suivant - time.perf_counter()
        if reste > 0:
            time.sleep(reste)
        else:
            self.depassements += 1
            if reste < -self.ts:          # retard de plus d'une période : on recale l'horloge
                self.t_suivant = time.perf_counter()
        return v

    def tient(self, duree):
        fin = time.perf_counter() + duree
        while time.perf_counter() < fin:
            self.periode()

    def rampe(self, cible, pente, palier=0.0):
        consigne_sure(cible)
        self.marque(f"rampe de consigne {self.consigne:.1f} -> {cible:.1f} V à {pente:.0f} V/s")
        while abs(self.consigne - cible) > 1e-9:
            pas = pente * self.ts
            self.consigne = consigne_sure(
                min(self.consigne + pas, cible) if cible > self.consigne else max(self.consigne - pas, cible))
            self.periode()
        self.tient(palier)

    def echelon(self, cible, duree):
        self.consigne = consigne_sure(cible)
        self.marque(f"échelon de consigne -> {cible:.1f} V")
        self.tient(duree)

    def attend_operateur(self, message, duree_max):
        """Régule pendant que l'opérateur agit ; Entrée marque l'instant de son action."""
        self.clavier.vide()
        self.log(f"  >>> {message} (Entrée quand c'est fait ; stop : tout arrêter)")
        fin = time.perf_counter() + duree_max
        while time.perf_counter() < fin:
            self.periode_sans_clavier()
            s = self.clavier.ligne()
            if s is None:
                continue
            if s.strip().lower() == "stop":
                raise KeyboardInterrupt("stop demandé au clavier")
            return True
        self.log("  (pas de réponse dans le délai)")
        return False

    def periode_sans_clavier(self):
        c, self.clavier = self.clavier, None
        try:
            return self.periode()
        finally:
            self.clavier = c


# ------------------------------------------------------------------ performances
def performances(lignes, marques, ts):
    """Par échelon de consigne : temps de montée 10-90 %, dépassement, établissement ±1 V, erreur."""
    a = np.array(lignes)
    if a.size == 0:
        return []
    t, c, v, d = a[:, 0], a[:, 1], a[:, 2], a[:, 7]
    res = []
    tm = [x for x in marques if x[1].startswith("échelon")]
    fins = [x[0] for x in marques[1:]] + [t[-1]]
    for (t0, txt) in tm:
        t1 = min([f for f in fins if f > t0 + 1e-6], default=t[-1])
        sel = (t >= t0) & (t < t1)
        avant = (t < t0) & (t > t0 - 0.5)
        if sel.sum() < 5 or avant.sum() < 2:
            continue
        v0, cible = float(v[avant].mean()), float(c[sel][0])
        dv = cible - v0
        if abs(dv) < 2.0:        # pas un échelon (consigne déjà atteinte)
            continue
        tt, vv = t[sel] - t0, v[sel]
        x = (vv - v0) / dv if dv else np.zeros_like(vv)
        t10 = tt[np.argmax(x >= 0.1)] if np.any(x >= 0.1) else math.nan
        t90 = tt[np.argmax(x >= 0.9)] if np.any(x >= 0.9) else math.nan
        hors = np.nonzero(np.abs(vv - cible) > 1.0)[0]
        t_etab = float(tt[hors[-1] + 1]) if len(hors) and hors[-1] + 1 < len(tt) else (0.0 if not len(hors) else math.nan)
        fin = tt > tt[-1] - 1.0
        res.append(dict(echelon=txt, t0=float(t0), v0=v0, consigne=cible,
                        montee_10_90_s=float(t90 - t10), depassement_pct=float(100 * max(0.0, (x.max() - 1))),
                        etablissement_1V_s=t_etab, erreur_moy_V=float((cible - vv[fin]).mean()),
                        erreur_eff_V=float(np.sqrt(np.mean((cible - vv[fin]) ** 2))),
                        d_final=float(d[sel][-1])))
    return res


# ------------------------------------------------------------------ principal
def modele_identifie(simulation, r_fixe=None, vprim=5.0):
    """(K [V par unité de D], tau [s], source) de la dernière identification À LA MÊME CHARGE
    ET AU MÊME RAIL PRIMAIRE (le gain est proportionnel à V_prim)."""
    if simulation:
        from simulateur import C_SORTIE, LP, R_CHARGE, T
        r = R_CHARGE if not r_fixe else 1 / (1 / R_CHARGE + 1 / r_fixe)
        k = 5.0 * math.sqrt(r * T / (2 * LP) * 0.72)
        return k, r * C_SORTIE / 2, "simulateur"
    ids = sorted((RACINE / "mesures").glob("identification-*/resultats.json"))
    for f in reversed(ids):
        res = json.loads(f.read_text(encoding="utf-8"))
        if res.get("charge_fixe") != r_fixe or abs(res.get("vprim_attendu", 5.0) - vprim) > 0.5:
            continue
        sy = res.get("synthese", {})
        if "tau_echelons" in sy and "gain_petit_signal_V_par_D" in sy:
            return sy["gain_petit_signal_V_par_D"], sy["tau_echelons"], f.parent.name
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--simulation", action="store_true", help="faux AD2, aucun matériel")
    ap.add_argument("--defaut", help="défaut injecté en simulation (voir simulateur.py)")
    ap.add_argument("--vprim", type=float, default=5.0, help="rail primaire attendu (sortie OKI), V")
    ap.add_argument("--ts", type=float, default=0.040, help="période de la boucle, s (20 à 50 ms)")
    ap.add_argument("--tau-bf", type=float, default=0.20, help="constante de temps visée en boucle fermée, s")
    ap.add_argument("--charge-fixe", type=float, metavar="kOHM",
                    help="charge branchée sur J5 pendant tout l'essai, kΩ (vérifiée au démarrage)")
    ap.add_argument("--kp", type=float, help="impose Kp [1/V] (sinon : compensation de pôle)")
    ap.add_argument("--ti", type=float, help="impose Ti [s]")
    ap.add_argument("--pente", type=float, default=20.0, help="pente des rampes de consigne, V/s")
    ap.add_argument("--palier", type=float, default=4.0, help="durée des paliers, s")
    ap.add_argument("--echelons", type=float, nargs="*", default=[80, 90, 70, 80], help="consignes, V")
    ap.add_argument("--rapide-toutes", type=int, default=5, help="une forme d'onde drain toutes les N périodes")
    ap.add_argument("--charge", action="store_true", help="phase de variation de charge faite par l'opérateur")
    ap.add_argument("--seulement-charge", action="store_true",
                    help="scénario réduit à la variation de charge : 50 V -> 80 V, charge, retour (implique --charge)")
    ap.add_argument("--court", action="store_true", help="scénario réduit (tests)")
    args = ap.parse_args()
    args.charge = args.charge or args.seulement_charge
    if not 0.02 <= args.ts <= 0.05:
        ap.error("--ts doit être entre 0,02 et 0,05 s")
    for v in args.echelons:
        if not 0 < v <= S.VOUT_CONSIGNE_MAX:
            ap.error(f"consigne {v} V hors ]0, {S.VOUT_CONSIGNE_MAX:.0f}] V")

    horo = datetime.now().strftime("%Y%m%d-%H%M%S" if args.simulation else "%Y%m%d-%H%M")
    dossier = RACINE / "mesures" / (("simulation-" if args.simulation else "") + f"regulation-{horo}")
    base, k = dossier, 1
    while True:      # deux essais dans la même minute (ou seconde) : jamais le même dossier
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
        log(f"Étalon FB_EXT ({e['source']}) : VOUT = {etalon[0]:.3f} x FB_EXT + {etalon[1]:.2f} V")
    r_fixe = args.charge_fixe * 1e3 if args.charge_fixe else None
    mod = modele_identifie(args.simulation, r_fixe, args.vprim)
    if mod is None and (args.kp is None or args.ti is None):
        log("!! pas d'identification exploitable : lancer banc/identification.py ou imposer --kp et --ti")
        return 1
    if mod:
        log(f"Modèle ({mod[2]}) : K = {mod[0] / 100:.2f} V par % de D, tau = {mod[1] * 1e3:.0f} ms")
    kp, ti = reglage(mod[0], mod[1], args.tau_bf) if mod else (None, None)
    kp, ti = args.kp if args.kp is not None else kp, args.ti if args.ti is not None else ti
    log(f"PI : Kp = {kp * 100:.4f} % de D par V, Ti = {ti * 1e3:.0f} ms, Ts = {args.ts * 1e3:.0f} ms, "
        f"tau visée en boucle fermée {args.tau_bf * 1e3:.0f} ms")
    log(f"Limites : D dans [{D_MIN_REGULATION:.0%}, {S.D_MAX:.0%}]"
        + (f" ({S.D_MAX_CHARGE:.0%} une fois la charge vérifiée)" if r_fixe else "") + f", pas max {S.PAS_D_MAX:.1%} par période, "
        f"consigne <= {S.VOUT_CONSIGNE_MAX:.0f} V, arrêt si VOUT > {S.VOUT_ARRET:.0f} V ou pic drain > {S.DRAIN_ARRET:.0f} V")
    log("L'alimentation de J3 (VIN, entrée OKI) reste sous TON contrôle : le script ne peut pas la couper.")
    log("Arrêt à tout moment : Ctrl+C, ou taper « stop » + Entrée.")
    if args.charge:
        log("Phase charge : à 80 V, tu brancheras puis débrancheras une charge sur J5 quand je le demande.")
    if not args.simulation:
        if input("Taper GO + Entrée pour ouvrir l'AD2 et démarrer : ").strip() != "GO":
            log("Abandon, rien n'a été lancé.")
            return 1
    clavier = Clavier()
    palier = 1.5 if args.court else args.palier
    statut, boucle, historique, pi = "terminé", None, [], None
    b = None
    try:
        with Banc(vin_attendu=args.vprim, simulation=args.simulation, defaut=args.defaut,
                  etalon=etalon, journal=log, charge_fixe=r_fixe) as b:
            b.test_homme_mort()
            if r_fixe and not b.verifie_charge():
                b._arret("charge déclarée non vérifiée : essai abandonné, rien au-delà de 5 %")
            b.rampe_vers(S.D_DEMARRAGE)
            b.attends(1.0)
            pi = PI(kp, ti, args.ts, D_MIN_REGULATION, b.plafond_D(), S.PAS_D_MAX)
            boucle = Boucle(b, pi, args.ts, args.rapide_toutes, log, clavier)
            boucle.demarre()
            boucle.rampe(50.0, args.pente, palier)
            if args.seulement_charge:
                boucle.rampe(80.0, args.pente, palier)
            else:
                boucle.rampe(100.0 if not args.court else 80.0, args.pente, palier)
                for v in (args.echelons if not args.court else [70, 80]):
                    boucle.echelon(v, palier)
            if args.charge:
                if abs(boucle.consigne - 80.0) > 0.5:
                    boucle.echelon(80.0, palier)
                for action, marque in (("BRANCHE la charge sur J5", "charge branchée"),
                                       ("DÉBRANCHE la charge", "charge débranchée")):
                    if args.simulation:
                        b.dev.charge_en_plus = marque == "charge branchée"
                        ok = True
                    else:
                        ok = boucle.attend_operateur(action, 120)
                    if ok:
                        boucle.marque(marque)
                        boucle.tient(palier)
            boucle.rampe(50.0, args.pente, 1.0)
            boucle.marque("PI arrêté")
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
    lignes = boucle.lignes if boucle else []
    marques = boucle.marques if boucle else []
    perf = performances(lignes, marques, args.ts)
    for p in perf:
        log(f"  {p['echelon']:32s} : montée 10-90 % {p['montee_10_90_s'] * 1e3:5.0f} ms, dépassement "
            f"{p['depassement_pct']:4.1f} %, établi à ±1 V en {p['etablissement_1V_s'] * 1e3:5.0f} ms, "
            f"erreur finale {p['erreur_moy_V']:+.2f} V (eff. {p['erreur_eff_V']:.2f} V)")
    if boucle:
        per = np.diff([x[10] for x in lignes]) if len(lignes) > 1 else np.array([args.ts])
        log(f"Période réelle : moyenne {per.mean() * 1e3:.1f} ms, max {per.max() * 1e3:.1f} ms ; "
            f"{boucle.depassements} échéance(s) manquée(s) sur {boucle.n}")
    colonnes = ["t_s", "consigne_V", "vout_V", "erreur_V", "p", "i", "u_brut", "d", "sature", "refus_montee",
                "t_debut_periode_s"]
    with open(dossier / "boucle.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(colonnes)
        w.writerows(lignes)
    h = np.array([[x if x is not None else np.nan for x in ligne] for ligne in historique]) \
        if historique else np.zeros((0, 6))
    np.savez_compressed(dossier / "brut.npz", boucle=np.array(lignes) if lignes else np.zeros((0, 11)),
                        boucle_colonnes=np.array(colonnes), historique=h,
                        historique_colonnes=np.array(["t_s", "d", "vout_fb", "vout_drain", "pic", "vin"]))
    sauve_json(dossier / "resultats.json", dict(
        date=datetime.now().isoformat(timespec="seconds"), simulation=args.simulation, defaut=args.defaut,
        statut=statut, etalon_fb=etalon, modele=dict(K_V_par_D=mod[0], tau=mod[1], source=mod[2]) if mod else None,
        pi=dict(kp=kp, ti=ti, ts=args.ts, tau_bf=args.tau_bf, d_min=D_MIN_REGULATION, d_max=pi.d_max if pi else S.D_MAX,
                charge_fixe=r_fixe,
                pas_max=S.PAS_D_MAX),
        marques=marques, performances=perf,
        depassements=boucle.depassements if boucle else None, periodes=boucle.n if boucle else 0))
    (dossier / "journal.txt").write_text("\n".join(lignes_log) + "\n", encoding="utf-8")
    log(f"Données : {dossier}")
    if lignes:
        import figures_regulation
        for fig in figures_regulation.trace(dossier):
            log(f"Figure : {fig}")
    return 0 if statut == "terminé" else 2


if __name__ == "__main__":
    sys.exit(main())
