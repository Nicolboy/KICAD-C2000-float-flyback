"""Garde-fou du banc : le SEUL chemin vers le PWM du prototype.

Tout script d'essai ouvre le banc par `with Banc(...) as b:` et ne touche le
rapport cyclique que par `b.regle_D()` / `b.rampe_vers()`. Les limites
ci-dessous sont vérifiées dans le code, sur ce chemin obligatoire :

1. Homme mort MATÉRIEL : le générateur de l'AD2 tourne en « run » de
   RUN_HOMME_MORT secondes et retombe tout seul à l'état BAS s'il n'est pas
   réarmé. Chaque mesure réarme. Script planté, figé ou tué : le PWM
   s'arrête en moins d'une seconde. Testé à chaque ouverture du banc
   (`test_homme_mort`) : sans test réussi, D reste plafonné à D_DEMARRAGE.
2. Rapport cyclique plafonné (D_MAX, D_ABSOLU), pas maximal par appel
   (PAS_D_MAX), démarrage depuis 0 seulement jusqu'à D_DEMARRAGE.
3. V+ (REFIN de l'AMC, J1) allumé depuis au moins 0,5 s avant tout PWM :
   sinon le BAT54S de PWM_ISO_IN rétro-alimente RAIL_3V3_ISO par 100 Ω.
4. Arrêt immédiat si VOUT > VOUT_ARRET (lu par FB_EXT OU par le plateau du
   drain), si le pic drain > DRAIN_ARRET, si une voie sature, si les deux
   lectures de VOUT divergent, si la conduction n'est plus visible sur le
   drain, si V_prim (rail primaire, sortie OKI) sort de sa plage. Une mesure qu'on ne sait pas lire est
   traitée comme dangereuse.
5. Coupure dans __exit__, atexit et sur Ctrl+C / Ctrl+Pause.
6. Fréquence de découpage variable (`regle_frequence`, étude de rendement) :
   D est alors un rapport cyclique ÉQUIVALENT à 100 kHz, D_eq = D·sqrt(FSW/f),
   à puissance égale en DCM (P ∝ t_on²·f). Toutes les limites de D portent
   sur D_eq ; s'y ajoutent D réel <= D_ABSOLU, t_on <= TON_MAX (courant crête),
   f dans [F_MIN, F_MAX] et au plus un facteur RAPPORT_F_MAX par changement.

L'alimentation de VIN (J3, entrée de l'OKI, 10,5 V) n'est PAS commandée par ce script : elle reste à la main
de l'opérateur. Le script affiche en clair chaque démarrage et chaque arrêt
du PWM.
"""
from __future__ import annotations

import atexit
import json
import math
import signal
import time
from pathlib import Path

import numpy as np

from analyse import analyse_drain

# ----------------------------------------------------------------- montage
FSW = 100e3            # Hz, fréquence de découpage
CANAL_PWM = 0          # W1 (sortie analogique 0) -> J4.1 ; DIO 0 si ad2.SORTIE_PWM = "DIO"
VPLUS = 3.3            # V+ de l'AD2 -> J1.1 (RAIL_3V3_ISO = VDD2 et REFIN de l'AMC0311R)
SONDE_C1 = 10.0        # sonde x10 sur le drain de Q1
# Pont de mesure TEL QUE MONTÉ : 2x240k + 10k (le schéma indique 2x270k ;
# rapport 49,1 mesuré au multimètre sur TAP_HT le 2026-12-11, confirmé par l'opérateur)
R_DIV_HAUT, R_DIV_BAS = 2 * 240e3, 10e3
PONT = (R_DIV_HAUT + R_DIV_BAS) / R_DIV_BAS          # 49
R_BAL = 2 * 100e3
R_CHARGE = 1 / (1 / R_BAL + 1 / (R_DIV_HAUT + R_DIV_BAS))   # ≈ 142,0 kΩ vue par VOUT
VCLIP_AMC = 2.56       # AMC0311R, VClipping (fiche SBASAR1A p.4 tbl 6.3, cf. amc0311r.yaml)
VFSR_MAX_AMC = 2.25    # AMC0311R, entrée pleine échelle spécifiée (même tableau)

