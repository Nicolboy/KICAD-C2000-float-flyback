"""Étape 3 bis : correcteur échantillonné. Gendarme, témoin, lot, mesures.

Huit boucles : correcteurs VMC et PCMC de l'étape 0 réglés en R1,
discrétisés, aux points R1 et R2, mesure sur vC puis sur vout ; cinq
fréquences d'injection chacune. Contrôles au voisinage de fc : amplitude
×0,5 partout, pas de 1 ns en R1 (vC).

Dépouillement : celui de l'étape 3 (lance_etape3.phaseurs, .interpole).
Référence : modèle de l'étape 0 avec le retard continu équivalent de la
séquence retenue, 1 T ; les modèles à 0,5 T et 1,5 T sont reportés pour
situer la mesure.

Usage : python lance_etape3bis.py [--mesure]   (--mesure : dépouillement seul)
Sortie : etape3bis_resultats.json.
"""
import functools
import json
import math
import pathlib
import sys
import time
import tomllib

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
SKILLS = pathlib.Path(r"C:/Users/Nicolas/workspace_ccstheia/.claude/skills")
sys.path.insert(0, str(SKILLS / "sim-spice" / "scripts"))
sys.path.insert(0, str(ICI.parent / "etape3"))
from ngspice_run import lance, lance_parallele        # noqa: E402
import gendarme as gd                                    # noqa: E402
from lance_etape3 import phaseurs, interpole, cpx       # noqa: E402

import gen_etape3bis                                     # noqa: E402

print = functools.partial(print, flush=True)
ATT = json.loads((ICI / "etape3bis_attendu.json").read_text(encoding="utf-8"))
B = {b["boucle"]: b for b in ATT["boucles"]}
TEMOIN = ("pcmc_R1_R1_vC", "base", 100)


def fiche(boucle):
    return tomllib.loads((ICI / f"banc_{boucle}.toml").read_text(encoding="utf-8"))


def simule(cirs):
    refus = 0
    for c in cirs:
        v = gd.avant_vol(c["cir"].read_text(encoding="utf-8"), fiche(c["boucle"]))
        if v.refuse:
            refus += 1
            print(v.rapport())
    print(f"gendarme : {len(cirs)} netlists, {refus} refus")
    if refus:
        raise SystemExit("lancement refusé par le gendarme")
    tem = next(c for c in cirs if (c["boucle"], c["var"], c["n"]) == TEMOIN)
    t0 = time.time()
    r = lance(tem["cir"], tem["cir"].parent, timeout=3600)
    dt_tem = time.time() - t0
    if not r["ok"]:
        raise SystemExit(f"témoin en échec : {r['diagnostic']}")
    p = phaseurs(tem["cir"].with_suffix(".raw"))
    b = B[TEMOIN[0]]
    k = [i["n"] for i in b["injection"]].index(TEMOIN[2])
    att = b["attendu"]["1T"]
    print(f"témoin {TEMOIN} : {dt_tem:.0f} s ; |L| {cpx(p['L'])['mag_db']:+.2f} dB "
          f"(modèle 1 T : {att['mag_db'][k]:+.2f}), phase {cpx(p['L'])['phase_deg']:.1f}° "
          f"(modèle 1 T : {att['phase_deg'][k]:.1f}°)")
    if abs(cpx(p["L"])["mag_db"] - att["mag_db"][k]) > 3:
        raise SystemExit("témoin hors de 3 dB du modèle : banc à revoir avant le lot")
    reste = [c for c in cirs if c is not tem]
    t0 = time.time()
    res = lance_parallele([{"netlist": c["cir"], "dossier": c["cir"].parent, "timeout": 3600}
                           for c in reste])
    dt_lot = time.time() - t0
    echecs = [c for c, rr in zip(reste, res) if not rr["ok"]]
    print(f"lot : {len(reste)} cas en {dt_lot:.0f} s, {len(echecs)} échecs")
    if echecs:
        for c in echecs:
            print("  échec", c["cir"])
        raise SystemExit("lot incomplet")
    return dt_tem, dt_lot


