"""Étape 2 : boucle de courant seule. Gendarme, témoin, lot, mesures.

Pour chaque cas (R1 15 V, coin 11 V ; sans et avec rampe) et chaque pas
(0,5 et 0,25 ns), trois runs : δ = 0 (référence), +0,2 A, −0,2 A sur le
courant de vallée initial.

Mesures, cycle par cycle :
  - courant de vallée v(n) = i_m(nT), i_m = i(L1) + i(L2) ;
  - instant de basculement du comparateur (cs = Ic, interpolé) et courant
    à cet instant ; crête ; instant d'ouverture (v(g) = 0,5) ;
  - dépassement = crête − courant au basculement ; retard effectif.

Rapport α : δ(n) = v(n) perturbé − v(n) de référence, puis moindres carrés
α = Σ δ(n)δ(n+1) / Σ δ(n)², sur les cycles où |δ(n)| ≥ 20 mA et avant toute
saturation (ouverture par la fenêtre D_max, ou vallée nulle) dans l'un des
deux runs.

Sortie : etape2_resultats.json.
"""
import json
import pathlib
import sys
import time
import tomllib

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
SKILLS = pathlib.Path(r"C:/Users/Nicolas/workspace_ccstheia/.claude/skills")
sys.path.insert(0, str(SKILLS / "sim-spice" / "scripts"))
sys.path.insert(0, str(SKILLS / "sim-commun"))
from ngspice_run import lance, lance_parallele        # noqa: E402
from simcommun import lire                             # noqa: E402
import gendarme as gd                                    # noqa: E402

import gen_etape2                                        # noqa: E402

ATT = json.loads((ICI / "etape2_attendu.json").read_text(encoding="utf-8"))
A = {c["cas"]: c for c in ATT["cas"]}
T, DMAX, NPER = ATT["T"], ATT["d_max"], gen_etape2.N_PER
SEUIL_DELTA = 0.02
TEMOIN = ("R1_15V_sans_rampe", "p500ps", "ref")


def fiche(cas):
    return tomllib.loads((ICI / f"banc_{cas}.toml").read_text(encoding="utf-8"))


def croise(t, y, niveau, sens):
    """Instants interpolés où y franchit niveau (sens +1 montant, −1 descendant)."""
    s = np.sign(y - niveau)
    k = np.nonzero(np.diff(s) == 2 * sens)[0]
    return t[k] + (niveau - y[k]) / (y[k + 1] - y[k]) * (t[k + 1] - t[k])


def cycles(raw, ic):
    r = lire(raw)
    t = np.asarray(r.x, float)
    im = np.real(np.asarray(r.trace("i(l1)"))) + np.real(np.asarray(r.trace("i(l2)")))
    g = np.real(np.asarray(r.trace("v(g)")))
    cs = np.real(np.asarray(r.trace("v(cs)")))
    out = []
    for n in range(NPER):
        s = (t >= n * T) & (t <= (n + 1) * T)
        ts, ims = t[s], im[s]
        tb = croise(ts, cs[s], ic, +1)
        to = croise(ts, g[s], 0.5, -1)
        tb = tb[0] if len(tb) else np.nan
        to = to[0] if len(to) else np.nan
        par_fenetre = bool(np.isnan(tb) or (not np.isnan(to) and to - n * T > DMAX * T - 1e-9))
        out.append(dict(
            n=n, vallee=float(np.interp(n * T, t, im)), crete=float(ims.max()),
            t_bascule=float(tb - n * T), t_ouverture=float(to - n * T),
            i_bascule=float(np.interp(tb, t, im)) if not np.isnan(tb) else None,
            retard_ns=float((to - tb) * 1e9) if not np.isnan(tb) else None,
            par_fenetre=par_fenetre))
    return out


def alpha(ref, pert):
    d = np.array([p["vallee"] - q["vallee"] for p, q in zip(pert, ref)])
    sat = [p["par_fenetre"] or q["par_fenetre"] or p["vallee"] <= 1e-3
           or q["vallee"] <= 1e-3 for p, q in zip(pert, ref)]
    n_max = next((i for i, x in enumerate(sat) if x), len(d)) - 1
    idx = [i for i in range(min(n_max, len(d) - 1)) if abs(d[i]) >= SEUIL_DELTA]
    if len(idx) < 2:
        return dict(alpha=None, cycles=idx, delta=d.tolist(), n_sat=n_max + 1)
    a = float(np.dot(d[idx], d[[i + 1 for i in idx]]) / np.dot(d[idx], d[idx]))
    return dict(alpha=a, cycles=idx, delta=d.tolist(), n_sat=n_max + 1,
                rapports=[float(d[i + 1] / d[i]) for i in idx])


