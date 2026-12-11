"""Étape 1 : étalonnage de FB_EXT et caractéristique statique VOUT = f(D).

Paliers de D (5 / 7,5 / 10 / 12,5 % par défaut), régime établi, puis :
  - FB_EXT moyen sur ~130 ms (8 acquisitions filtrées de 16 ms) ;
  - 5 formes d'onde drain + FB_EXT à 100 MS/s (plateau, Vin, t_on, pic) ;
  - lecture du multimètre sur J5 tapée par l'opérateur (facultative).
Sortie : mesures/etalonnage-AAAAMMJJ-HHMM/ (npz brut, csv, json, figures).

Lancement (WaveForms FERMÉ, alimentation de J3 présente, sonde x10 sur le drain) :
    py -3.12 banc/etalonnage.py
Essai sans matériel :
    py -3.12 banc/etalonnage.py --simulation [--defaut fb_mort|surtension|...]
"""
from __future__ import annotations

import argparse
import csv
import queue
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import securite as S  # noqa: E402
from securite import ArretSecurite, Banc, sauve_json  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
ARRET_MONTEE = 105.0   # V : au-delà, on ne monte plus de palier


class Clavier:
    """Lecture clavier dans un fil séparé : la surveillance ne s'arrête jamais."""

    def __init__(self):
        self.q = queue.Queue()
        threading.Thread(target=self._lit, daemon=True).start()

    def _lit(self):
        while True:
            try:
                self.q.put(input())
            except EOFError:
                return

    def vide(self):
        while not self.q.empty():
            self.q.get_nowait()

    def ligne(self):
        try:
            return self.q.get_nowait()
        except queue.Empty:
            return None


def stabilise(b, duree_min, log):
    b.attends(duree_min)
    prec = None
    for _ in range(25):
        w = b.attends(0.6)
        v = float(np.mean([m["vout_fb"] for m in w]))
        if prec is not None and abs(v - prec) < max(0.3, 0.003 * abs(v)):
            return v
        prec = v
    log("  (régime pas strictement stable après 15 s : mesure quand même)")
    return prec


def mesure_palier(b):
    lentes = [b.mesure_lente() for _ in range(8)]
    rapides = [b.mesure_rapide() for _ in range(5)]
    ok = [m["analyse"] for m in rapides if m["analyse"]["ok"]]
    med = lambda c: float(np.median([a[c] for a in ok])) if ok else float("nan")  # noqa: E731
    fb = np.array([m["fb"] for m in lentes])
    return dict(
        d=b.d, fb=float(fb.mean()), fb_ecart=float(fb.std()),
        vout_fb_theo=float(S.gain_theorique() * fb.mean()),
        vin=med("vin"), plateau=med("plateau"), ton=med("ton"), d_eff=med("d_eff"),
        tdemag=med("tdemag"), f_res=med("f_res"), vout_drain=med("vout"),
        pic=float(max(m["pic"] for m in rapides)), n_formes=len(ok),
        _brut=dict(t=rapides[0]["t"], drain=rapides[0]["drain"], fb=rapides[0]["fb_brut"],
                   t_lent=lentes[0]["t"], fb_lent=lentes[0]["fb_brut"]),
    )


def demande_multimetre(b, clavier, attente, log):
    clavier.vide()
    log(f"  >>> D = {b.d:.1%} stable. Lis VOUT sur J5 au multimètre et tape la valeur "
        "en volts + Entrée  (Entrée seule : passer ; stop : tout arrêter)")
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
    log("  (pas de lecture multimètre dans le délai)")
    return None, vfb


