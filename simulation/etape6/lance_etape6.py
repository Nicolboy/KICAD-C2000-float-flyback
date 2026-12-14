"""Étape 6 : lancement (témoin, établissements, scénarios) et compression des sorties.

  python lance_etape6.py              témoin seul, puis estimation du coût
  python lance_etape6.py --lot        établissements, puis les 64 scénarios

Chaque cas terminé est annoncé dans le journal (« FIN ... »). Un scénario
terminé est relu à pleine résolution (crête et déclenchements exacts), puis
rééchantillonné tous les 0,5 µs dans un .npz ; son .raw (plusieurs centaines
de Mo, ngspice écrit chaque pas) est alors effacé. La netlist reste : le .raw
se régénère.
"""
import json
import pathlib
import sys
import time
import tomllib
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import gen_etape6 as g6                                  # noqa: E402
from ngspice_run import lance                             # noqa: E402
import gendarme as gd                                     # noqa: E402

PROCS = 7
DT = 0.5e-6
TEMOIN = ("pcmc", "R1", "etab")


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def lit_raw(raw):
    """.raw binaire de ngspice ; le nombre de points se déduit de la taille
    (l'en-tête peut en annoncer un autre)."""
    raw = pathlib.Path(raw)
    b = raw.read_bytes()[:8192]
    k = b.index(b"Binary:\n") + len(b"Binary:\n")
    h = b[:k].decode("latin-1")
    nv = int(h.split("No. Variables:")[1].split()[0])
    n = (raw.stat().st_size - k) // (8 * nv)
    noms = [l.split()[1].lower() for l in
            h.split("Variables:\n")[1].split("Binary:")[0].strip().splitlines()]
    with open(raw, "rb") as f:
        f.seek(k)
        d = np.fromfile(f, dtype="<f8", count=n * nv).reshape(n, nv)
    return {nm: d[:, i] for i, nm in enumerate(noms)}


def gendarme(c):
    r = gd.avant_vol(c["cir"].read_text(encoding="utf-8"),
                     tomllib.loads(c["fiche"].read_text(encoding="utf-8")))
    if r.refuse:
        print(r.rapport())
        raise SystemExit(f"gendarme : refus sur {c['cir']}")


def etats_finaux(c):
    x = lit_raw(c["cir"].with_suffix(".raw"))
    return {k: float(v[-1]) for k, v in x.items()}


def comprime(c):
    """Scénario terminé : grandeurs exactes, puis .npz à 0,5 µs, puis .raw effacé."""
    raw = c["cir"].with_suffix(".raw")
    x = lit_raw(raw)
    t = x["time"]
    tg = np.arange(0.0, t[-1] + DT / 2, DT)
    vtr = x["v(vtr)"] > 0.5
    resume = dict(ipk_max=float(x["v(ph)"].max()), n_trip=int(np.sum(vtr[1:] & ~vtr[:-1])),
                  t_fin=float(t[-1]), n_pas=int(len(t)), vout_max=float(x["v(nout)"].max()))
    np.savez_compressed(c["cir"].with_suffix(".npz"), t=tg,
                        **{k[2:-1]: np.interp(tg, t, v) for k, v in x.items() if k != "time"},
                        resume=json.dumps(resume))
    raw.unlink()
    return resume


def run(c):
    t0 = time.time()
    r = lance(c["cir"], c["dossier"], timeout=5400, verbose=False)
    dt = time.time() - t0
    res = dict(ok=r["ok"], duree_s=dt, diagnostic=r.get("diagnostic", ""))
    if r["ok"] and c["sc"] != "etab":
        res.update(comprime(c))
    return c, res


def lot(cs):
    out = {}
    with ThreadPoolExecutor(max_workers=PROCS) as ex:
        futs = [ex.submit(run, c) for c in cs]
        for f in as_completed(futs):
            c, res = f.result()
            nom = f"{c['mode']} {c['point']} {c['sc']}"
            if res["ok"]:
                extra = (f" ; Ipk max {res['ipk_max']:.2f} A, {res['n_trip']} déclenchements"
                         if "ipk_max" in res else "")
                log(f"FIN {nom} en {res['duree_s']:.0f} s{extra}")
            else:
                log(f"ECHEC {nom} en {res['duree_s']:.0f} s : {res['diagnostic'][:300]}")
            out[(c["mode"], c["point"], c["sc"])] = res
    return out


