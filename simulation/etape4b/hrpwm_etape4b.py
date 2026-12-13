"""Étape 4b-2 : quantification de la commande (HRPWM, floor()) en boucle fermée.

Banc : celui de l'étape 3 bis (correcteur réellement échantillonné, R1, vC)
plus les ajouts de 4a (C_nœud 2 nF, clamp SMCJ43A, fuite k = 0,9798).
La commande chargée u (rapport cyclique en VMC, d_ref de la consigne en
PCMC) est quantifiée par troncature : u_q = q·floor(u/q), au chargement.

Pas q (deux valeurs, « faire les deux ») :
  - HRPWM : 310 ps max (SPRSP85D p.174), q = 310 ps / T = 6,2·10⁻⁵ ;
  - sans HRPWM : 1 coup d'horloge EPWMCLK 150 MHz, 6,67 ns, q = 1/750.
Le plan (§2.3) laisse ouvert le HRPWM sur la voie de consigne PCMC ; en VMC
il est exigé (§4.3, à cause de la largeur minimale) ; le pas de 6,67 ns est
simulé ici pour voir son effet sur la boucle.

Valeurs attendues (formule fermée, modèle de l'étape 0) :
  - pas de Vout par pas de commande : q·G(0), G(0) gain statique u → vC du
    modèle échantillonné (× V_FS/GAIN_I en PCMC) ; donné sans pertes et avec
    les 0,5 Ω équivalents à la fuite trouvés en 4a ;
  - sans injection : la boucle a un intégrateur et l'ADC n'est pas quantifié,
    donc la commande oscille entre codes voisins : cycle limite d'amplitude
    de l'ordre d'un pas de Vout (moyenne par période) ;
  - avec injection (0,5 % de Vout, soit des variations de u de l'ordre de
    10⁻³ à 10⁻²) : L(f) inchangé à ±0,3 dB et ±2° pour q = 6,2·10⁻⁵ ;
    pour q = 1/750 la quantification est du même ordre que l'injection :
    aucune tolérance écrite, l'écart est seulement relevé.

Usage : python hrpwm_etape4b.py [--mesure]
Sortie : etape4b_hrpwm_resultats.json.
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
sys.path.insert(0, str(SKILLS / "sim-commun"))
for d in ("etape0", "etape3", "etape3bis", "etape4a"):
    sys.path.insert(0, str(SIM / d))
from ngspice_run import lance, lance_parallele        # noqa: E402
from simcommun import lire                              # noqa: E402
import gendarme as gd                                    # noqa: E402
import gen_etape3bis as g3b                              # noqa: E402
import gen_etape3 as g3                                  # noqa: E402
from lance_etape3 import phaseurs, cpx                   # noqa: E402
import boucle_etape4a as b4a                             # noqa: E402

print = functools.partial(print, flush=True)
T = g3b.T
PAS = b4a.PAS
Q = {"q310ps": 310e-12 / T, "q6n67": (1 / 150e6) / T}
VARIANTES = ("continu", "q310ps", "q6n67")
BOUCLES = ("vmc_R1_R1_vC", "pcmc_R1_R1_vC")
N_INJ = (143, 100)
FEN_LC = 30e-3                  # fenêtre enregistrée sans injection (cycle limite)
T_LC = 40e-3
TEMOIN = ("pcmc_R1_R1_vC", "q310ps", 100)
B = {b["boucle"]: b for b in g3b.ATT["boucles"]}


def netlist(b, n, var):
    inj = next(i for i in b["injection"] if i["n"] == n) if n else b["injection"][0]
    txt = g3b.netlist(b, inj, PAS, g3b.AMPL_REL if n else 0.0)
    txt = b4a.ajoute(txt)
    assert "Cn   np 0" in txt and "K1   L1 L2 0.97" in txt
    txt = txt.replace("* Étape 3 bis,", "* Étape 4b-2 (3 bis + 4a, quantification " + var + "),", 1)
    if var != "continu":
        a = "Bzul uli 0 V = v(um)"
        assert txt.count(a) == 1
        txt = txt.replace(a, f"Bzul uli 0 V = {Q[var]:.9e} * floor(v(um) / {Q[var]:.9e})")
    if not n:
        # sans injection : 40 ms, enregistrées de 10 à 40 ms, sorties interpolées
        # tous les 0,5 µs (.options interp ; le pas d'intégration reste 1,85 ns)
        lignes = txt.splitlines()
        k = next(i for i, l in enumerate(lignes) if l.startswith(".tran"))
        ch = lignes[k].split()
        ch[1], ch[2], ch[3] = "5e-07", f"{T_LC:.6e}", f"{T_LC - FEN_LC:.6e}"
        lignes[k] = " ".join(ch)
        ks = next(i for i, l in enumerate(lignes) if l.startswith(".save"))
        lignes[ks] = ".save v(nout) v(nesr) v(uh) v(x)\n.options interp"
        txt = "\n".join(lignes) + "\n"
    return txt


def fiche(b, var):
    f = g3b.fiche(b)
    rep = [('k = 1 (fuite au §4 seulement)',
            'k = 0,9798, fuite 0,40 µH ; C_nœud 2 nF et clamp SMCJ43A entre SW_PRI et GND'),
           ('pas_max_s = 2.0e-9', f'pas_max_s = {PAS:.3e}'),
           ('étape 3 bis du plan de simulation (révision 4) : correcteur échantillonné',
            f'étape 4b-2 du plan de simulation (révision 4) : quantification de la commande ({var})')]
    for a, bb in rep:
        assert f.count(a) == 1, a
        f = f.replace(a, bb)
    if var != "continu":
        f = f.replace('commande = "', f'commande = "commande quantifiée u = q·floor(u/q), q = {Q[var]:.4g} ; ', 1)
    return f


def gain_statique(nb, drp):
    """dvC/du du modèle échantillonné de l'étape 0 (× V_FS/GAIN_I en PCMC)."""
    import etape0_analytique as e0
    import etape0_pcmc_correcteurs as pc
    pc.V_FS = g3b.ATT["V_FS"]
    mode = "vmc" if nb.startswith("vmc") else "pcmc"
    rp0 = pc.RP
    pc.RP = rp0 + drp
    try:
        lin = pc.lineaire(e0.point(15.0, 8.4, 12.6), mode)
        g = float(np.real(pc.G(np.array([1e-3]), lin)[0]))
    finally:
        pc.RP = rp0
    return g * (g3b.ATT["V_FS"] / g3b.ATT["GAIN_I"] if mode == "pcmc" else 1.0)


