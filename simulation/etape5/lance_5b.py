"""Étape 5b : Q1 réel (IPD050N10N5, modèle Infineon) à la place de
l'interrupteur idéal et des 2 nF POSÉS.

Un seul changement conceptuel par rapport à la 4a « fuite » : la capacité du
nœud passe de POSÉE à réelle. Concrètement :
  - S1 + Cn (2 nF) retirés ;
  - X1 = IPD050N10N5 (models/IPD050N10N5.lib, Infineon OptiMOS5 100 V) ;
  - pilote UCC27517 sur RAIL_8V25 + R11 = 1 Ω + R7 = 100 kΩ (netlist du
    schéma KICAD-HT) : source de 0 à 8,25 V, fronts de 2 ns, résistance de
    sortie ROH = 5,0 Ω à la charge, ROL = 0,55 Ω à la décharge (fiche
    SLUSAY4D p.6, VDD entre 4,5 et 12 V ; ROH ne décrit que le canal P,
    le pilote réel monte plus vite : choix pessimiste à l'allumage) ;
  - clamp SMCJ43A : même modèle BV/IBV/RS, plus sa capacité de jonction
    (CJO, M ajustés sur la courbe Bourns p.4, VJ POSÉ, etape5_attendu).
Le reste (Rp, Rs, diode quasi idéale, Cout, charge, rapport cyclique,
fenêtre, pas) est celui de la 4a.

Mesures : celles de la 4a, plus le facteur Q de la résonance de la fuite
(décroissance de l'enveloppe, appliquée aussi aux raws de la 4a comme
référence).

Usage : python lance_5b.py [--mesure] [--ref4a]
"""
import functools
import json
import math
import pathlib
import re
import sys
import time
import tomllib

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
QUATRE_A = ICI.parent / "etape4a"
SKILLS = pathlib.Path(r"C:/Users/Nicolas/workspace_ccstheia/.claude/skills")
sys.path.insert(0, str(SKILLS / "sim-spice" / "scripts"))
sys.path.insert(0, str(SKILLS / "sim-commun"))
sys.path.insert(0, str(QUATRE_A))
from ltspice_run import lance as lance_lt, lance_lot  # noqa: E402
from simcommun import lire                              # noqa: E402
import gendarme as gd                                   # noqa: E402
import lance_etape4a as l4a                             # noqa: E402

print = functools.partial(print, flush=True)
POINTS = ["R1", "R2", "par_11V_6V3", "ser_25V_12V6"]
TEMOIN = "R1"
T = 5e-6
LIB = (ICI.parent / "models" / "IPD050N10N5.lib").as_posix()
ATT5 = json.loads((ICI / "etape5_attendu.json").read_text())
CL = ATT5["clamps"]["SMCJ43A"]
V_DRV, R11, ROH, ROL = 8.25, 1.0, 5.0, 0.55


