"""Étape 6 : diagnostic du blocage de ngspice (temps figé, millions de points
écrits au même instant, presque toujours au début d'un cycle kT).

Cas de reproduction : PCMC ser25_12V6, échelon de charge, bloqué à 1,15 ms
(alors que le cas entier tourne d'habitude en 2 min). On coupe la netlist à
1,6 ms et on compare trois variantes, chacune limitée à 240 s :
  A  netlist d'origine (doit se bloquer) ;
  B  dents de scie à palier de 0,5 ps au lieu de 1 fs (PULSE pw) ;
  C  netlist d'origine + .options minbreak=1e-11.
Un cas qui finit dans le temps n'est pas bloqué ; on vérifie en plus que le
temps du .raw atteint 1,6 ms et qu'aucun instant n'est répété en masse.
"""
import pathlib
import re
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import lance_etape6  # noqa: E402,F401  (chemins de ngspice_run)
from ngspice_run import lance  # noqa: E402
from reprise_raw import entete  # noqa: E402

FIN = 1.6e-3
SRC = ICI / "runs" / "pcmc_ser25_12V6" / "charge.cir"
DOS = ICI / "diag_blocage"


def court(txt):
    txt, n = re.subn(r"^\.tran 5e-07 \S+ ", f".tran 5e-07 {FIN:.9e} ", txt, flags=re.M)
    assert n == 1
    return txt


def variantes():
    a = court(SRC.read_text(encoding="utf-8"))
    b, n = re.subn(r"(PULSE\([^)]* 1e-12) 1e-15 ", r"\1 5e-13 ", a)
    assert n >= 2, n
    c = a.replace(".options reltol=1e-5", ".options reltol=1e-5 minbreak=1e-11")
    assert c != a
    return {"A_origine": a, "B_palier_05ps": b, "C_minbreak": c}


def essai(nom_txt):
    nom, txt = nom_txt
    d = DOS / nom
    d.mkdir(parents=True, exist_ok=True)
    cir = d / "cas.cir"
    cir.write_text(txt, encoding="utf-8")
    r = lance(cir, d, timeout=240, verbose=False)
    raw = d / "cas.raw"
    fin, fige = None, None
    if raw.exists() and raw.stat().st_size > 10000:
        k, nv, npts, noms = entete(raw)
        x = np.memmap(raw, dtype="<f8", mode="r", offset=k, shape=(npts, nv))
        t = np.asarray(x[: npts - 1, 0])
        fin = float(t[-1])
        fige = int(np.sum(np.diff(t) == 0))
        del x
    return nom, r["ok"], round(r["duree_s"], 1), fin, fige, r.get("diagnostic", "")[:120]


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as ex:
        for res in ex.map(essai, variantes().items()):
            print(*res, flush=True)
