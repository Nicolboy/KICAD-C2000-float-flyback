"""Faux AD2 : même interface que `ad2.AD2`, prototype simulé au premier ordre.

Sert UNIQUEMENT à tester le banc et ses garde-fous sans matériel
(`--simulation`). Les valeurs numériques (rendement, retard de commande,
offset AMC) sont arbitraires et ne doivent jamais apparaître dans un
résultat.

Défauts injectables (`--defaut`) pour vérifier que chaque arrêt se déclenche :
  fb_mort        FB_EXT reste à 0 V
  surtension     rendement apparent 1,6 : VOUT dépasse 120 V avant D_MAX
  pic_drain      pointe de fuite à 38 V
  homme_mort_hs  le générateur ignore la durée de run
  sonde_x1       sonde du drain laissée sur x1
  vin_bas        rail primaire (sortie OKI) à 3,3 V au lieu de 5 V
"""
from __future__ import annotations

import math
import time

import numpy as np

from analyse import synthese_drain

from securite import PONT, R_CHARGE  # noqa: E402

C_SORTIE, LP, T = 2e-6, 25e-6, 1e-5


class FauxAD2:
    def __init__(self, defaut=None, vin=5.0, r_en_plus=None):
        self.defaut = defaut
        self.vin = 3.3 if defaut == "vin_bas" else vin
        self.eta = 1.6 if defaut == "surtension" else 0.72
        self.retard = 60e-9
        self.vout = 0.0
        self.t = time.perf_counter()
        self.n_periode = 1000
        self.n_haut = 0
        self.demarre = None
        self.run = 1.0
        self.vp = False
        self.canal_configure = False
        self.charge_en_plus = False      # 470 kΩ en parallèle sur VOUT (essai de charge simulé)
        self.r_en_plus = r_en_plus       # charge fixe sur J5 pendant tout l'essai (None : aucune)
        self.rng = np.random.default_rng(7)

    def _tourne(self, now):
        if self.demarre is None or not self.canal_configure:
            return False
        return self.defaut == "homme_mort_hs" or now - self.demarre < self.run

    def _avance(self):
        now = time.perf_counter()
        dt = now - self.t
        # intègre par petits pas pour respecter l'expiration de l'homme mort
        while dt > 0:
            h = min(dt, 0.01)
            sim_t = self.t + h
            g = 1 / R_CHARGE + (1 / 470e3 if self.charge_en_plus else 0) \
                + (1 / self.r_en_plus if self.r_en_plus else 0)
            r = 1 / g
            if self._tourne(sim_t) and self.n_haut:
                d = self.n_haut / self.n_periode
                cible = (d + self.retard / T) * self.vin * math.sqrt(r * T / (2 * LP) * self.eta)
                tau = r * C_SORTIE / 2
            else:
                cible, tau = 0.0, r * C_SORTIE
            self.vout = cible + (self.vout - cible) * math.exp(-h / tau)
            self.t = sim_t
            dt -= h

    # ------------------------------------------------- interface de ad2.AD2
    def vplus(self, volts):
        self.vp = volts is not None

    def vplus_actif(self):
        return self.vp

    def pwm_prepare(self, canal, frequence, duree_run):
        self.run = duree_run
        self.canal_configure = True
        return self.n_periode

    def _applique_canal(self):
        self.canal_configure = True

    def pwm_charge(self, n_haut):
        self._avance()
        self._applique_canal()
        self.n_haut = n_haut

    def pwm_demarre(self):
        self._avance()
        self.demarre = time.perf_counter()

    def pwm_tourne(self):
        return self._tourne(time.perf_counter())

    def pwm_arrete(self):
        self._avance()
        self.demarre = None

    def acquiert(self, frequence, n, plages, moyenne):
        self._avance()
        now = time.perf_counter()
        d = self.n_haut / self.n_periode if self._tourne(now) else 0.0
        t = np.arange(n) / frequence
        if frequence >= 50e6:
            _, drain = synthese_drain(frequence, n, 1 / T, d, self.vin, self.vout,
                                      l_fuite_pic=38.0 if self.defaut == "pic_drain" else 24.0,
                                      dt_retard=self.retard if d else 0.0, rng=self.rng)
            bruit_fb = 0.008
        else:
            drain = np.full(n, self.vin) + 0.01 * self.rng.standard_normal(n)
            bruit_fb = 0.001 if moyenne else 0.008
        fb = 0.0 if self.defaut == "fb_mort" else self.vout / PONT * 3.3 / 2.56 + 0.012
        fb = fb + bruit_fb * self.rng.standard_normal(n)
        sonde = 1.0 if self.defaut == "sonde_x1" else 10.0
        brut = {0: drain / sonde, 1: fb}
        donnees, fen = {}, {}
        for v, (pl, off) in plages.items():
            pl = 5.0 if pl <= 5 else 50.0
            fen[v] = (off - pl / 2, off + pl / 2)
            donnees[v] = np.clip(brut[v], *fen[v])
        time.sleep(0.004)
        return t, donnees, fen

    def ferme(self):
        pass