def netlist(src_txt, point):
    out, ton = [], None
    for l in src_txt.splitlines():
        m = re.match(r"Vg\s+g\s+0\s+PULSE\(0 1 0 1e-12 1e-12 (\S+) (\S+)\)", l)
        if m:
            ton = m.group(1)
            gup, gdn = 1 / (ROH + R11), 1 / (ROL + R11)
            out += [
                f"Vg   g 0 PULSE(0 {V_DRV} 0 2e-09 2e-09 {ton} {m.group(2)})",
                "* pilote UCC27517 + R11 : ROH à la charge, ROL à la décharge",
                f"Bdrv g ngd I = (v(g)-v(ngd)) * ({gdn:.6g} + ({gup:.6g}-{gdn:.6g})"
                f" * (0.5+0.5*tanh((v(g)-v(ngd))/0.05)))",
                "R7   ngd nsw 100k",
                "X1   np ngd nsw IPD050N10N5",
            ]
            continue
        if l.startswith(("S1 ", "Cn ", ".model SWM", "Besr", "Cesr")):
            continue
        if l.startswith(".model DCL"):
            l = (f".model DCL D(BV=47.8 IBV=0.001 RS=1 CJO={CL['cj0']:.4g} "
                 f"VJ={CL['vj']} M={CL['m']:.4f})")
        # Moteur : LTspice. Sous ngspice, le réseau Miller du modèle Infineon
        # (MOS auxiliaires en interrupteurs) fait échouer la mise en
        # conduction (« timestep too small » sur x1.g1, à 26 ns puis à
        # 132 µs avec rshunt=1e9) ; seul gear passe, et il amortirait la
        # résonance mesurée. Le modèle est publié pour LTspice.
        if l.startswith(".tran"):
            # D1 : pas de `uic` avec un modèle encapsulé. `.ic` seul : point
            # de fonctionnement calculé, Cout préchargée ; le courant initial
            # de L1 (ic=) est ignoré, il part de 0 (dérive contrôlée).
            l = re.sub(r"\s+uic\b", "", l)
            vc = re.search(r"C1\s+nesr\s+0\s+\S+\s+ic=(\S+)", src_txt).group(1)
            out.append(f".ic v(nesr)={vc} v(jcl)=0 v(jsw)=0")
        if l.startswith(".save"):
            l = l.replace(" v(jsr)", "") + " v(ngd)"
        if l.startswith("* Étape 4a"):
            l = f"* Étape 5b, {point} : Q1 IPD050N10N5 réel, Cj du SMCJ43A, C_nœud POSÉE retirée"
            out += [l, f'.include "{LIB}"']
            continue
        out.append(l)
    assert ton is not None
    return "\n".join(out) + "\n"


def fiche(src_toml, point):
    f = src_toml.replace("# FICHE DE BANC — étape 4a", "# FICHE DE BANC — étape 5b (Q1 réel), reprise de l'étape 4a")
    f = re.sub(r'interrupteur\s*=.*', 'interrupteur  = "IPD050N10N5, modèle Infineon OptiMOS5 (models/IPD050N10N5.lib), '
               'piloté par UCC27517 sous 8,25 V via R11 = 1 Ω (ROH 5 Ω, ROL 0,55 Ω, fiche SLUSAY4D p.6), commande fixe"', f)
    f = re.sub(r'noeud\s*=.*', 'noeud         = "Coss de Q1 (modèle Infineon) et clamp SMCJ43A avec sa capacité de jonction '
               '(courbe Bourns p.4) ; plus de C_nœud POSÉE"', f)
    f = re.sub(r'dvdt_v_ns\s*=.*', 'dvdt_v_ns = 6', f)
    f = re.sub(r'justification_vitesse\s*=.*', 'justification_vitesse = "fixée par le modèle de Q1 et le pilote réel : '
               'Ipk / Coss ≈ 4,5 A / 0,8 nF ≈ 6 V/ns à la coupure ; mesurée dans le run"', f)
    f = re.sub(r'grandeur\s*=.*', 'grandeur = "Ipk, Vds crête, fréquence et facteur Q de la résonance de la fuite"', f)
    f = re.sub(r'reference\s*=.*', 'reference = "Ipk à 5 % de la 4a ; fréquence dans les bornes Coss(V) + Cj(V) (etape5_attendu)"', f)
    f = re.sub(r'justification_reltol\s*=.*', 'justification_reltol = "comme à l’étape 1 ; moteur LTspice (modèle Infineon publié pour LTspice, échec de convergence sous ngspice), recoupé par l’étape 5a"', f)
    f = re.sub(r'c_noeud\s*=.*', 'c_noeud     = "datasheet"       # Coss modèle Infineon + Cj Bourns p.4', f)
    return f


def prepare():
    cas = []
    for p in POINTS:
        nom = f"{p}_fuite"
        src = (QUATRE_A / "runs" / nom / f"{nom}.cir").read_text(encoding="utf-8")
        d = ICI / "runs" / f"5b_{p}"
        d.mkdir(parents=True, exist_ok=True)
        cir = d / f"5b_{p}.cir"
        cir.write_text(netlist(src, p), encoding="utf-8")
        fi = d / "banc.toml"
        fi.write_text(fiche((QUATRE_A / f"banc_{nom}.toml").read_text(encoding="utf-8"), p),
                      encoding="utf-8")
        cas.append(dict(boucle=nom, point=p, ajout="fuite", cir=cir, fiche=fi))
    return cas


