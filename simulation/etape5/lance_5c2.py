"""Étape 5c, reprise : U12 = modèle SIMPLE construit sur la description
fonctionnelle de la fiche UCC24612 (SLUSCM5A, §7.1-7.3, p.10-20), une
fonction à la fois. Remplace l'émulation de lance_5c.py (u1/u2), dont les
bascules analogiques en tanh produisaient des pics de grille.

Primitives : portes logiques LTspice (A-devices : SCHMITT, OR/NOR, AND, BUF).
ATTENTION : borne 6 = sortie INVERSÉE, borne 7 = sortie directe (essai
runs/5c_diag/porte.cir, contraire de la référence CIRCUIT-ELEMENTS),
sorties 0/1 nettes, retards explicites. VDS = v(nd) (Q2 côté bas, source à la
masse, comme en 5c).

Niveaux (chacun ajoute UNE fonction au précédent) :
  m0  comparateurs seuls : allumage VDS < −240 mV, extinction VDS > −9 mV
      (bascule RS), grille 9,4 V par RSOURCE 5,7 Ω / RSINK 0,45 Ω + R12 1 Ω ;
  m1  + retards : td_on 80 ns (-1) / 170 ns (-2), td_off 16 ns ;
  m2  + temps de conduction minimal tON(min) 375 / 540 ns (p.7 ; p.18 dit
      360 ns pour -1 : le tableau des caractéristiques prime) ;
  m3  + blocage après extinction (p.18) : rallumage interdit pendant
      max(400 ns ; 70 % du temps bloqué de Q2). Simplification : le temps
      bloqué de la période précédente est remplacé par sa valeur en régime
      établi normal, la conduction de Q1 (voir t_blank_de) ;
  m4  + commande proportionnelle (p.15) : la grille est réduite pour tenir
      VDS vers −50 mV quand le courant baisse (régulateur proportionnel,
      gain POSÉ 1000 V/V, plancher 4,1 V = VTO du modèle Infineon).

Non repris (POSÉ, dit dans le README) : seuil abaissé à −150 mV en CCM
profond, activation de m4 après 50 % de la conduction précédente, horloge
DCM ×2,2, saut de cycle si le blocage expire pendant la diode de structure,
tOFF_MAX, veille, VTHARM.

Usage : python lance_5c2.py --niveau m0..m4 --version 1|2 [--points R1,par_11V_6V3] [--mesure]
"""
import json
import math
import re
import sys
import time

import numpy as np

from lance_5b import ICI, POINTS, T, gd, l4a, lance_lt, lance_lot, lire, derive
import lance_5c as c5
import tomllib

V = {1: dict(td_on=80e-9, ton_min=375e-9), 2: dict(td_on=170e-9, ton_min=540e-9)}
TD_OFF, VGH, RSRC, RSNK, R12, R8 = 16e-9, 9.4, 5.7, 0.45, 1.0, 100e3
VTH_ON, VTH_OFF, VREG, KREG, VPLANCHER = -0.240, -0.009, -0.050, 1000.0, 4.1
NIV = ["m0", "m1", "m2", "m3", "m4"]
# Départ court (demande du concepteur, 2026-12-14) : état (Vcout, i(L1), i(L2))
# d'un run COMPLET voisin du même point (--depart <préfixe de run>),
# 100 périodes simulées, 60 enregistrées, mesures sur les 40 dernières.
# Validé contre un run complet avant usage (voir JOURNAL.md).
COURT_DEB, COURT_FIN = 40, 100
# Tolérance (étude de pas pas_5c2.py, 2026-12-14) : à reltol 1e-5 toutes les
# grandeurs sont convergées à 0,1 % sauf les pertes de D4 (−3 %) ; à 1e-6 elles
# le sont à ~0,4 % (1e-7 et 3e-7 : LTspice s'arrête au 1er pas). Le pas max
# 1,85 ns et les fronts logiques de 1 ns sont gardés (5 ns : jusqu'à 1 % d'écart,
# sans gain de temps). `--reltol 2e-6` : second run pour extrapoler P(D4) à
# reltol → 0 (Richardson, pertes de D4 linéaires en reltol).
RELTOL = "1e-6"
SUFFIXE = ""
LOG = "Vhigh=1 Vlow=0 Trise=1n"


