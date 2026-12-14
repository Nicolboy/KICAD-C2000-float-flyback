"""Étape 6 : garde contre le blocage de ngspice.

Toutes les 60 s, pour chaque ngspice qui tourne dans runs/, lit le dernier
instant écrit dans son .raw. S'il n'a pas bougé depuis le contrôle précédent
de plus de 1 µs alors que le fichier a grossi de plus de 100 000 points
(points écrits au même instant, ou reptation à pas quasi nul), le calcul est
bloqué : on l'arrête et on l'écrit dans blocage.log. Le lot l'enregistre
alors en ECHEC, et le .raw partiel est effacé à la relance.

Ne touche qu'aux ngspice dont le dossier de travail est sous runs/.
"""
import pathlib
import sys
import time

import numpy as np
import psutil

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
from reprise_raw import entete  # noqa: E402

RUNS = ICI / "runs"


def dernier_instant(raw):
    k, nv, n, _ = entete(raw)
    if n < 3:
        return None, n
    x = np.memmap(raw, dtype="<f8", mode="r", offset=k, shape=(n, nv))
    t = float(x[n - 2, 0])
    del x
    return t, n


def main():
    vu = {}
    while True:
        for p in psutil.process_iter(["pid", "name"]):
            if p.info["name"] != "ngspice_con.exe":
                continue
            try:
                d = pathlib.Path(p.cwd())
                raw = d / p.cmdline()[-2]
            except (psutil.Error, IndexError):
                continue
            if RUNS not in d.parents or not raw.exists():
                continue
            try:
                t, n = dernier_instant(raw)
            except Exception:  # noqa: BLE001  (fichier en cours d'écriture)
                continue
            if t is None:
                continue
            avant = vu.get(p.pid)
            if avant and t - avant[0] < 1e-6 and n > avant[1] + 100000:
                p.kill()
                print(time.strftime("%H:%M:%S"), f"BLOCAGE {d.name}/{raw.stem} à t = {t * 1e3:.4f} ms "
                      f"({n - avant[1]} points pour {(t - avant[0]) * 1e9:.1f} ns simulées en 60 s) : arrêté", flush=True)
                vu.pop(p.pid, None)
                continue
            vu[p.pid] = (t, n)
        time.sleep(60)


if __name__ == "__main__":
    main()
