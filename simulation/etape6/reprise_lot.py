"""Étape 6 : reprise des scénarios non aboutis, avec minbreak=1e-11.

Les calculs arrêtés le 14/12 au soir étaient bloqués par ngspice (temps
figé au début d'un cycle, voir diag_blocage.py). On reprend tous les
scénarios sans .npz, netlist d'origine + minbreak=1e-11, après contrôle du
gendarme. L'équivalence de l'option a été vérifiée sur deux cas finis
(equiv_minbreak.py).

Les scénarios de vmc front_dcm sont écrits ici, son établissement ayant été
refait à part (relance_front_dcm.py). Fin de fenêtre décalée de 0,25 µs
(gen_etape6.durcit).
"""
import json

import gen_etape6 as g6
import lance_etape6 as l6


def main():
    cs = g6.cas()
    et = next(c for c in cs if (c["mode"], c["point"], c["sc"]) == ("vmc", "front_dcm", "etab"))
    assert "Total elapsed" in et["cir"].with_suffix(".log").read_text(encoding="utf-8", errors="replace")
    x = l6.etats_finaux(et)
    fd = [c for c in cs if (c["mode"], c["point"]) == ("vmc", "front_dcm") and c["sc"] != "etab"]
    for c in fd:
        g6.ecrit(c, g6.scenario(c["b"], c["sc"], None if c["sc"] == "demarrage" else x))
    f_et = l6.ICI / "etats_etablis.json"
    e = json.loads(f_et.read_text(encoding="utf-8"))
    e["vmc_front_dcm"] = {k: v for k, v in x.items() if k in ("v(nout)", "v(ph)", "v(uh)", "i(l1)")}
    f_et.write_text(json.dumps(e, indent=1), encoding="utf-8")
    sc = [c for c in cs if c["sc"] != "etab" and c["cir"].exists()
          and not c["cir"].with_suffix(".npz").exists()]
    for c in sc:
        c["cir"].write_text(g6.durcit(c["cir"].read_text(encoding="utf-8")), encoding="utf-8")
        l6.gendarme(c)
    l6.log(f"reprise (minbreak) : {len(sc)} cas sur {l6.PROCS} processus :",
           " ".join(f"{c['mode']}_{c['point']}/{c['sc']}" for c in sc))
    r = l6.lot(sc)
    f_lot = l6.ICI / "lot_etape6.json"
    anciens = json.loads(f_lot.read_text(encoding="utf-8")) if f_lot.exists() else {}
    f_lot.write_text(json.dumps(anciens | {" ".join(k): v for k, v in r.items()}, indent=1, ensure_ascii=False),
                     encoding="utf-8")
    l6.log(f"lot terminé : {sum(v['ok'] for v in r.values())}/{len(r)} OK")


if __name__ == "__main__":
    main()
