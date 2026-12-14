"""Étape 5d : transformateur à fuites explicites, puis pertes fer.

Base : netlists 5c (diode idéale, décision du concepteur 2026-12-14). Un seul
changement par variante :

  fuite : L1, L2 couplées (10 µH, k = 0,9798) remplacées par le schéma en T
          équivalent : fuite 0,202 µH de chaque côté, inductance magnétisante
          9,798 µH couplée à k = 1. Équivalence exacte attendue (L1 = Lf + Lm,
          M = Lm) : contrôle de câblage, écarts attendus < 0,1 %.
  fer   : fuite + Rfe = 477 Ω en parallèle sur l'inductance magnétisante côté
          primaire (pertes noyau du calculateur Coilcraft, pertes_fer.py).

Noms : L1 et L2 restent les inductances de FUITE, parcourues par les courants
des enroulements : i(L1) et i(L2) gardent leur sens pour les mesures.

Usage : python lance_5d.py --variante fuite|fer [--mesure]
"""
import json
import re
import sys
import time

from lance_5b import ICI, POINTS, gd, l4a, lance_lt, lance_lot, derive
import lance_5c as c5
import tomllib

L, K = 10e-6, 0.979796
LF, LM = (1 - K) * L, K * L
RFE = 477.0          # pertes_fer.py : calculateur Coilcraft ≡ Rp 477 Ω (dispersion 0,8 %)
TEMOIN = "R1"


def netlist(src, var, point):
    out = []
    for l in src.splitlines():
        if l.startswith("* Étape 5c"):
            l = f"* Étape 5d ({var}), {point} : fuites explicites" + (f" + Rfe {RFE:g} Ω" if var == "fer" else "") + ", base 5c diode"
        m = re.match(r"^L1\s+nl\s+np\s+\S+\s+ic=(\S+)", l)
        if m:
            out += [f"L1   nl n1 {LF:.6e} ic={m.group(1)}",
                    f"Lm1  n1 np {LM:.6e} ic={m.group(1)}"]
            if var == "fer":
                out.append(f"Rfe  n1 np {RFE:g}")
            continue
        m = re.match(r"^L2\s+nd\s+ns\s+\S+\s+ic=(\S+)", l)
        if m:
            out += [f"Lm2  nd n2 {LM:.6e} ic={m.group(1)}",
                    f"L2   n2 ns {LF:.6e} ic={m.group(1)}"]
            continue
        if l.startswith("K1 "):
            l = "K1   Lm1 Lm2 1"
        if l.startswith(".ic"):
            l = l.replace(" v(q)=0 v(a)=0", "")
        if l.startswith(".save"):
            l = l.replace(" v(q) v(a) v(vds)", "") + " v(n1) v(n2)"
        out.append(l)
    s = "\n".join(out) + "\n"
    for x in ("L1   nl n1", "Lm1  n1 np", "Lm2  nd n2", "L2   n2 ns", "K1   Lm1 Lm2 1"):
        assert x in s, x
    return s


def prepare(var):
    cas = []
    for p in POINTS:
        s = ICI / "runs" / f"5c_diode_{p}"
        d = ICI / "runs" / f"5d_{var}_{p}"
        d.mkdir(parents=True, exist_ok=True)
        cir = d / f"5d_{var}_{p}.cir"
        cir.write_text(netlist((s / f"5c_diode_{p}.cir").read_text(encoding="utf-8"), var, p), encoding="utf-8")
        fi = d / "banc.toml"
        f = (s / "banc.toml").read_text(encoding="utf-8").replace(
            "étape 5c (diode)", f"étape 5d ({var}) : fuites explicites" + (" + Rfe" if var == "fer" else ""))
        # la fiche décrit le schéma en T (le gendarme compare la valeur déclarée
        # aux inductances de la netlist : c'est la magnétisante qui est déclarée)
        f = re.sub(r'^inductance\s*=.*$', f'inductance    = "{LM*1e6:.4g} µH magnétisante + 2 × {LF*1e6:.3g} µH '
                   f'de fuite : schéma en T de MSD1514-103ME 10 µH, 1:1, k = 0.9798"', f, count=1, flags=re.M)
        fi.write_text(f, encoding="utf-8")
        cas.append(dict(boucle=f"5d_{var}", point=p, ajout="fuite", cir=cir, fiche=fi))
    return cas


def simule(cas):
    for c in cas:
        v = gd.avant_vol(c["cir"].read_text(encoding="utf-8"),
                         tomllib.loads(c["fiche"].read_text(encoding="utf-8")))
        if v.refuse:
            print(v.rapport())
            raise SystemExit("refus du gendarme")
    tem = next(c for c in cas if c["point"] == TEMOIN)
    t0 = time.time()
    r = lance_lt(tem["cir"], delai=1800)
    if not r["ok"]:
        raise SystemExit(f"témoin en échec : {r['diagnostic']}")
    print(f"témoin {TEMOIN} : {time.time() - t0:.0f} s", flush=True)
    reste = [c for c in cas if c is not tem]
    res = lance_lot([c["cir"] for c in reste], delai=1800, procs=3)
    ech = [k for k, v in res.items() if not v["ok"]]
    if ech:
        res2 = lance_lot([c["cir"] for c in reste if c["cir"].stem in ech], delai=1800, procs=3)
        ech = [k for k, v in res2.items() if not v["ok"]]
    if ech:
        raise SystemExit("échecs : " + " | ".join(ech))


def main():
    var = sys.argv[sys.argv.index("--variante") + 1]
    cas = prepare(var)
    if "--mesure" not in sys.argv:
        simule(cas)
    ref = {x["point"]: x for x in json.loads((ICI / "resultats_5c_diode.json").read_text(encoding="utf-8"))["cas"]}
    G = ("vout", "ipk_rampe", "vds_max", "vds_q2_max", "p_d4", "il2_min")
    sortie = []
    for c in cas:
        m = l4a.mesure(c)
        m.update(c5.mesure_sec(c["cir"]), derive_vout_pct=derive(c["cir"]), ipk_rampe=c5.ipk_rampe(c["cir"]))
        r = ref[c["point"]]
        m["ecarts_5c_pct"] = {g: 100 * (m[g] / r[g] - 1) for g in G}
        m["ecart_ipk_rampe_4a_pct"] = 100 * (m["ipk_rampe"] / r["ipk_rampe_4a"] - 1)
        sortie.append(m)
        print(f"{c['point']:13s} {var} | Vout {m['vout']:.3f} V | Ipk rampe {m['ipk_rampe']:.3f} A "
              f"({m['ecart_ipk_rampe_4a_pct']:+.2f} % / 4a) | Vds Q1 {m['vds_max']:.1f} V | Vds Q2 "
              f"{m['vds_q2_max']:.1f} V | D4 {m['p_d4']*1e3:.0f} mW | dérive {m['derive_vout_pct']:+.3f} % | écarts / 5c : "
              + " ".join(f"{g} {v:+.2f}" for g, v in m["ecarts_5c_pct"].items()), flush=True)
    (ICI / f"resultats_5d_{var}.json").write_text(json.dumps(dict(
        date=time.strftime("%Y-%m-%d"), variante=var, rfe_ohm=RFE if var == "fer" else None, cas=sortie),
        indent=1, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
