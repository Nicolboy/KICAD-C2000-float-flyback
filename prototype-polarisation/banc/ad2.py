"""Pilote bas niveau de l'Analog Discovery 2 (SDK WaveForms, dwf.dll, ctypes).

Ce module ne contient AUCUNE limite de sécurité : il est importé seulement
par `securite.py`, qui est le seul chemin autorisé vers le PWM. Ne pas
l'utiliser directement dans un script d'essai.

Choix faits ici :
- AutoConfigure désactivé : rien n'est appliqué au matériel sans appel
  explicite à un *Configure.
- DwfParamOnClose = 1 (stop) : fermer le périphérique arrête les instruments.
- Le PWM tourne en mode « run » de durée finie (homme mort matériel) :
  sans réarmement il retombe à l'état de repos BAS tout seul.
- Sortie du PWM : W1 (générateur analogique, voie 0), impulsions 0 / 3,3 V.
  Le générateur numérique (DIO 0) ne sait que démarrer ou s'arrêter : chaque
  changement de D le relançait, avec un trou aléatoire de plus de 500 µs dans
  le PWM, au moins toutes les 200 ms (constaté le 12/12/2026 à l'oscilloscope ;
  il faussait la lecture du courant d'entrée). W1 accepte une configuration
  appliquée en marche (FDwfAnalogOutConfigure(…, 3), manuel du SDK) : D et
  f changent sans relance. SORTIE_PWM = "DIO" rétablit l'ancien câblage.
"""
from __future__ import annotations

import time
from ctypes import byref, c_bool, c_byte, c_double, c_int, c_uint, cdll, create_string_buffer

import numpy as np

_dwf = None


def dll():
    global _dwf
    if _dwf is None:
        _dwf = cdll.dwf
    return _dwf


class ErreurAD2(RuntimeError):
    pass


def _ok(r, quoi):
    if r == 0:
        msg = create_string_buffer(512)
        dll().FDwfGetLastErrorMsg(msg)
        raise ErreurAD2(f"{quoi} : {msg.value.decode(errors='replace').strip()}")


# Constantes dwf.h
_ENUM_ALL = 0
_PARAM_ONCLOSE = 4
_TRIG_NONE = 0
_ACQ_SINGLE = 0
_FILTER_DECIMATE = 0
_FILTER_AVERAGE = 1
_STATE_DONE = 2
_DO_PULSE = 0
_DO_IDLE_LOW = 1
_STATE_READY = 0
_AO_NOEUD = 0          # AnalogOutNodeCarrier
_AO_PULSE = 7          # funcPulse : 0 / +amplitude (à vérifier par essai_w1.py)
_AO_IDLE_OFFSET = 1    # au repos, la sortie vaut l'offset (0 V)
AO_NIVEAU = 3.3        # V, niveau haut du PWM sur W1 (entrée de l'ISO7710, VCC1 = 3,3 V)
AO_APPLIQUE = 3        # FDwfAnalogOutConfigure : appliquer sans changer l'état

SORTIE_PWM = "W1"      # "W1" (générateur analogique) ou "DIO" (DIO 0, ancien câblage)
# « wait at least 2 seconds for the offset to stabilize » (exemples du SDK,
# AnalogIn_Acquisition.py) : toute mesure prise juste après un changement de
# plage ou de décalage est fausse. Mesuré le 2026-12-11 : 14 V lus au lieu de 5 V.
ATTENTE_DECALAGE = 2.5