def attendus():
    out = {}
    for nb in BOUCLES:
        g0, g5 = gain_statique(nb, 0.0), gain_statique(nb, 0.5)
        out[nb] = dict(dvdu_sans_pertes=g0, dvdu_avec_0p5ohm=g5,
                       pas_vout_V={v: dict(sans_pertes=q * g0, avec_0p5ohm=q * g5) for v, q in Q.items()})
    return out


def cas():
    l = []
    for nb in BOUCLES:
        b = B[nb]
        for var in VARIANTES:
            fp = ICI / f"banc_hrpwm_{nb}_{var}.toml"
            fp.write_text(fiche(b, var), encoding="utf-8")
            for n in N_INJ + (0,):
                d = ICI / "runs" / "hrpwm" / f"{nb}_{var}_n{n}"
                d.mkdir(parents=True, exist_ok=True)
                p = d / f"{nb}.cir"
                p.write_text(netlist(b, n, var), encoding="utf-8")
                l.append(dict(boucle=nb, var=var, n=n, cir=p, fiche=fp))
    return l


def simule(cirs):
    ko = 0
    for c in cirs:
        v = gd.avant_vol(c["cir"].read_text(encoding="utf-8"),
                         tomllib.loads(c["fiche"].read_text(encoding="utf-8")))
        if v.refuse:
            ko += 1
            if ko <= 2:
                print(v.rapport())
    print(f"gendarme : {len(cirs)} netlists, {ko} refus")
    if ko:
        raise SystemExit("refusé")
    tem = next(c for c in cirs if (c["boucle"], c["var"], c["n"]) == TEMOIN)
    t0 = time.time()
    r = lance(tem["cir"], tem["cir"].parent, timeout=3600)
    dt = time.time() - t0
    if not r["ok"]:
        raise SystemExit(f"témoin en échec : {r['diagnostic']}")
    L = cpx(phaseurs(tem["cir"].with_suffix(".raw"))["L"])
    print(f"témoin {TEMOIN} : {dt:.0f} s ; |L| {L['mag_db']:+.2f} dB, {L['phase_deg']:.1f}° "
          f"(4a, banc de l'étape 3, 2 kHz : −0,84 dB, −118,8°)")
    if abs(L["mag_db"] + 0.84) > 3:
        raise SystemExit("témoin à plus de 3 dB de 4a : banc à revoir")
    reste = [c for c in cirs if c is not tem]
    print(f"estimation du lot : {dt * len(reste) / 12:.0f} s ({len(reste)} cas, 12 cœurs)")
    t0 = time.time()
    rs = lance_parallele([{"netlist": c["cir"], "dossier": c["cir"].parent, "timeout": 3600} for c in reste])
    print(f"lot : {len(reste)} cas en {time.time() - t0:.0f} s, {sum(not x['ok'] for x in rs)} échecs")
    for c, x in zip(reste, rs):
        if not x["ok"]:
            print("  échec", c["cir"], x["diagnostic"][:300])
    return dt


