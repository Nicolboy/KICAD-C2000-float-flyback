"""Étape 5c : redresseur synchrone réel au secondaire.

Base : netlists 5b (Q1 réel, Cj du SMCJ43A). Un seul changement de nature :
la diode quasi idéale D1 est remplacée par Q2 = IPD050N10N5 (modèle Infineon),
D4 = SMCJ54A (avec Cj, Bourns p.4) en parallèle drain-source, et la commande
de Q2 (U12) sous trois formes, lancées l'une après l'autre :

  ideal : créneau complémentaire de Vg1, 10 V, 100 ns de temps mort de chaque
          côté — le proxy de gen_asc.py (`sync_ideal`) utilisé pour les
          enveloppes results/envelope_18w9_*.csv ;
  u1, u2 : émulation comportementale UCC24612-1 / -2, valeurs typiques de la
          fiche SLUSCM3A p.6-7 (etape5_attendu.json, clé ucc24612).

Q2 côté bas comme sur la carte : source à VOUT_N (la masse du banc), drain
sur l'enroulement (SW_SEC = nd) ; L2 et Rs déplacés, boucle identique.

Ce que l'émulation ne reprend PAS (POSÉ) : tOFF_MAX (3,68 µs, plus long que
tout temps bas des 4 points sauf R2), tOFF_ABSMIN, la mise en veille, la
dispersion min/max ; seuils et retards typiques.

Usage : python lance_5c.py --variante diode|ideal|u1|u2 [--mesure]
"""
import json
import math
import re
import sys
import time

import numpy as np

import lance_5b as b5
from lance_5b import ICI, QUATRE_A, POINTS, TEMOIN, T, gd, l4a, lance_lt, lance_lot, lire, derive
import tomllib

ATT5 = json.loads((ICI / "etape5_attendu.json").read_text(encoding="utf-8"))
D54 = ATT5["clamps"]["SMCJ54A"]

# UCC24612, valeurs typiques SLUSCM3A p.6-7 (preuves evidence/ucc24612/)
U = dict(vth_on=-0.240, vth_off=-0.009, vth_arm=0.5, td_off=16e-9, vgh=9.4,
         rsource=5.7, rsink=0.45)
VAR = {"u1": dict(td_on=80e-9, ton_min=375e-9), "u2": dict(td_on=170e-9, ton_min=540e-9)}
R12, R8 = 1.0, 100e3       # netlist KiCad : R12 de U12 VG à GATE_Q2, R8 grille-source
DEAD = 100e-9              # proxy gen_asc (run_point.py : 100 ns)
VG_IDEAL = 10.0            # proxy gen_asc : PULSE 0-10 V


def ton_de(src):
    m = re.search(r"^Vg\s+g 0 PULSE\(\S+ \S+ \S+ \S+ \S+ (\S+) (\S+)\)", src, re.M)
    return float(m.group(1)), float(m.group(2))


