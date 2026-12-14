"""Étape 5b-0 : le modèle Infineon de l'IPD050N10N5, seul, sous ngspice.

Avant de le mettre dans le banc : le modèle tourne-t-il sous ngspice, et
rend-il la fiche ?
  - Coss(VDS) = Cds + Cgd, VGS = 0, petit signal à 1 MHz, contre le relevé
    du diagramme 11 (etape5_attendu.COSS_PF) : ±15 % (lecture graphique,
    plus l'écart typique de modèle) ;
  - Coss(50 V) contre le tableau p.4 : 560 pF typ, 730 pF max ;
  - RDS(on) à VGS = 10 V, 10 A, 25 °C : fiche p.3 (lu ci-dessous, image
    evidence/ipd050n10n5/rdson.png).

Usage : python controle_modele_q.py
"""
import json
import math
import pathlib
import sys

ICI = pathlib.Path(__file__).resolve().parent
SKILLS = pathlib.Path(r"C:/Users/Nicolas/workspace_ccstheia/.claude/skills")
sys.path.insert(0, str(SKILLS / "sim-spice" / "scripts"))
sys.path.insert(0, str(SKILLS / "sim-commun"))
from ngspice_run import lance_parallele                # noqa: E402
from simcommun import lire                              # noqa: E402
import etape5_attendu as ea                             # noqa: E402

LIB = (ICI.parent / "models" / "IPD050N10N5.lib").as_posix()
VDS = [1, 4, 10, 20, 30, 40, 50, 60, 80, 99]
F = 1e6


def netlist_coss(v):
    return f"""* 5b-0 Coss de l'IPD050N10N5 a VDS = {v} V
.include "{LIB}"
Vd d 0 DC {v} AC 1
X1 d 0 0 IPD050N10N5
.ac lin 1 {F:g} {F:g}
.save i(Vd)
.end
"""


def netlist_rdson():
    return f"""* 5b-0 RDS(on) de l'IPD050N10N5, VGS = 10 V, ID = 10 A
.include "{LIB}"
Vg g 0 DC 10
Id 0 d DC 10
X1 d g 0 IPD050N10N5
.dc Id 10 10 1
.save v(d)
.end
"""


def main():
    d = ICI / "runs" / "5b0_modele_q"
    d.mkdir(parents=True, exist_ok=True)
    taches = []
    for v in VDS:
        c = d / f"coss_{v}V.cir"
        c.write_text(netlist_coss(v), encoding="utf-8")
        taches.append({"netlist": c, "dossier": d})
    c = d / "rdson.cir"
    c.write_text(netlist_rdson(), encoding="utf-8")
    taches.append({"netlist": c, "dossier": d})
    res = lance_parallele(taches)
    for t, r in zip(taches, res):
        if not r["ok"]:
            raise SystemExit(f"{t['netlist'].name} : {r['diagnostic']}")
    sortie = {"coss": []}
    ok = True
    for v in VDS:
        r = lire(d / f"coss_{v}V.raw")
        i = complex(r.trace("i(Vd)")[0])
        c = abs(i.imag) / (2 * math.pi * F)
        ref = ea.coss(v)
        e = 100 * (c / ref - 1)
        ok &= abs(e) <= 15
        sortie["coss"].append({"vds": v, "modele_pF": c * 1e12, "fiche_pF": ref * 1e12,
                               "ecart_pct": e})
        print(f"VDS {v:3d} V : modèle {c*1e12:6.0f} pF, fiche {ref*1e12:6.0f} pF ({e:+.1f} %)")
    r = lire(d / "rdson.raw")
    vd = float(abs(r.trace("v(d)")[0]))
    sortie["rdson_mohm"] = vd / 10 * 1e3
    print(f"RDS(on) à 10 V / 10 A : {sortie['rdson_mohm']:.2f} mΩ")
    sortie["coss_conforme"] = ok
    (ICI / "resultats_5b0.json").write_text(json.dumps(sortie, indent=1), encoding="utf-8")
    print("Coss", "CONFORME" if ok else "NON CONFORME", "(±15 %)")


if __name__ == "__main__":
    main()
