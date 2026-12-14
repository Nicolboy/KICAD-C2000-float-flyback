"""Étape 6 : blocage résiduel avec minbreak, scénarios « à vide » en VMC.

Hypothèse : à vide, D est saturé à 0 exactement. Le comparateur
Bg = u(v(dcmd) - v(saw)) reçoit alors 0 - 0 au début de chaque cycle, où la
dent de scie repart de 0 : u() est discontinu en 0 et le solveur ne tranche
pas. Même cas en PCMC : Bq1 = u(v(uh) - v(sawc)) avec uh saturé à 0, et
sawc nulle pendant 18,5 ns au début de chaque cycle.

Variantes sur vmc R2 « vide » (bloqué à 4,55 ms), coupé à 6 ms :
  A  netlist actuelle (minbreak), doit se bloquer ;
  B  seuil décalé : u(v(dcmd) - v(saw) - 1e-9). L'impulsion de grille est
     raccourcie de 1e-9 × T = 5 fs, sans effet physique.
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


def court(txt, fin=6e-3):
    m = re.search(r"^\.tran 5e-07 (\S+) ", txt, re.M)
    return txt.replace(m.group(0), f".tran 5e-07 {fin + 0.25e-6:.9e} ")


def variantes():
    a = court((ICI / "runs" / "vmc_R2" / "vide.cir").read_text(encoding="utf-8"))
    assert "minbreak" in a
    b = a.replace("u(v(dcmd) - v(saw))", "u(v(dcmd) - v(saw) - 1e-9)")
    assert b != a
    return {"V_A_minbreak": a, "V_B_seuil": b}


def essai(nom_txt):
    nom, txt = nom_txt
    d = DOS / nom
    d.mkdir(parents=True, exist_ok=True)
    (d / "cas.cir").write_text(txt, encoding="utf-8")
    r = lance(d / "cas.cir", d, timeout=300, verbose=False)
    raw = d / "cas.raw"
    fin = fige = None
    if raw.exists() and raw.stat().st_size > 10000:
        k, nv, npts, noms = entete(raw)
        x = np.memmap(raw, dtype="<f8", mode="r", offset=k, shape=(npts, nv))
        t = np.array(x[: npts - 1, 0])
        fin, fige = float(t[-1]), int(np.sum(np.diff(t) == 0))
        del x
        raw.unlink()
    return nom, r["ok"], round(r["duree_s"], 1), fin, fige, r.get("diagnostic", "")[:160]


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as ex:
        for res in ex.map(essai, variantes().items()):
            print(*res, flush=True)