def commande(var, ton, per):
    if var == "diode":
        # Décision du concepteur (2026-12-14) : le redresseur synchrone est
        # remplacé par une diode idéale. Q2 reste en place, grille à 0 V, pour
        # garder sa Coss (résonance avec la fuite et D4) ; la diode idéale
        # (Vfwd 50 mV = consigne de régulation de l'UCC24612, Ron = RDS(on))
        # prend le courant avant la diode de structure.
        return ["* U12 remplacé par une diode idéale (Q2 bloqué, Coss conservée)",
                "Vg2  ngd2 0 0",
                "Dsr  0 nd DSR",
                ".model DSR D(Ron=5m Roff=100Meg Vfwd=0.05)"]
    if var == "ideal":
        td2, pw2 = ton + DEAD, per - ton - 2 * DEAD
        return [f"* U12 proxy (gen_asc sync_ideal) : complémentaire, {DEAD*1e9:.0f} ns de temps mort",
                f"Vg2  ngd2 0 PULSE(0 {VG_IDEAL} {td2:.9e} 2e-09 2e-09 {pw2:.9e} {per:.6e})"]
    v = VAR[var]
    gup, gdn = 1 / (U["rsource"] + R12), 1 / (U["rsink"] + R12)
    s = lambda x: f"(0.5+0.5*tanh(({x})/0.01))"                       # noqa: E731
    h = lambda n: f"(0.5+0.5*tanh((v({n})-0.5)/0.02))"                # noqa: E731
    return [
        f"* U12 = UCC24612-{var[1]} comportemental (SLUSCM3A typ.)",
        "Bvds vds 0 V = v(nd)",
        # détection, puis retards par lignes adaptées (comme l'étape 4c)
        f"Bdon don 0 V = {s(f'{U['vth_on']}-v(vds)')}",
        f"Tdon don 0 dond 0 Z0=50 Td={v['td_on']:.3e}",
        "Rdon dond 0 50",
        f"Bdof dof 0 V = {s(f'v(vds)-({U['vth_off']})')}",
        f"Tdof dof 0 dofd 0 Z0=50 Td={U['td_off']:.3e}",
        "Rdof dofd 0 50",
        # temps de conduction minimal : q retardé de ton_min
        f"Bqb qb 0 V = {h('q')}",
        f"Tmin qb 0 qbd 0 Z0=50 Td={v['ton_min']:.3e}",
        "Rmin qbd 0 50",
        # réarmement : VDS > 0,5 V pendant que Q2 est bloqué ; désarmé à l'allumage
        f"Ba 0 a I = ({s(f'v(vds)-{U['vth_arm']}')}*(1-{h('q')}) + {h('a')}*(1-{h('q')}) "
        f"- {s(f'v(vds)-{U['vth_arm']}')}*(1-{h('q')})*{h('a')}*(1-{h('q')}) - v(a))*1",
        "Ca a 0 0.5n",
        # bascule : S = allumage retardé ET armé ; R = extinction retardée ET ton_min écoulé
        # S exige VDS sous le seuil MAINTENANT et td_on plus tôt : la ligne
        # seule transportait l'état d'AVANT le réarmement (conduction de la
        # diode de structure en fin de période) et rallumait Q2 80 ns après
        # l'allumage de Q1 (court-circuit secondaire, −25 A : essai du 2026-12-14)
        f"Bq 0 q I = (v(dond)*v(don)*{h('a')} + {h('q')}*(1-v(dofd)*v(qbd)) "
        f"- v(dond)*v(don)*{h('a')}*{h('q')}*(1-v(dofd)*v(qbd)) - v(q))*1",
        "Cq q 0 0.5n",
        # étage de sortie : 9,4 V, RSOURCE / RSINK, + R12, référencé à la source
        f"Bu ug 0 V = {U['vgh']}*{h('q')}",
        f"Bdr2 ug ngd2 I = (v(ug)-v(ngd2)) * ({gdn:.6f} + ({gup:.6f}-{gdn:.6f}) * "
        f"(0.5+0.5*tanh((v(ug)-v(ngd2))/0.05)))",
        f"R8   ngd2 0 {R8:g}",
    ]


def netlist(src, var, point):
    ton, per = ton_de(src)
    out = []
    for l in src.splitlines():
        if l.startswith("* Étape 5b"):
            l = f"* Étape 5c ({var}), {point} : Q2 IPD050N10N5 + D4 SMCJ54A + U12 {var}, base 5b"
        # Topologie de la carte : Q2 côté bas, source à VOUT_N (= masse ici),
        # drain sur l'enroulement (SW_SEC = nd). Boucle identique :
        # nout -> charge -> 0 -> Q2 (source -> drain) -> L2 -> Rs -> nout.
        # Côté haut (source flottante), LTspice calait au démarrage.
        if l.startswith("L2 "):
            assert l.split()[1:3] == ["0", "ns"], l
            l = l.replace("L2   0 ns", "L2   nd ns", 1).replace("L2 0 ns", "L2 nd ns", 1)
            assert l.split()[1:3] == ["nd", "ns"], l
        if l.startswith("Rs "):
            assert l.split()[1:3] == ["ns", "nd"], l
            l = re.sub(r"^Rs\s+ns\s+nd", "Rs   ns nout", l)
        if l.startswith("D1 "):
            assert l.split()[1:4] == ["nd", "nout", "DID"], l
            out += ["X2   nd ngd2 0 IPD050N10N5",
                    # RS du SMCJ54A sorti du modèle (équivalent exact : RS est
                    # en série avec toute la jonction, Cj comprise) ; il sert
                    # de sonde de courant. Une source 0 V en série avec D4
                    # bloquait LTspice (runs/5c_diag).
                    f"Rd4  nd nd4 {D54['rs']:.4g}",
                    "Dd4  0 nd4 D54"] + commande(var, ton, per)
            continue
        if l.startswith(".model DID"):
            l = (f".model D54 D(BV={D54['bv']} IBV=0.001 CJO={D54['cj0']:.4e} "
                 f"VJ=0.7 M={D54['m']:.4g})")
        if l.startswith(".ic"):
            l += " v(q)=0 v(a)=0" if var != "ideal" else ""
        if l.startswith(".save"):
            l += " v(nd) v(nd4) v(ngd2)" + (" v(q) v(a) v(vds)" if var != "ideal" else "")
        out.append(l)
    return "\n".join(out) + "\n"