# ----------------------------------------------------------------- limites
D_ABSOLU = 0.30        # jamais au-delà, quel que soit le rail
D_MAX = 0.13           # rail primaire 5,0 V (sortie OKI) : 12,5 % ~ 103 V d'après la série manuelle
D_MAX_CHARGE = 0.25    # avec une charge fixe DÉCLARÉE ET VÉRIFIÉE (verifie_charge), sinon D_MAX
VOUT_VIDE_5 = 47.0     # V à D = 5 % sans charge ajoutée (etalonnage-20261211-2027) : référence de verifie_charge
D_DEMARRAGE = 0.05     # seul saut autorisé depuis l'arrêt
PAS_D_MAX = 0.005      # variation maximale de D par appel
VOUT_ARRET = 120.0     # V ; FB_EXT ou plateau drain
VOUT_CONSIGNE_MAX = 100.0  # V ; plafond de consigne pour la régulation
VOUT_MONTEE_MAX = 105.0    # V ; au-delà, toute AUGMENTATION de D est refusée
DRAIN_ARRET = 35.0     # V crête
TON_MAX = 4.0e-6       # s : ΔI = V_prim·t_on/L_p <= 0,8 A à 5 V (Isat de T1 : 1,3 A)
F_MIN, F_MAX = 15e3, 200e3   # Hz ; F_MIN : une capture de 82 µs à 100 MS/s voit toujours une coupure
RAPPORT_F_MAX = 2.0    # facteur maximal sur f par appel de regle_frequence
V_COND_MAX = 0.5       # V : drain lu pendant la conduction de Q1 (vrai : ~10 mV).
                       # Au-delà, la sonde x10 n'est pas compensée et le plateau
                       # est faux (2026-12-11 : 1,4 V lu, plateau compressé x0,72)
VIN_TOLERANCE = 0.5    # V autour de vin_attendu (V_prim, lu au drain PWM arrêté)
# Sur W1, seul un redémarrage complet réarme l'homme mort, avec un trou de
# 0,9 à 1,4 ms dans le PWM (essai-w1-20261212-0857). Réarmer toutes les 2 s
# coûte 0,06 % du temps, à intervalle régulier ; l'homme mort passe de 1 à 3 s.
# Sans charge fixe, D reste <= D_MAX = 13 % (~100 V sur le pont de 142 kΩ, toujours
# monté) : 3 s de PWM figé au dernier D ne mettent rien en danger.
RUN_HOMME_MORT = 3.0   # s sans réarmement -> PWM coupé par l'AD2
REARME_PERIODE = 2.0   # s entre deux réarmements
ECART_FB_DRAIN = (15.0, 0.15)  # V + fraction : au-delà, une des deux lectures ment

# plages de l'oscilloscope (plage crête à crête, offset) à l'entrée de l'AD2
PLAGE_DRAIN = (5.0, 1.5)   # -1..4 V entrée = -10..40 V au drain
PLAGE_FB = (5.0, 1.5)      # -1..4 V ; FB_EXT <= VREFIN
REPLI_PLAGE = (50.0, 0.0)  # si l'offset demandé n'est pas obtenu


class ArretSecurite(Exception):
    """Levée APRÈS coupure du PWM."""


class PlafondVout(Exception):
    """Augmentation de D refusée (VOUT > VOUT_MONTEE_MAX). Le PWM continue à D inchangé."""


def gain_theorique():
    """V de VOUT par V de FB_EXT : pont x49, gain AMC = VREFIN / VClipping."""
    return PONT * VCLIP_AMC / VPLUS


