"""Étape 4b-1 : chaîne de coupure élément par élément (banc de l'étape 2).

Banc de l'étape 2 : consigne de courant fixe, Vout tenue par une source
raide de 12,6 V, k = 1, interrupteur idéal. Deux variantes par cas :

  pur    : le retard pur de 124 ns de l'étape 2 (référence) ;
  chaine : la chaîne réelle du plan §2.2, élément par élément :
           U14 (TSV791) en passe-bas du 1er ordre τ = 46 ns sur la seule
           mesure de courant (la rampe s'ajoute après, sur COMP_REG) ;
           LMV7219 20 ns ; 3 portes × 5 ns ; UCC27517 23 ns ; coupure de
           Q1 20 ns (retards purs XSPICE, sur les deux fronts, la sortie
           du pilote et la coupure retardant aussi l'allumage).

Valeurs attendues (formules fermées de l'étape 2, inchangées) :
  - dépassement : sur une rampe de pente m₁, le passe-bas du 1er ordre
    retarde le COURANT de τ (régime établi, t_on ≫ τ), mais pas la rampe,
    qui s'ajoute après U14. La mesure filtrée franchit donc le seuil
    Δt = τ·m₁/(m₁ + Se) après la mesure non filtrée, d'où
    ΔI = m₁·(78 ns + τ·m₁/(m₁ + Se)) : 124 ns sans rampe, 110 ns à 15 V et
    107 ns à 11 V avec Se = 0,63 A/µs. Mesuré entre la crête et le courant à
    l'instant où la mesure NON filtrée (i + rampe) franchit la consigne.
    (Premier attendu, 124 ns dans tous les cas : faux avec rampe, il
    oubliait que la rampe n'est pas filtrée.) ;
  - rapport α = −(m₂ − Se)/(m₁ + Se), inchangé à ±0,03.

Usage : python chaine_etape4b.py [--mesure]
Sortie : etape4b_chaine_resultats.json.
"""
import functools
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
sys.path.insert(0, str(ICI.parent / "etape2"))
from ngspice_run import lance, lance_parallele        # noqa: E402
from simcommun import lire                              # noqa: E402
import gendarme as gd                                    # noqa: E402
import gen_etape2 as g2                                  # noqa: E402
from lance_etape2 import croise, alpha                   # noqa: E402

print = functools.partial(print, flush=True)
T, DMAX, NPER = g2.T, g2.DMAX, g2.N_PER
TAU_U14 = 46e-9
CHAINE = [("cmp", 20e-9), ("p1", 5e-9), ("p2", 5e-9), ("p3", 5e-9)]   # chemin de coupure
APRES = [("drv", 23e-9), ("q1", 20e-9)]                                # pilote et Q1, deux fronts
PAS = 5e-10
TEMOIN = ("coin_11V_rampe", "chaine", "ref")


def netlist(c, delta, var):
    t = g2.netlist(c, delta, PAS)
    if var == "pur":
        return t.replace("Bcs  cs 0 V = i(Vsh) + v(rmp)",
                         "Bcs  cs 0 V = i(Vsh) + v(rmp)\nBcr  csr 0 V = i(Vsh) + v(rmp)").replace(
            ".save v(cs)", ".save v(csr) v(cs)")
    a = ("* U14 : passe-bas du 1er ordre, tau = 46 ns, sur la mesure de courant seule\n"
         "B14  i14 0 V = i(Vsh)\n"
         "R14  i14 cf 1\n"
         f"C14  cf 0 {TAU_U14:g} ic={c['ival_A'] + delta:.6f}\n"
         "Bcs  cs 0 V = v(cf) + v(rmp)\n"
         "Bcr  csr 0 V = i(Vsh) + v(rmp)")
    t = t.replace("Bcs  cs 0 V = i(Vsh) + v(rmp)", a)
    # retards purs regroupés après la bascule (équivalent pour une bascule réarmée
    # à chaque cycle) : coupure = comparateur + 3 portes + pilote + Q1 = 78 ns ;
    # allumage = pilote + Q1 = 43 ns. Des tampons placés AVANT la bascule
    # partaient dans un état initial inconnu et faisaient sauter le cycle 0.
    t = t.replace("Adl  arm armd retard", "Adl  arm armd chaine_m")
    t = t.replace(".model retard d_buffer", "* (retard pur remplacé)\n.model retard d_buffer")
    mods = (".model chaine_m d_buffer(rise_delay=43e-9 fall_delay=78e-9)\n")
    t = t.replace(".model haut d_pullup", mods + ".model haut d_pullup")
    t = t.replace(".save v(cs)", ".save v(csr) v(cf) v(cs)")
    t = t.replace("* Étape 2, boucle de courant seule", "* Étape 4b-1, chaîne de coupure réelle", 1)
    assert "chaine_m" in t and "C14" in t
    return t


def fiche(c, var):
    f = g2.fiche(c)
    if var == "chaine":
        rep = [("retard pur de 124 ns sur le front de coupure (d_buffer)",
                "chaîne réelle : U14 passe-bas τ = 46 ns, LMV7219 20 ns, 3 portes × 5 ns, UCC27517 23 ns, coupure de Q1 20 ns"),
               ('retard     = "spec"            # 124 ns, plan §7 (somme de la chaîne de coupure)',
                'retard     = "datasheet"       # plan §2.2 : TSV791, LMV7219, UCC27517 ; portes et Q1 POSÉS')]
        for a, b in rep:
            assert f.count(a) == 1, a
            f = f.replace(a, b)
    return f.replace("étape 2 du plan de simulation (révision 4) : boucle de courant seule",
                     f"étape 4b-1 du plan de simulation (révision 4) : chaîne de coupure, variante {var}")


