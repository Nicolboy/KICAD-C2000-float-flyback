"""Étape 4a, contrôle en boucle fermée : fc et MP en R1 avec l'étage réaliste.

Bancs de l'étape 3 (vmc_R1_R1 et pcmc_R1_R1, 5 fréquences d'injection
chacun), auxquels on ajoute C_nœud 2 nF, le clamp SMCJ43A et la fuite
(k = 0,9798), au pas de 1,85 ns. Référence : la mesure de l'étape 3 sur le
même banc sans ces ajouts. Attendu : fc et MP inchangées (les ajouts
agissent à 1 et 6 MHz, la boucle coupe à 2 kHz). En PCMC, la décharge de
C_nœud passe dans la mesure de courant (i(Vsh)) et doit être masquée par
le blanking de 200 ns.

Usage : python boucle_etape4a.py [--mesure]
Sortie : etape4a_boucle_resultats.json.
"""
import functools
import json
import math
import pathlib
import sys
import time

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
SKILLS = pathlib.Path(r"C:/Users/Nicolas/workspace_ccstheia/.claude/skills")
sys.path.insert(0, str(SKILLS / "sim-spice" / "scripts"))
sys.path.insert(0, str(ICI.parent / "etape3"))
from ngspice_run import lance_parallele                 # noqa: E402
import gendarme as gd                                     # noqa: E402
import gen_etape3 as g3                                   # noqa: E402
from lance_etape3 import phaseurs, interpole, cpx        # noqa: E402

print = functools.partial(print, flush=True)
A4 = json.loads((ICI / "etape4a_attendu.json").read_text(encoding="utf-8"))
R3 = {b["boucle"]: b for b in json.loads(
    (ICI.parent / "etape3" / "etape3_resultats.json").read_text(encoding="utf-8"))["boucles"]}
BOUCLES = ("vmc_R1_R1", "pcmc_R1_R1")
# en VMC, la fc tombe sous les fréquences de l'étape 3 : cinq fréquences plus
# basses, sous-multiples entiers de fsw, pour l'encadrer
INJ_BAS = {"vmc_R1_R1": [dict(n=n, f=200e3 / n) for n in (1600, 1400, 1250, 1000, 800, 625, 400, 300, 250, 200, 160)]}
PAS = 1.85e-9
C = A4["CLAMP"]
AJOUT = (f"Cn   np 0 {A4['C_NODE']:.6g} ic=0\n"
         "Vcl  np ncl DC 0\n"
         "Dcl  0 ncl DCL\n"
         f".model DCL D(BV={C['BV']:g} IBV={C['IBV']:g} RS={C['RS']:g})\n")


def ajoute(txt):
    assert txt.count("K1   L1 L2 1\n") == 1 and txt.count("Vsh  nsw 0 DC 0\n") == 1
    txt = txt.replace("K1   L1 L2 1\n", f"K1   L1 L2 {A4['K_FUITE']:.6f}\n")
    txt = txt.replace("Vsh  nsw 0 DC 0\n", "Vsh  nsw 0 DC 0\n" + AJOUT)
    return txt.replace("* Étape 3,", "* Étape 4a (C_nœud + clamp + fuite), boucle fermée,", 1)


def fiche(b):
    f = g3.fiche(b)
    rep = [('k = 1 (fuite au §4 seulement)', f'k = {A4["K_FUITE"]:.4f}, fuite 0,40 µH ; C_nœud 2 nF et clamp SMCJ43A entre SW_PRI et GND'),
           ('pas_max_s = 2.0e-9', f'pas_max_s = {PAS:.3e}'),
           ('k_couplage  = "POSEE"           # 1 à cette étape, 0,9798 à l\'étape 4',
            'k_couplage  = "datasheet"       # 0,9798, fuite 0,40 µH typ. MSD1514 p.2\nc_noeud     = "POSEE"           # 2 nF'),
           ('étape 3 du plan de simulation (révision 4) : boucles externes',
            'étape 4a du plan de simulation (révision 4) : contrôle en boucle fermée avec C_nœud, clamp et fuite')]
    for a, bb in rep:
        assert f.count(a) == 1, a
        f = f.replace(a, bb)
    return f


def modele(nb, f, drp=0.0):
    """L(f) du modèle de l'étape 0 (retard 1,5 T), avec drp ohms ajoutés à Rp."""
    sys.path.insert(0, str(ICI.parent / "etape0"))
    import etape0_analytique as e0
    import etape0_pcmc_correcteurs as pc
    import etape3_attendu as ea
    a3 = g3.ATT
    pc.V_FS = a3["V_FS"]
    nc, mode = ("vmc_R1", "vmc") if nb.startswith("vmc") else ("pcmc_R1", "pcmc")
    rp0 = pc.RP
    pc.RP = rp0 + drp
    try:
        lin = pc.lineaire(e0.point(15.0, 8.4, 12.6), mode)
        h = pc.boucle(np.atleast_1d(f), lin, mode, ea.corr_fn(nc, a3["correcteurs"][nc]),
                      1.5 * pc.T, a3["fp_cons"] if mode == "pcmc" else None)
    finally:
        pc.RP = rp0
    h = complex(h[0])
    return 20 * math.log10(abs(h)), math.degrees(np.angle(h))