def lit_interp(raw):
    """Lecture directe du .raw binaire : ngspice ignore .options interp ici et
    écrit tous les pas (environ 18 millions), avec dans l'en-tête un nombre
    de points faux ; le nombre réel se déduit de la taille du fichier."""
    b = pathlib.Path(raw).read_bytes()[:4096]
    k = b.index(b"Binary:\n") + len(b"Binary:\n")
    h = b[:k].decode("latin-1")
    nv = int(h.split("No. Variables:")[1].split()[0])
    n = (pathlib.Path(raw).stat().st_size - k) // (8 * nv)
    noms = [l.split()[1] for l in h.split("Variables:\n")[1].split("Binary:")[0].strip().splitlines()]
    with open(raw, "rb") as f:
        f.seek(k)
        d = np.fromfile(f, dtype="<f8", count=n * nv).reshape(n, nv)
    return {nm: d[:, i] for i, nm in enumerate(noms)}


def cycle_limite(raw):
    d = lit_interp(raw)
    t, v, u, x = d["time"], d["v(nout)"], d["v(uh)"], d["v(x)"]
    assert np.all(np.diff(t) >= 0), "temps non monotone"
    n0 = math.ceil(t[0] / T - 1e-9)
    n1 = math.floor(t[-1] / T + 1e-9)
    tg = np.arange(n0, n1)[:, None] * T + np.arange(400)[None, :] * T / 400
    tg = tg.ravel()          # grille uniforme (pas variables)
    vg = np.interp(tg, t, v).reshape(n1 - n0, 400).mean(axis=1)
    ug = np.interp((np.arange(n0, n1) + 0.5) * T, t, u)
    codes = np.unique(np.round(ug, 9))
    f = np.fft.rfft(vg - vg.mean())
    k = int(np.argmax(np.abs(f[1:]))) + 1
    xg = np.interp(tg, t, x).reshape(n1 - n0, 400).mean(axis=1)
    chg = int(np.sum(np.abs(np.diff(ug)) > 1e-9))
    # tendance lente (établissement résiduel) retirée par une droite
    kk = np.arange(len(vg))
    vd = vg - np.polyval(np.polyfit(kk, vg, 1), kk)
    return dict(changements_de_code_par_ms=chg / ((n1 - n0) * T * 1e3),
                vout_pp_sans_tendance_mV=float(1e3 * (vd.max() - vd.min())),
                vout_moy=float(vg.mean()), erreur_moy=float(xg.mean()),
 vout_pp_moyennes_mV=float(1e3 * (vg.max() - vg.min())),
                n_codes=int(len(codes)), u_min=float(ug.min()), u_max=float(ug.max()),
                f_dominante_Hz=float(k / ((n1 - n0) * T)))