class AD2:
    """Accès minimal : alimentation V+, PWM sur un DIO, oscilloscope 2 voies."""

    def __init__(self):
        d = dll()
        n = c_int()
        _ok(d.FDwfEnum(_ENUM_ALL, byref(n)), "FDwfEnum")
        if n.value < 1:
            raise ErreurAD2("aucun Analog Discovery détecté")
        occupe = c_int()
        _ok(d.FDwfEnumDeviceIsOpened(0, byref(occupe)), "FDwfEnumDeviceIsOpened")
        if occupe.value:
            raise ErreurAD2("l'AD2 est déjà ouvert (WaveForms ?) : fermer WaveForms")
        _ok(d.FDwfParamSet(_PARAM_ONCLOSE, 1), "FDwfParamSet(OnClose=stop)")
        self.h = c_int()
        _ok(d.FDwfDeviceOpen(c_int(-1), byref(self.h)), "FDwfDeviceOpen")
        _ok(d.FDwfDeviceAutoConfigureSet(self.h, 0), "AutoConfigure off")
        hz = c_double()
        _ok(d.FDwfDigitalOutInternalClockInfo(self.h, byref(hz)), "horloge DigitalOut")
        self.horloge_do = hz.value
        self.canal_pwm = None
        self.sortie = SORTIE_PWM
        self._voies = None   # (plages) actuellement appliquées et stabilisées

    # ------------------------------------------------------------ alimentation
    def vplus(self, volts: float | None):
        """V+ à `volts`, ou coupé si None."""
        d = dll()
        if volts is None:
            _ok(d.FDwfAnalogIOChannelNodeSet(self.h, 0, 0, c_double(0)), "V+ off")
            _ok(d.FDwfAnalogIOEnableSet(self.h, 0), "AnalogIO master off")
        else:
            _ok(d.FDwfAnalogIOChannelNodeSet(self.h, 0, 1, c_double(volts)), "V+ tension")
            _ok(d.FDwfAnalogIOChannelNodeSet(self.h, 0, 0, c_double(1)), "V+ on")
            _ok(d.FDwfAnalogIOEnableSet(self.h, 1), "AnalogIO master on")
        _ok(d.FDwfAnalogIOConfigure(self.h), "AnalogIO configure")

    def vplus_actif(self) -> bool:
        d = dll()
        _ok(d.FDwfAnalogIOStatus(self.h), "AnalogIO status")
        e = c_int()
        _ok(d.FDwfAnalogIOEnableStatus(self.h, byref(e)), "AnalogIO enable status")
        return bool(e.value)

    # --------------------------------------------------------------------- PWM
    def pwm_prepare(self, canal: int, frequence: float, duree_run: float):
        """Configure le canal en impulsions, repos BAS, run fini (homme mort).

        DIO : arrête le générateur. W1 : prépare sans rien appliquer ; la
        nouvelle fréquence part avec le prochain pwm_demarre (en marche : sans
        relance, en même temps que le nouveau D)."""
        self.canal_pwm = canal
        self.n_periode = int(round(self.horloge_do / frequence))
        self._duree_run = duree_run
        if self.sortie == "W1":
            self._ao_configure()
            return self.n_periode
        cmin, cmax = c_uint(), c_uint()
        _ok(dll().FDwfDigitalOutCounterInfo(self.h, canal, byref(cmin), byref(cmax)), "DO compteur info")
        if self.n_periode > cmax.value:
            raise ErreurAD2(f"période de {self.n_periode} pas > compteur max {cmax.value} : "
                            f"{frequence / 1e3:.1f} kHz trop bas")
        self._duree_run = duree_run
        _ok(dll().FDwfDigitalOutReset(self.h), "DigitalOut reset")
        self._applique_canal()
        return self.n_periode

    def _applique_canal(self):
        # Réappliqué à CHAQUE chargement : un FDwfDigitalOutReset efface tout
        # (voie, type, repos, run). Constaté le 2026-12-11 : après un arrêt
        # par Reset, le redémarrage ne sortait plus aucune impulsion.
        d = dll()
        c = self.canal_pwm
        _ok(d.FDwfDigitalOutEnableSet(self.h, c, 1), "DO enable")
        _ok(d.FDwfDigitalOutTypeSet(self.h, c, _DO_PULSE), "DO type")
        _ok(d.FDwfDigitalOutIdleSet(self.h, c, _DO_IDLE_LOW), "DO idle bas")
        _ok(d.FDwfDigitalOutDividerSet(self.h, c, c_uint(1)), "DO diviseur")
        _ok(d.FDwfDigitalOutTriggerSourceSet(self.h, _TRIG_NONE), "DO trigger")
        _ok(d.FDwfDigitalOutWaitSet(self.h, c_double(0)), "DO wait")
        _ok(d.FDwfDigitalOutRunSet(self.h, c_double(self._duree_run)), "DO run (homme mort)")
        _ok(d.FDwfDigitalOutRepeatSet(self.h, c_uint(1)), "DO repeat=1")

    def _ao_configure(self):
        d, h, c = dll(), self.h, self.canal_pwm
        _ok(d.FDwfAnalogOutNodeEnableSet(h, c, _AO_NOEUD, 1), "W1 enable")
        _ok(d.FDwfAnalogOutNodeFunctionSet(h, c, _AO_NOEUD, _AO_PULSE), "W1 fonction")
        _ok(d.FDwfAnalogOutNodeFrequencySet(h, c, _AO_NOEUD, c_double(self.horloge_do / self.n_periode)),
            "W1 fréquence")
        _ok(d.FDwfAnalogOutNodeAmplitudeSet(h, c, _AO_NOEUD, c_double(AO_NIVEAU)), "W1 amplitude")
        _ok(d.FDwfAnalogOutNodeOffsetSet(h, c, _AO_NOEUD, c_double(0)), "W1 offset")
        _ok(d.FDwfAnalogOutIdleSet(h, c, _AO_IDLE_OFFSET), "W1 repos")
        _ok(d.FDwfAnalogOutTriggerSourceSet(h, c, _TRIG_NONE), "W1 trigger")
        _ok(d.FDwfAnalogOutWaitSet(h, c, c_double(0)), "W1 wait")
        _ok(d.FDwfAnalogOutRunSet(h, c, c_double(self._duree_run)), "W1 run (homme mort)")
        _ok(d.FDwfAnalogOutRepeatSet(h, c, c_int(1)), "W1 repeat=1")

    def pwm_charge(self, n_haut: int):
        """Charge la configuration complète et les compteurs. Sans démarrer."""
        d = dll()
        if self.sortie == "W1":
            _ok(d.FDwfAnalogOutNodeSymmetrySet(self.h, self.canal_pwm, _AO_NOEUD,
                                               c_double(100.0 * n_haut / self.n_periode)), "W1 symétrie")
            return
        self._applique_canal()
        n_bas = self.n_periode - n_haut
        # départ par une période BAS complète : un réarmement ne peut
        # qu'allonger un temps mort, jamais allonger un t_on
        _ok(d.FDwfDigitalOutCounterInitSet(self.h, self.canal_pwm, 0, c_uint(n_bas)), "DO init")
        _ok(d.FDwfDigitalOutCounterSet(self.h, self.canal_pwm, c_uint(n_bas), c_uint(n_haut)), "DO compteurs")

    @property
    def applique_rearme(self) -> bool:
        """Vrai si pwm_demarre() en marche relance aussi la minuterie homme mort.
        W1 : non. Ni une application seule ni une durée de run repoussée ne la
        relancent (essai-w1-20261212-0854 et -0855 : arrêt à 1,01 s)."""
        return self.sortie != "W1"

    def pwm_demarre(self):
        """Démarre le générateur, ou applique la configuration s'il tourne.

        DIO : relance toujours (trou de plus de 500 µs, réarme l'homme mort).
        W1 en marche : appliqué sans relance, sans trou, SANS réarmer l'homme
        mort (voir applique_rearme) : securite.py réarme par pwm_rearme()."""
        d, h, c = dll(), self.h, self.canal_pwm
        if self.sortie == "W1":
            if self.pwm_tourne():
                _ok(d.FDwfAnalogOutConfigure(h, c, AO_APPLIQUE), "W1 applique")
            else:
                self.pwm_rearme()
            return
        _ok(d.FDwfDigitalOutConfigure(h, 1), "DO start")

    def pwm_rearme(self):
        """Relance complète : réarme l'homme mort. Sur W1, trou de 0,9 à 1,4 ms
        dans le PWM (essai-w1-20261212-0857) : à faire rarement."""
        d, h, c = dll(), self.h, self.canal_pwm
        if self.sortie == "W1":
            _ok(d.FDwfAnalogOutRunSet(h, c, c_double(self._duree_run)), "W1 run (homme mort)")
            _ok(d.FDwfAnalogOutConfigure(h, c, 1), "W1 start")
            return
        _ok(d.FDwfDigitalOutConfigure(h, 1), "DO start")

    def pwm_tourne(self) -> bool:
        s = c_byte()
        if self.sortie == "W1":
            _ok(dll().FDwfAnalogOutStatus(self.h, self.canal_pwm, byref(s)), "W1 status")
        else:
            _ok(dll().FDwfDigitalOutStatus(self.h, byref(s)), "DO status")
        return s.value != _STATE_DONE and s.value != _STATE_READY

    def pwm_arrete(self):
        """Arrêt : la sortie retombe à l'état de repos BAS. Configuration conservée."""
        if self.sortie == "W1":
            dll().FDwfAnalogOutConfigure(self.h, self.canal_pwm, 0)
        dll().FDwfDigitalOutConfigure(self.h, 0)

    # ------------------------------------------------------------ oscilloscope
    def acquiert(self, frequence: float, n: int, plages: dict, moyenne: bool):
        """Acquisition unique immédiate des voies de `plages`.

        plages = {voie: (plage_cc, offset)}. Rend (t, {voie: tension à l'entrée
        AD2}, {voie: (bas, haut) de la fenêtre réellement obtenue}).
        """
        d = dll()
        h = self.h
        cle = tuple(sorted(plages.items()))
        if cle != self._voies:
            # changement de plage/décalage : appliquer, puis laisser stabiliser
            for v in (0, 1):
                _ok(d.FDwfAnalogInChannelEnableSet(h, v, int(v in plages)), "AI enable")
            for v, (plage, off) in plages.items():
                _ok(d.FDwfAnalogInChannelRangeSet(h, v, c_double(plage)), "AI plage")
                _ok(d.FDwfAnalogInChannelOffsetSet(h, v, c_double(off)), "AI offset")
            _ok(d.FDwfAnalogInConfigure(h, 1, 0), "AI configure (voies)")
            time.sleep(ATTENTE_DECALAGE)
            self._voies = cle
        _ok(d.FDwfAnalogInFrequencySet(h, c_double(frequence)), "AI fréquence")
        _ok(d.FDwfAnalogInBufferSizeSet(h, c_int(n)), "AI buffer")
        _ok(d.FDwfAnalogInAcquisitionModeSet(h, _ACQ_SINGLE), "AI mode")
        _ok(d.FDwfAnalogInTriggerSourceSet(h, _TRIG_NONE), "AI trigger")
        for v in plages:
            _ok(d.FDwfAnalogInChannelFilterSet(h, v, _FILTER_AVERAGE if moyenne else _FILTER_DECIMATE), "AI filtre")
        _ok(d.FDwfAnalogInConfigure(h, 1, 1), "AI configure")
        fr = c_double()
        _ok(d.FDwfAnalogInFrequencyGet(h, byref(fr)), "AI fréquence réelle")
        fenetres = {}
        for v in plages:
            p, o = c_double(), c_double()
            _ok(d.FDwfAnalogInChannelRangeGet(h, v, byref(p)), "AI plage réelle")
            _ok(d.FDwfAnalogInChannelOffsetGet(h, v, byref(o)), "AI offset réel")
            fenetres[v] = (o.value - p.value / 2, o.value + p.value / 2)
        s = c_byte()
        t0 = time.perf_counter()
        while True:
            _ok(d.FDwfAnalogInStatus(h, 1, byref(s)), "AI status")
            if s.value == _STATE_DONE:
                break
            if time.perf_counter() - t0 > 2.0:
                raise ErreurAD2("acquisition non terminée après 2 s")
        donnees = {}
        for v in plages:
            buf = (c_double * n)()
            _ok(d.FDwfAnalogInStatusData(h, v, buf, n), "AI données")
            donnees[v] = np.frombuffer(buf, dtype=float).copy()
        t = np.arange(n) / fr.value
        return t, donnees, fenetres

    def ferme(self):
        d = dll()
        d.FDwfAnalogOutConfigure(self.h, -1, 0)
        d.FDwfAnalogOutReset(self.h, -1)
        d.FDwfDigitalOutConfigure(self.h, 0)
        d.FDwfDigitalOutReset(self.h)
        d.FDwfDeviceClose(self.h)
