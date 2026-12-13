"""Étape 4a : gendarme, témoin, lot, mesures.

Mesures sur les N_FIN dernières périodes (fenêtre d'un nombre entier de
périodes) :
  - puissances du clamp et de l'interrupteur : énergies intégrées dans
    ngspice, lues aux bornes de la fenêtre ;
  - V_on (nœud à l'allumage, kT − 1 ns), Ipk (primaire à la coupure), Vout ;
  - perte d'allumage attendue ½·C_nœud·⟨V_on²⟩·f, plus la conduction R_on·i²
    et la fuite de l'interrupteur ouvert v²/R_off, sur grille uniforme ;
  - puissance attendue du clamp : formule corrigée (etape4a_attendu.p_clamp)
    avec l'Ipk et le Vr = Vin + Vout mesurés ;
  - fréquence de la vallée (cn, DCM) : demi-période entre la fin de la
    démagnétisation et le fond de vallée ;
  - fréquence de la fuite : passages par la moyenne pendant la conduction du
    secondaire, après l'écrêtage.

Usage : python lance_etape4a.py [--mesure]
Sortie : etape4a_resultats.json.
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
from simcommun import lire                              # noqa: E402
import gendarme as gd                                    # noqa: E402
import gen_etape4a as gen                                # noqa: E402
import etape4a_attendu as ea                             # noqa: E402

print = functools.partial(print, flush=True)
ATT = gen.ATT
T = ATT["T"]
TEMOIN = "R1_fuite"
DT = 0.5e-9          # grille uniforme de dépouillement


def simule(cirs):
    refus = 0
    for c in cirs:
        f = tomllib.loads((ICI / f"banc_{c['boucle']}.toml").read_text(encoding="utf-8"))
        v = gd.avant_vol(c["cir"].read_text(encoding="utf-8"), f)
        if v.refuse:
            refus += 1
            print(v.rapport())
    print(f"gendarme : {len(cirs)} netlists, {refus} refus")
    if refus:
        raise SystemExit("lancement refusé par le gendarme")
    tem = next(c for c in cirs if c["boucle"] == TEMOIN)
    t0 = time.time()
    r = lance(tem["cir"], tem["cir"].parent, timeout=3600)
    dt_tem = time.time() - t0
    if not r["ok"]:
        raise SystemExit(f"témoin en échec : {r['diagnostic']}")
    m = mesure(tem)
    print(f"témoin {TEMOIN} : {dt_tem:.0f} s ; clamp {m['p_clamp']:.3f} W "
          f"(attendu {m['p_clamp_attendu']:.3f} W), résonance {m['f_fuite'] / 1e6:.3f} MHz")
    if not 0.5 < m["p_clamp"] / m["p_clamp_attendu"] < 2:
        raise SystemExit("témoin hors d'un facteur 2 : banc à revoir avant le lot")
    reste = [c for c in cirs if c is not tem]
    t0 = time.time()
    res = lance_parallele([{"netlist": c["cir"], "dossier": c["cir"].parent, "timeout": 3600}
                           for c in reste])
    dt_lot = time.time() - t0
    ech = [c for c, rr in zip(reste, res) if not rr["ok"]]
    print(f"lot : {len(reste)} cas en {dt_lot:.0f} s, {len(ech)} échecs")
    if ech:
        raise SystemExit("lot incomplet : " + ", ".join(c["boucle"] for c in ech))
    return dt_tem, dt_lot


def frequence_passages(t, v):
    s = v - v.mean()
    i = np.where(np.diff(np.sign(s)) != 0)[0]
    if len(i) < 3:
        return None
    tz = t[i] - s[i] * (t[i + 1] - t[i]) / (s[i + 1] - s[i])
    return (len(tz) - 1) / (2 * (tz[-1] - tz[0]))


def mesure(c):
    p = ATT["points"][c["point"]]
    r = lire(c["cir"].with_suffix(".raw"))
    t = np.asarray(r.x, float)
    g = lambda s: np.real(np.asarray(r.trace(s), float))       # noqa: E731
    n0, n1 = math.ceil(t[0] / T + 1e-9), math.floor(t[-1] / T - 1e-9)
    ta, tb = n0 * T, n1 * T
    dur = tb - ta
    P = lambda s: (np.interp(tb, t, g(s)) - np.interp(ta, t, g(s))) / dur   # noqa: E731
    tu = np.arange(ta, tb, DT)
    u = {s: np.interp(tu, t, g(s)) for s in ("v(np)", "v(nout)", "v(g)", "i(L1)", "i(L2)", "i(Vcl)")}
    on = u["v(g)"] > 0.5
    von = np.array([np.interp(k * T - 1e-9, t, g("v(np)")) for k in range(n0 + 1, n1 + 1)])
    p_on = 0.5 * ATT["C_NODE"] * np.mean(von ** 2) / T
    p_cond = gen.R_ON * np.mean(np.where(on, u["i(L1)"], 0) ** 2)
    p_off = np.mean(np.where(on, 0, u["v(np)"] ** 2)) / 1e6
    ipks, vmin, fz = [], [], []
    for k in range(n0, n1):
        s = (tu >= k * T) & (tu < (k + 1) * T)
        ts, vn, il1, il2, icl = tu[s], u["v(np)"][s], u["i(L1)"][s], u["i(L2)"][s], u["i(Vcl)"][s]
        ipks.append(il1[on[s]].max())
        vmin.append(il1[0])
        # résonance de la fuite : après l'écrêtage, tant que le secondaire conduit
        if c["ajout"] == "fuite":
            k_off = np.argmax(~on[s])
            apres = np.arange(len(ts)) > k_off
            fin_cl = k_off + np.argmax(apres[k_off:] & (icl[k_off:] < 1e-3) &
                                       (np.arange(len(ts) - k_off) > 10))
            cond = (np.arange(len(ts)) > fin_cl + 40) & (np.abs(il2) > 0.05) & ~on[s]
            idx = np.where(cond)[0]
            if len(idx) > 200:
                idx = idx[: np.argmax(np.diff(idx) > 1)] if np.any(np.diff(idx) > 1) else idx
                f = frequence_passages(ts[idx], vn[idx])
                if f:
                    fz.append(f)
    ipk = float(np.mean(ipks))
    vout = float(np.mean(u["v(nout)"]))
    vr = p["vin"] + vout
    out = dict(boucle=c["boucle"], point=c["point"], ajout=c["ajout"], n_periodes=n1 - n0,
               vout=vout, ipk=ipk, vr=vr, vallee_min=float(min(vmin)),
               vds_max=float(u["v(np)"].max()), i_clamp_max=float(u["i(Vcl)"].max()),
               p_clamp=P("v(jcl)"), p_sw=P("v(jsw)"),
               v_on_moy=float(von.mean()), v_on_min=float(von.min()), v_on_max=float(von.max()),
               p_allumage=p_on, p_cond=p_cond, p_off=p_off, p_sw_attendu=p_on + p_cond + p_off,
               # attendu du clamp évalué à Ipk et Vout MESURÉS (le rapport cyclique
               # vient du modèle k = 1, le point dérive) ; nul sans fuite (k = 1)
               p_clamp_attendu=ea.p_clamp(ipk, vr) if c["ajout"] == "fuite" else 0.0,
               p_clamp_attendu_vc_cst=ea.p_clamp(ipk, vr, modele=False) if c["ajout"] == "fuite" else 0.0,
               p_clamp_etape0=ea.p_clamp_etape0(ipk, vout, 47.8) if c["ajout"] == "fuite" else 0.0,
               f_fuite=float(np.median(fz)) if fz else None,
               f_fuite_disp=float(np.std(fz) / np.median(fz)) if fz else None)
    # vallée en DCM, sans fuite : demi-période entre la fin de la
    # démagnétisation (le nœud est à Vin + Vout) et le fond de vallée
    if c["ajout"] == "cn" and not p["ccm"]:
        fv = []
        for k in range(n0, n1):
            s = (tu >= k * T) & (tu < (k + 1) * T - 3e-9)
            ts, vn, il2, gs = tu[s], u["v(np)"][s], u["i(L2)"][s], on[s]
            k_off = np.argmax(~gs)
            n = np.arange(len(ts))
            conduit = (n > k_off) & (np.abs(il2) > 1e-3)
            if not conduit.any():
                continue
            k_dem = np.argmax(conduit) + np.argmax(~conduit[np.argmax(conduit):])   # fin de la démagnétisation
            seg = vn[k_dem:]
            dv = np.diff(seg)
            # premier fond de vallée : la tension cesse de descendre
            j = np.where((dv[:-1] < 0) & (dv[1:] >= 0))[0]
            if len(j) == 0 or k_dem <= np.argmax(conduit):
                continue
            fv.append(1 / (2 * (ts[k_dem + j[0] + 1] - ts[k_dem])))
        out["f_vallee"] = float(np.median(fv)) if fv else None
    return out


def main():
    t_debut = time.time()
    cirs = gen.main()
    dt_tem = dt_lot = None
    if "--mesure" not in sys.argv:
        dt_tem, dt_lot = simule(cirs)
    res = [mesure(c) for c in cirs]
    for m in res:
        l = (f"{m['boucle']:20s} Ipk {m['ipk']:.2f} A Vout {m['vout']:.2f} V Vds max {m['vds_max']:.1f} V | "
             f"clamp {m['p_clamp']:.3f} W (attendu {m['p_clamp_attendu']:.3f}, Vc cst "
             f"{m['p_clamp_attendu_vc_cst']:.3f}, étape 0 {m['p_clamp_etape0']:.3f}) | inter. "
             f"{m['p_sw'] * 1e3:.1f} mW (attendu {m['p_sw_attendu'] * 1e3:.1f} : allumage "
             f"{m['p_allumage'] * 1e3:.1f}, V_on {m['v_on_moy']:.1f} V)")
        if m["f_fuite"]:
            l += f" | fuite {m['f_fuite'] / 1e6:.3f} MHz (±{100 * m['f_fuite_disp']:.1f} %)"
        if m.get("f_vallee"):
            l += f" | vallée {m['f_vallee'] / 1e6:.4f} MHz"
        print(l)
    (ICI / "etape4a_resultats.json").write_text(json.dumps(dict(
        date=time.strftime("%Y-%m-%d"), duree_temoin_s=dt_tem, duree_lot_s=dt_lot,
        f_vallee_attendue=ATT["f_vallee"], f_fuite_attendue=ATT["f_fuite"], cas=res),
        indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"total {time.time() - t_debut:.0f} s")


if __name__ == "__main__":
    main()
