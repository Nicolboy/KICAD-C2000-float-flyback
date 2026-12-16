"""Consigne bridée à 80 % (8,1 A, sous la protection de 8,43 A) : le défaut franc
ne doit pas se déclencher en marche normale.

Netlists de l'étape 7 reprises telles quelles (PCMC, correcteurs R2, rampe
idéale) ; seule la borne haute de d_ref passe de 1 à BRIDE, dans la saturation
et dans l'anti-emballement.
"""
import json, pathlib, sys
ICI = pathlib.Path(__file__).resolve().parent
E7 = ICI.parent / "etape7"
sys.path.insert(0, str(ICI.parent / "etape6"))
import lance_etape6 as l6      # noqa: E402
BRIDE = 0.8
CAS = [("coin", "demarrage"), ("coin", "vin"), ("par11_6V3", "vin")]


def main():
    cs = []
    for pt, sc in CAS:
        o = E7 / "runs" / f"pcmc_{pt}"
        d = ICI / "runs" / f"bride_{pt}"; d.mkdir(parents=True, exist_ok=True)
        t = (o / f"{sc}.cir").read_text(encoding="utf-8")
        for a, b in (("* v(eh), 0), 1)", f"* v(eh), 0), {BRIDE})"), ("min(max(v(um), 0), 1)", f"min(max(v(um), 0), {BRIDE})")):
            assert t.count(a) == 1, (pt, sc, a, t.count(a))
            t = t.replace(a, b)
        f = (o / f"banc_{sc}.toml").read_text(encoding="utf-8")
        assert f.count("0 ≤ d_ref ≤ 1") == 1
        c = dict(mode="pcmc", point=pt, sc=sc, dossier=d, cir=d / f"{sc}.cir", fiche=d / f"banc_{sc}.toml")
        c["cir"].write_text(t, encoding="utf-8")
        c["fiche"].write_text(f.replace("0 ≤ d_ref ≤ 1", f"0 ≤ d_ref ≤ {BRIDE}"), encoding="utf-8")
        l6.gendarme(c); cs.append(c)
    r = l6.lot(cs)
    (ICI / "bride.json").write_text(json.dumps({" ".join(k): v for k, v in r.items()}, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