def main():
    cirs = cas()
    att = attendus()
    for nb, a in att.items():
        print(f"{nb} : dvC/du {a['dvdu_sans_pertes']:.3f} (sans pertes), {a['dvdu_avec_0p5ohm']:.3f} (+0,5 Ω) ; "
              + "  ".join(f"{v} {1e3 * x['sans_pertes']:.3f}/{1e3 * x['avec_0p5ohm']:.3f} mV"
                          for v, x in a["pas_vout_V"].items()))
    if "--lc" in sys.argv:
        lc = [c for c in cirs if c["n"] == 0]
        t0 = time.time()
        rs = lance_parallele([{"netlist": c["cir"], "dossier": c["cir"].parent, "timeout": 5400} for c in lc])
        print(f"cycles limites : {len(lc)} cas en {time.time() - t0:.0f} s, {sum(not x['ok'] for x in rs)} échecs")
        dt = None
    else:
        dt = None if "--mesure" in sys.argv else simule(cirs)
    res = dict(date=time.strftime("%Y-%m-%d"), q=Q, duree_temoin_s=dt, attendu=att, boucles={})
    for nb in BOUCLES:
        s = res["boucles"][nb] = {}
        for var in VARIANTES:
            e = s[var] = {}
            for n in N_INJ:
                c = next(c for c in cirs if (c["boucle"], c["var"], c["n"]) == (nb, var, n))
                p = phaseurs(c["cir"].with_suffix(".raw"))
                e[f"n{n}"] = dict(f=200e3 / n, **cpx(p["L"]), vallee_min=p["vallee_min"])
            c = next(c for c in cirs if (c["boucle"], c["var"], c["n"]) == (nb, var, 0))
            e["sans_injection"] = cycle_limite(c["cir"].with_suffix(".raw"))
        for var in VARIANTES[1:]:
            for n in N_INJ:
                a, b = s[var][f"n{n}"], s["continu"][f"n{n}"]
                s[var][f"n{n}"]["ecart_db"] = a["mag_db"] - b["mag_db"]
                s[var][f"n{n}"]["ecart_deg"] = a["phase_deg"] - b["phase_deg"]
        for var in VARIANTES:
            ci = s[var]["sans_injection"]
            print(f"{nb:15s} {var:8s} " + "  ".join(
                f"{200 / n:.2f} kHz {s[var][f'n{n}']['mag_db']:+.2f} dB {s[var][f'n{n}']['phase_deg']:.1f}°"
                + (f" ({s[var][f'n{n}']['ecart_db']:+.2f} dB {s[var][f'n{n}']['ecart_deg']:+.1f}°)" if var != "continu" else "")
                for n in N_INJ)
                + f"  | sans injection : Vout pp {ci['vout_pp_sans_tendance_mV']:.2f} mV (sans tendance), {ci['n_codes']} codes, "
                  f"{ci['changements_de_code_par_ms']:.0f} changements/ms, "
                  f"f dom {ci['f_dominante_Hz']:.0f} Hz")
    (ICI / "etape4b_hrpwm_resultats.json").write_text(json.dumps(res, indent=1, ensure_ascii=False),
                                                     encoding="utf-8")


if __name__ == "__main__":
    main()