def main():
    cirs = gen_etape2.main()
    ko = []
    for x in cirs:
        v = gd.avant_vol(x["cir"].read_text(encoding="utf-8"), fiche(x["cas"]),
                         source_mesure=str(pathlib.Path(__file__)))
        if v.refuse:
            ko.append(str(x["cir"]))
            print(v.rapport())
    if ko:
        raise SystemExit(f"gendarme : lancement refusé pour {ko}")
    print(f"gendarme : {len(cirs)} netlists recevables")

    # 1. témoin seul, chronométré
    tem = next(x for x in cirs if (x["cas"], x["pas"], x["delta"]) == TEMOIN)
    t0 = time.time()
    r0 = lance(tem["cir"], tem["cir"].parent, timeout=600)
    t_seul = time.time() - t0
    if not r0["ok"]:
        raise SystemExit(f"témoin en échec : {r0['diagnostic']}")
    a0 = A[tem["cas"]]
    c0 = cycles(r0["raw"], a0["ic_seuil_A"])
    v_fin = c0[-1]["vallee"]
    print(f"témoin : {t_seul:.1f} s, vallée {v_fin:.4f} A (attendu {a0['ival_A']:.4f}), "
          f"crête {c0[-1]['crete']:.4f} A (attendu {a0['ipk_A']:.4f})")
    if abs(v_fin - a0["ival_A"]) > 0.05 or any(c["par_fenetre"] for c in c0):
        raise SystemExit("LE BANC NE SIMULE PAS CE QUI ÉTAIT VOULU. Lot non lancé.")

    # 2. lot
    reste = [x for x in cirs if x is not tem]
    est = t_seul * sum(2 if x["pas"] == "p250ps" else 1 for x in reste) / 16
    print(f"estimation du lot : {est:.0f} s pour {len(reste)} cas")
    rs = lance_parallele([{"netlist": x["cir"], "dossier": x["cir"].parent,
                           "timeout": 600} for x in reste])
    runs = {(tem["cas"], tem["pas"], tem["delta"]): c0}
    for x, r in zip(reste, rs):
        if not r["ok"]:
            raise SystemExit(f"ÉCHEC {x['cir']} : {r['diagnostic']}")
        runs[(x["cas"], x["pas"], x["delta"])] = cycles(r["raw"], A[x["cas"]]["ic_seuil_A"])

    # 3. mesures
    res = []
    for cas, a in A.items():
        for pas in gen_etape2.PAS:
            ref = runs[(cas, pas, "ref")]
            m = dict(cas=cas, pas=pas, attendu=a, cycles_ref=ref,
                     cycles_plus=runs[(cas, pas, "plus")],
                     cycles_moins=runs[(cas, pas, "moins")])
            m["fit_plus"] = alpha(ref, m["cycles_plus"])
            m["fit_moins"] = alpha(ref, m["cycles_moins"])
            # dépassement : cycles de référence non saturés, hors cycle 0
            dep = [c["crete"] - c["i_bascule"] for c in ref[1:]
                   if not c["par_fenetre"] and c["i_bascule"] is not None]
            ret = [c["retard_ns"] for c in ref[1:] if c["retard_ns"] is not None]
            m["depassement_A"] = float(np.mean(dep)) if dep else None
            m["depassement_ecart_pct"] = (100 * (m["depassement_A"] - a["depassement_A"])
                                          / a["depassement_A"]) if dep else None
            m["retard_ns_min_max"] = [float(min(ret)), float(max(ret))] if ret else None
            als = [f["alpha"] for f in (m["fit_plus"], m["fit_moins"]) if f["alpha"] is not None]
            m["alpha_mesure"] = float(np.mean(als)) if als else None
            m["alpha_ecart"] = (m["alpha_mesure"] - a["alpha"]) if als else None
            m["conforme"] = bool(als and abs(m["alpha_ecart"]) <= a["tolerance_alpha"]
                                 and dep and abs(m["depassement_ecart_pct"]) <= 100 * a["tolerance_depassement"]
                                 and all(c["vallee"] > 1e-3 for c in ref))
            res.append(m)
            print(f"{cas:22s} {pas}  α {m['alpha_mesure']:+.4f} (attendu {a['alpha']:+.4f}, "
                  f"écart {m['alpha_ecart']:+.4f}) [+δ {m['fit_plus']['alpha']}, −δ {m['fit_moins']['alpha']}]  "
                  f"dépassement {m['depassement_A']:.4f} A ({m['depassement_ecart_pct']:+.1f} %)  "
                  f"retard {m['retard_ns_min_max']} ns  {'OK' if m['conforme'] else 'KO'}")
    (ICI / "etape2_resultats.json").write_text(
        json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