class Banc:
    def __init__(self, *, vin_attendu=5.0, d_max=D_MAX, simulation=False, defaut=None,
                 etalon=None, journal=None, charge_fixe=None):
        if not 0 < d_max <= D_ABSOLU:
            raise ValueError(f"d_max={d_max} hors ]0, {D_ABSOLU}]")
        if charge_fixe is not None and not 10e3 <= charge_fixe <= 1e6:
            raise ValueError(f"charge_fixe={charge_fixe} hors [10 kΩ, 1 MΩ]")
        # charge ajoutée sur J5 pour tout l'essai : n'élève le plafond de D qu'une fois vérifiée
        self.charge_fixe = charge_fixe
        self.charge_verifiee = False
        self.r_totale = R_CHARGE if charge_fixe is None else 1 / (1 / R_CHARGE + 1 / charge_fixe)
        self.vin_attendu = vin_attendu
        self.d_max = d_max
        self.simulation = simulation
        self.defaut = defaut
        self.dev = None
        self.d = 0.0                # rapport cyclique ÉQUIVALENT à FSW (= D réel à FSW)
        self.fsw = FSW
        self.pwm_on = False
        self.homme_mort_ok = False
        self.vin_ok = False
        self.t_vplus = None
        self.t_rearme = 0.0
        self._sans_rearme = False
        self.derniere_vout = 0.0
        self.t0 = time.perf_counter()
        self.historique = []        # (t, d, vout_fb, vout_drain, pic, vin)
        self.journal = journal or print
        self.gain, self.offset = (etalon or (gain_theorique(), 0.0))
        self.plages = {0: PLAGE_DRAIN, 1: PLAGE_FB}

    # ------------------------------------------------------------ ouverture
    def __enter__(self):
        if self.simulation:
            from simulateur import FauxAD2
            self.dev = FauxAD2(defaut=self.defaut, vin=self.vin_attendu,
                               r_en_plus=None if self.defaut == "charge_absente" else self.charge_fixe)
        else:
            from ad2 import AD2
            self.dev = AD2()
        atexit.register(self.coupe_tout)
        for nom in ("SIGBREAK", "SIGTERM"):
            if hasattr(signal, nom):
                signal.signal(getattr(signal, nom), self._signal)
        self.journal("AD2 ouvert" + (" (SIMULATION, aucun matériel)" if self.simulation else ""))
        self.dev.vplus(VPLUS)
        self.t_vplus = time.perf_counter()
        time.sleep(0.6)
        if not self.dev.vplus_actif():
            raise ArretSecurite("V+ ne s'active pas (surintensité ?) : J1 à vérifier")
        self.journal(f"V+ = {VPLUS} V actif sur J1 (RAIL_3V3_ISO)")
        self.dev.pwm_prepare(CANAL_PWM, FSW, RUN_HOMME_MORT)
        self._choisit_plages()
        self.repos = self._etat_repos()
        return self

    def __exit__(self, typ, val, tb):
        if typ is not None:
            self.journal(f"!! sortie sur {typ.__name__}: {val}")
        self.coupe_tout()
        return False

    def _signal(self, signum, frame):
        raise KeyboardInterrupt(f"signal {signum}")

    def _choisit_plages(self):
        # une seule configuration des deux voies (chaque changement coûte
        # ATTENTE_DECALAGE de stabilisation)
        _, _, fen = self.dev.acquiert(1e6, 1000, self.plages, moyenne=True)
        repli = False
        for v, (bas, haut) in fen.items():
            if bas > -0.5 or haut < 3.6:
                self.journal(f"voie {v + 1} : fenêtre obtenue {bas:.2f}..{haut:.2f} V, repli sur ±25 V")
                self.plages[v] = REPLI_PLAGE
                repli = True
        if repli:
            self.dev.acquiert(1e6, 1000, self.plages, moyenne=True)

    def _etat_repos(self):
        ms = [self.mesure_rapide() for _ in range(3)] + [self.mesure_lente()]
        vins = [m["vin"] for m in ms[:3]]
        fbs = [m["fb"] for m in ms]
        m = ms[0]
        vin = float(np.median(vins))
        self.journal(f"Repos : V_prim (drain, PWM arrêté) = {vin:.2f} V "
                     f"[{min(vins):.2f}..{max(vins):.2f}], FB_EXT = {np.median(fbs):.3f} V "
                     f"[{min(fbs):.3f}..{max(fbs):.3f}]")
        stable = max(vins) - min(vins) < 0.2 and max(fbs) - min(fbs) < 0.02
        self.vin_ok = stable and abs(vin - self.vin_attendu) <= VIN_TOLERANCE
        if not stable:
            self.journal("!! lectures au repos instables : oscilloscope pas stabilisé ou "
                         "sonde mal branchée, PWM interdit")
        elif not self.vin_ok:
            self.journal(f"!! V_prim hors {self.vin_attendu} ± {VIN_TOLERANCE} V : PWM interdit "
                         "(sortie OKI ? sonde x10 réglée sur x1 ? alimentation J3 absente ?)")
        return m

    # ------------------------------------------------------------- coupure
    def coupe_pwm(self, raison):
        if self.dev is not None:
            try:
                self.dev.pwm_arrete()
            except Exception as e:  # on coupe quand même le reste
                self.journal(f"!! erreur à l'arrêt du PWM : {e}")
        if self.pwm_on:
            self.journal("=" * 64)
            self.journal(f"  PWM COUPÉ  ({raison})  -- l'alimentation de J3 reste branchée")
            self.journal("=" * 64)
        self.pwm_on = False
        self.d = 0.0

    def coupe_tout(self):
        if self.dev is None:
            return
        self.coupe_pwm("fin du script")
        time.sleep(0.05)
        try:
            self.dev.vplus(None)
            self.dev.ferme()
        except Exception as e:
            self.journal(f"!! erreur à la fermeture : {e}")
        self.dev = None
        self.journal("AD2 fermé (PWM coupé, V+ coupé)")

    def _arret(self, raison):
        self.coupe_pwm("ARRÊT DE SÉCURITÉ : " + raison)
        raise ArretSecurite(raison)

    # ------------------------------------------------------------- consigne
    def regle_D(self, d):
        if self.dev is None:
            raise ArretSecurite("banc fermé")
        if not (isinstance(d, (int, float)) and math.isfinite(d)):
            self._arret(f"rapport cyclique invalide : {d!r}")
        plafond = min(D_ABSOLU, self.plafond_D())
        if d < 0 or d > plafond + 1e-9:
            self._arret(f"D = {d:.4f} refusé (plafond {plafond:.3f}"
                        + ("" if self.homme_mort_ok else ", homme mort non testé") + ")")
        if d == 0:
            self.coupe_pwm("consigne D = 0")
            self.t_dernier_D = time.perf_counter() - self.t0
            return
        if not self.pwm_on:
            if time.perf_counter() - self.t_vplus < 0.5 or not self.dev.vplus_actif():
                self._arret("V+ (J1) pas établi : PWM interdit")
            if not self.vin_ok:
                self._arret("V_prim au repos hors tolérance : PWM interdit")
            if d > D_DEMARRAGE + 1e-9:
                self._arret(f"démarrage à D = {d:.3f} refusé : depuis l'arrêt, au plus {D_DEMARRAGE}")
        elif abs(d - self.d) > PAS_D_MAX + 1e-9:
            self._arret(f"saut de D {self.d:.4f} -> {d:.4f} refusé (pas max {PAS_D_MAX})")
        elif d > self.d + 1e-9 and self.derniere_vout > VOUT_MONTEE_MAX:
            raise PlafondVout(f"VOUT = {self.derniere_vout:.1f} V > {VOUT_MONTEE_MAX:.0f} V : "
                              "augmentation de D refusée")
        n_haut = self.code(d)
        d_reel = n_haut / self.dev.n_periode
        if d_reel > D_ABSOLU + 1e-9:
            self._arret(f"D réel = {d_reel:.3f} > {D_ABSOLU} à {self.fsw / 1e3:.1f} kHz")
        if d_reel / self.fsw > TON_MAX + 1e-12:
            if d > self.d:
                raise PlafondVout(f"t_on = {d_reel / self.fsw * 1e6:.2f} µs > {TON_MAX * 1e6:.1f} µs : "
                                  "augmentation de D refusée")
            self._arret(f"t_on = {d_reel / self.fsw * 1e6:.2f} µs > {TON_MAX * 1e6:.1f} µs")
        self.dev.pwm_charge(n_haut)
        self.dev.pwm_demarre()
        maintenant = time.perf_counter()
        if self.dev.applique_rearme or not self.pwm_on:
            self.t_rearme = maintenant
        self.t_dernier_D = maintenant - self.t0   # instant du changement (échelons)
        if not self.pwm_on:
            self.journal("=" * 64)
            self.journal(f"  PWM ACTIF  D = {100 * n_haut / self.dev.n_periode:.2f} %  à {self.fsw / 1e3:.1f} kHz")
            self.journal("=" * 64)
        self.pwm_on = True
        self.d = self.d_du_code(n_haut)

    # ------------------------------------------- fréquence de découpage
    def _k(self, f=None):
        return math.sqrt((f or self.fsw) / FSW)

    def code(self, d_eq):
        """Nombre de pas d'horloge à l'état haut pour un D équivalent."""
        return int(round(d_eq * self._k() * self.dev.n_periode))

    def d_du_code(self, n):
        return n / (self.dev.n_periode * self._k())

    def code_borne(self, d_eq, pas=PAS_D_MAX):
        """Code le plus proche de d_eq qui respecte, APRÈS arrondi, le pas maximal depuis
        le D actuel et le plafond. Hors 100 kHz, le pas d'horloge ne vaut plus 0,1 % de D
        équivalent : un arrondi au plus proche peut dépasser le pas de 0,005 (arrêt du
        11/12/2026, 104,17 kHz : 0,0970 -> 0,1021)."""
        n, n0 = self.code(d_eq), self.code(self.d)
        plafond = min(D_ABSOLU, self.plafond_D())
        while n != n0 and (abs(self.d_du_code(n) - self.d) > pas + 1e-9
                           or self.d_du_code(n) > plafond + 1e-9):
            n += -1 if n > n0 else 1
        return n

    @property
    def d_reel(self):
        return self.d * self._k() if self.pwm_on else 0.0

    def regle_frequence(self, f):
        """Change la fréquence de découpage à D équivalent constant (puissance ~ constante).

        Lève PlafondVout (rien n'est changé) si le t_on ou le D réel qui en
        résulteraient dépassent leurs limites ; arrêt de sécurité pour une
        demande hors bornes.
        """
        if self.dev is None:
            raise ArretSecurite("banc fermé")
        if not self.homme_mort_ok:
            self._arret("changement de fréquence avant le test homme mort")
        if not (isinstance(f, (int, float)) and math.isfinite(f) and F_MIN <= f <= F_MAX):
            self._arret(f"fréquence {f!r} Hz hors [{F_MIN / 1e3:.0f}, {F_MAX / 1e3:.0f}] kHz")
        if max(f / self.fsw, self.fsw / f) > RAPPORT_F_MAX + 1e-9:
            self._arret(f"fréquence {self.fsw / 1e3:.1f} -> {f / 1e3:.1f} kHz : facteur > {RAPPORT_F_MAX}")
        d_reel = self.d * self._k(f)
        if self.pwm_on and (d_reel > D_ABSOLU or d_reel / f > TON_MAX):
            raise PlafondVout(f"{f / 1e3:.1f} kHz refusé : D réel {d_reel:.1%}, t_on {d_reel / f * 1e6:.2f} µs "
                              f"(limites {D_ABSOLU:.0%}, {TON_MAX * 1e6:.1f} µs)")
        n_periode = int(round(self.dev.horloge_do / f))
        if n_periode < 100:
            self._arret(f"{f / 1e3:.1f} kHz : période de {n_periode} pas d'horloge, trop courte")
        etait = self.pwm_on
        d_eq = self.d
        self.dev.pwm_prepare(CANAL_PWM, f, RUN_HOMME_MORT)   # DIO : arrête ; W1 : appliqué avec le D
        self.fsw = self.dev.horloge_do / self.dev.n_periode
        if etait:
            n = self.code(d_eq)
            if self.d_du_code(n) > min(D_ABSOLU, self.plafond_D()) + 1e-9:
                n -= 1
            self.dev.pwm_charge(n)
            self.dev.pwm_demarre()
            if self.dev.applique_rearme:
                self.t_rearme = time.perf_counter()
            self.d = self.d_du_code(n)
        return self.fsw

    def rampe_vers(self, d_cible, pas=PAS_D_MAX, palier=0.15, rappel=None):
        """Rampe de D par pas <= PAS_D_MAX, surveillance entre chaque pas.

        Rend False si la montée a été arrêtée par VOUT_MONTEE_MAX (D reste
        à la dernière valeur atteinte), True sinon.
        """
        try:
            self._rampe(d_cible, pas, palier, rappel)
            return True
        except PlafondVout as e:
            self.journal(f"  montée arrêtée à D = {self.d:.1%} : {e}")
            return False

    def _rampe(self, d_cible, pas, palier, rappel):
        if d_cible > 0 and not self.pwm_on:
            self.regle_D(min(d_cible, D_DEMARRAGE))
            self.attends(palier, rappel)
        while abs(self.d - d_cible) > 1e-9:
            if d_cible == 0 and self.d <= D_DEMARRAGE + 1e-9:
                self.regle_D(0)
                break
            pas_ = min(pas, abs(d_cible - self.d))
            self.regle_D(self.d + math.copysign(pas_, d_cible - self.d))
            self.attends(palier, rappel)

    def plafond_D(self):
        if not self.homme_mort_ok:
            return D_DEMARRAGE
        if self.charge_verifiee:
            return max(self.d_max, D_MAX_CHARGE)
        return self.d_max

    # ------------------------------------------------------- charge fixe
    def verifie_charge(self, duree=1.5):
        """À D = 5 %, VOUT doit correspondre à la charge déclarée, sinon le plafond reste D_MAX.

        Modèle DCM : VOUT ∝ sqrt(R). Sans charge : VOUT_VIDE_5 ; avec : VOUT_VIDE_5·sqrt(R_tot/R_CHARGE).
        Seuil haut = moyenne géométrique des deux (charge absente au-dessus) ; seuil bas = moitié
        de l'attendu (charge plus lourde que déclarée, ou court-circuit partiel).
        """
        if self.charge_fixe is None:
            return False
        if not self.homme_mort_ok:
            self._arret("vérification de charge avant le test homme mort")
        k = math.sqrt(self.r_totale / R_CHARGE)
        # en DCM, VOUT ∝ V_prim·D : la référence à vide, mesurée sur 5 V, suit le rail
        # (sans cela, à 3,3 V, une charge absente donnerait 31 V, sous le seuil haut de 33,6 V)
        vide = VOUT_VIDE_5 * self.vin_attendu / 5.0
        attendu, seuil_haut, seuil_bas = vide * k, vide * math.sqrt(k), 0.5 * vide * k
        self.journal(f"Vérification de la charge déclarée ({self.charge_fixe / 1e3:.0f} kΩ sur J5, "
                     f"{self.r_totale / 1e3:.1f} kΩ au total) : à D = 5 %, VOUT attendu ≈ {attendu:.1f} V "
                     f"(sans charge : {vide:.0f} V)")
        if self.d > D_DEMARRAGE + 1e-9:
            self.rampe_vers(D_DEMARRAGE)
        elif self.d < D_DEMARRAGE - 1e-9:
            self.regle_D(D_DEMARRAGE)
        self.attends(duree)
        v = float(np.mean([self.mesure_lente()["vout_fb"] for _ in range(3)]))
        if v > seuil_haut:
            self.journal(f"!! VOUT = {v:.1f} V > {seuil_haut:.1f} V : charge ABSENTE ou débranchée, "
                         f"plafond de D maintenu à {self.d_max:.0%}")
            return False
        if v < seuil_bas:
            self.journal(f"!! VOUT = {v:.1f} V < {seuil_bas:.1f} V : charge plus lourde que déclarée, "
                         f"plafond de D maintenu à {self.d_max:.0%}")
            return False
        self.charge_verifiee = True
        self.journal(f"Charge vérifiée : VOUT = {v:.1f} V (attendu {attendu:.1f}, fenêtre "
                     f"{seuil_bas:.1f}..{seuil_haut:.1f} V) ; plafond de D porté à {self.plafond_D():.0%}")
        return True

    # --------------------------------------------------------- homme mort
    def test_homme_mort(self):
        """D = 5 % sans réarmement : l'AD2 doit couper seul en RUN_HOMME_MORT."""
        self.journal(f"Test homme mort : D = {D_DEMARRAGE:.0%} sans réarmement pendant "
                     f"{RUN_HOMME_MORT + 0.6:.1f} s, le PWM doit s'arrêter tout seul")
        self.regle_D(D_DEMARRAGE)
        self._sans_rearme = True
        try:
            self._test_homme_mort_suite()
        finally:
            self._sans_rearme = False
        self.derniere_vout = 0.0
        self.attends(1.0)  # laisse retomber VOUT

    def _test_homme_mort_suite(self):
        time.sleep(0.4)
        if not self.dev.pwm_tourne():
            self._arret("le PWM ne tourne pas juste après le démarrage")
        m = self._acquiert_rapide()
        a = analyse_drain(m["t"], m["drain"], self.fsw, self.d_reel)
        if not a["ok"]:
            v = np.asarray(m["drain"], float)
            if not self.simulation:  # garde la forme d'onde pour comprendre l'échec
                cap = Path(__file__).resolve().parent.parent / "mesures" / \
                    f"capture-echec-{time.strftime('%Y%m%d-%H%M%S')}.npz"
                np.savez_compressed(cap, t=np.asarray(m["t"]), drain=v, fsw=self.fsw, d=self.d_reel)
                self.journal(f"Capture du drain gardée : {cap}")
            self._arret(f"pas de conduction visible au drain à 5 % ({a.get('raison')} ; drain : min "
                        f"{v.min():.2f} V, médiane {np.median(v):.2f} V, max {v.max():.2f} V) : "
                        "sonde C1, J4 ou chaîne ISO7710F/74LVC1G17 à vérifier")
        time.sleep(RUN_HOMME_MORT + 0.2)
        tourne = self.dev.pwm_tourne()
        m2 = self._acquiert_rapide()
        a2 = analyse_drain(m2["t"], m2["drain"], self.fsw, self.d_reel)
        if tourne or a2["ok"]:
            self._arret("HOMME MORT INOPÉRANT : le PWM tourne encore après expiration")
        self.journal("=" * 64)
        self.journal("  PWM COUPÉ PAR L'AD2 LUI-MÊME (homme mort)  -- l'alimentation de J3 reste branchée")
        self.journal("=" * 64)
        self.pwm_on = False
        self.d = 0.0
        self.coupe_pwm("fin du test homme mort")
        self.journal(f"Homme mort OK ; à 5 % : t_on lu {a['ton'] * 1e9:.0f} ns, "
                     f"plateau {a['plateau']:.2f} V, V_prim {a['vin']:.2f} V")
        self.homme_mort_ok = True

    # ------------------------------------------------------------ mesures
    def _rearme(self):
        if not self.pwm_on or self._sans_rearme:
            return
        if time.perf_counter() - self.t_rearme < REARME_PERIODE:
            return
        if not self.dev.pwm_tourne():
            self._arret("homme mort expiré : boucle trop lente, PWM déjà arrêté par l'AD2")
        self.dev.pwm_rearme()
        self.t_rearme = time.perf_counter()

    def _sature(self, x, v):
        bas, haut = self._fen[v]
        m = 0.005 * (haut - bas)
        return bool(np.any(x >= haut - m) or np.any(x <= bas + m))

    def _acquiert(self, fs, n, moyenne):
        self._rearme()
        t, data, fen = self.dev.acquiert(fs, n, self.plages, moyenne=moyenne)
        self._fen = fen
        self._rearme()
        sat = [v for v in (0, 1) if self._sature(data[v], v)]
        tm = time.perf_counter() - self.t0
        # tc : milieu de la fenêtre d'acquisition (tm = fin), pour dater un transitoire
        return dict(t=t, drain=data[0] * SONDE_C1, fb_brut=data[1], sat=sat,
                    tm=tm, tc=tm - float(t[-1]) / 2, d=self.d)

    def _acquiert_rapide(self):
        return self._acquiert(100e6, 8192, moyenne=False)

    def vout_fb(self, fb):
        return self.gain * fb + self.offset

    def mesure_lente(self):
        """16 ms à 500 kS/s, filtre moyenneur : FB_EXT moyen -> VOUT."""
        m = self._acquiert(500e3, 8192, moyenne=True)
        m["fb"] = float(m["fb_brut"].mean())
        m["vout_fb"] = self.vout_fb(m["fb"])
        m["vout_drain"] = None
        m["pic"] = None
        m["vin"] = None
        self._controle(m)
        return m

    def mesure_rapide(self):
        """Drain : 82 µs à 100 MS/s (plateau, pic), fenêtre élargie sous ~43 kHz.

        Sous 43 kHz, 82 µs ne couvrent plus 3,5 périodes : l'analyse se fait sur
        une capture plus lente, mais le pic de surveillance vient toujours d'une
        capture à 100 MS/s (la pointe de fuite dure quelques dizaines de ns).
        """
        m = self._acquiert_rapide()
        besoin = 3.5 / self.fsw
        if besoin > 8192 / 100e6:
            m_pic = m
            m = self._acquiert(100e6 / math.ceil(besoin * 100e6 / 8192), 8192, moyenne=False)
            m["sat"] = sorted(set(m["sat"]) | set(m_pic["sat"]))
        else:
            m_pic = None
        a = analyse_drain(m["t"], m["drain"], self.fsw, self.d_reel)
        if m_pic is not None:
            a["pic"] = max(a["pic"], float(m_pic["drain"].max()))
        m["analyse"] = a
        m["fb"] = float(m["fb_brut"].mean())
        m["vout_fb"] = self.vout_fb(m["fb"])
        m["pic"] = a["pic"]
        m["vin"] = a["vin"]
        m["vout_drain"] = a["vout"] if a["ok"] else None
        self._controle(m)
        return m

    def _controle(self, m):
        self.derniere_vout = max(m["vout_fb"], m["vout_drain"] or 0.0)
        self.historique.append((m["tm"], self.d, m["vout_fb"], m["vout_drain"], m["pic"], m["vin"]))
        if 1 in m["sat"]:
            self._arret("voie 2 (FB_EXT) saturée : VOUT illisible")
        if m["vout_fb"] > VOUT_ARRET:
            self._arret(f"VOUT lu par FB_EXT = {m['vout_fb']:.1f} V > {VOUT_ARRET} V")
        if "analyse" not in m:
            return
        if 0 in m["sat"]:
            self._arret("voie 1 (drain) saturée : pic drain illisible (> 40 V ?)")
        if m["pic"] > DRAIN_ARRET:
            self._arret(f"pic drain = {m['pic']:.1f} V > {DRAIN_ARRET} V")
        if not self.pwm_on:
            return
        a = m["analyse"]
        if self.d >= 0.03 and not a["ok"]:
            self._arret(f"conduction invisible au drain à D = {self.d:.1%} ({a.get('raison')})")
        if a["ok"]:
            if a["v_cond"] > V_COND_MAX:
                self._arret(f"drain lu à {a['v_cond']:.2f} V pendant la conduction (attendu ~0) : "
                            "sonde x10 non compensée, plateau et VOUT drain faux")
            if abs(a["vin"] - self.vin_attendu) > VIN_TOLERANCE:
                self._arret(f"V_prim = {a['vin']:.2f} V hors {self.vin_attendu} ± {VIN_TOLERANCE} V")
            if a["vout"] > VOUT_ARRET:
                self._arret(f"VOUT lu par le plateau drain = {a['vout']:.1f} V > {VOUT_ARRET} V")
            seuil = ECART_FB_DRAIN[0] + ECART_FB_DRAIN[1] * max(a["vout"], m["vout_fb"])
            if a["vout"] > 15 and abs(a["vout"] - m["vout_fb"]) > seuil:
                self._arret(f"lectures incohérentes : FB_EXT {m['vout_fb']:.1f} V, "
                            f"drain {a['vout']:.1f} V (FB_EXT mort ? REFIN ? pont ?)")

    def attends(self, duree, rappel=None, toutes=4):
        """Attend `duree` s en surveillant : mesures lentes, une rapide sur `toutes`."""
        fin = time.perf_counter() + duree
        i = 0
        sortie = []
        while True:
            m = self.mesure_rapide() if i % toutes == toutes - 1 else self.mesure_lente()
            sortie.append(m)
            if rappel:
                rappel(m)
            i += 1
            if time.perf_counter() >= fin:
                return sortie


def sauve_json(chemin, obj):
    Path(chemin).write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
