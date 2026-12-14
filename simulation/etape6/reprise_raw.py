"""Étape 6 : dépouillement, un par un, des scénarios dont le calcul a abouti mais
dont la relecture a échoué dans le lot (fichiers .raw de 0,5 à 1 Go relus en
même temps que 7 calculs tournaient).

Mêmes contrôles que le lanceur : journal ngspice analysé par le runner
(`_analyse_journal`), transitoire mené jusqu'à son Tstop, puis compression
en .npz à 0,5 µs et effacement du .raw. Lecture en np.memmap : le fichier
n'est pas chargé en entier.
"""
import json
import pathlib
import re
import sys

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import gen_etape6 as g6                                  # noqa: E402
import ngspice_run as nr                                  # noqa: E402

DT = 0.5e-6


def entete(raw):
    b = raw.read_bytes()[:8192]
    k = b.index(b"Binary:\n") + len(b"Binary:\n")
    h = b[:k].decode("latin-1")
    nv = int(h.split("No. Variables:")[1].split()[0])
    n = (raw.stat().st_size - k) // (8 * nv)
    noms = [l.split()[1].lower() for l in
            h.split("Variables:\n")[1].split("Binary:")[0].strip().splitlines()]
    return k, nv, n, noms


def reprend(c):
    raw = c["cir"].with_suffix(".raw")
    journal = c["cir"].with_suffix(".log").read_text(encoding="utf-8", errors="replace")
    erreurs, _ = nr._analyse_journal(journal)
    if erreurs or "Total elapsed" not in journal:
        return dict(ok=False, diagnostic="journal : " + " ; ".join(erreurs or ["incomplet"]))
    k, nv, n, noms = entete(raw)
    d = np.memmap(raw, dtype="<f8", mode="r", offset=k, shape=(n, nv))
    t = np.array(d[:, noms.index("time")])
    tstop = float(re.search(r"^\.tran \S+ (\S+)", c["cir"].read_text(encoding="utf-8"), re.M).group(1))
    if t[-1] < 0.999 * tstop:
        return dict(ok=False, diagnostic=f"transitoire tronqué à {t[-1]:.6g} s sur {tstop:.6g} s")
    tg = np.arange(0.0, t[-1] + DT / 2, DT)
    x = {nm: np.interp(tg, t, d[:, i]) for i, nm in enumerate(noms) if nm != "time"}
    ph = np.array(d[:, noms.index("v(ph)")])
    vtr = np.array(d[:, noms.index("v(vtr)")]) > 0.5
    resume = dict(ipk_max=float(ph.max()), n_trip=int(np.sum(vtr[1:] & ~vtr[:-1])), t_fin=float(t[-1]),
                  n_pas=int(n), vout_max=float(np.max(d[:, noms.index("v(nout)")])))
    np.savez_compressed(c["cir"].with_suffix(".npz"), t=tg, **{k_[2:-1]: v for k_, v in x.items()},
                        resume=json.dumps(resume))
    del d
    raw.unlink()
    return dict(ok=True, **resume)


def main():
    # seuls les cas annoncés en échec par le lot : un cas fini sans échec est
    # peut-être en cours de compression par le lot lui-même
    echecs = set(re.findall(r"ECHEC (\S+) (\S+) (\S+) en", "".join(
        (ICI / f).read_text(encoding="utf-8") for f in ("suite.log", "reprise.log") if (ICI / f).exists())))
    for c in g6.cas():
        if c["sc"] == "etab" or (c["mode"], c["point"], c["sc"]) not in echecs:
            continue
        raw, npz, lg = (c["cir"].with_suffix(s) for s in (".raw", ".npz", ".log"))
        if npz.exists() or not raw.exists() or not lg.exists():
            continue
        r = reprend(c)
        print(c["mode"], c["point"], c["sc"], json.dumps(r, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
