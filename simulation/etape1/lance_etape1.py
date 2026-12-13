"""Étape 1 : bancs idéaux, convergence sur le pas et ablation.

Séquence imposée (sim-spice) : gendarme sur chaque netlist et sa fiche,
UN cas témoin seul et chronométré, contrôle de son point de fonctionnement,
estimation du lot, puis tous les autres cas en parallèle.

Configurations (5 points chacune) :
  - base       : fronts 1 ps, pas 20 ns, reltol 1e-5, diode N = 0,01 (fiches) ;
  - convergence: pas 20, 5, 2 ns × reltol 1e-5, 1e-6 ;
  - ablation   : diode N = 0,002 et 0,0005 (chute réduite), le reste en base ;
  - fronts10ns : l'ancien choix, gardé comme témoin de la cause, aux mêmes
                 pas (20, 10, 5, 2 ns) et reltol (1e-5, 1e-6).

Mesures : mesures_etape1.py. Sortie : etape1_resultats.json.
"""
import json
import pathlib
import sys
import time
import tomllib

ICI = pathlib.Path(__file__).resolve().parent
SKILLS = pathlib.Path(r"C:/Users/Nicolas/workspace_ccstheia/.claude/skills")
sys.path.insert(0, str(SKILLS / "sim-spice" / "scripts"))
from ngspice_run import lance, lance_parallele        # noqa: E402
import gendarme as gd                                    # noqa: E402

import gen_netlists                                      # noqa: E402
import mesures_etape1 as me                              # noqa: E402

TEMOIN = "R1_ser_15V_12V6"
BUDGET_S = 1800.0
ATT_ALL = json.loads((ICI / "etape1_attendu.json").read_text(encoding="utf-8"))
ATT = {p["nom"]: p for p in ATT_ALL["points"]}

CONFIGS = {"base": dict()}          # fiches : fronts 1 ps, pas 20 ns, reltol 1e-5
for pas in (20e-9, 5e-9, 2e-9):
    for rt in (1e-5, 1e-6):
        CONFIGS[f"pas{pas * 1e9:.0f}ns_rt{rt:g}"] = dict(pas_s=pas, reltol=rt)
for n in (0.002, 0.0005):          # ablation : chute de la diode réduite
    # N = 0,0005 : numériquement aberrant en DCM (courant négatif au repos),
    # exclu des conclusions sur ces points ; N = 0,002 suffit à isoler l'effet
    CONFIGS[f"diodeN{n:g}"] = dict(diode_n=n)
CONFIGS["fronts10ns"] = dict(t_front=10e-9)   # témoin de la cause (choix abandonné)
for pas in (20e-9, 10e-9, 5e-9, 2e-9):     # témoin : pas et reltol à fronts de 10 ns
    for rt in (1e-5, 1e-6):
        if (pas, rt) != (20e-9, 1e-5):
            CONFIGS[f"fronts10ns_pas{pas * 1e9:.0f}ns_rt{rt:g}"] = dict(t_front=10e-9, pas_s=pas, reltol=rt)


def fiche_de(nom):
    return tomllib.loads((ICI / f"banc_{nom}.toml").read_text(encoding="utf-8"))


def gendarme_ok(cirs):
    ko = []
    for cir in cirs:
        v = gd.avant_vol(cir.read_text(encoding="utf-8"), fiche_de(cir.stem),
                         source_mesure=str(pathlib.Path(__file__)))
        if v.refuse:
            ko.append(str(cir))
            print(v.rapport())
    return ko


def mesurer(cfg, cir, res):
    nom = cir.stem
    f = fiche_de(nom)
    c = f["conditions"]
    a = ATT[nom]
    m = me.mesure(res["raw"], c["vin_v"], c["vout_v"], a["r"], c["fsw_hz"],
                  c["duty"], ATT_ALL["ESR"])
    tol = f["mesurande"]["tolerance"]
    ref, dref = a["vout_formule"], a["delta_i_formule_A"]
    mode_ok = (m["ival"] > 1e-3) if a["mode"] == "CCM" else (abs(m["ival"]) < 1e-3)
    m.update(
        config=cfg, nom=nom, mode=a["mode"], duree_s=res["duree_s"],
        ecart_formule_pct=100 * (m["vout_moy"] - ref) / ref,
        ecart_exact_pct=100 * (m["vout_moy"] - a["vout_regime_exact"]) / a["vout_regime_exact"],
        ecart_delta_i_pct=100 * (m["delta_i"] - dref) / dref,
        ival_attendu=a["ic_ival_A"], mode_ok=bool(mode_ok),
        conforme=bool(abs(m["vout_moy"] - ref) / ref < tol
                      and abs(m["delta_i"] - dref) / dref < tol and mode_ok
                      and m["bilan_ok"]),
    )
    return m


def main():
    cirs = {cfg: gen_netlists.main("" if cfg == "base" else cfg, **kw)
            for cfg, kw in CONFIGS.items()}
    tous = [(cfg, c) for cfg, l in cirs.items() for c in l]
    ko = gendarme_ok([c for _, c in tous])
    if ko:
        raise SystemExit(f"gendarme : lancement refusé pour {ko}")
    print(f"gendarme : {len(tous)} netlists recevables")

    # 1. le témoin, seul et chronométré (base, R1)
    tem = next(c for c in cirs["base"] if c.stem == TEMOIN)
    t0 = time.time()
    r0 = lance(tem, tem.parent, timeout=int(BUDGET_S))
    t_seul = time.time() - t0
    if not r0["ok"]:
        raise SystemExit(f"témoin en échec : {r0['diagnostic']}")
    m0 = mesurer("base", tem, r0)
    print(f"témoin : {t_seul:.1f} s, Vout {m0['vout_moy']:.4f} V "
          f"({m0['ecart_formule_pct']:+.3f} % de la formule)")
    if abs(m0["ecart_formule_pct"]) > 10 or not m0["mode_ok"]:
        raise SystemExit("LE BANC NE SIMULE PAS CE QUI ÉTAIT VOULU. Lot non lancé.")
    resultats = [m0]

    # 2. le lot : coût estimé sur le témoin, pondéré par le nombre de pas
    reste = [(cfg, c) for cfg, c in tous if c != tem]
    poids = sum(20e-9 / CONFIGS[cfg].get("pas_s", 20e-9) for cfg, _ in reste)
    est = t_seul * poids / 16
    print(f"estimation du lot : {est:.0f} s pour {len(reste)} cas sur 16 cœurs")
    if est > BUDGET_S:
        raise SystemExit("au-delà du budget : réduire les cas d'abord")
    rs = lance_parallele([{"netlist": c, "dossier": c.parent,
                           "timeout": int(BUDGET_S)} for _, c in reste])
    for (cfg, c), r in zip(reste, rs):
        if not r["ok"]:
            print(f"ÉCHEC {cfg} {c.stem} : {r['diagnostic']}")
            continue
        resultats.append(mesurer(cfg, c, r))

    (ICI / "etape1_resultats.json").write_text(
        json.dumps(resultats, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(resultats)} cas mesurés")


if __name__ == "__main__":
    main()
