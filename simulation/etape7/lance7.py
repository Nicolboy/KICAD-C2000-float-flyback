"""Étape 7 : lancement, avec le pilote de l'étape 6 (correcteurs réglés en R2).

  python lance7.py               témoin seul (PCMC au point R1), puis coût estimé
  python lance7.py --etab        les 15 autres établissements
  python lance7.py --scen P...   scénarios : PCMC aux 8 points, VMC aux points P

Un établissement n'enregistre que sa dernière période : ses états finaux
sont gardés (etats_etablis.json). La VMC
réglée en R2 est instable aux points CCM (étape 0) : son établissement y est
le résultat. Les scénarios ne partent que d'un établissement stable.
"""
import json
import sys

import cadre7  # noqa: F401  (redirige l'étape 6 vers l'étape 7, correcteurs R2)
import gen_etape6 as g6
import lance_etape6 as l6

ICI = cadre7.ICI
F_ET = ICI / "etats_etablis.json"


def garde_etats(cs):
    e = json.loads(F_ET.read_text(encoding="utf-8")) if F_ET.exists() else {}
    for c in cs:
        raw = c["cir"].with_suffix(".raw")
        if not raw.exists():
            continue
        x = l6.etats_finaux(c)
        e[f"{c['mode']}_{c['point']}"] = x
        F_ET.write_text(json.dumps(e, indent=1), encoding="utf-8")
        l6.log(f"établissement {c['mode']} {c['point']} : vC {x['v(nout)']:.3f} V (consigne {c['b']['vout']}), "
               f"Ipk du dernier cycle {x['v(ph)']:.3f} A (modèle {c['b']['ipk']:.3f})")


def main():
    cs = g6.cas()
    if "--etab" in sys.argv:
        et = [c for c in cs if c["sc"] == "etab" and (c["mode"], c["point"], c["sc"]) != l6.TEMOIN]
        for c in et:
            g6.ecrit(c, g6.etab(c["b"]))
            l6.gendarme(c)
        l6.log(f"établissements : {len(et)} cas sur {l6.PROCS} processus")
        l6.lot(et)
        garde_etats([c for c in cs if c["sc"] == "etab"])
        l6.log("établissements terminés")
        return
    if "--scen" in sys.argv:
        vmc = set(sys.argv[sys.argv.index("--scen") + 1:])
        e = json.loads(F_ET.read_text(encoding="utf-8"))
        sc = [c for c in cs if c["sc"] != "etab" and (c["mode"] == "pcmc" or c["point"] in vmc)
              and not c["cir"].with_suffix(".npz").exists()]
        for c in sc:
            if c["sc"] == "demarrage":
                g6.ecrit(c, g6.scenario(c["b"], "demarrage", None))
            else:
                g6.ecrit(c, g6.scenario(c["b"], c["sc"], e[f"{c['mode']}_{c['point']}"]))
            l6.gendarme(c)
        l6.log(f"scénarios : {len(sc)} cas sur {l6.PROCS} processus")
        r = l6.lot(sc)
        f_lot = ICI / "lot_etape7.json"
        anciens = json.loads(f_lot.read_text(encoding="utf-8")) if f_lot.exists() else {}
        f_lot.write_text(json.dumps(anciens | {" ".join(k): v for k, v in r.items()}, indent=1,
                                    ensure_ascii=False), encoding="utf-8")
        l6.log(f"lot terminé : {sum(v['ok'] for v in r.values())}/{len(r)} OK")
        return
    if not l6.temoin(cs):
        raise SystemExit("témoin hors attendu : banc à revoir")


if __name__ == "__main__":
    main()
