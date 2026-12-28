"""Démarrage filament chaud : boucle fermée (correcteur R2, consigne bornée à 8,1 A), vraie chaîne de protection, self saturable.
Sans les parasites de la carte : ils jouent en nanosecondes (étude du pic), le démarrage en millisecondes. python demarre.py cas..."""
import json, sys, time; from banc8 import *; from ltspice_run import lance_lot; from simcommun import lire
import chrono
d = ICI / "runs/demarre"; d.mkdir(parents=True, exist_ok=True); n = Cuivre(False).n
base = dict(vout=12.6, r=8.4, im0=0., iin0=0., vc0=0., parasites=False, pas=5e-9, t0=0.)
CAS = {"15V": dict(vin=15., boucle=(5e-3, .8)), "11V": dict(vin=11., boucle=(5e-3, .8)), "11V_pire": dict(vin=11., boucle=(5e-3, .8), cas="max", sat="bas", l=.8), "25V_pire": dict(vin=25., boucle=(5e-3, .8), cas="max", sat="bas", l=.8),
       "11V_sans_bride": dict(vin=11., boucle=(5e-3, 1.)), "11V_froid": dict(vin=11., boucle=(5e-3, .8), r=1.4)}
CHOIX = [a for a in sys.argv[1:] if a != "mesure"] or list(CAS)


def main(fin=8e-3):
    cirs = []
    for k in CHOIX:
        p = d / f"{k}.cir"; p.write_text(netlist("démarrage " + k, fin=fin, save=f"v({n('C3.1')}) v({n('Q2.3')}) v(T1_3) v(T1_2) i(Lm) i(Vsh) v(isns) v(npreocp) v(fault) v(ic) v(ref) v(cons) v(drv)", **{**base, **CAS[k]}), encoding="utf-8"); cirs.append(p)
    t0 = time.time(); r = lance_lot(cirs, procs=4, delai=1800); dt = time.time() - t0; chrono.calcul(f"{len(cirs)} démarrages", dt); print(f"{dt:.0f} s")
    for k in r:
        if not r[k]["ok"]: print(k, "ECHEC", r[k]["diagnostic"][:300])


if __name__ == "__main__" and "mesure" not in sys.argv: main(float(__import__("os").environ.get("FIN", 8e-3)))