def minuterie(nom, etat, inverse, duree):
    """Minuterie redéclenchable : sortie `nom` à 1 quand `etat` est à 1 depuis
    au moins `duree`, sans interruption. Rampe de 1 V en `duree` (source de
    courant constante dans Cm 1 nF), vidée par un interrupteur de 1 Ω dès que
    `inverse` (le complément de `etat`) passe à 1 ; comparateur à 1 V.
    Éléments continus : un `if` dans une source B bloquait le solveur.
    Un retard pur (BUF Td) NE convient PAS : il recopie l'état d'il y a
    `duree` et laisse passer les allumages répétés (premier essai m2/m3)."""
    return [f"I{nom} 0 v{nom} DC {1e-9/duree:.6g}",
            f"C{nom} v{nom} 0 1n",
            f"S{nom} v{nom} 0 {inverse} 0 SWT",
            f"A{nom} v{nom} 0 0 0 0 x_{nom} {nom} 0 SCHMITT Vt=1 Vh=5m {LOG}"]


def u12(niv, ver, t_blank):
    k = NIV.index(niv)
    v = V[ver]
    td_on = v["td_on"] if k >= 1 else 0
    td_off = TD_OFF if k >= 1 else 0
    L = [f"* U12 = UCC24612-{ver}, modèle fonctionnel niveau {niv} (lance_5c2.py)",
         # comparateurs (hystérésis 1 mV contre le broutage numérique)
         f"Aon  nd 0 0 0 0 s0 x_on 0 SCHMITT Vt={VTH_ON} Vh=1m {LOG} Td={td_on:.3e}",
         f"Aoff nd 0 0 0 0 x_of r0 0 SCHMITT Vt={VTH_OFF} Vh=1m {LOG} Td={td_off:.3e}"]
    # m2 : extinction autorisée seulement après tON(min) de conduction
    if k >= 2:
        L += minuterie("qmin", "q", "qn", v["ton_min"]) + [f"Ar   r0 qmin 0 0 0 x_r r 0 AND {LOG}"]
    else:
        L += [f"Ar   r0 0 0 0 0 x_r r 0 BUF {LOG}"]
    # m3 : allumage autorisé seulement après t_blank de blocage
    if k >= 3:
        L += minuterie("qbl", "qn", "q", t_blank) + [f"As   s0 qbl 0 0 0 x_s s 0 AND {LOG}"]
    else:
        L += [f"As   s0 0 0 0 0 x_s s 0 BUF {LOG}"]
    # bascule RS en deux NOR (sortie complémentaire des portes OR)
    # Td = 1 ns : sans retard, la bascule oscille dans l'état indéterminé
    # (essai runs/5c_diag/porte2.cir)
    L += [f"Aq1  r qn 0 0 0 q x_q1 0 OR {LOG} Td=1n",
          f"Aq2  s q 0 0 0 qn x_q2 0 OR {LOG} Td=1n"]
    # étage de sortie
    if k >= 4:
        amp = f"limit({VPLANCHER}+{KREG:g}*(-v(nd)+({VREG})),{VPLANCHER},{VGH})"
    else:
        amp = f"{VGH}"
    gup, gdn = 1 / (RSRC + R12), 1 / (RSNK + R12)
    L += [f"Bu   ug 0 V = v(q)*{amp}",
          f"Bdr2 ug ngd2 I = (v(ug)-v(ngd2)) * ({gdn:.6f} + ({gup:.6f}-{gdn:.6f}) * "
          f"(0.5+0.5*tanh((v(ug)-v(ngd2))/0.05)))",
          f"R8   ngd2 0 {R8:g}"]
    if k >= 2:
        L += [".model SWT SW(Ron=1 Roff=1e9 Vt=0.5 Vh=-0.2)"]
    return L