def fiche(src, var):
    f = src.replace("étape 5b (Q1 réel)", f"étape 5c ({var}) : Q2 réel + D4 + U12 {var}")
    com = ("créneau complémentaire idéal 10 V, 100 ns de temps mort (proxy gen_asc sync_ideal)" if var == "ideal"
           else "diode idéale Vfwd 50 mV, Ron 5 mΩ, Q2 bloqué (décision du concepteur 2026-12-14)" if var == "diode"
           else f"UCC24612-{var[1]} comportemental, valeurs typiques SLUSCM3A p.6-7")
    f = re.sub(r'diode\s*=.*', f'diode         = "redresseur synchrone : Q2 IPD050N10N5 (modèle Infineon), '
               f'D4 SMCJ54A avec Cj (Bourns p.4) ; commande U12 : {com}"', f)
    f = re.sub(r'grandeur\s*=.*', 'grandeur = "Ipk, Vout, Vds crête de Q2 et énergie du clamp D4"', f)
    f = re.sub(r'reference\s*=.*', 'reference = "Ipk à 5 % de la 4a ; Vds_Q2 ≤ BV + RS·I du SMCJ54A et < 100 V ; '
               'enveloppes results/envelope_18w9_*.csv"', f)
    return f


def prepare(var):
    cas = []
    for p in POINTS:
        s5 = ICI / "runs" / f"5b_{p}"
        d = ICI / "runs" / f"5c_{var}_{p}"
        d.mkdir(parents=True, exist_ok=True)
        cir = d / f"5c_{var}_{p}.cir"
        cir.write_text(netlist((s5 / f"5b_{p}.cir").read_text(encoding="utf-8"), var, p), encoding="utf-8")
        fi = d / "banc.toml"
        fi.write_text(fiche((s5 / "banc.toml").read_text(encoding="utf-8"), var), encoding="utf-8")
        cas.append(dict(boucle=f"5c_{var}", point=p, ajout="fuite", cir=cir, fiche=fi))
    return cas


def mesure_sec(cir, n=40):
    """Vds_Q2 crête, courant crête de D4 et énergie qu'il absorbe par période,
    courant inverse maximal dans Q2 (conduction forcée), sur n périodes."""
    r = lire(cir.with_suffix(".raw"))
    t = np.asarray(r.x, float)
    g = lambda x: np.real(np.asarray(r.trace(x), float))            # noqa: E731
    n1 = math.floor(t[-1] / T - 1e-9)
    tu = np.arange((n1 - n) * T, n1 * T, 0.25e-9)
    vds = np.interp(tu, t, g("v(nd)"))
    id4 = np.interp(tu, t, (g("v(nd)") - g("v(nd4)")) / D54["rs"])
    il2 = np.interp(tu, t, g("i(L2)"))
    p4 = vds * id4
    return dict(vds_q2_max=float(vds.max()), id4_max=float(np.abs(id4).max()),
                p_d4=float(p4.mean()), il2_min=float(il2.min()))


def ipk_rampe(cir, n=40):
    """Ipk de RAMPE : droite ajustée sur i(L1) pendant la commande (après
    100 ns), évaluée à la coupure de la commande. Moyenne la résonance du
    secondaire excitée à l'allumage de Q1 (Coss_Q2 + Cj_D4 chargées à travers
    la fuite), que le maximum brut de i(L1) ajoute à l'Ipk."""
    r = lire(cir.with_suffix(".raw"))
    t = np.asarray(r.x, float)
    il1, vg = (np.real(np.asarray(r.trace(x), float)) for x in ("i(L1)", "v(g)"))
    n1 = math.floor(t[-1] / T - 1e-9)
    out = []
    for k in range(n1 - n, n1):
        tu = np.arange(k * T, (k + 1) * T, 0.5e-9)
        on = np.interp(tu, t, vg) > 0.5 * vg.max()
        i_on = np.where(on)[0]
        t_off = tu[i_on[-1]]
        m = on & (tu > tu[i_on[0]] + 100e-9)
        a, b = np.polyfit(tu[m], np.interp(tu[m], t, il1), 1)
        out.append(a * t_off + b)
    return float(np.mean(out))


