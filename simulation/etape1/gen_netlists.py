"""Écrit une netlist ngspice par fiche banc_<point>.toml (étape 1).

Banc idéal du plan §7 : interrupteur et diode idéaux, flyback 1:1 à k = 1,
Cout et son ESR, charge R, Vin raide. Conditions initiales = régime établi
exact du banc (etape1_attendu.json), via ic= sur L1 et C1, avec uic (pas de
modèle encapsulé : le refus D1 ne s'applique pas).

Orientation : L1 vin -> np (point côté vin), L2 0 -> ns (point côté 0).
Pendant la conduction, V(ns) = -Vin et D1 bloque ; à l'ouverture, V(ns)
monte à Vout et D1 conduit. Courant magnétisant : im = I(L1) + I(L2).

Commande : fronts de 1 ps (concepteur, 2026-12-13). La grille franchit
Vt = 0,5 V à mi-front, soit à 0,5 ps des points de rupture de la source :
l'instant de commutation est donc posé par le calcul, pas arrondi au pas.
Avec des fronts de 10 ns, il tombait entre deux points de rupture et
ngspice le plaçait au pas près (0,1 à 0,9 ns d'erreur, variable dans le
temps, qui relançait la résonance LC). PW = D·T - t_front pour que la
conduction vaille exactement D·T.

Diode quasi idéale : modèle D à N = 0,01 et RS = 1 mΩ. Sa chute est de
10 à 15 mV au pic, soit 0,07 à 0,14 % de Vout, mesurée et attribuée par
ablation (lance_etape1.py).
"""
import json
import pathlib
import tomllib

ICI = pathlib.Path(__file__).resolve().parent
A = {p["nom"]: p for p in json.loads(
    (ICI / "etape1_attendu.json").read_text(encoding="utf-8"))["points"]}
ATT = json.loads((ICI / "etape1_attendu.json").read_text(encoding="utf-8"))

T_FRONT = 1e-12
N_FEN = 200             # périodes enregistrées en fin de run (.tran tstart)


def netlist(fiche: pathlib.Path, pas_s=None, reltol=None, diode_n=0.01, t_front=T_FRONT) -> str:
    f = tomllib.loads(fiche.read_text(encoding="utf-8"))
    c = f["conditions"]
    nom = fiche.stem.removeprefix("banc_")
    a = A[nom]
    T = 1 / c["fsw_hz"]
    pw = c["duty"] * T - t_front
    tstop = c["fenetre_s"]
    tstart = tstop - N_FEN * T
    pas = pas_s or c["pas_max_s"]
    rt = reltol or c["reltol"]
    esr = ATT["ESR"]
    return f"""* etape 1 : flyback 1:1 ideal, boucle ouverte -- {nom}
* fiche : {fiche.name} ; mode {f['montage']['mode']} ; D = {c['duty']:.6f}
V1  vin 0 DC {c['vin_v']}
Vg  g 0 PULSE(0 1 0 {t_front:g} {t_front:g} {pw:.9e} {T:.6e})
S1  np 0 g 0 SWM
L1  vin np 10u ic={a['ic_ival_A']:.6f}
L2  0 ns 10u ic=0
K1  L1 L2 1
D1  ns nout DID
Rc  nout nesr {esr:g}
C1  nesr 0 660u ic={a['ic_vc_V']:.6f}
Rl  nout 0 {a['r']:g}
.model SWM SW(Ron=1m Roff=1meg Vt=0.5 Vh=0)
.model DID D(IS=1e-14 N={diode_n:g} RS=1m)
.options reltol={rt:g} plotwinsize=0
.tran {pas:g} {tstop:g} {tstart:.9g} {pas:g} uic
.save v(nout) v(ns) v(np) v(nesr) i(L1) i(L2) i(V1)
.end
"""


def main(sous_dossier="", **kw):
    out = []
    for fiche in sorted(ICI.glob("banc_*.toml")):
        nom = fiche.stem.removeprefix("banc_")
        d = ICI / "runs" / nom / sous_dossier
        d.mkdir(parents=True, exist_ok=True)
        cir = d / f"{nom}.cir"
        cir.write_text(netlist(fiche, **kw), encoding="utf-8")
        out.append(cir)
        print("écrit", cir.relative_to(ICI))
    return out


if __name__ == "__main__":
    main()
