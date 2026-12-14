"""Étape 6 : scénarios « à vide » interrompus par un blocage de ngspice.

Le blocage survient quand le découpage s'éteint (D → 0) : temps figé ou pas
quasi nul (garde_blocage.py). Tout ce qui précède est un calcul normal :
même journal, mêmes tolérances. On garde donc la partie calculée, jusqu'au
dernier instant avant le blocage, rééchantillonnée à 0,5 µs comme les autres
cas, dans vide_partiel.npz (jamais vide.npz : le résultat est marqué
« interrompu »). Puis le .raw est effacé, comme pour un cas complet.

Ce qu'on en tire : la crête de vC après la perte de charge. Elle est
« atteinte » si vC n'a plus monté de plus de 0,05 % de la consigne sur la
dernière milliseconde calculée ; sinon c'est une borne basse.
"""
import json
import pathlib
import sys

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import gen_etape6 as g6  # noqa: E402
import ngspice_run as nr  # noqa: E402
from reprise_raw import entete  # noqa: E402

DT = 0.5e-6


def extrait(c):
    raw = c["cir"].with_suffix(".raw")
    journal = c["cir"].with_suffix(".log").read_text(encoding="utf-8", errors="replace")
    erreurs, _ = nr._analyse_journal(journal)
    erreurs = [e for e in erreurs if "code" not in e]
    if erreurs:
        return dict(ok=False, diagnostic=" ; ".join(erreurs))
    k, nv, n, noms = entete(raw)
    x = np.memmap(raw, dtype="<f8", mode="r", offset=k, shape=(n, nv))
    t = np.array(x[: n - 1, 0])
    fin = int(np.searchsorted(t, t[-1]))          # premier point à l'instant figé
    t = t[: fin + 1]
    tg = np.arange(0.0, t[-1], DT)
    y = {nm[2:-1]: np.interp(tg, t, np.array(x[: fin + 1, i])) for i, nm in enumerate(noms) if nm != "time"}
    del x
    v = y["nesr"]
    cible = c["b"]["vout"]
    i_pk = int(np.argmax(v))
    der = tg >= tg[-1] - 1e-3
    montee = float(v[der][-1] - v[der][0]) / cible * 100
    resume = dict(interrompu=True, t_blocage=float(t[-1]), vout_max=float(v.max()), t_crete=float(tg[i_pk]),
                  depassement_pct=float((v.max() / cible - 1) * 100), montee_derniere_ms_pct=montee,
                  crete_atteinte=bool(montee < 0.05), uh_fin=float(y["uh"][-1]),
                  ipk_max=float(y["ph"].max()), n_trip=int(np.sum(np.diff((y["vtr"] > 0.5).astype(int)) > 0)))
    np.savez_compressed(c["cir"].parent / "vide_partiel.npz", t=tg, **y, resume=json.dumps(resume))
    raw.unlink()
    return dict(ok=True, **resume)


def main():
    out = {}
    f = ICI / "vide_partiel.json"
    if f.exists():
        out = json.loads(f.read_text(encoding="utf-8"))
    for c in g6.cas():
        if c["sc"] != "vide" or c["cir"].with_suffix(".npz").exists():
            continue
        raw = c["cir"].with_suffix(".raw")
        if not raw.exists() or not c["cir"].with_suffix(".log").exists():
            continue
        if "Total elapsed" in c["cir"].with_suffix(".log").read_text(encoding="utf-8", errors="replace"):
            continue                                   # cas fini : relève de reprise_raw.py
        r = extrait(c)
        out[f"{c['mode']}_{c['point']}"] = r
        print(c["mode"], c["point"], json.dumps(r, ensure_ascii=False), flush=True)
    f.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
