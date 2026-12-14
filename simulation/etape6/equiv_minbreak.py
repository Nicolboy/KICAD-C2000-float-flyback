"""Étape 6 : minbreak=1e-11 change-t-il les résultats ?

On relance deux scénarios déjà finis sans l'option (échelon de charge en R1,
VMC et PCMC) avec minbreak=1e-11, et on compare aux .npz du lot : moyenne de
vC et crête de courant, cycle par cycle (10 échantillons de 0,5 µs par
période). Seuil d'acceptation : 0,05 % de la consigne sur vC, 1 % sur Ipk.
"""
import json
import pathlib
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import gen_etape6 as g6  # noqa: E402
import lance_etape6 as l6  # noqa: E402
from ngspice_run import lance  # noqa: E402

N = 10  # échantillons par cycle


def par_cycle(t, v, f):
    n = len(t) // N
    return f(v[: n * N].reshape(n, N), axis=1)


def essai(mode):
    src = ICI / "runs" / f"{mode}_R1"
    d = ICI / "diag_blocage" / f"equiv_{mode}"
    d.mkdir(parents=True, exist_ok=True)
    cir = d / "charge.cir"
    cir.write_text(g6.with_minbreak((src / "charge.cir").read_text(encoding="utf-8")), encoding="utf-8")
    r = lance(cir, d, timeout=1800, verbose=False)
    if not r["ok"]:
        return mode, dict(ok=False, diagnostic=r.get("diagnostic", ""))
    x = l6.lit_raw(d / "charge.raw")
    z = np.load(src / "charge.npz")
    tg = z["t"]
    vn = np.interp(tg, x["time"], x["v(nesr)"])
    pn = np.interp(tg, x["time"], x["v(ph)"])
    cible = float(np.mean(z["nesr"][:N * 50]))
    dv = np.max(np.abs(par_cycle(tg, vn, np.mean) - par_cycle(tg, z["nesr"], np.mean))) / cible * 100
    dp = np.max(np.abs(par_cycle(tg, pn, np.max) - par_cycle(tg, z["ph"], np.max))) / np.max(z["ph"]) * 100
    (d / "charge.raw").unlink()
    return mode, dict(ok=True, duree_s=round(r["duree_s"]), ecart_vC_pct=round(float(dv), 4),
                      ecart_Ipk_pct=round(float(dp), 3), accepte=bool(dv < 0.05 and dp < 1.0))


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as ex:
        res = dict(ex.map(essai, ("vmc", "pcmc")))
    print(json.dumps(res, indent=1, ensure_ascii=False))
    (ICI / "diag_blocage" / "equiv_minbreak.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
