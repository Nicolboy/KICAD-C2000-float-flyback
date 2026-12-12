"""Essai de la sortie PWM sur W1, HORS étage de puissance.

Pourquoi : le PWM sortait de DIO 0, dont chaque changement de D relance le
générateur numérique (trous aléatoires de plus de 500 µs, constatés le
12/12/2026). ad2.py sort maintenant le PWM sur W1, mis à jour en marche
(FDwfAnalogOutConfigure(…, 3)). Avant de brancher W1 sur J4, cet essai vérifie
sur W1 seul :
  1. les niveaux (0 / 3,3 V) et le D obtenu pour quelques codes ;
  2. le repos à 0 V une fois arrêté ;
  3. l'absence de trou quand D et f changent en marche ;
  4. l'homme mort : W1 doit continuer tant qu'on réarme toutes les 0,2 s,
     et s'arrêter seul 1 s après le dernier réarmement. Premier essai
     (essai-w1-20261212-0854) : une application seule ne réarme pas ; le
     pilote repousse maintenant l'échéance du run à chaque réarmement.
     Deuxième essai (essai-w1-20261212-0855) : ne réarme pas non plus.
  5. la durée du trou d'une relance complète de W1 en marche (réarmement
     par relance, comme avec DIO 0, mais peut-être plus court).

Montage : alimentation du rail primaire COUPÉE ; W1 débranché de J4 et relié
à la voie 2 de l'AD2 (2+ sur W1, 2- sur la masse de l'AD2) ; la voie 1 peut
rester sur le drain. Le script refuse de démarrer si le drain dépasse 0,5 V
(rail sous tension) : l'étage de puissance ne peut pas être piloté par cet essai.

Exception assumée à la règle « ad2.py seulement par securite.py » : rien ici ne
peut alimenter le flyback (rail coupé, vérifié), et c'est le pilote lui-même
qu'on teste. Le générateur est coupé dans un finally et par atexit.

Lancement (WaveForms FERMÉ) :  py -3.12 banc\\essai_w1.py
"""
from __future__ import annotations

import atexit
import json
import sys
import time
from ctypes import byref, c_byte, c_double, c_int
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from ad2 import AD2, AO_NIVEAU, _ok, dll  # noqa: E402

SONDE_C1 = 10.0
DRAIN_REPOS_MAX = 0.5      # V au drain : au-delà, le rail est alimenté -> refus
RUN = 1.0                  # s, homme mort
PLAGES = {0: (5.0, 0.0), 1: (10.0, 2.0)}   # voie 1 drain (/10), voie 2 W1


def front_montants(v, seuil):
    h = v > seuil
    return np.flatnonzero(~h[:-1] & h[1:]) + 1