def facteur_q(cir):
    """Q de la résonance de la fuite : sur chaque période, après la fin de
    l'écrêtage et tant que le secondaire conduit, enveloppe des extrema de
    v(np) autour de sa tendance linéaire ; ajustement ln(A) = a − t/τ ;
    Q = π f τ. Médiane sur les périodes."""
    r = lire(cir.with_suffix(".raw"))
    t = np.asarray(r.x, float)
    g = lambda s: np.real(np.asarray(r.trace(s), float))       # noqa: E731
    n0, n1 = math.ceil(t[0] / T + 1e-9), math.floor(t[-1] / T - 1e-9)
    dt = 0.25e-9
    qs, chutes = [], []
    for k in range(n1 - 40, n1):
        tu = np.arange(k * T, (k + 1) * T, dt)
        vn = np.interp(tu, t, g("v(np)"))
        vg = np.interp(tu, t, g("v(g)"))
        il2 = np.interp(tu, t, g("i(L2)"))
        icl = np.interp(tu, t, g("i(Vcl)"))
        # commande réelle 0 -> 8,25 V : la coupure est la DERNIÈRE descente
        # sous mi-hauteur (à t = kT exact, la rampe de 2 ns est encore à 0)
        on = vg > 0.5 * vg.max()
        k_off = np.where(on)[0][-1] + 1
        off = np.arange(len(tu)) >= k_off
        apres = np.arange(len(tu)) > k_off
        # Fin d'écrêtage : repérée sur la TENSION. Avec la Cj du SMCJ, i(Vcl)
        # porte aussi le courant capacitif de la résonance (±0,3 A tout au
        # long de la période) : un seuil sur ce courant ne s'annule jamais.
        k_pic = k_off + int(np.argmax(vn[k_off:k_off + int(400e-9 / dt)]))
        k0 = k_pic + int(0.6 * 140e-9 / dt)
        cond = np.where((np.arange(len(tu)) > k0) & (np.abs(il2) > 0.05) & off)[0]
        if len(cond) < 200:
            continue
        cond = cond[: np.argmax(np.diff(cond) > 1)] if np.any(np.diff(cond) > 1) else cond
        ts, s = tu[cond], vn[cond]
        s = s - np.polyval(np.polyfit(ts, s, 1), ts)
        f = l4a.frequence_passages(ts, s)
        if not f:
            continue
        # extrema : un par demi-période
        demi = 1 / (2 * f)
        pics_t, pics_a = [], []
        t0 = ts[0]
        while t0 + demi <= ts[-1]:
            m = (ts >= t0) & (ts < t0 + demi)
            j = np.argmax(np.abs(s[m]))
            pics_t.append(ts[m][j])
            pics_a.append(abs(s[m][j]))
            t0 += demi
        pics_t, pics_a = np.array(pics_t), np.array(pics_a)
        ok = pics_a > 1e-3 * pics_a.max()
        if ok.sum() < 4:
            continue
        a, b = np.polyfit(pics_t[ok], np.log(pics_a[ok]), 1)
        if a >= 0:
            qs.append(float("inf"))
            chutes.append(float(pics_a[ok][-1] / pics_a[ok][0]))
            continue
        qs.append(math.pi * f / (-a))
        chutes.append(float(pics_a[ok][-1] / pics_a[ok][0]))
    if not qs:
        return None, None
    return float(np.median(qs)), float(np.median(chutes))