def netlist(src5c, niv, ver, point, t_blank, etat=None):
    out, skip = [], False
    for l in src5c.splitlines():
        if l.startswith("* Étape 5c"):
            l = f"* Étape 5c2, {point} : U12 UCC24612-{ver} fonctionnel {niv}, base 5c (Q2 + D4)"
        if l.startswith("* U12 ="):
            skip = True
            out += u12(niv, ver, t_blank)
            continue
        if skip:
            if re.match(r"^(Bvds|Bdon|Tdon|Rdon|Bdof|Tdof|Rdof|Bqb|Tmin|Rmin|Ba |Ca |Bq |Cq |Bu |Bdr2|R8 )", l):
                continue
            skip = False
        if l.startswith(".options"):
            l = re.sub(r"reltol=\S+", f"reltol={RELTOL}", l)
        if l.startswith(".ic"):
            l = re.sub(r" v\(q\)=0 v\(a\)=0", "", l)
            if etat is not None:    # départ court : état d'un run complet voisin
                l = re.sub(r"v\(nesr\)=\S+", f"v(nesr)={etat['v(nesr)']:.6f}", l)
        # courants initiaux : LTspice honore `ic=` sur la ligne de l'inductance
        # sans `uic`, mais IGNORE I(L) dans `.ic` (essai runs/5c_diag/ic_L.cir)
        if etat is not None and re.match(r"^L[12]\s", l):
            l = re.sub(r"ic=\S+", f"ic={etat['i(' + l.split()[0] + ')']:.6f}", l)
        if l.startswith(".tran") and etat is not None:
            l = f".tran 20n {COURT_FIN * T:.6e} {COURT_DEB * T:.6e} 1.85e-09"
        if l.startswith(".save"):
            l = l.replace(" v(q) v(a) v(vds)", " v(q) v(s) v(r)")
        out.append(l)
    txt = "\n".join(out) + "\n"
    assert "Bq " not in txt and "Aq1" in txt, "substitution U12 incomplète"
    return txt


def t_blank_de(src):
    """Blocage après extinction, en régime établi : 70 % du temps bloqué de Q2
    de la période précédente (p.18). En fonctionnement normal (un allumage du
    SR par période), ce temps bloqué est la conduction de Q1 : on prend donc
    0,7 × t_on de Q1 (commande du banc), plancher tOFF_ABSMIN 400 ns, plafond
    tOFF_MAX 3,68 µs. Le temps mesuré au niveau m2 n'est pas utilisable : la
    grille y broute (16 à 20 allumages par période)."""
    ton, _ = c5.ton_de(src)
    return min(max(400e-9, 0.7 * ton), 3.68e-6)


def etat_depart(depart, p):
    """État d'un run COMPLET voisin au début de son avant-dernière période :
    tension de Cout (v(nesr)) et courants de L1, L2. `depart` = préfixe du
    dossier de run, par ex. « 5c_ideal » ou « 5c2_m3_v1 »."""
    r = lire(ICI / "runs" / f"{depart}_{p}" / f"{depart}_{p}.raw")
    t = np.asarray(r.x, float)
    t0 = (math.floor(t[-1] / T - 1e-9) - 1) * T
    return {s: float(np.interp(t0, t, np.real(np.asarray(r.trace(s), float))))
            for s in ("v(nesr)", "i(L1)", "i(L2)")}


def prepare(niv, ver, points, depart=None):
    cas = []
    for p in points:
        base = ICI / "runs" / f"5c_u1_{p}"
        src = (base / f"5c_u1_{p}.cir").read_text(encoding="utf-8")
        tb = t_blank_de(src) if NIV.index(niv) >= 3 else 0.0
        etat = etat_depart(depart, p) if depart else None
        d = ICI / "runs" / (f"5c2_{niv}_v{ver}_{p}" + SUFFIXE + ("_court" if depart else ""))
        d.mkdir(parents=True, exist_ok=True)
        cir = d / (f"5c2_{niv}_v{ver}_{p}" + SUFFIXE + ("_court" if depart else "") + ".cir")
        cir.write_text(netlist(src, niv, ver, p, tb, etat), encoding="utf-8")
        fi = d / "banc.toml"
        fi.write_text((base / "banc.toml").read_text(encoding="utf-8").replace(
            "UCC24612-1 comportemental, valeurs typiques SLUSCM3A p.6-7",
            f"UCC24612-{ver} modèle fonctionnel {niv} (SLUSCM5A §7.3), portes logiques"), encoding="utf-8")
        if depart:
            f = fi.read_text(encoding="utf-8")
            f = re.sub(r"fenetre_s\s*=.*", f"fenetre_s = {(COURT_FIN - COURT_DEB) * T:.4e}", f)
            f = re.sub(r"justification_fenetre\s*=.*", f'justification_fenetre = "départ court : Cout préchargée à la '
                       f'tension et aux courants L1, L2 du run complet {depart} au début d\'une période ({etat["v(nesr)"]:.4f} V, {etat["i(L1)"]:.3f} A, {etat["i(L2)"]:.3f} A), {COURT_FIN} périodes simulées, '
                       f'{COURT_FIN - COURT_DEB} enregistrées ; validé contre un run complet (JOURNAL.md)"', f)
            fi.write_text(f, encoding="utf-8")
        cas.append(dict(boucle=f"5c2_{niv}", point=p, ajout="fuite", cir=cir, fiche=fi, t_blank=tb,
                        court=bool(depart)))
    return cas


