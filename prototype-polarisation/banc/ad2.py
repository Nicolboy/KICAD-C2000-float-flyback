"""Pilote bas niveau de l'Analog Discovery 2 (SDK WaveForms, dwf.dll, ctypes).

Ce module ne contient AUCUNE limite de sécurité : il est importé seulement
par `securite.py`, qui est le seul chemin autorisé vers le PWM. Ne pas
l'utiliser directement dans un script d'essai.

Choix faits ici :
- AutoConfigure désactivé : rien n'est appliqué au matériel sans appel
  explicite à un *Configure.
- DwfParamOnClose = 1 (stop) : fermer le périphérique arrête les instruments.
- Le PWM (DIO 0) tourne en mode « run » de durée finie (homme mort
  matériel) : sans réarmement il retombe à l'état de repos BAS tout seul.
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
        """Configure le canal en impulsions, repos BAS, run fini (homme mort)."""
        self.canal_pwm = canal
        self.n_periode = int(round(self.horloge_do / frequence))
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

    def pwm_charge(self, n_haut: int):
        """Charge la configuration complète et les compteurs. Sans démarrer."""
        d = dll()
        self._applique_canal()
        n_bas = self.n_periode - n_haut
        # départ par une période BAS complète : un réarmement ne peut
        # qu'allonger un temps mort, jamais allonger un t_on
        _ok(d.FDwfDigitalOutCounterInitSet(self.h, self.canal_pwm, 0, c_uint(n_bas)), "DO init")
        _ok(d.FDwfDigitalOutCounterSet(self.h, self.canal_pwm, c_uint(n_bas), c_uint(n_haut)), "DO compteurs")

    def pwm_demarre(self):
        """(Re)démarre le générateur : relance aussi la minuterie homme mort."""
        _ok(dll().FDwfDigitalOutConfigure(self.h, 1), "DO start")

    def pwm_tourne(self) -> bool:
        s = c_byte()
        _ok(dll().FDwfDigitalOutStatus(self.h, byref(s)), "DO status")
        return s.value != _STATE_DONE and s.value != 0

    def pwm_arrete(self):
        """Arrêt : la sortie retombe à l'état de repos BAS. Configuration conservée."""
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
        d.FDwfDigitalOutConfigure(self.h, 0)
        d.FDwfDigitalOutReset(self.h)
        d.FDwfDeviceClose(self.h)