def cycles(raw, ic):
    r = lire(raw)
    t = np.asarray(r.x, float)
    tr = lambda s: np.real(np.asarray(r.trace(s), float))     # noqa: E731
    im = tr("i(l1)") + tr("i(l2)")
    g, csr = tr("v(g)"), tr("v(csr)")
    out = []
    for n in range(NPER):
        s = (t >= n * T) & (t <= (n + 1) * T)
        tb = croise(t[s], csr[s], ic, +1)
        to = croise(t[s], g[s], 0.5, -1)
        tb = tb[0] if len(tb) else np.nan
        to = to[0] if len(to) else np.nan
        out.append(dict(n=n, vallee=float(np.interp(n * T, t, im)), crete=float(im[s].max()),
                        i_bascule=float(np.interp(tb, t, im)) if not np.isnan(tb) else None,
                        retard_ns=float((to - tb) * 1e9) if not np.isnan(tb) else None,
                        par_fenetre=bool(np.isnan(tb) or (not np.isnan(to) and to - n * T > DMAX * T - 1e-9))))
    return out


def main():
    cirs = []
    for c in g2.ATT["cas"]:
        for var in ("pur", "chaine"):
            fp = ICI / f"banc_chaine_{c['cas']}_{var}.toml"
            fp.write_text(fiche(c, var), encoding="utf-8")
            for nd, d in g2.DELTAS.items():
                dd = ICI / "runs" / "chaine" / f"{c['cas']}_{var}_{nd}"
                dd.mkdir(parents=True, exist_ok=True)
                p = dd / f"{c['cas']}.cir"
                p.write_text(netlist(c, d, var), encoding="utf-8")
                cirs.append(dict(cas=c["cas"], var=var, delta=nd, cir=p, fiche=fp))
    if "--mesure" not in sys.argv:
        ko = [x for x in cirs if gd.avant_vol(x["cir"].read_text(encoding="utf-8"),
                                               tomllib.loads(x["fiche"].read_text(encoding="utf-8"))).refuse]
        print(f"gendarme : {len(cirs)} netlists, {len(ko)} refus")
        if ko:
            for x in ko[:2]:
                print(gd.avant_vol(x["cir"].read_text(encoding="utf-8"),
                                   tomllib.loads(x["fiche"].read_text(encoding="utf-8"))).rapport())
            raise SystemExit("refusé")
        tem = next(x for x in cirs if (x["cas"], x["var"], x["delta"]) == TEMOIN)
        t0 = time.time()
        r = lance(tem["cir"], tem["cir"].parent, timeout=600)
        print(f"témoin {TEMOIN} : {time.time() - t0:.1f} s, ok={r['ok']}")
        if not r["ok"]:
            raise SystemExit(r["diagnostic"])
        reste = [x for x in cirs if x is not tem]
        t0 = time.time()
        rs = lance_parallele([{"netlist": x["cir"], "dossier": x["cir"].parent, "timeout": 600} for x in reste])
        print(f"lot : {len(reste)} cas en {time.time() - t0:.0f} s, {sum(not q['ok'] for q in rs)} échecs")
        if not all(q["ok"] for q in rs):
            raise SystemExit("lot incomplet")
    A = {c["cas"]: c for c in g2.ATT["cas"]}
    res = []
    for cas, a in A.items():
        for var in ("pur", "chaine"):
            run = {nd: cycles(next(x for x in cirs if (x["cas"], x["var"], x["delta"]) == (cas, var, nd))
                              ["cir"].with_suffix(".raw"), a["ic_seuil_A"]) for nd in g2.DELTAS}
            ref = run["ref"]
            dep = [q["crete"] - q["i_bascule"] for q in ref[1:] if not q["par_fenetre"] and q["i_bascule"] is not None]
            als = [f["alpha"] for f in (alpha(ref, run["plus"]), alpha(ref, run["moins"])) if f["alpha"] is not None]
            # U14 filtre le courant, pas la rampe : la mesure i(t−τ) + Se·t franchit le
            # seuil Δt = τ·m₁/(m₁ + Se) après i(t) + Se·t (régime établi, t_on ≫ τ).
            # Sans rampe Δt = τ et l'on retrouve 124 ns.
            t_eq = (124e-9 if var == "pur" else
                    78e-9 + TAU_U14 * a["m1_A_s"] / (a["m1_A_s"] + a["se_A_s"]))
            m = dict(cas=cas, var=var, depassement_A=float(np.mean(dep)) if dep else None,
                     depassement_attendu_A=a["m1_A_s"] * t_eq, retard_equivalent_ns=t_eq * 1e9,
                     depassement_124ns_A=a["depassement_A"],
                     alpha=float(np.mean(als)) if als else None, alpha_attendu=a["alpha"],
                     vallee_fin=ref[-1]["vallee"], crete_fin=ref[-1]["crete"])
            m["ecart_dep_pct"] = None if m["depassement_A"] is None else 100 * (m["depassement_A"] / m["depassement_attendu_A"] - 1)
            m["ecart_alpha"] = None if m["alpha"] is None else m["alpha"] - a["alpha"]
            res.append(m)
            print(f"{cas:22s} {var:7s} t_eq {m['retard_equivalent_ns']:.1f} ns  dépassement {m['depassement_A']:.4f} A (attendu {m['depassement_attendu_A']:.4f}, "
                  f"{m['ecart_dep_pct']:+.1f} %)  α {m['alpha'] if m['alpha'] is None else round(m['alpha'], 4)} "
                  f"(attendu {a['alpha']:+.4f})  vallée fin {m['vallee_fin']:.3f} A")
    (ICI / "etape4b_chaine_resultats.json").write_text(json.dumps(dict(
        date=time.strftime("%Y-%m-%d"), cas=res), indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
