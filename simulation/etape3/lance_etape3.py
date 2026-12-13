"""Étape 3 : boucles externes. Gendarme, témoin, lot, mesures.

Six boucles (correcteurs VMC et PCMC réglés en R1, aux points R1, R2 et
coin), cinq fréquences d'injection chacune ; au voisinage de fc, trois
contrôles : pas de 1 ns, amplitude d'injection ×0,5 et ×2.

Mesure, par run : les phaseurs X et Y à la fréquence d'injection sont lus
sur les intégrateurs de Fourier de la netlist (valeur finale), sur toute la
fenêtre et sur ses deux moitiés ; L = −Y/X.

Par boucle :
  - fc : croisement de |L| = 1, interpolé linéairement en log|L| / log f
    entre les deux fréquences qui l'encadrent ;
  - MP = 180° + phase de L à fc, interpolée linéairement en log f ;
  - la même interpolation appliquée au L de l'étape 0 aux mêmes fréquences
    sépare l'erreur d'interpolation de l'écart simulation / modèle.
La phase mesurée est déroulée sur celle de l'étape 0 : φ = φ₀ + arg(L/L₀).

Contrôle de mode : en CCM, le courant magnétisant reste > 0 sur les
périodes enregistrées ; en DCM, il s'annule à chaque période.

Sortie : etape3_resultats.json.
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
sys.path.insert(0, str(SKILLS / "sim-commun"))
from ngspice_run import lance, lance_parallele        # noqa: E402
from simcommun import lire                             # noqa: E402
import gendarme as gd                                    # noqa: E402

import gen_etape3                                        # noqa: E402

print = functools.partial(print, flush=True)   # journal lisible en cours de route
ATT = json.loads((ICI / "etape3_attendu.json").read_text(encoding="utf-8"))
B = {b["boucle"]: b for b in ATT["boucles"]}
T = ATT["T"]
TEMOIN = ("pcmc_R1_R1", "base", 100)


def fiche(boucle):
    return tomllib.loads((ICI / f"banc_{boucle}.toml").read_text(encoding="utf-8"))


def phaseurs(raw):
    r = lire(raw)
    v = {n: float(np.real(np.asarray(r.trace(f"v({n})")))[-1])
         for n in ("jxc", "jxs", "jyc", "jys", "kxc", "kxs", "kyc", "kys")}
    ph = lambda c, s: complex(c, -s) / 100
    X, Y = ph(v["jxc"], v["jxs"]), ph(v["jyc"], v["jys"])
    X1, Y1 = ph(v["kxc"], v["kxs"]), ph(v["kyc"], v["kys"])
    X2, Y2 = 2 * X - X1, 2 * Y - Y1
    t = np.asarray(r.x, float)
    im = np.real(np.asarray(r.trace("i(l1)"))) + np.real(np.asarray(r.trace("i(l2)")))
    # courant magnétisant au début de chaque période enregistrée (vallée en CCM)
    t0 = t[0]
    debut = np.arange(math.ceil(t0 / T - 1e-6), math.floor(t[-1] / T + 1e-6)) * T
    vallees = np.interp(debut, t, im)
    return dict(X=X, Y=Y, L=-Y / X, L1=-Y1 / X1, L2=-Y2 / X2,
                im_min=float(im.min()), vallee_min=float(vallees.min()),
                vallee_max=float(vallees.max()))


def interpole(fs, mag_db, ph_deg):
    """fc (|L| = 1) et phase à fc, interpolées en log f."""
    lf = np.log10(fs)
    k = [i for i in range(len(fs) - 1) if mag_db[i] >= 0 > mag_db[i + 1]]
    if len(k) != 1:
        return None, None, len(k)
    i = k[0]
    a = mag_db[i] / (mag_db[i] - mag_db[i + 1])
    lfc = lf[i] + a * (lf[i + 1] - lf[i])
    phc = ph_deg[i] + a * (ph_deg[i + 1] - ph_deg[i])
    return 10 ** lfc, 180 + phc, 1


def cpx(z):
    return dict(re=z.real, im=z.imag, mag_db=20 * math.log10(abs(z)),
                phase_deg=math.degrees(np.angle(z)))


def main():
    t_debut = time.time()
    cirs = gen_etape3.main() + gen_etape3.variantes()
    if "--mesure" in sys.argv:          # dépouillement seul, sur les .raw existants
        dt_tem = dt_lot = None
    else:
        dt_tem, dt_lot = simule(cirs)
    depouille(cirs, dt_tem, dt_lot, t_debut)


def simule(cirs):

    # 1. Gendarme sur toutes les netlists
    refus = 0
    for c in cirs:
        v = gd.avant_vol(c["cir"].read_text(encoding="utf-8"), fiche(c["boucle"]))
        if v.refuse:
            refus += 1
            print(v.rapport())
    print(f"gendarme : {len(cirs)} netlists, {refus} refus")
    if refus:
        raise SystemExit("lancement refusé par le gendarme")

    # 2. Témoin seul, chronométré
    tem = next(c for c in cirs if (c["boucle"], c["var"], c["n"]) == TEMOIN)
    t0 = time.time()
    r = lance(tem["cir"], tem["cir"].parent, timeout=3600)
    dt_tem = time.time() - t0
    if not r["ok"]:
        raise SystemExit(f"témoin en échec : {r['diagnostic']}")
    p = phaseurs(tem["cir"].with_suffix(".raw"))
    att = next(i for i in B[TEMOIN[0]]["injection"] if i["n"] == TEMOIN[2])
    print(f"témoin {TEMOIN} : {dt_tem:.0f} s ; |L| {cpx(p['L'])['mag_db']:+.2f} dB "
          f"(attendu {att['mag_db']:+.2f}), phase {cpx(p['L'])['phase_deg']:.1f}° "
          f"(attendu {att['phase_deg']:.1f}°)")
    if abs(cpx(p["L"])["mag_db"] - att["mag_db"]) > 3:
        raise SystemExit("témoin hors de 3 dB de l'attendu : banc à revoir avant le lot")

    # 3. Lot en parallèle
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


def depouille(cirs, dt_tem, dt_lot, t_debut):
    # 4. Mesures
    mes = {}
    for c in cirs:
        mes[(c["boucle"], c["var"], c["n"])] = phaseurs(c["cir"].with_suffix(".raw"))

    sortie = dict(date=time.strftime("%Y-%m-%d"), duree_temoin_s=dt_tem, duree_lot_s=dt_lot,
                  ampl_rel=gen_etape3.AMPL_REL, boucles=[])
    for nb, b in B.items():
        fs, mdb, ph, ph0, m0 = [], [], [], [], []
        points = []
        for inj in b["injection"]:
            m = mes[(nb, "base", inj["n"])]
            L0 = 10 ** (inj["mag_db"] / 20) * np.exp(1j * math.radians(inj["phase_deg"]))
            dphi = math.degrees(np.angle(m["L"] / L0))
            phm = inj["phase_deg"] + dphi
            fs.append(inj["f"]); mdb.append(cpx(m["L"])["mag_db"]); ph.append(phm)
            ph0.append(inj["phase_deg"]); m0.append(inj["mag_db"])
            st = lambda z: (20 * math.log10(abs(z / m["L"])), math.degrees(np.angle(z / m["L"])))
            points.append(dict(
                n=inj["n"], f=inj["f"], mag_db=mdb[-1], phase_deg=phm,
                attendu_mag_db=inj["mag_db"], attendu_phase_deg=inj["phase_deg"],
                ecart_db=mdb[-1] - inj["mag_db"], ecart_deg=dphi,
                moitie1_vs_tout=st(m["L1"]), moitie2_vs_tout=st(m["L2"]),
                vallee_min=m["vallee_min"], vallee_max=m["vallee_max"]))
        fs, mdb, ph = np.array(fs), np.array(mdb), np.array(ph)
        fc, pm, nx = interpole(fs, mdb, ph)
        fc0i, pm0i, _ = interpole(fs, np.array(m0), np.array(ph0))
        ctrl = {}
        for var in ("p1ns", "a05", "a2"):
            k = next(kk for kk in mes if kk[0] == nb and kk[1] == var)
            ref = mes[(nb, "base", k[2])]["L"]
            z = mes[k]["L"] / ref
            ctrl[var] = dict(n=k[2], ecart_db=20 * math.log10(abs(z)),
                             ecart_deg=math.degrees(np.angle(z)))
        mode_ok = bool(all((pt["vallee_min"] > 1e-3) == b["ccm"] for pt in points))
        sortie["boucles"].append(dict(
            boucle=nb, mode="CCM" if b["ccm"] else "DCM", mode_verifie=mode_ok,
            fc_attendu=b["fc"], pm_attendu=b["pm"],
            fc_mesure=fc, pm_mesure=pm, n_croisements=nx,
            fc_interp_etape0=fc0i, pm_interp_etape0=pm0i,
            ecart_fc_pct=None if fc is None else 100 * (fc / b["fc"] - 1),
            ecart_pm_deg=None if pm is None else pm - b["pm"],
            conforme=bool(fc is not None and abs(fc / b["fc"] - 1) <= 0.10
                      and abs(pm - b["pm"]) <= 5.0),
            points=points, controles=ctrl))
        s = sortie["boucles"][-1]
        print(f"{nb:13s} fc {fc:7.1f} Hz ({s['ecart_fc_pct']:+.1f} %)  MP {pm:5.1f}° "
              f"({s['ecart_pm_deg']:+.1f}°)  interp. étape 0 : {fc0i:7.1f} Hz, {pm0i:5.1f}°  "
              f"mode {'OK' if mode_ok else 'FAUX'}  "
              + "  ".join(f"{k} {v['ecart_db']:+.2f} dB {v['ecart_deg']:+.1f}°" for k, v in ctrl.items()))
    (ICI / "etape3_resultats.json").write_text(
        json.dumps(sortie, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"total {time.time() - t_debut:.0f} s")


if __name__ == "__main__":
    main()