def ajuste(paliers):
    """Gain/offset FB_EXT -> VOUT. Référence : multimètre si >= 3 lectures."""
    mm = [p for p in paliers if p.get("vout_mm") is not None]
    if len(mm) >= 3:
        ref, pts = "multimètre J5", mm
        y = np.array([p["vout_mm"] for p in pts])
    else:
        ref, pts = "plateau drain", [p for p in paliers if np.isfinite(p["vout_drain"])]
        y = np.array([p["vout_drain"] for p in pts])
    if len(pts) < 2:
        return None
    x = np.array([p["fb"] for p in pts])
    a, c = np.polyfit(x, y, 1)
    res = y - (a * x + c)
    return dict(reference=ref, gain_V_par_V=float(a), offset_V=float(c),
                gain_theorique=S.gain_theorique(), residus_V=res.round(3).tolist(),
                n_points=len(pts))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--simulation", action="store_true", help="faux AD2, aucun matériel")
    ap.add_argument("--defaut", help="défaut injecté en simulation (voir simulateur.py)")
    ap.add_argument("--paliers", type=float, nargs="+", default=[5, 7.5, 10, 12.5], help="D en %%")
    ap.add_argument("--stabilisation", type=float, default=3.0, help="s minimum par palier")
    ap.add_argument("--vprim", type=float, default=5.0,
                    help="tension attendue du rail primaire (sortie OKI, RAIL_3V3_DIG), V")
    ap.add_argument("--attente-multimetre", type=float, default=90.0)
    ap.add_argument("--sans-multimetre", action="store_true")
    args = ap.parse_args()

    horo = datetime.now().strftime("%Y%m%d-%H%M%S" if args.simulation else "%Y%m%d-%H%M")
    dossier = RACINE / "mesures" / (("simulation-" if args.simulation else "") + f"etalonnage-{horo}")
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

    log("Étalonnage FB_EXT et VOUT = f(D) -- prototype polarisation HT")
    log(f"Paliers {args.paliers} % ; plafond D {S.D_MAX:.0%} ; arrêt si VOUT > {S.VOUT_ARRET:.0f} V "
        f"ou pic drain > {S.DRAIN_ARRET:.0f} V ; plus de palier au-delà de {ARRET_MONTEE:.0f} V")
    log("L'alimentation de J3 (VIN, entrée OKI) reste sous TON contrôle : le script ne peut pas le couper.")
    log("Arrêt à tout moment : Ctrl+C, ou taper « stop » + Entrée.")
    if not args.simulation:
        if input("Taper GO + Entrée pour ouvrir l'AD2 et démarrer : ").strip() != "GO":
            log("Abandon, rien n'a été lancé.")
            return 1
    clavier = Clavier()
    paliers, statut, historique = [], "terminé", []
    b = None
    try:
        with Banc(vin_attendu=args.vprim, simulation=args.simulation, defaut=args.defaut, journal=log) as b:
            b.test_homme_mort()
            for dp in args.paliers:
                d = dp / 100
                if d > b.d_max + 1e-9:
                    log(f"Palier {dp} % ignoré : au-delà du plafond {b.d_max:.1%}")
                    continue
                log(f"--- palier D = {dp} %")
                if not b.rampe_vers(d):
                    log(f"Palier {dp} % non atteint (VOUT > {S.VOUT_MONTEE_MAX:.0f} V) : fin de la montée")
                    break
                stabilise(b, args.stabilisation, log)
                p = mesure_palier(b)
                log(f"  FB_EXT {p['fb']:.4f} V (±{p['fb_ecart'] * 1e3:.1f} mV) | V_prim {p['vin']:.3f} V | "
                    f"plateau {p['plateau']:.3f} V -> VOUT drain {p['vout_drain']:.1f} V | "
                    f"VOUT FB (gain théorique) {p['vout_fb_theo']:.1f} V | t_on {p['ton'] * 1e9:.0f} ns "
                    f"(D_eff {p['d_eff']:.2%}) | pic {p['pic']:.1f} V")
                if args.sans_multimetre:
                    p["vout_mm"] = None
                elif args.simulation:
                    p["vout_mm"] = round(p["vout_drain"] + np.random.default_rng(int(dp * 10)).normal(0, 0.3), 1)
                    log(f"  multimètre simulé : {p['vout_mm']} V")
                else:
                    p["vout_mm"], vfb = demande_multimetre(b, clavier, args.attente_multimetre, log)
                    p["vout_fb_pendant_lecture"] = float(np.mean(vfb)) if vfb else None
                paliers.append(p)
                if max(p["vout_drain"], p["vout_fb_theo"]) > ARRET_MONTEE:
                    log(f"VOUT > {ARRET_MONTEE:.0f} V : on ne monte plus")
                    break
            log("--- redescente")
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

    # ------------------------------------------------------------ sauvegarde
    brut = {}
    for i, p in enumerate(paliers):
        for k, v in p.pop("_brut").items():
            brut[f"p{i}_{k}"] = v
    h = np.array([[x if x is not None else np.nan for x in ligne] for ligne in historique]) \
        if historique else np.zeros((0, 6))
    np.savez_compressed(dossier / "brut.npz", historique=h,
                        historique_colonnes=np.array(["t_s", "d", "vout_fb", "vout_drain", "pic", "vin"]),
                        **brut)
    colonnes = ["d", "d_eff", "ton", "tdemag", "f_res", "vin", "plateau", "vout_drain",
                "fb", "fb_ecart", "vout_fb_theo", "vout_mm", "pic", "n_formes"]
    with open(dossier / "paliers.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(colonnes)
        for p in paliers:
            w.writerow(["" if p.get(c) is None else p.get(c) for c in colonnes])
    fit = ajuste(paliers)
    sauve_json(dossier / "resultats.json", dict(
        date=datetime.now().isoformat(timespec="seconds"), simulation=args.simulation,
        defaut=args.defaut, statut=statut, vprim_attendu=args.vprim,
        limites=dict(D_MAX=S.D_MAX, VOUT_ARRET=S.VOUT_ARRET, DRAIN_ARRET=S.DRAIN_ARRET),
        montage=dict(FSW=S.FSW, SONDE_C1=S.SONDE_C1, PONT=S.PONT, VPLUS=S.VPLUS),
        paliers=paliers, etalon=fit))
    (dossier / "journal.txt").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    log(f"Données : {dossier}")
    if fit:
        log(f"Étalon ({fit['reference']}, {fit['n_points']} points) : VOUT = "
            f"{fit['gain_V_par_V']:.3f} x FB_EXT + {fit['offset_V']:.2f} V "
            f"(gain théorique {fit['gain_theorique']:.3f}) ; résidus {fit['residus_V']} V")
        if fit["reference"].startswith("multimètre") and not args.simulation and statut == "terminé":
            sauve_json(RACINE / "mesures" / "etalon-fb.json", dict(fit, source=dossier.name))
            log("Étalon enregistré dans mesures/etalon-fb.json (utilisé par les étapes suivantes)")
    if paliers:
        import figures_etalonnage
        for fig in figures_etalonnage.trace(dossier):
            log(f"Figure : {fig}")
    return 0 if statut == "terminé" else 2


if __name__ == "__main__":
    sys.exit(main())
