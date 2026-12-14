"""Étude de pas (demande du concepteur, 2026-12-14) : réglages plus grossiers
du modèle fonctionnel m3 -1 sur R1, comparés au run de référence
(Trise logique 1 ns, pas max 1,85 ns, reltol 1e-5 ; resultats_5c2_m3_v1.json).
Critère : chaque grandeur à 0,1 % au plus de la référence (écart absolu pour
les temps, rapporté à la période, et pour I(L2) min, rapporté à Ipk).

Usage : python pas_5c2.py [--mesure]   (sortie : resultats_pas_5c2.json)
"""
import json
import re
import sys
import time

import lance_5c2 as m5
from lance_5b import ICI, T, l4a, lance_lot, derive
import lance_5c as c5

# nom : (Trise logique, pas max, reltol)
GROSSIER = {   # 1er essai : tous hors 0,1 % (resultats_pas_5c2_grossier.json), sans gain de temps
    "t5":     ("5n", "1.85e-09", "1e-5"),
    "d5":     ("1n", "5e-09", "1e-5"),
    "t5d5":   ("5n", "5e-09", "1e-5"),
    "t5d5r4": ("5n", "5e-09", "1e-4"),
}
# 2e essai : la référence est-elle elle-même juste à 0,1 % ? (pas et tolérance resserrés)
VARIANTES = {
    "r2e6":   ("1n", "1.85e-09", "2e-6"),   # 1e-7 et 3e-7 : LTspice s'arrête au 1er pas (raw vide)
    "r5e6":   ("1n", "1.85e-09", "5e-6"),
}
GRANDEURS = ("vout", "ipk_rampe", "vds_q2_max", "p_d4", "il2_min", "t_canal_s", "t_diode_s")


def variante(base, nom, trise, dtmax, reltol):
    s = base.read_text(encoding="utf-8")
    s = s.replace("Trise=1n", f"Trise={trise}")
    s = re.sub(r"^(\.tran \S+ \S+ \S+) \S+", rf"\1 {dtmax}", s, flags=re.M)
    s = re.sub(r"reltol=\S+", f"reltol={reltol}", s)
    d = ICI / "runs" / f"5c2_pas_{nom}"
    d.mkdir(parents=True, exist_ok=True)
    cir = d / f"5c2_pas_{nom}.cir"
    cir.write_text(s, encoding="utf-8")
    return cir


def ecart(g, a, b, ipk):
    if g.startswith("t_"):
        return 100 * (b - a) / T            # en % de la période
    if g == "il2_min":
        return 100 * (b - a) / ipk          # en % de Ipk
    return 100 * (b / a - 1)


def main():
    c = m5.prepare("m3", 1, ["R1"])[0]
    cirs = {n: variante(c["cir"], n, *v) for n, v in VARIANTES.items()}
    durees = {}
    if "--mesure" not in sys.argv:
        t0 = time.time()
        res = lance_lot(list(cirs.values()), delai=5400)  # durée = fin du lot entier
        for k, x in res.items():
            durees[k] = round(time.time() - t0)
            if not x["ok"]:
                print("ECHEC", k, x["diagnostic"][:200])
    ref = {x["point"]: x for x in json.loads((ICI / "resultats_5c2_m3_v1.json").read_text(encoding="utf-8"))["cas"]}["R1"]
    sortie = {}
    for n, cir in cirs.items():
        if not cir.with_suffix(".raw").exists() or cir.with_suffix(".raw").stat().st_size == 0:
            continue
        cc = dict(c, cir=cir)
        m = l4a.mesure(cc)
        m.update(c5.mesure_sec(cir)); m.update(m5.conduction(cir))
        m.update(ipk_rampe=c5.ipk_rampe(cir), derive_vout_pct=derive(cir, n=130))
        e = {g: ecart(g, ref[g], m[g], ref["ipk_rampe"]) for g in GRANDEURS}
        pire = max(abs(v) for v in e.values())
        sortie[n] = dict(reglage=VARIANTES[n], duree_s=durees.get(cir.stem), ecarts_pct=e,
                         pire_pct=pire, conforme=pire <= 0.1, mesures=m)
        print(f"{n:7s} {VARIANTES[n]} | " + " ".join(f"{g} {v:+.3f}" for g, v in e.items())
              + f" | pire {pire:.3f} % -> {'OK' if pire <= 0.1 else 'HORS 0,1 %'} | {durees.get(cir.stem)} s")
    (ICI / "resultats_pas_5c2.json").write_text(json.dumps(sortie, indent=1, ensure_ascii=False, default=str),
                                                encoding="utf-8")


if __name__ == "__main__":
    main()