def simule(cas):
    for c in cas:
        v = gd.avant_vol(c["cir"].read_text(encoding="utf-8"),
                         tomllib.loads(c["fiche"].read_text(encoding="utf-8")))
        if v.refuse:
            print(v.rapport())
            raise SystemExit("refus du gendarme")
    tem = next(c for c in cas if c["point"] == TEMOIN)
    t0 = time.time()
    r = lance_lt(tem["cir"], delai=3600)
    dt_tem = time.time() - t0
    if not r["ok"]:
        raise SystemExit(f"témoin en échec : {r['diagnostic']}")
    m = l4a.mesure(tem)
    print(f"témoin {TEMOIN} : {dt_tem:.0f} s ; dérive Vout {derive(tem['cir']):+.3f} % ; Ipk {m['ipk']:.3f} A ; "
          f"{mesure_sec(tem['cir'])}")
    reste = [c for c in cas if c is not tem]
    t0 = time.time()
    res = lance_lot([c["cir"] for c in reste], delai=3600)
    dt_lot = time.time() - t0
    ech = [k for k, v in res.items() if not v["ok"]]
    print(f"lot : {len(reste)} cas en {dt_lot:.0f} s, {len(ech)} échecs")
    if ech:
        raise SystemExit("lot incomplet : " + " | ".join(f"{k} {res[k]['diagnostic'][:200]}" for k in ech))
    return dt_tem, dt_lot


def main():
    var = sys.argv[sys.argv.index("--variante") + 1]
    cas = prepare(var)
    dt = (None, None) if "--mesure" in sys.argv else simule(cas)
    ref = {c["point"]: c for c in json.loads(
        (QUATRE_A / "etape4a_resultats.json").read_text())["cas"] if c["ajout"] == "fuite"}
    sortie = []
    for c in cas:
        m = l4a.mesure(c)
        m.update(mesure_sec(c["cir"]), derive_vout_pct=derive(c["cir"]),
                 ipk_rampe=ipk_rampe(c["cir"]),
                 ipk_rampe_4a=ipk_rampe(QUATRE_A / "runs" / f"{c['point']}_fuite" / f"{c['point']}_fuite.cir"))
        m["ecart_ipk_rampe_pct"] = 100 * (m["ipk_rampe"] / m["ipk_rampe_4a"] - 1)
        r4 = ref[c["point"]]
        e = 100 * (m["ipk"] / r4["ipk"] - 1)
        lim = D54["bv"] + D54["rs"] * m["id4_max"]
        m.update(ecart_ipk_pct=e, conforme_ipk=abs(m["ecart_ipk_rampe_pct"]) <= 5, vds_q2_limite=lim,
                 conforme_vds_q2=m["vds_q2_max"] <= 1.02 * lim and m["vds_q2_max"] < 100)
        sortie.append(m)
        print(f"{c['point']:13s} Ipk {m['ipk']:.3f} A ({e:+.2f} % / 4a) | Vout {m['vout']:.3f} V (4a {r4['vout']:.3f}) "
              f"| Ipk rampe {m['ipk_rampe']:.3f} A ({m['ecart_ipk_rampe_pct']:+.2f} % / 4a {m['ipk_rampe_4a']:.3f}) | Vds Q1 {m['vds_max']:.1f} V | Vds Q2 {m['vds_q2_max']:.1f} V (lim {lim:.1f}) | "
              f"D4 {m['id4_max']:.2f} A crête, {m['p_d4']*1e3:.0f} mW | I(L2) min {m['il2_min']:+.2f} A | "
              f"dérive {m['derive_vout_pct']:+.3f} %")
    (ICI / f"resultats_5c_{var}.json").write_text(json.dumps(dict(
        date=time.strftime("%Y-%m-%d"), variante=var, duree_temoin_s=dt[0], duree_lot_s=dt[1], cas=sortie),
        indent=1, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
