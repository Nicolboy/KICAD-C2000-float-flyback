"""Court-circuit franc au connecteur Out1 (5 mΩ, 20 nH, en 0,1 µs). python court.py [mesure]"""
import json, sys, time; from banc8 import *; from ltspice_run import lance_lot; from simcommun import lire
import chrono
d = ICI / "runs/court"; d.mkdir(parents=True, exist_ok=True); u = Cuivre(True); n = u.n
BR = SOMME * 8.1; TC = 21e-6                            # consigne bridée à 80 % (8,1 A) ; court-circuit au milieu du 5e cycle
R1 = dict(vin=15., vout=12.6, r=8.4, im0=1.07, iin0=1.3, cons="0.55"); V25 = dict(vin=25., vout=12.6, r=8.4, im0=.16, iin0=.78, cons="0.505"); V11 = dict(vin=11., vout=12.6, r=8.4, im0=1.75, iin0=1.75, cons="0.593")
monte = lambda c: f"{c}+({BR:.4g}-{c})*u(time-{TC})"
pire = dict(cas="max", sat="bas", l=.8)
BRIDE = {"25V": {**V25, "cons": monte("0.505")}, "15V": {**R1, "cons": monte("0.55")}, "11V": {**V11, "cons": monte("0.593")}}     # la boucle a déjà monté la consigne à la bride
SEUIL = {"": .926966, "_seuil_bas": .926966 * 7.95 / 8.43, "_seuil_haut": .926966 * 8.91 / 8.43}                                # dispersion : doc/justification-protection-courant.md
CAS = {f"{v}_bride{s}": {**q, "seuil": x} for s, x in SEUIL.items() for v, q in BRIDE.items()}
CAS |= {
    "15V_bride_diode": {**BRIDE["15V"], "vf": .8},                                             # U12 sans alimentation : la diode de Q2 conduit seule
    "25V_bride_franc": {**BRIDE["25V"], "rsc": 1e-3},                                          # court-circuit de 1 mΩ au lieu de 5
    "25V_bride_cable": {**BRIDE["25V"], "rsc": 15e-3, "lsc": .5e-6},                             # court-circuit au bout de 0,5 m de câble de 1,5 mm²
    "demarre_25V": {**V25, "cons": f"{BR:.4g}", "im0": 0., "iin0": 0., "vc0": 0., "court": 0.},   # démarrage sur un court-circuit déjà présent
    "demarre_25V_pire": {**V25, **pire, "seuil": SEUIL["_seuil_haut"], "cons": f"{BR:.4g}", "im0": 0., "iin0": 0., "vc0": 0., "court": 0.},
    "25V_bride_amorti": {**BRIDE["25V"], "snub": (22, 1e-9)}, "15V_bride_amorti": {**BRIDE["15V"], "snub": (22, 1e-9)},
    "sans_prot": {**R1, "protege": False, "dmax": .4577}, "sans_prot_lineaire": {**R1, "protege": False, "dmax": .4577, "sat": None}}
FIN = {k: 160e-6 for k in CAS}; FIN.update({k: 300e-6 for k in CAS if k[:3] in ("11V", "15V")}); FIN.update({k: 61e-6 for k in CAS if k.startswith("demarre")})


FIN["11V_bride"] = 1e-3                                                                   # prolongé : la crête montait encore à 300 µs
CHOIX = [a for a in sys.argv[1:] if a != "mesure"]


def main():
    cirs = []
    for k, q in CAS.items():
        if CHOIX and k not in CHOIX: continue
        q = {"court": TC, "rbf": True, **q}; sv = defaut(n, 1, q.get("protege", True)) + f" v({n('Q5.2')}) v({n('Q5.3')}) v({n('R25.1')}) v({n('R25.2')}) v({n('D1.1')}) v({n('D1.2')})"
        p = d / f"{k}.cir"; p.write_text(netlist("court-circuit " + k, fin=FIN.get(k, 46e-6), pas=.5e-9, save=sv, **q), encoding="utf-8"); cirs.append(p)
    t0 = time.time(); r = lance_lot(cirs, procs=int(__import__('os').environ.get('PROCS', 4)), delai=500); dt = time.time() - t0; chrono.calcul(f"{len(cirs)} courts-circuits", dt); print(f"{dt:.0f} s")
    for k in r:
        if not r[k]["ok"]: print(k, "ECHEC", r[k]["diagnostic"][:300])


def charge(k):
    w = lire(d / f"{k}.raw"); t = np.asarray(w.x, float); return t, lambda q: np.asarray(w.trace(q), float), lambda a: np.asarray(w.trace(f"v({n(a)})"), float)


def mesure():
    out = {}
    for k, q in CAS.items():
        if CHOIX and k not in CHOIX: continue
        t, f, v = charge(k); tc = q.get("court", TC); m = t > tc; il, im, ich, sh = f("i(Vl1)"), f("i(Lm)"), f("i(Lcc)"), f("i(Vsh)"); front = lambda y, a=.5: t[1:][(y[1:] > a) & (y[:-1] <= a)]
        b = out[k] = {"Ipk avant (A)": round(il[(t > tc - T) & (t < tc)].max(), 2) if tc else 0, "Ipk T1 (A)": round(il[m].max(), 2), "I magnétisant max (A)": round(im[m].max(), 2), "I shunt max (A)": round(sh[m].max(), 2)}
        if q.get("protege", True):
            o = front(1 - f("v(npreocp)")); o = o[o > tc]; z = front(f("v(fault)")); b["dépassements (µs après)"] = [round(float(x - tc) * 1e6, 2) for x in o]; b["défaut franc (µs après)"] = round(float(z[0] - tc) * 1e6, 2) if len(z) else None
            if len(z): m2 = t > z[0] + 300e-9; b["Q1 conduit après le défaut"] = bool((f("v(drv)")[m2] > .5).any())
        fin = t > t[-1] - 5 * T; b["fin de fenêtre : crête magnétisante, I moyen de sortie (A)"] = [round(float(im[fin].max()), 2), round(float(np.trapezoid(ich[fin], t[fin]) / np.ptp(t[fin])), 2)]
        q5 = (v("Q5.2") - v("Q5.3")) * (ich); p25 = 10e-3 * ich ** 2; b["I court-circuit max (A)"] = round(ich[m].max(), 0); b["durée > 100 A (µs)"] = round(float(np.trapezoid((ich > 100).astype(float), t)) * 1e6, 1)
        b["énergie Q5 (mJ)"] = round(float(np.trapezoid(q5[m], t[m])) * 1e3, 1); b["énergie R25 (mJ)"] = round(float(np.trapezoid(p25[m], t[m])) * 1e3, 1); b["I2t (A2s)"] = round(float(np.trapezoid(ich[m] ** 2, t[m])), 2); b["Vds Q5 max (V)"] = round((v("Q5.2") - v("Q5.3"))[m].max(), 1)
        b["Vds Q1 max (V)"] = round((v("Q1.2") - v("Q1.3"))[m].max(), 1); b["Vds Q2 max (V)"] = round((v("Q2.2") - v("Q2.3"))[m].max(), 1); print(k, json.dumps(b, ensure_ascii=False))
    F = ICI / "court.json"; out = {**(json.loads(F.read_text(encoding="utf-8")) if F.exists() else {}), **out}; F.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    if "mesure" not in sys.argv: main()
    mesure()