def main():
    cirs = []
    for b in g3.ATT["boucles"]:
        nb = f"{b['correcteur']}_{b['point']}"
        if nb not in BOUCLES:
            continue
        fp = ICI / f"banc_boucle_{nb}.toml"
        fp.write_text(fiche(b), encoding="utf-8")
        for inj in b["injection"] + INJ_BAS.get(nb, []):
            d = ICI / "runs" / f"boucle_{nb}" / f"n{inj['n']}"
            d.mkdir(parents=True, exist_ok=True)
            p = d / f"{nb}.cir"
            p.write_text(ajoute(g3.netlist(b, inj, PAS)), encoding="utf-8")
            cirs.append(dict(boucle=nb, n=inj["n"], f=inj["f"], cir=p, fiche=fp))
    if "--mesure" not in sys.argv:
        import tomllib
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
        # les cas déjà simulés (même netlist, .raw présent) ne sont pas relancés
        a_faire = [c for c in cirs if "--tout" in sys.argv or not c["cir"].with_suffix(".raw").exists()]
        res = lance_parallele([{"netlist": c["cir"], "dossier": c["cir"].parent, "timeout": 3600}
                               for c in a_faire])
        print(f"lot : {len(a_faire)} cas en {time.time() - t0:.0f} s, "
              f"{sum(not r['ok'] for r in res)} échecs")
        if not all(r["ok"] for r in res):
            raise SystemExit("lot incomplet")
    sortie = []
    for nb in BOUCLES:
        r3 = R3[nb]
        cs = [c for c in cirs if c["boucle"] == nb]
        fs, mdb, ph, pts = [], [], [], []
        for c in cs:
            m = phaseurs(c["cir"].with_suffix(".raw"))
            p3 = next((p for p in r3["points"] if p["n"] == c["n"]), None)
            # phase déroulée : référence étape 3 si mesurée, sinon modèle de l'étape 0
            ref = (p3["mag_db"], p3["phase_deg"]) if p3 else modele(nb, c["f"])
            L3 = 10 ** (ref[0] / 20) * np.exp(1j * math.radians(ref[1]))
            d = m["L"] / L3
            fs.append(c["f"]); mdb.append(cpx(m["L"])["mag_db"])
            ph.append(ref[1] + math.degrees(np.angle(d)))
            pts.append(dict(n=c["n"], f=c["f"], mag_db=mdb[-1], phase_deg=ph[-1],
                            reference="étape 3" if p3 else "modèle étape 0",
                            ecart_db=20 * math.log10(abs(d)), ecart_deg=math.degrees(np.angle(d)),
                            vallee_min=m["vallee_min"]))
        o = np.argsort(fs)
        fs, mdb, ph = list(np.array(fs)[o]), list(np.array(mdb)[o]), list(np.array(ph)[o])
        fc, pm, _ = interpole(np.array(fs), np.array(mdb), np.array(ph))
        s = dict(boucle=nb, fc=fc, pm=pm, fc_etape3=r3["fc_mesure"], pm_etape3=r3["pm_mesure"],
                 ecart_fc_pct=None if fc is None else 100 * (fc / r3["fc_mesure"] - 1),
                 ecart_pm_deg=None if pm is None else pm - r3["pm_mesure"],
                 mag_db_max=max(mdb), f_min=min(fs), points=pts)
        if nb.startswith("vmc"):
            # repère, pas valeur attendue : fc et MP du modèle de l'étape 0
            # auquel on ajoute une résistance de pertes en série, ajustée sur
            # les points mesurés (moindres carrés sur |L| en dB)
            drs = np.arange(0.2, 1.21, 0.05)
            err = [sum((modele(nb, f, dr)[0] - m) ** 2 for f, m in zip(fs, mdb)) for dr in drs]
            dr = float(drs[int(np.argmin(err))])
            fg = np.logspace(1.5, 3.5, 160)
            mm = np.array([modele(nb, f, dr) for f in fg])
            j = int(np.where(np.diff(np.sign(mm[:, 0])))[0][0])
            s.update(r_pertes_ajustee=dr, fc_modele_ajuste=float(fg[j]),
                     pm_modele_ajuste=float(180 + mm[j, 1]),
                     ecart_rms_db=float(math.sqrt(min(err) / len(fs))))
        sortie.append(s)
        if nb.startswith("vmc"):
            print(f"{nb}: fc mesurée {fc} Hz, MP {pm} ; |L| < 0 dB de {min(fs):.0f} à {max(fs):.0f} Hz (max {max(mdb):+.1f} dB) ; "
                  f"modèle étape 0 + {s['r_pertes_ajustee']:.2f} Ω (écart rms {s['ecart_rms_db']:.2f} dB) : "
                  f"fc {s['fc_modele_ajuste']:.0f} Hz, MP {s['pm_modele_ajuste']:.0f}° "
                  f"(étape 3 : {r3['fc_mesure']:.0f} Hz, {r3['pm_mesure']:.1f}°)")
        else:
            print(f"{nb}: fc {fc:.1f} Hz (étape 3 : {r3['fc_mesure']:.1f}, {s['ecart_fc_pct']:+.1f} %), "
                  f"MP {pm:.2f}° (étape 3 : {r3['pm_mesure']:.2f}°, {s['ecart_pm_deg']:+.2f}°) ; "
                  "points : " + ", ".join(f"{p['ecart_db']:+.2f} dB {p['ecart_deg']:+.1f}°" for p in pts))
    (ICI / "etape4a_boucle_resultats.json").write_text(
        json.dumps(dict(date=time.strftime("%Y-%m-%d"), boucles=sortie), indent=1,
                   ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