def derive(cir, n=130):
    """Écart de Vout moyenne entre les deux moitiés des n dernières
    périodes (grille uniforme), en % : contrôle de régime établi."""
    r = lire(cir.with_suffix(".raw"))
    t = np.asarray(r.x, float)
    v = np.real(np.asarray(r.trace("v(nout)"), float))
    n1 = math.floor(t[-1] / T - 1e-9)
    a = np.arange((n1 - n) * T, (n1 - n // 2) * T, 1e-9)
    b = np.arange((n1 - n // 2) * T, n1 * T, 1e-9)
    va, vb = np.interp(a, t, v).mean(), np.interp(b, t, v).mean()
    return 100 * (vb / va - 1)


def simule(cas):
    for c in cas:
        v = gd.avant_vol(c["cir"].read_text(encoding="utf-8"),
                         tomllib.loads(c["fiche"].read_text(encoding="utf-8")))
        if v.refuse:
            print(v.rapport())
            raise SystemExit("refus du gendarme")
    tem = next(c for c in cas if c["point"] == TEMOIN)
    t0 = time.time()
    r = lance_lt(tem["cir"], delai=2400)
    dt_tem = time.time() - t0
    if not r["ok"]:
        raise SystemExit(f"témoin en échec : {r['diagnostic']}")
    print(f"témoin dérive Vout {derive(tem['cir']):+.3f} %")
    m = l4a.mesure(tem)
    print(f"témoin {TEMOIN} : {dt_tem:.0f} s ; Ipk {m['ipk']:.3f} A, Vds max {m['vds_max']:.1f} V, "
          f"fuite {m['f_fuite'] / 1e6 if m['f_fuite'] else float('nan'):.3f} MHz")
    reste = [c for c in cas if c is not tem]
    t0 = time.time()
    res = lance_lot([c["cir"] for c in reste], delai=2400)
    dt_lot = time.time() - t0
    ech = [k for k, v in res.items() if not v["ok"]]
    print(f"lot : {len(reste)} cas en {dt_lot:.0f} s, {len(ech)} échecs")
    if ech:
        raise SystemExit("lot incomplet : " + ", ".join(ech) + " | "
                         + " | ".join(res[k]["diagnostic"][:200] for k in ech))
    return dt_tem, dt_lot


def main():
    if "--ref4a" in sys.argv:
        for p in POINTS:
            q, ch = facteur_q(QUATRE_A / "runs" / f"{p}_fuite" / f"{p}_fuite.cir")
            print(f"4a {p:13s} Q = {q:.0f}, rapport d'amplitude fin/début {ch:.2f}")
        return
    cas = prepare()
    dt = (None, None) if "--mesure" in sys.argv else simule(cas)
    ref = {c["point"]: c for c in json.loads(
        (QUATRE_A / "etape4a_resultats.json").read_text())["cas"] if c["ajout"] == "fuite"}
    sortie = []
    for c in cas:
        m = l4a.mesure(c)
        q, ch = facteur_q(c["cir"])
        q4, ch4 = facteur_q(QUATRE_A / "runs" / c["boucle"] / f"{c['boucle']}.cir")
        a = ATT5["points"][c["point"]]
        r4 = ref[c["point"]]
        e_ipk = 100 * (m["ipk"] / r4["ipk"] - 1)
        fb = a["f_fuite_bornes_Hz"]
        dans = m["f_fuite"] is not None and fb[0] <= m["f_fuite"] <= fb[1]
        m.update(q=q, chute=ch, q_4a=q4, chute_4a=ch4, ecart_ipk_pct=e_ipk,
                 derive_vout_pct=derive(c["cir"]),
                 f_attendue=a["f_fuite_attendue_Hz"], f_bornes=fb,
                 conforme_ipk=abs(e_ipk) <= 5, conforme_f=dans)
        sortie.append(m)
        print(f"{c['point']:13s} Ipk {m['ipk']:.3f} A ({e_ipk:+.2f} % / 4a) | Vout {m['vout']:.3f} V "
              f"(4a {r4['vout']:.3f}) | Vds max {m['vds_max']:.1f} V (4a {r4['vds_max']:.1f}) | "
              f"fuite {m['f_fuite']/1e6 if m['f_fuite'] else float('nan'):.2f} MHz "
              f"(attendu {a['f_fuite_attendue_Hz']/1e6:.2f} [{fb[0]/1e6:.2f} ; {fb[1]/1e6:.2f}], 4a "
              f"{r4['f_fuite']/1e6:.2f}) | Q {q} (4a {q4}) | clamp {m['p_clamp']:.3f} W "
              f"(4a {r4['p_clamp']:.3f}) | dérive Vout {m['derive_vout_pct']:+.3f} %")
    (ICI / "resultats_5b.json").write_text(json.dumps(dict(
        date=time.strftime("%Y-%m-%d"), duree_temoin_s=dt[0], duree_lot_s=dt[1], cas=sortie),
        indent=1, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
