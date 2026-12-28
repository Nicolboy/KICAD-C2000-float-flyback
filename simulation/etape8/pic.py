"""Pic de courant à l'allumage de Q1 face aux seuils, en marche normale. python pic.py [mesure]
Marge en temps : le pic est masqué 0,42 µs. Marge en niveau : ISNS_AMP contre 0,927 V (défaut), SOMME_REG contre I_CONSIGNE (coupure trop tôt)."""
import json, sys, time; from banc8 import *; from ltspice_run import lance_lot; from simcommun import lire
import chrono
from scipy.signal import lfilter
d = ICI / "runs/pic"; d.mkdir(parents=True, exist_ok=True); u = Cuivre(True); n = u.n
R1 = dict(vin=15., vout=12.6, r=8.4, im0=1.07, iin0=1.3, cons="0.55"); V25 = dict(vin=25., vout=12.6, r=8.4, im0=.16, iin0=.78, cons="0.505"); V11 = dict(vin=11., vout=12.6, r=8.4, im0=1.75, iin0=1.75, cons="0.593"); P25 = dict(vin=25., vout=6.3, r=2.1, im0=2.2, iin0=.8, cons="0.505")
F27, SN = dict(r27=470), dict(snub=(22, 1e-9))
CAS = {"11V": V11, "15V": R1, "25V": V25, "25V_6V3": P25, "25V_6V3_sans_cuivre": {**P25, "parasites": False}, "25V_6V3_shunt_0": {**P25, "lsh": 0}, "25V_6V3_shunt_1nH": {**P25, "lsh": 1e-9}, "25V_6V3_shunt_2nH": {**P25, "lsh": 2e-9}, "25V_6V3_shunt_5nH": {**P25, "lsh": 5e-9},
       "25V_6V3_filtre": {**P25, **F27}, "25V_6V3_amorti": {**P25, **SN}, "25V_6V3_filtre_amorti": {**P25, **F27, **SN}, "25V_6V3_2nH_filtre_amorti": {**P25, **F27, **SN, "lsh": 2e-9}, "15V_filtre_amorti": {**R1, **F27, **SN}, "11V_filtre_amorti": {**V11, **F27, **SN}, "11V_amorti": {**V11, **SN}, "15V_amorti": {**R1, **SN}, "25V_amorti": {**V25, **SN}}
CHOIX = [a for a in sys.argv[1:] if a != "mesure"] or list(CAS)
N = 16


def main():
    cirs = []
    for k, q in CAS.items():
        if k not in CHOIX: continue
        m = Cuivre(q.get("parasites", True)).n; sv = " ".join(dict.fromkeys((defaut(m) + f" v({m('U14.3')}) v({m('R28.2')})").replace("v(0)", "").split()))
        p = d / f"{k}.cir"; p.write_text(netlist("pic " + k, fin=N * T, pas=.25e-9, save=sv, **q), encoding="utf-8"); cirs.append(p)
    t0 = time.time(); r = lance_lot(cirs, procs=4, delai=300); dt = time.time() - t0; chrono.calcul("15 pics d'allumage", dt); print(f"{dt:.0f} s"); [print(k, r[k]["diagnostic"][:300]) for k in r if not r[k]["ok"]]


def p_rc(t, f, m, R, C, dt=.5e-9):                                                       # courant du RC recalculé d'après la tension de Q2, moyenne sur 8 cycles
    x = np.arange((N - 9) * T, N * T, dt); v = np.interp(x, t, f(f"v({m('Q2.2')})") - f(f"v({m('Q2.3')})")); a = 1 - np.exp(-dt / R / C); i = (v - lfilter([0, a], [1, a - 1], v)) / R; k = x >= (N - 8) * T; return float(R * (i[k] ** 2).mean())


def mesure():
    out = {}
    for k, q in CAS.items():
        w = lire(d / f"{k}.raw"); t = np.asarray(w.x, float); f = lambda x: np.asarray(w.trace(x), float); c = (N - 2) * T + .5e-6; x = (t - c) * 1e6; sh, isn, som, con, leb, drv = f("i(Vsh)"), f("v(isns)"), f("v(som)"), f("v(cons)"), f("v(lebl)"), f("v(drv)")
        cyc = (x > 0) & (x < 4.9); on = x[cyc & (drv > .5)]
        if not len(on): out[k] = {"verrouillé en défaut en marche normale": bool(f("v(fault)")[-1] > .5), "à (µs)": round(float(t[np.argmax(f("v(fault)") > .5)]) * 1e6, 1)}; print(k, out[k]); continue
        m = cyc & (leb < .5) & (x < 1); ap = cyc & (leb > .5) & (x < on[-1] - .15); b = out[k] = {}
        b["conduction (µs)"] = round(float(on[-1] - on[0]), 3); b["pic du shunt, masqué (A)"] = round(float(sh[m].max()), 2); b["pic vu par l'ampli, masqué (A)"] = round(float(isn[m].max() / .11), 2); b["vraie rampe à 0,42 µs (A)"] = round(float(np.interp(.42, x, f("i(Lm)"))), 2)
        b["ISNS_AMP max après masquage (mV)"] = round(float(isn[cyc & (leb > .5)].max()) * 1e3); b["marge de la fin de rampe au seuil nominal (%)"] = round(100 * (1 - float(isn[cyc & (leb > .5)].max()) / .927)); b["marge du pic masqué, seuil nominal puis seuil bas 7,95 A (%)"] = [round(100 * (1 - float(isn[m].max()) / .11 / z)) for z in (8.43, 7.95)]; b["régulation : marge mini juste après le masquage (mV)"] = round(float((con - som)[ap & (x < 1.)].min()) * 1e3)
        b["puissance dans l'amortisseur (W)"] = round(p_rc(t, f, Cuivre(q.get("parasites", True)).n, *q["snub"]), 2) if "snub" in q else None; o = f("v(npreocp)"); b["dépassements"] = int(((o[1:] < .5) & (o[:-1] >= .5)).sum()); up, dn = (t[1:][z] for z in ((drv[1:] > .5) & (drv[:-1] <= .5), (drv[1:] < .5) & (drv[:-1] >= .5))); ton = np.array([dn[dn > a][0] - a for a in up[-9:-1]]); b["conduction, 8 derniers cycles (ns) : moyenne, étendue"] = [round(float(ton.mean()) * 1e9), round(float(np.ptp(ton)) * 1e9)]; print(k, json.dumps(b, ensure_ascii=False))
    (ICI / "pic.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    if "mesure" not in sys.argv: main()
    mesure()