def depouille(cirs, dt_tem, dt_lot):
    mes = {(c["boucle"], c["var"], c["n"]): phaseurs(c["cir"].with_suffix(".raw")) for c in cirs}
    sortie = dict(date=time.strftime("%Y-%m-%d"), duree_temoin_s=dt_tem, duree_lot_s=dt_lot,
                  sequence=ATT["sequence"], ampl_rel=gen_etape3bis.AMPL_REL, boucles=[])
    for nb, b in B.items():
        a1 = b["attendu"]["1T"]
        fs, mdb, ph, points = [], [], [], []
        for k, inj in enumerate(b["injection"]):
            m = mes[(nb, "base", inj["n"])]
            L0 = 10 ** (a1["mag_db"][k] / 20) * np.exp(1j * math.radians(a1["phase_deg"][k]))
            dphi = math.degrees(np.angle(m["L"] / L0))
            fs.append(inj["f"]); mdb.append(cpx(m["L"])["mag_db"]); ph.append(a1["phase_deg"][k] + dphi)
            st = lambda z: (20 * math.log10(abs(z / m["L"])), math.degrees(np.angle(z / m["L"])))
            points.append(dict(
                n=inj["n"], f=inj["f"], mag_db=mdb[-1], phase_deg=ph[-1],
                ecart_db_1T=mdb[-1] - a1["mag_db"][k], ecart_deg_1T=dphi,
                ecart_deg_05T=ph[-1] - b["attendu"]["0.5T"]["phase_deg"][k],
                ecart_deg_15T=ph[-1] - b["attendu"]["1.5T"]["phase_deg"][k],
                moitie1_vs_tout=st(m["L1"]), moitie2_vs_tout=st(m["L2"]),
                vallee_min=m["vallee_min"], vallee_max=m["vallee_max"]))
        fc, pm, nx = interpole(np.array(fs), np.array(mdb), np.array(ph))
        fci, pmi, _ = interpole(np.array(fs), np.array(a1["mag_db"]), np.array(a1["phase_deg"]))
        ctrl = {}
        for kk in [kk for kk in mes if kk[0] == nb and kk[1] != "base"]:
            z = mes[kk]["L"] / mes[(nb, "base", kk[2])]["L"]
            ctrl[kk[1]] = dict(n=kk[2], ecart_db=20 * math.log10(abs(z)),
                               ecart_deg=math.degrees(np.angle(z)))
        mode_ok = bool(all((pt["vallee_min"] > 1e-3) == b["ccm"] for pt in points))
        s = dict(boucle=nb, correcteur=b["correcteur"], point=b["point"], grandeur=b["grandeur"],
                 mode="CCM" if b["ccm"] else "DCM", mode_verifie=mode_ok,
                 fc_mesure=fc, pm_mesure=pm, n_croisements=nx,
                 modele={k: dict(fc=v["fc"], pm=v["pm"]) for k, v in b["attendu"].items()},
                 fc_interp_modele_1T=fci, pm_interp_modele_1T=pmi,
                 ecart_fc_pct=None if fc is None else 100 * (fc / a1["fc"] - 1),
                 ecart_pm_deg=None if pm is None else pm - a1["pm"],
                 conforme=bool(pm is not None and abs(pm - a1["pm"]) <= 5.0
                               and abs(fc / a1["fc"] - 1) <= 0.10),
                 points=points, controles=ctrl)
        sortie["boucles"].append(s)
        print(f"{nb:17s} fc {fc:7.1f} Hz ({s['ecart_fc_pct']:+.1f} %)  MP {pm:5.1f}° "
              f"(modèle 1 T {a1['pm']:.1f}°, écart {s['ecart_pm_deg']:+.1f}° ; 0,5 T "
              f"{b['attendu']['0.5T']['pm']:.1f}°, 1,5 T {b['attendu']['1.5T']['pm']:.1f}°)  "
              f"mode {'OK' if mode_ok else 'FAUX'}  "
              + "  ".join(f"{k} {v['ecart_db']:+.2f} dB {v['ecart_deg']:+.1f}°" for k, v in ctrl.items()))
    (ICI / "etape3bis_resultats.json").write_text(
        json.dumps(sortie, indent=1, ensure_ascii=False), encoding="utf-8")


def main():
    t_debut = time.time()
    cirs = gen_etape3bis.main() + gen_etape3bis.variantes()
    dt_tem = dt_lot = None
    if "--mesure" not in sys.argv:
        dt_tem, dt_lot = simule(cirs)
    depouille(cirs, dt_tem, dt_lot)
    print(f"total {time.time() - t_debut:.0f} s")


if __name__ == "__main__":
    main()