def temoin(cs):
    c = next(c for c in cs if (c["mode"], c["point"], c["sc"]) == TEMOIN)
    g6.ecrit(c, g6.etab(c["b"]))
    gendarme(c)
    log("témoin lancé :", c["cir"])
    c, res = run(c)
    if not res["ok"]:
        raise SystemExit(f"témoin en échec : {res['diagnostic']}")
    x = etats_finaux(c)
    b = c["b"]
    vo, ph, uh = x["v(nout)"], x["v(ph)"], x["v(uh)"]
    tf = g6.FEN["pcmc"]["etab"]
    log(f"témoin : {res['duree_s']:.0f} s pour {tf * 1e3:.0f} ms, soit {res['duree_s'] / tf / 1e3:.1f} s/ms ; "
        f"Vout {vo:.3f} V (consigne {b['vout']}), Ipk {ph:.3f} A (modèle {b['ipk']:.3f}), "
        f"d_ref {uh:.4f} (modèle {b['d_ref0']:.4f})")
    ok = abs(vo / b["vout"] - 1) < 0.02 and abs(ph / b["ipk"] - 1) < 0.15
    ms = sum(g6.FEN[m]["etab"] + g6.FEN[m]["t1"] * 3 + g6.FEN[m]["palier"] * 4 + g6.FEN[m]["demarrage"]
             + g6.FEN[m]["vide"] for m in g6.MODES) * len(g6.POINTS) * 1e3
    est = res["duree_s"] / tf / 1e3 * ms / PROCS / 60
    log(f"coût estimé du reste : {ms:.0f} ms simulées, environ {est:.0f} min sur {PROCS} processus "
        f"(au rythme du témoin) ; témoin {'CONFORME' if ok else 'HORS ATTENDU'}")
    return ok


def main():
    cs = g6.cas()
    if "--lot" not in sys.argv:
        if not temoin(cs):
            raise SystemExit("témoin hors attendu : banc à revoir")
        return
    if "--suite" in sys.argv:
        # reprise : scénarios des seuls points dont l'établissement est fini
        # (journal ngspice complet), sans relancer les établissements
        prets = [k for k in ((c["mode"], c["point"]) for c in cs if c["sc"] == "etab")
                 if (ICI / "runs" / f"{k[0]}_{k[1]}" / "etab.log").exists()
                 and "Total elapsed" in (ICI / "runs" / f"{k[0]}_{k[1]}" / "etab.log").read_text(
                     encoding="utf-8", errors="replace")
                 and not (ICI / "runs" / f"{k[0]}_{k[1]}" / "charge.npz").exists()]
        et = []
        cs = [c for c in cs if (c["mode"], c["point"]) in prets]
        log("reprise : points prêts", prets)
    else:
        et = [c for c in cs if c["sc"] == "etab" and (c["mode"], c["point"], c["sc"]) != TEMOIN]
    for c in et:
        g6.ecrit(c, g6.etab(c["b"]))
        gendarme(c)
    log(f"établissements : {len(et)} cas sur {PROCS} processus")
    r = lot(et) if et else {}
    if any(not v["ok"] for v in r.values()):
        raise SystemExit("établissement en échec")
    sc = [c for c in cs if c["sc"] != "etab"]
    finaux = {}
    for c in sc:
        if c["sc"] == "demarrage":
            g6.ecrit(c, g6.scenario(c["b"], "demarrage", None))
        else:
            k = (c["mode"], c["point"])
            if k not in finaux:
                finaux[k] = etats_finaux(next(e for e in cs if (e["mode"], e["point"], e["sc"]) == k + ("etab",)))
            g6.ecrit(c, g6.scenario(c["b"], c["sc"], finaux[k]))
        gendarme(c)
    f_et = ICI / "etats_etablis.json"
    anciens = json.loads(f_et.read_text(encoding="utf-8")) if f_et.exists() else {}
    f_et.write_text(
        json.dumps(anciens | {f"{m}_{p}": {k: v for k, v in x.items() if k in ("v(nout)", "v(ph)", "v(uh)", "i(l1)")}
                              for (m, p), x in finaux.items()}, indent=1), encoding="utf-8")
    log(f"scénarios : {len(sc)} cas sur {PROCS} processus")
    r = lot(sc)
    f_lot = ICI / "lot_etape6.json"
    anciens = json.loads(f_lot.read_text(encoding="utf-8")) if f_lot.exists() else {}
    f_lot.write_text(json.dumps(anciens | {" ".join(k): v for k, v in r.items()}, indent=1, ensure_ascii=False),
                     encoding="utf-8")
    log(f"lot terminé : {sum(v['ok'] for v in r.values())}/{len(r)} OK")


if __name__ == "__main__":
    main()
