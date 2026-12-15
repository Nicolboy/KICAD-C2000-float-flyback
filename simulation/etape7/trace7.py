"""Étape 7 : trajectoire complète de l'établissement de la VMC réglée en R2.

L'établissement n'enregistre que sa dernière période : il ne dit pas si la
boucle est stable. On refait les 8 établissements VMC (même netlist, même
fenêtre de 24 ms, mêmes conditions initiales, celles du modèle de l'étape 0)
en enregistrant depuis t = 0 les signaux des scénarios (vC, crête par cycle,
commande, déclenchements). Sortie : runs/vmc_<point>/trace.npz.
"""
import re

import cadre7  # noqa: F401
import gen_etape6 as g6
import lance_etape6 as l6


def cas():
    l = []
    for c in g6.cas():
        if c["mode"] != "vmc" or c["sc"] != "etab":
            continue
        b = c["b"]
        n = round(g6.FEN["vmc"]["etab"] / g6.T)
        t = g6.entete(g6.tran(g6.base(b), n * g6.T, 0.0, g6.SAVE), f"vmc {b['point']} trace")
        cir = c["dossier"] / "trace.cir"
        fiche = c["dossier"] / "banc_trace.toml"
        cir.write_text(t, encoding="utf-8")
        fen = float(re.search(r"^\.tran \S+ (\S+)", t, re.M).group(1))
        fiche.write_text(g6.fiche(b, "etab", fen), encoding="utf-8")
        d = dict(c, sc="trace", cir=cir, fiche=fiche)
        l6.gendarme(d)
        l.append(d)
    return l


if __name__ == "__main__":
    cs = [c for c in cas() if not c["cir"].with_suffix(".npz").exists()]
    l6.log(f"trajectoires VMC : {len(cs)} cas sur {l6.PROCS} processus")
    r = l6.lot(cs)
    l6.log(f"trajectoires terminées : {sum(v['ok'] for v in r.values())}/{len(r)} OK")