def conduction(cir, n=20):
    r = lire(cir.with_suffix(".raw"))
    t = np.asarray(r.x, float)
    n1 = math.floor(t[-1] / T - 1e-9)
    tu = np.arange((n1 - n) * T, n1 * T, 0.5e-9)
    q = np.interp(tu, t, np.real(np.asarray(r.trace("v(q)"), float))) > 0.5
    vds = np.interp(tu, t, np.real(np.asarray(r.trace("v(nd)"), float)))
    vg1 = np.interp(tu, t, np.real(np.asarray(r.trace("v(g)"), float))) > 4
    fronts = int(np.sum(np.diff(q.astype(int)) == 1))
    return dict(t_canal_s=float(q.mean() * T), t_diode_s=float((vds < -0.3).mean() * T),
                allumages_par_periode=fronts / n, recouvrement_q1_q2_s=float((q & vg1).mean() * T))


def main():
    niv = sys.argv[sys.argv.index("--niveau") + 1]
    ver = int(sys.argv[sys.argv.index("--version") + 1])
    pts = sys.argv[sys.argv.index("--points") + 1].split(",") if "--points" in sys.argv else POINTS
    depart = sys.argv[sys.argv.index("--depart") + 1] if "--depart" in sys.argv else None
    global RELTOL, SUFFIXE
    if "--reltol" in sys.argv:
        RELTOL = sys.argv[sys.argv.index("--reltol") + 1]
        SUFFIXE = "_r" + RELTOL.replace("-", "")
    cas = prepare(niv, ver, pts, depart)
    if "--mesure" not in sys.argv:
        for c in cas:
            v = gd.avant_vol(c["cir"].read_text(encoding="utf-8"),
                             tomllib.loads(c["fiche"].read_text(encoding="utf-8")))
            if v.refuse:
                print(v.rapport())
                raise SystemExit("refus du gendarme")
        procs = int(sys.argv[sys.argv.index("--procs") + 1]) if "--procs" in sys.argv else None
        res = lance_lot([c["cir"] for c in cas], delai=3600, procs=procs)
        ech = [k for k, x in res.items() if not x["ok"]]
        if ech:   # LTspice rend parfois un .raw vide : une relance, puis abandon
            res2 = lance_lot([c["cir"] for c in cas if c["cir"].stem in ech], delai=3600, procs=procs)
            ech = [k for k, x in res2.items() if not x["ok"]]
        if ech:
            raise SystemExit("échecs : " + " | ".join(ech))
    r5b = {x["point"]: x for x in json.loads((ICI / "resultats_5b.json").read_text(encoding="utf-8"))["cas"]}
    sortie = []
    for c in cas:
        m = l4a.mesure(c)
        m.update(c5.mesure_sec(c["cir"])); m.update(conduction(c["cir"])); m.update(ipk_rampe=c5.ipk_rampe(c["cir"]),
                 derive_vout_pct=derive(c["cir"], n=(COURT_FIN - COURT_DEB) if c["court"] else 130), t_blank_s=c["t_blank"], niveau=niv, version=ver)
        b = r5b[c["point"]]
        sortie.append(m)
        print(f"{c['point']:13s} {niv} -{ver} | Vout {m['vout']:.3f} V (5b diode {b['vout']:.3f}) | Ipk rampe "
              f"{m['ipk_rampe']:.3f} A | canal {m['t_canal_s']*1e9:.0f} ns, diode {m['t_diode_s']*1e9:.0f} ns, "
              f"{m['allumages_par_periode']:.2f} allumage/période, recouvrement Q1-Q2 "
              f"{m['recouvrement_q1_q2_s']*1e9:.0f} ns | Vds Q2 {m['vds_q2_max']:.1f} V | D4 "
              f"{m['p_d4']*1e3:.0f} mW | I(L2) min {m['il2_min']:+.2f} A | dérive {m['derive_vout_pct']:+.3f} %")
    f = ICI / (f"resultats_5c2_{niv}_v{ver}" + SUFFIXE + ("_court" if depart else "") + ".json")
    anc = {x["point"]: x for x in json.loads(f.read_text(encoding="utf-8"))["cas"]} if f.exists() else {}
    anc.update({x["point"]: x for x in sortie})
    f.write_text(json.dumps(dict(date=time.strftime("%Y-%m-%d"), niveau=niv, version=ver,
                                 cas=list(anc.values())), indent=1, ensure_ascii=False, default=str),
                 encoding="utf-8")


if __name__ == "__main__":
    main()