def main():
    dossier = Path(__file__).resolve().parent.parent / "mesures" / f"essai-w1-{datetime.now():%Y%m%d-%H%M}"
    dossier.mkdir(parents=True, exist_ok=True)
    jl = open(dossier / "journal.txt", "w", encoding="utf-8")

    def log(m):
        m = f"[{datetime.now():%H:%M:%S}] {m}"
        print(m, flush=True)
        jl.write(m + "\n")
        jl.flush()

    log("Essai de W1 HORS étage de puissance : rail primaire COUPÉ, W1 sur la voie 2, PAS sur J4.")
    if input("Taper GO + Entrée quand c'est le cas : ").strip().upper() != "GO":
        log("abandon")
        return 1
    dev = AD2()
    res = {"ok": True}

    def coupe():
        try:
            dev.pwm_arrete()
        except Exception:
            pass
    atexit.register(coupe)

    def echec(m):
        res["ok"] = False
        log("!! " + m)

    try:
        dev.pwm_prepare(0, 100e3, RUN)
        t, v, _ = dev.acquiert(1e6, 4096, PLAGES, True)
        drain = v[0] * SONDE_C1
        log(f"Repos : drain {np.mean(drain):.2f} V, W1 {np.mean(v[1]):.3f} V")
        if np.max(np.abs(drain)) > DRAIN_REPOS_MAX:
            raise SystemExit(f"drain à {np.max(np.abs(drain)):.2f} V : le rail est alimenté, essai refusé")

        # 1. niveaux et D
        log("1. Niveaux et D (100 kHz, 1000 pas)")
        res["niveaux"] = []
        for n_haut in (50, 94, 95, 96, 100, 200):
            dev.pwm_charge(n_haut)
            dev.pwm_demarre()
            time.sleep(0.05)
            t, v, _ = dev.acquiert(100e6, 8192, PLAGES, False)
            w = v[1]
            bas, haut = np.percentile(w, 2), np.percentile(w, 98)
            fm = front_montants(w, (bas + haut) / 2)
            hautes = w > (bas + haut) / 2
            per = np.diff(fm).mean() / 100e6 if len(fm) > 2 else np.nan
            d = hautes[fm[0]:fm[-1]].mean() if len(fm) > 2 else np.nan
            r = dict(n_haut=n_haut, d_demande=n_haut / 1000, d_lu=float(d), f_lu=float(1 / per),
                     bas=float(bas), haut=float(haut), drain_max=float(np.max(np.abs(v[0] * SONDE_C1))))
            res["niveaux"].append(r)
            log(f"   code {n_haut:4d} : D demandé {n_haut / 10:.1f} %, lu {d * 100:.2f} %, f {1 / per / 1e3:.2f} kHz, "
                f"niveaux {bas:.2f} / {haut:.2f} V")
            if r["drain_max"] > DRAIN_REPOS_MAX:
                raise SystemExit("le drain bouge : W1 pilote l'étage de puissance, essai arrêté")
            if not (-0.3 < bas < 0.3 and abs(haut - AO_NIVEAU) < 0.4):
                echec(f"niveaux {bas:.2f} / {haut:.2f} V au lieu de 0 / {AO_NIVEAU} V")

        # 2. repos
        dev.pwm_arrete()
        time.sleep(0.05)
        t, v, _ = dev.acquiert(1e6, 4096, PLAGES, True)
        res["repos_arrete"] = float(np.max(np.abs(v[1])))
        log(f"2. Arrêté : W1 au plus {res['repos_arrete']:.3f} V")
        if res["repos_arrete"] > 0.3:
            echec("W1 ne retombe pas à 0 V une fois arrêté")

        # 3. trous pendant des changements en marche
        log("3. Trous : 30 captures de 4,1 ms, un changement de D ou de f au milieu de chacune")
        d, h = dll(), dev.h
        dev.pwm_prepare(0, 100e3, RUN)
        dev.pwm_charge(200)
        dev.pwm_demarre()
        dev.acquiert(2e6, 8192, PLAGES, False)   # voies et plages en place
        pires, s = [], c_byte()
        for i in range(30):
            _ok(d.FDwfAnalogInConfigure(h, 1, 1), "AI départ")
            time.sleep(0.002)
            if i % 5 == 4:
                f = 104.17e3 if dev.n_periode == 1000 else 100e3
                dev.pwm_prepare(0, f, RUN)
                dev.pwm_charge(round(0.2 * dev.n_periode))
            else:
                dev.pwm_charge(round((0.20 if i % 2 else 0.21) * dev.n_periode))
            t_app = time.perf_counter()
            dev.pwm_demarre()
            t_app = time.perf_counter() - t_app
            t0 = time.perf_counter()
            while True:
                _ok(d.FDwfAnalogInStatus(h, 1, byref(s)), "AI status")
                if s.value == 2:
                    break
                if time.perf_counter() - t0 > 2:
                    raise RuntimeError("capture non terminée")
            buf = (c_double * 8192)()
            _ok(d.FDwfAnalogInStatusData(h, 1, buf, 8192), "AI données")
            w = np.frombuffer(buf, dtype=float)
            fm = front_montants(w, AO_NIVEAU / 2)
            ecart = np.diff(fm).max() / 2e6 if len(fm) > 2 else np.inf
            per = dev.n_periode / dev.horloge_do
            pires.append(ecart / per)
            log(f"   capture {i + 1:2d} : {len(fm)} fronts, plus grand écart {ecart * 1e6:.1f} µs "
                f"({ecart / per:.2f} période), application {t_app * 1e3:.1f} ms")
        res["trou_max_periodes"] = float(max(pires))
        if max(pires) > 1.5:
            echec(f"trou de {max(pires):.1f} périodes pendant un changement en marche")
        else:
            log("   aucun trou : le plus grand écart entre fronts reste d'une période")

        # 4. homme mort
        log("4. Homme mort : réarmé toutes les 0,2 s pendant 5 s, puis plus rien pendant 1,6 s")
        dev.pwm_prepare(0, 100e3, RUN)
        dev.pwm_charge(200)
        dev.pwm_arrete()
        dev.pwm_demarre()
        t0 = time.perf_counter()
        tourne = True
        while time.perf_counter() - t0 < 5.0:
            time.sleep(0.2)
            if not dev.pwm_tourne():
                tourne = False
                log(f"   W1 arrêté à {time.perf_counter() - t0:.2f} s malgré les réarmements")
                break
            dev.pwm_demarre()
        res["applique_rearme"] = tourne
        if tourne:
            log("   W1 tourne encore après 5 s : repousser l'échéance réarme bien l'homme mort")
        else:
            echec("repousser l'échéance ne réarme pas l'homme mort")
        time.sleep(RUN + 0.6)
        res["homme_mort_coupe"] = not dev.pwm_tourne()
        t, v, _ = dev.acquiert(1e6, 4096, PLAGES, True)
        res["w1_apres_homme_mort"] = float(np.max(v[1]))
        log(f"   1,6 s sans réarmement : W1 {'arrêté' if res['homme_mort_coupe'] else 'TOURNE ENCORE'}, "
            f"au plus {res['w1_apres_homme_mort']:.2f} V")
        if not res["homme_mort_coupe"] or res["w1_apres_homme_mort"] > 0.3:
            echec("l'homme mort ne coupe pas W1")
        # 5. trou d'un redémarrage complet de W1 (pour un réarmement par relance)
        log("5. Redémarrage complet de W1 en marche : 30 captures de 4,1 ms, une relance au milieu de chacune")
        dev.pwm_prepare(0, 100e3, RUN)
        dev.pwm_charge(200)
        dev.pwm_arrete()
        dev.pwm_demarre()
        dev.acquiert(2e6, 8192, PLAGES, False)
        trous = []
        for i in range(30):
            _ok(d.FDwfAnalogInConfigure(h, 1, 1), "AI départ")
            time.sleep(0.002)
            _ok(d.FDwfAnalogOutConfigure(h, 0, 1), "W1 relance")
            t0 = time.perf_counter()
            while True:
                _ok(d.FDwfAnalogInStatus(h, 1, byref(s)), "AI status")
                if s.value == 2:
                    break
                if time.perf_counter() - t0 > 2:
                    raise RuntimeError("capture non terminée")
            buf = (c_double * 8192)()
            _ok(d.FDwfAnalogInStatusData(h, 1, buf, 8192), "AI données")
            fm = front_montants(np.frombuffer(buf, dtype=float), AO_NIVEAU / 2)
            ecart = np.diff(fm).max() / 2e6 if len(fm) > 2 else np.inf
            trous.append(ecart)
        trous = np.array(trous)
        res["relance_trou_us"] = [float(x * 1e6) for x in trous]
        log(f"   trou à la relance : médiane {np.median(trous) * 1e6:.0f} µs, max {trous.max() * 1e6:.0f} µs "
            f"(période 10 µs) ; {int((trous > 15e-6).sum())}/30 captures avec un trou")
    finally:
        coupe()
        dev.ferme()
        log("W1 coupé, AD2 fermé")
        (dossier / "resultats.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    log("ESSAI W1 : " + ("TOUT EST OK, W1 peut être branché sur J4" if res["ok"] else "ÉCHEC, ne pas brancher W1"))
    log(f"Données : {dossier}")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
