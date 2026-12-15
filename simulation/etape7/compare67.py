"""Étape 7 : tableau comparatif, correcteurs réglés en R1 (étape 6) contre R2 (étape 7)."""
import json
import pathlib

ICI = pathlib.Path(__file__).resolve().parent
R6 = json.loads((ICI.parent / "etape6" / "etape6_resultats.json").read_text(encoding="utf-8"))
R7 = json.loads((ICI / "etape7_resultats.json").read_text(encoding="utf-8"))
ST = json.loads((ICI / "stabilite_vmc.json").read_text(encoding="utf-8"))
POINTS = ("R1", "R2", "coin", "ser25_12V6", "par11_6V3", "par25_6V3", "front_ccm", "front_dcm")


def cle(r, sc):
    if r is None or sc not in r:
        return None
    m = r[sc]
    if sc in ("charge", "vin"):
        e1, e2 = m["echelon1"], m["echelon2"]
        return dict(e1=e1["ecart_max_pct"], e2=e2["ecart_max_pct"], t1=e1["t_etab_ms"], t2=e2["t_etab_ms"],
                    et=e1["etabli"] and e2["etabli"], trip=m["n_trip"], ipk=m["ipk_max"])
    if sc == "demarrage":
        return dict(t99=m["t99_ms"], dep=m["depassement_pct"], trip=m["n_trip"], ipk=m["ipk_max"])
    return dict(dep=m["depassement_pct"], atteinte=m["crete_atteinte"], statut=m["statut"],
                trip=m["n_trip"], ipk=m["ipk_max"])


def main():
    out = {}
    for mode in ("vmc", "pcmc"):
        for p in POINTS:
            k = f"{mode}_{p}"
            out[k] = {sc: dict(R1=cle(R6.get(k), sc), R2=cle(R7.get(k), sc))
                      for sc in ("charge", "vin", "demarrage", "vide")}
            if mode == "vmc":
                out[k]["stabilite_R2"] = ST[p]
    (ICI / "comparaison_R1_R2.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    for k, v in out.items():
        for sc in ("charge", "vin", "demarrage", "vide"):
            a, b = v[sc]["R1"], v[sc]["R2"]
            f = (lambda d: "—" if d is None else " ".join(
                f"{x}={y:.2f}" if isinstance(y, float) else f"{x}={y}" for x, y in d.items()))
            print(f"{k:16s} {sc:9s} R1: {f(a)}\n{'':26s} R2: {f(b)}")


if __name__ == "__main__":
    main()
