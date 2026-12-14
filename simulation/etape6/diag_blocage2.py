"""Étape 6 : suite du diagnostic du blocage ngspice.

minbreak=1e-11 lève le blocage (diag_blocage.py), mais le scénario PCMC
« charge » en R1 s'arrête alors en fin de fenêtre : « Timestep too small,
time = 0.00650001 » (tstop = 6,5 ms, multiple exact de T). Variantes :
  P1  minbreak=1e-11                       (reproduction)
  P2  minbreak=1e-12
  P3  minbreak=1e-11, tstop décalé de +0,25 µs (hors des points d'arrêt)
  S2  minbreak=1e-12 sur le cas bloqué (ser25_12V6 charge coupé à 1,6 ms)
"""
import pathlib
import re
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import lance_etape6  # noqa: E402,F401
from ngspice_run import lance  # noqa: E402
from reprise_raw import entete  # noqa: E402

DOS = ICI / "diag_blocage"


def opt(txt, mb):
    return txt.replace(".options reltol=1e-5", f".options reltol=1e-5 minbreak={mb}")


def tstop(txt, f):
    m = re.search(r"^\.tran 5e-07 (\S+) ", txt, re.M)
    return txt.replace(m.group(0), f".tran 5e-07 {f(float(m.group(1))):.9e} ")


def variantes():
    r1 = (ICI / "runs" / "pcmc_R1" / "charge.cir").read_text(encoding="utf-8")
    s = tstop((ICI / "runs" / "pcmc_ser25_12V6" / "charge.cir").read_text(encoding="utf-8").replace(
        " minbreak=1e-11", ""), lambda t: 1.6e-3)
    return {"P1_mb11": opt(r1, "1e-11"), "P2_mb12": opt(r1, "1e-12"),
            "P3_mb11_tstop": tstop(opt(r1, "1e-11"), lambda t: t + 0.25e-6), "S2_mb12": opt(s, "1e-12")}


def essai(nom_txt):
    nom, txt = nom_txt
    d = DOS / nom
    d.mkdir(parents=True, exist_ok=True)
    (d / "cas.cir").write_text(txt, encoding="utf-8")
    r = lance(d / "cas.cir", d, timeout=400, verbose=False)
    raw = d / "cas.raw"
    fin = fige = None
    if raw.exists() and raw.stat().st_size > 10000:
        k, nv, npts, noms = entete(raw)
        x = np.memmap(raw, dtype="<f8", mode="r", offset=k, shape=(npts, nv))
        t = np.asarray(x[: npts - 1, 0])
        fin, fige = float(t[-1]), int(np.sum(np.diff(t) == 0))
        del x
    return nom, r["ok"], round(r["duree_s"], 1), fin, fige, r.get("diagnostic", "")[:160]


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as ex:
        for res in ex.map(essai, variantes().items()):
            print(*res, flush=True)
