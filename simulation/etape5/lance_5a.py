"""Étape 5a : la netlist 4a « fuite » telle quelle, sous LTspice.

But : séparer l'effet du changement de moteur (ngspice -> LTspice) de celui
des modèles constructeur, qui arrivent en 5b. Seules deux lignes changent
dans la netlist : le titre, et rien d'autre côté circuit.

Mesures : exactement celles de la 4a (lance_etape4a.mesure), sur les mêmes
130 dernières périodes. Comparaison contre etape4a_resultats.json avec les
tolérances de etape5_attendu.json (5a).

Usage : python lance_5a.py [--mesure]
Sortie : resultats_5a.json
"""
import functools
import json
import pathlib
import re
import sys
import time
import tomllib

ICI = pathlib.Path(__file__).resolve().parent
QUATRE_A = ICI.parent / "etape4a"
SKILLS = pathlib.Path(r"C:/Users/Nicolas/workspace_ccstheia/.claude/skills")
sys.path.insert(0, str(SKILLS / "sim-spice" / "scripts"))
sys.path.insert(0, str(SKILLS / "sim-commun"))
sys.path.insert(0, str(QUATRE_A))
from ltspice_run import lance as lance_lt, lance_lot   # noqa: E402
from ngspice_run import lance_parallele               # noqa: E402
import gendarme as gd                                  # noqa: E402
import lance_etape4a as l4a                            # noqa: E402

print = functools.partial(print, flush=True)
POINTS = ["R1", "R2", "par_11V_6V3", "ser_25V_12V6"]
TEMOIN = "R1"
ATT5 = json.loads((ICI / "etape5_attendu.json").read_text())
TOL = ATT5["tolerances"]["5a"]


def prepare():
    cas = []
    for p in POINTS:
        nom = f"{p}_fuite"
        src = QUATRE_A / "runs" / nom / f"{nom}.cir"
        d = ICI / "runs" / f"5a_{p}"
        d.mkdir(parents=True, exist_ok=True)
        txt = src.read_text(encoding="utf-8").splitlines()
        assert txt[0].startswith("*")
        vc = next(re.search(r"ic=(\S+)", l).group(1) for l in txt if l.startswith("C1 "))
        out = []
        for l in txt:
            if l.startswith(".tran"):
                l = re.sub(r"\s+uic\b", "", l)
                out.append(f".ic v(nesr)={vc} v(jcl)=0 v(jsw)=0 v(jsr)=0")
            out.append(l)
        cirs = {}
        for mot in ("ng", "lt"):
            out[0] = (f"* Étape 5a, {p} : netlist 4a « fuite », sans uic (.ic), moteur "
                      + ("ngspice" if mot == "ng" else "LTspice"))
            cirs[mot] = d / f"5a_{p}_{mot}.cir"
            cirs[mot].write_text("\n".join(out) + "\n", encoding="utf-8")
        fiche = (QUATRE_A / f"banc_{nom}.toml").read_text(encoding="utf-8")
        fiche = fiche.replace(
            "# FICHE DE BANC — étape 4a",
            "# FICHE DE BANC — étape 5a (netlist 4a sous LTspice), reprise de l'étape 4a")
        (d / "banc.toml").write_text(fiche, encoding="utf-8")
        for mot, cir in cirs.items():
            cas.append(dict(boucle=nom, point=p, ajout="fuite", cir=cir, moteur=mot,
                            fiche=d / "banc.toml"))
    return cas


def simule(cas):
    for c in cas:
        v = gd.avant_vol(c["cir"].read_text(encoding="utf-8"),
                         tomllib.loads(c["fiche"].read_text(encoding="utf-8")))
        if v.refuse:
            print(v.rapport())
            raise SystemExit("refus du gendarme")
    tem = next(c for c in cas if c["point"] == TEMOIN and c["moteur"] == "lt")
    t0 = time.time()
    r = lance_lt(tem["cir"], delai=1800)
    dt_tem = time.time() - t0
    if not r["ok"]:
        raise SystemExit(f"témoin en échec : {r['diagnostic']}")
    m = l4a.mesure(tem)
    print(f"témoin {TEMOIN} LTspice : {dt_tem:.0f} s ; Ipk {m['ipk']:.3f} A, "
          f"fuite {m['f_fuite'] / 1e6:.3f} MHz")
    lt = [c for c in cas if c["moteur"] == "lt" and c is not tem]
    ng = [c for c in cas if c["moteur"] == "ng"]
    t0 = time.time()
    res = lance_lot([c["cir"] for c in lt], delai=1800)
    rng = lance_parallele([{"netlist": c["cir"], "dossier": c["cir"].parent, "timeout": 3600}
                           for c in ng])
    dt_lot = time.time() - t0
    ech = [k for k, v in res.items() if not v["ok"]] + [
        c["cir"].stem for c, v in zip(ng, rng) if not v["ok"]]
    print(f"lot : {len(lt) + len(ng)} cas en {dt_lot:.0f} s, {len(ech)} échecs")
    if ech:
        raise SystemExit("lot incomplet : " + ", ".join(ech))
    return dt_tem, dt_lot


def compare(m, ref):
    lignes, ok = [], True
    for k, tol in (("vout", TOL["moyennes_pct"]), ("p_clamp", TOL["moyennes_pct"] * 5),
                   ("ipk", TOL["ipk_pct"]), ("vds_max", TOL["vds_crete_pct"]),
                   ("f_fuite", TOL["f_fuite_pct"]), ("v_on_moy", TOL["vds_crete_pct"])):
        e = 100 * (m[k] / ref[k] - 1)
        bon = abs(e) <= tol
        ok &= bon
        lignes.append(f"{k} {m[k]:.4g} / {ref[k]:.4g} ({e:+.2f} %, tol {tol} %)"
                      + ("" if bon else " HORS"))
    return ok, lignes


def main():
    cas = prepare()
    dt = (None, None) if "--mesure" in sys.argv else simule(cas)
    ref = {c["point"]: c for c in json.loads(
        (QUATRE_A / "etape4a_resultats.json").read_text())["cas"] if c["ajout"] == "fuite"}
    sortie = []
    mes = {(c["point"], c["moteur"]): l4a.mesure(c) for c in cas}
    for p in POINTS:
        lt, ng = mes[(p, "lt")], mes[(p, "ng")]
        ok1, l1 = compare(lt, ng)
        ok2, l2 = compare(ng, ref[p])
        sortie.append(dict(point=p, lt=lt, ng=ng, moteur_conforme=ok1, demarrage_conforme=ok2))
        print(f"{p:13s} MOTEUR (LTspice / ngspice) {'CONFORME' if ok1 else 'NON CONFORME'} : " + " ; ".join(l1))
        print(f"{'':13s} DÉMARRAGE (ngspice .ic / 4a uic) {'CONFORME' if ok2 else 'NON CONFORME'} : " + " ; ".join(l2))
    (ICI / "resultats_5a.json").write_text(json.dumps(dict(
        date=time.strftime("%Y-%m-%d"), duree_temoin_s=dt[0], duree_lot_s=dt[1],
        cas=sortie), indent=1, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
