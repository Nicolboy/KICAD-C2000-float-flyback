"""Étape 4d : ESR de Cout à 0,5× la valeur maximale, boucles R1 (VMC et PCMC).

Banc : celui de la 4a en boucle fermée (étape 3 + C_nœud 2 nF, clamp
SMCJ43A, fuite k = 0,9798), ESR 3,25 mΩ (deux 16SVPG330M à 6,5 mΩ max)
remplacée par 1,625 mΩ (0,5×, POSÉ, plan : ESR balayée de 0,5× à 1×).
Rien d'autre ne change : la mesure de référence est celle de la 4a, aux
mêmes fréquences d'injection, sur la même netlist.

Valeur attendue (différentielle) : rapport L(ESR/2) / L(ESR) du modèle de
l'étape 0 (retard 1,5 T). La boucle est mesurée sur vC (tension du
condensateur, prémisse de l'étape 0), pas sur vout : le zéro d'ESR
(74 kHz → 148 kHz) n'y apparaît pas, l'ESR n'agit que par l'amortissement
du filtre de sortie. L'effet attendu est donc minuscule ; la tolérance est
la répétabilité de la mesure de 4a (±0,1 dB, ±0,5°).
En VMC, la boucle coupe près du double pôle du filtre de sortie, où l'ESR
amortit : le modèle sans pertes y prévoit +0,10 dB et −0,86° à 1,4 kHz.
Le banc a des pertes en plus (la fuite, ≈ 0,55 Ω équivalents, ajustés en
4a) qui amortissent déjà ce pôle : deux attendus (« faire les deux »),
sans pertes et avec +0,55 Ω ; le point est conforme s'il tombe dans la
tolérance de l'un des deux.

Contrôle (--controle) : en VMC, le même changement d'ESR sur le banc
« C_nœud seul » de 4a (k = 1, sans fuite), à 143 Hz et 2 kHz, comparé au
même banc à ESR maximale (mesures de controle_etape4a.py). Il dit si
l'effet de l'ESR sur le VMC passe par la fuite.

Usage : python boucle_etape4d.py [--mesure] [--controle]
Sortie : etape4d_resultats.json.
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
SIM = ICI.parent
SKILLS = pathlib.Path(r"C:/Users/Nicolas/workspace_ccstheia/.claude/skills")
sys.path.insert(0, str(SKILLS / "sim-spice" / "scripts"))
for d in ("etape3", "etape4a", "etape0"):
    sys.path.insert(0, str(SIM / d))
from ngspice_run import lance_parallele                 # noqa: E402
import gendarme as gd                                     # noqa: E402
import gen_etape3 as g3                                   # noqa: E402
import boucle_etape4a as b4a                              # noqa: E402
from lance_etape3 import phaseurs, cpx                    # noqa: E402

print = functools.partial(print, flush=True)
ESR = g3.ATT["ESR"]
ESR_D = ESR / 2
INJ = {"vmc_R1_R1": (1400, 1000, 143, 100), "pcmc_R1_R1": (143, 118, 100, 84)}
TOL_DB, TOL_DEG = 0.1, 0.5
R_PERTES = 0.55          # ajustée en 4a sur le VMC (repère, pas une mesure)


def netlist_4d(b, inj):
    t = b4a.ajoute(g3.netlist(b, inj, b4a.PAS))
    a = f"Rc   nout nesr {ESR:.6g}\n"
    assert t.count(a) == 1, a
    t = t.replace(a, f"Rc   nout nesr {ESR_D:.6g}\n")
    return t.replace("* Étape 4a (C_nœud + clamp + fuite), boucle fermée,",
                     "* Étape 4d (4a + ESR à 0,5×), boucle fermée,", 1)


def fiche(b):
    f = b4a.fiche(b)
    rep = [(f"son ESR {ESR * 1e3:.0f} mΩ (maximale)", f"son ESR {ESR_D * 1e3:.2f} mΩ (0,5× la maximale, POSÉ)"),
           ("étape 4a du plan de simulation (révision 4) : contrôle en boucle fermée avec C_nœud, clamp et fuite",
            "étape 4d du plan de simulation (révision 4) : ESR à 0,5×, boucle fermée avec C_nœud, clamp et fuite")]
    for a, bb in rep:
        assert f.count(a) == 1, a
        f = f.replace(a, bb)
    return f


def modele(nb, f, esr, drp=0.0):
    import etape0_analytique as e0
    import etape0_pcmc_correcteurs as pc
    import etape3_attendu as ea
    a3 = g3.ATT
    pc.V_FS = a3["V_FS"]
    nc, mode = ("vmc_R1", "vmc") if nb.startswith("vmc") else ("pcmc_R1", "pcmc")
    e0_, rp0 = pc.ESR, pc.RP
    pc.ESR, pc.RP = esr, rp0 + drp
    try:
        lin = pc.lineaire(e0.point(15.0, 8.4, 12.6), mode)
        h = pc.boucle(np.atleast_1d(f), lin, mode, ea.corr_fn(nc, a3["correcteurs"][nc]),
                      1.5 * pc.T, a3["fp_cons"] if mode == "pcmc" else None)
    finally:
        pc.ESR, pc.RP = e0_, rp0
    return complex(h[0])


def controle():
    b = next(b for b in g3.ATT["boucles"] if f"{b['correcteur']}_{b['point']}" == "vmc_R1_R1")
    nb = "vmc_R1_R1"
    injs = {i["n"]: i for i in b["injection"] + b4a.INJ_BAS.get(nb, [])}
    f4a = (SIM / "etape4a" / f"banc_boucle_{nb}_cn_seul.toml").read_text(encoding="utf-8")
    a = f"son ESR {ESR * 1e3:.0f} mΩ (maximale)"
    assert f4a.count(a) == 1
    fp = ICI / f"banc_esr_{nb}_cn_seul.toml"
    fp.write_text(f4a.replace(a, f"son ESR {ESR_D * 1e3:.2f} mΩ (0,5× la maximale, POSÉ)"), encoding="utf-8")
    cs = []
    for n in (1400, 100):
        t = netlist_4d(b, injs[n])
        k = f"K1   L1 L2 {b4a.A4['K_FUITE']:.6f}\n"
        assert t.count(k) == 1
        t = t.replace(k, "K1   L1 L2 1\n")
        d = ICI / "runs" / "controle_cn_seul" / f"n{n}"
        d.mkdir(parents=True, exist_ok=True)
        p = d / f"{nb}.cir"
        p.write_text(t, encoding="utf-8")
        ref = SIM / "etape4a" / "runs" / "controles" / f"cn_seul_n{n}" / "c.raw"
        assert ref.exists(), ref
        cs.append(dict(n=n, f=injs[n]["f"], cir=p, ref=ref))
    if "--mesure" not in sys.argv:
        ko = sum(gd.avant_vol(c["cir"].read_text(encoding="utf-8"),
                              tomllib.loads(fp.read_text(encoding="utf-8"))).refuse for c in cs)
        print(f"gendarme (contrôle) : {len(cs)} netlists, {ko} refus")
        if ko:
            raise SystemExit("refusé")
        t0 = time.time()
        res = lance_parallele([{"netlist": c["cir"], "dossier": c["cir"].parent, "timeout": 3600} for c in cs])
        print(f"contrôle : {len(cs)} cas en {time.time() - t0:.0f} s, {sum(not x['ok'] for x in res)} échecs")
        if not all(x["ok"] for x in res):
            raise SystemExit("contrôle incomplet")
    out = []
    for c in cs:
        d = phaseurs(c["cir"].with_suffix(".raw"))["L"] / phaseurs(c["ref"])["L"]
        da = modele(nb, c["f"], ESR_D) / modele(nb, c["f"], ESR)
        e = dict(n=c["n"], f=c["f"], ecart_db=20 * math.log10(abs(d)), ecart_deg=math.degrees(np.angle(d)),
                 attendu_db=20 * math.log10(abs(da)), attendu_deg=math.degrees(np.angle(da)))
        out.append(e)
        print(f"cn seul n{c['n']:<5d} {c['f']:7.1f} Hz : écart ESR/2 {e['ecart_db']:+.3f} dB {e['ecart_deg']:+.2f}° "
              f"(modèle sans pertes {e['attendu_db']:+.3f} dB {e['attendu_deg']:+.2f}°)")
    j = ICI / "etape4d_resultats.json"
    J = json.loads(j.read_text(encoding="utf-8"))
    J["controle_cn_seul"] = out
    j.write_text(json.dumps(J, indent=1, ensure_ascii=False), encoding="utf-8")


def main():
    if "--controle" in sys.argv:
        return controle()
    cirs = []
    for b in g3.ATT["boucles"]:
        nb = f"{b['correcteur']}_{b['point']}"
        if nb not in INJ:
            continue
        fp = ICI / f"banc_esr_{nb}.toml"
        fp.write_text(fiche(b), encoding="utf-8")
        injs = {i["n"]: i for i in b["injection"] + b4a.INJ_BAS.get(nb, [])}
        for n in INJ[nb]:
            d = ICI / "runs" / nb / f"n{n}"
            d.mkdir(parents=True, exist_ok=True)
            p = d / f"{nb}.cir"
            p.write_text(netlist_4d(b, injs[n]), encoding="utf-8")
            ref = SIM / "etape4a" / "runs" / f"boucle_{nb}" / f"n{n}" / f"{nb}.raw"
            assert ref.exists(), ref
            cirs.append(dict(boucle=nb, n=n, f=injs[n]["f"], cir=p, fiche=fp, ref=ref))
    if "--mesure" not in sys.argv:
        refus = 0
        for c in cirs:
            v = gd.avant_vol(c["cir"].read_text(encoding="utf-8"),
                             tomllib.loads(c["fiche"].read_text(encoding="utf-8")))
            if v.refuse:
                refus += 1
                print(v.rapport())
        print(f"gendarme : {len(cirs)} netlists, {refus} refus")
        if refus:
            raise SystemExit("refusé")
        t0 = time.time()
        temoin = cirs[0]
        r = lance_parallele([{"netlist": temoin["cir"], "dossier": temoin["cir"].parent, "timeout": 3600}])
        print(f"témoin {temoin['boucle']} n{temoin['n']} : {'OK' if r[0]['ok'] else r[0]['diagnostic']} en {time.time() - t0:.0f} s")
        if not r[0]["ok"]:
            raise SystemExit("témoin en échec")
        t0 = time.time()
        res = lance_parallele([{"netlist": c["cir"], "dossier": c["cir"].parent, "timeout": 3600}
                               for c in cirs[1:]])
        print(f"lot : {len(cirs) - 1} cas en {time.time() - t0:.0f} s, {sum(not x['ok'] for x in res)} échecs")
        if not all(x["ok"] for x in res):
            raise SystemExit("lot incomplet")
    sortie = []
    for c in cirs:
        m = phaseurs(c["cir"].with_suffix(".raw"))
        m4a = phaseurs(c["ref"])
        d = m["L"] / m4a["L"]
        da = modele(c["boucle"], c["f"], ESR_D) / modele(c["boucle"], c["f"], ESR)
        dp = modele(c["boucle"], c["f"], ESR_D, R_PERTES) / modele(c["boucle"], c["f"], ESR, R_PERTES)
        e = dict(boucle=c["boucle"], n=c["n"], f=c["f"], L_4d=cpx(m["L"]), L_4a=cpx(m4a["L"]),
                 ecart_db=20 * math.log10(abs(d)), ecart_deg=math.degrees(np.angle(d)),
                 attendu_db=20 * math.log10(abs(da)), attendu_deg=math.degrees(np.angle(da)),
                 attendu_pertes_db=20 * math.log10(abs(dp)), attendu_pertes_deg=math.degrees(np.angle(dp)),
                 vallee_min=m["vallee_min"])
        e["ok"] = bool(any(abs(e["ecart_db"] - e[f"attendu{s}_db"]) <= TOL_DB
                           and abs(e["ecart_deg"] - e[f"attendu{s}_deg"]) <= TOL_DEG for s in ("", "_pertes")))
        sortie.append(e)
        print(f"{c['boucle']:11s} n{c['n']:<5d} {c['f']:7.1f} Hz : L 4a {e['L_4a']['mag_db']:+6.2f} dB {e['L_4a']['phase_deg']:+7.1f}° | "
              f"écart ESR/2 {e['ecart_db']:+.3f} dB {e['ecart_deg']:+.2f}° (attendu {e['attendu_db']:+.3f} dB "
              f"{e['attendu_deg']:+.2f}° ; avec pertes {e['attendu_pertes_db']:+.3f} dB {e['attendu_pertes_deg']:+.2f}°) {'OK' if e['ok'] else 'HORS TOLÉRANCE'}")
    (ICI / "etape4d_resultats.json").write_text(json.dumps(dict(
        date=time.strftime("%Y-%m-%d"), esr=ESR, esr_4d=ESR_D, tol_db=TOL_DB, tol_deg=TOL_DEG, points=sortie),
        indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
