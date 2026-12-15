"""Étape 7 : reprise des cas annoncés « .raw illisible » (mémoire) par le lot.

Même procédure qu'à l'étape 6 (reprise_raw.reprend) : journal ngspice
analysé, Tstop atteint, lecture en np.memmap, .npz à 0,5 µs, .raw effacé.
Lit les ECHEC des journaux donnés en argument (trace.log, scen.log...).
"""
import json
import re
import sys

import cadre7
import reprise_raw as rr

ICI = cadre7.ICI


def main():
    echecs = set(re.findall(r"ECHEC (\S+) (\S+) (\S+) en \d+ s : \.raw illisible", "".join(
        (ICI / f).read_text(encoding="utf-8") for f in sys.argv[1:] if (ICI / f).exists())))
    for mode, point, sc in sorted(echecs):
        cir = ICI / "runs" / f"{mode}_{point}" / f"{sc}.cir"
        raw, npz, lg = (cir.with_suffix(s) for s in (".raw", ".npz", ".log"))
        if npz.exists() or not raw.exists() or not lg.exists():
            continue
        r = rr.reprend(dict(cir=cir))
        print(mode, point, sc, json.dumps(r, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
