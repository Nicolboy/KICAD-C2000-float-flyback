"""Chronomètre des étapes : python chrono.py "nom de l'étape" (ferme la précédente), python chrono.py --fin, python chrono.py (tableau)."""
import datetime as D, json, pathlib, sys
F = pathlib.Path(__file__).resolve().parent / "chrono.json"
j = json.loads(F.read_text(encoding="utf-8")) if F.exists() else {"etapes": [], "calculs": []}
N = lambda: D.datetime.now().astimezone().isoformat(timespec="seconds")


def calcul(nom, s):
    """Ajoute un temps de calcul (s) à l'étape en cours ; appelé par les scripts de simulation."""
    k = json.loads(F.read_text(encoding="utf-8")); k["calculs"].append(dict(etape=k["etapes"][-1]["nom"], nom=nom, s=round(s, 1))); F.write_text(json.dumps(k, ensure_ascii=False, indent=1), encoding="utf-8")


def tableau():
    f = D.datetime.fromisoformat; T = 0
    for e in j["etapes"]:
        d = (f(e.get("fin") or N()) - f(e["debut"])).total_seconds(); T += d; c = sum(x["s"] for x in j["calculs"] if x["etape"] == e["nom"])
        print(f"{e['nom']:55s} {d/60:7.1f} min   dont calcul {c/60:6.1f} min" + ("" if e.get("fin") else "   (en cours)"))
    print(f"{'Total':55s} {T/60:7.1f} min")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a:
        if j["etapes"] and not j["etapes"][-1].get("fin"): j["etapes"][-1]["fin"] = N()
        if a[0] != "--fin": j["etapes"].append(dict(nom=a[0], debut=N() if len(a) < 2 else a[1]))
        F.write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding="utf-8")
    tableau()
