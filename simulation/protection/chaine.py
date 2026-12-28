"""Chaîne complète : mesure, rampe, sommation, comparateurs, portes, bascules, driver.

Composants aux valeurs du schéma. Étage de puissance réduit à la pente du
courant : +Vin/L quand Q1 conduit, -Vout/L sinon (11 V à 25 V, 10 µH).
Retards logiques : typiques ou maximaux des fiches (cas « typ » et « max »).

Séquence (cycles de 5 µs) :
  0-11   régulation normale
  12     un seul cycle avec un coeur très saturé (pente x15) : dépassement isolé
  13-21  régulation normale
  22-    consigne perdue, bloquée à 2 V : la régulation ne coupe plus
  34     le C2000 arrête le PWM 300 µs, puis repart avec une consigne saine
Autres essais : pente raide (25 V, L -20 %), dépassement un cycle sur deux, coeur saturé deux cycles de suite.
"""
import json, pathlib, sys
import numpy as np
ICI = pathlib.Path(__file__).resolve().parent
SK = pathlib.Path(r"C:/Users/Nicolas/workspace_ccstheia/.claude/skills")
sys.path[:0] = [str(SK / "sim-spice/scripts"), str(SK / "sim-commun")]
from ngspice_run import lance_parallele   # noqa: E402
from simcommun import lire                # noqa: E402
T, N1, ARRET, N2, T0 = 5e-6, 34, 300e-6, 14, 1e-6
PERTE = 22
VOUT, ICONS = 12.6, 0.55
T2 = T0 + N1 * T + ARRET
FIN = T2 + N2 * T
#        comparateur, NAND, ET, bascule, driver, grille de Q1
RET = {"typ": (10e-9, 3e-9, 2e-9, 3e-9, 13e-9, 20e-9), "max": (20e-9, 6e-9, 3.6e-9, 5.9e-9, 30e-9, 50e-9)}


def pwl(ev, haut=1, bas=0):
    p = [(0, bas)]
    for a, b in ev:
        p += [(a, bas), (a + 3e-9, haut), (b, haut), (b + 3e-9, bas)]
    p.append((1, p[-1][1]))
    return " ".join(f"{t:.10g} {v}" for t, v in p)


# essais : retards, Vin, L, cycles à coeur saturé, consigne perdue ou non
ESSAIS = {"typ": ("typ", 15., 10e-6, [12], True), "max": ("max", 15., 10e-6, [12], True), "raide": ("max", 25., 8e-6, [], True),
          "alterne": ("max", 15., 10e-6, [6, 8, 10, 12, 14, 16], False), "double": ("max", 15., 10e-6, [12, 13], False)}


def netlist(essai):
    cas, VIN, L, SATS, perdue = ESSAIS[essai]
    cmp_, nand, et, ff, drv, q1 = RET[cas]; cd5 = {"typ": "10p", "max": "20p"}[cas]
    deb = [T0 + k * T for k in range(N1)] + [T2 + k * T for k in range(N2)]
    pw = [(a, a + 0.75 * T) for a in deb]
    return f"""* Chaine de protection et de regulation, essai {essai}, retards {cas}
* ---- commande : PWM isole (sortie ISO7710F, 50 ohms poses)
Vpwm pwmi 0 PWL({pwl(pw, 3.3)})
Rpwm pwmi pwm 50
Vsat sat 0 PWL({pwl([(T0 + k * T, T0 + k * T + 0.9 * T) for k in SATS], 15, 1)})
Vcons cons 0 PWL({pwl([(T0 + PERTE * T - 0.5e-6, T2 - 20e-6)] if perdue else [], 2.0, ICONS)})
* ---- courant magnetisant : 1 V = 1 A
Bim  0 im I = 1e-9*( v(q1)>0.5 ? {VIN / L:.6g}*v(sat) : ( v(im)>0 ? {-VOUT / L:.6g} : 0 ) )
Cim  im 0 1n ic=2.5
Rim  im 0 1g
* ---- shunt 10 mohms, filtre R27 C47, ampli gain 11 (50 MHz / 11)
Bsh  sh 0 V = 0.01*v(im)*v(q1)
R27  sh inp 1k
C47  inp 0 22p
* D5 BAT54S : 10 pF max par diode ; 10 pF au total poses en typique, 20 pF en max
Cd5  inp 0 {cd5}
Bamp ao 0 V = min(3.25, 11*v(inp))
Rbw  ao ab 1k
Cbw  ab 0 35p
Ebw  isns 0 ab 0 1
* ---- protection : seuil 0,927 V, masquage R33 C52, NAND U17
Vth  vth 0 {2.5 * 3.3 / 8.9:.6g}
E16  d16 0 isns vth 1
R33  pwm leb 5.6k
C52  leb 0 100p ic=0
* ---- regulation : rampe R16 C17, remise a zero U6 R17, somme R20 R36
R16  pwm vr 5.6k
C17  vr 0 1.5n ic=0
R17  vr raz 47
Sraz raz 0 vraz 0 sod
.model sod sw(vt=0.5 vh=0.1 ron=12 roff=10meg)
R20  vr som 6.8k
R36  isns som 1.8k
Csom som 0 5p
E2   d2 0 som cons 1
* ---- presence du PWM : R39 D3 C30 R38 U25
R39  pwm pd 470
D3   pd pr DS
C30  pr 0 1n ic=0
R38  pr 0 100k
.model DS D(IS=2.5e-9 N=1.75 RS=0.5)
* ---- passage en logique
Apwm [pwm] [dpwm] pont
Aleb [leb] [dleb] schm
Acmp [d16 d2] [dcomp dreg] comp
Aarm [pr] [darm] scha
* ---- U17, U8 : NAND ; U13 puis U26 : ET
Au17 [dleb dcomp] npreocp nand
Au8  [dleb dreg]  nprereg nand
Au13 [nfault npreocp] npreprot et
Au26 [nprereg npreprot] npre et
* ---- U18 : preset prioritaire sur le clear (fiche 1G74 : les deux bas => Q haut)
Ainv1 dpwm dpwmn inv
Ainv2 npre preh inv
Arst  [dpwmn npre] rst18 et0
Azero dzero bas
Au18 dzero dzero preh rst18 qtrip qtn ff
* ---- defaut franc : U21, U23, U24
Ainv3 npreocp ocph inv
Ainv4 darm darmn inv
Au21 dzero dpwm ocph darmn ocpcyc oc_n ff
Au23 ocpcyc dpwm dzero darmn ocpprec op_n ff
Au24 ocpprec ocpcyc dzero darmn fault nfault ff
* ---- U1 : IN+ et non IN-
Ainv5 qtrip qtripn inv
Au1  [dpwm qtripn] dg drv
Aq1  dg dq1 grille
Asor [dq1 dpwmn dcomp dreg npreocp nprereg npreprot npre qtrip ocpcyc ocpprec fault darm dleb dg] [q1 vraz comp reg preocp prereg preprot pre qt x y z arm lebl gate] dac
.model pont adc_bridge(in_low=1.4 in_high=1.6 rise_delay=1e-9 fall_delay=1e-9)
.model schm adc_bridge(in_low=0.84 in_high=1.87 rise_delay=1e-9 fall_delay=1e-9)
.model scha adc_bridge(in_low=0.88 in_high=1.71 rise_delay=5e-9 fall_delay=5e-9)
.model comp adc_bridge(in_low=-3.75e-3 in_high=3.75e-3 rise_delay={cmp_} fall_delay={cmp_})
.model nand d_nand(rise_delay={nand} fall_delay={nand})
.model et d_and(rise_delay={et} fall_delay={et})
.model et0 d_and(rise_delay=1e-10 fall_delay=1e-10)
.model inv d_inverter(rise_delay=1e-10 fall_delay=1e-10)
.model bas d_pulldown
.model ff d_dff(clk_delay={ff} set_delay={ff} reset_delay={ff} ic=0 rise_delay=1e-10 fall_delay=1e-10)
.model drv d_and(rise_delay={drv} fall_delay={drv})
.model grille d_buffer(rise_delay={q1} fall_delay={q1})
.model dac dac_bridge(out_low=0 out_high=1 t_rise=1e-9 t_fall=1e-9)
.options reltol=1e-4
.save v(pwm) v(im) v(isns) v(vr) v(som) v(cons) v(leb) v(pr) v(q1) v(comp) v(reg) v(preocp) v(prereg) v(preprot) v(pre) v(qt) v(x) v(y) v(z) v(arm) v(lebl) v(gate) v(vth) v(inp)
.tran 5e-9 {FIN:.6g} 0 5e-9 uic
.end
"""


def front(t, y, haut=True):
    a, b = (y[1:] > .5), (y[:-1] <= .5)
    return t[1:][a & b] if haut else t[1:][~a & ~b]


def main():
    d = ICI / "runs"; d.mkdir(exist_ok=True); cirs = {}
    for c in ESSAIS:
        cirs[c] = d / f"chaine_{c}.cir"; cirs[c].write_text(netlist(c), encoding="utf-8")
    lance_parallele([dict(netlist=str(p), dossier=str(d)) for p in cirs.values()])
    bilan, W = {}, {}
    for c, p in cirs.items():
        w = lire(p.with_suffix(".raw")); t = np.asarray(w.x, float); perdue = ESSAIS[c][4]; SATS = ESSAIS[c][3]
        v = {k: np.real(np.asarray(w.trace(f"v({k})"), float)) for k in "pwm im isns vr som cons leb pr q1 comp reg preocp prereg preprot pre qt x y z arm lebl gate vth inp".split()}
        W[c] = (t, v); cy = lambda q: [round((a - T0) / T, 3) for a in q]; b = bilan[c] = {}
        pic = lambda k: v["im"][(t > T0 + k * T) & (t < T0 + (k + 1) * T - 50e-9)].max()
        ocp = front(t, v["preocp"], False); b["cycles de dépassement"] = cy(ocp)
        z = front(t, v["z"]); b["FAULT monte au cycle"] = cy(z)
        dn = front(t, v["z"], False); b["FAULT retombe après l'arrêt (µs)"] = [round(1e6 * (q - (T0 + (N1 - 1) * T + .75 * T)), 1) for q in dn]
        b["crête en régulation (A)"] = round(pic(4), 2); b["crêtes, coeur saturé (A)"] = [round(pic(k), 1) for k in SATS]
        if perdue:
            ks = [int((a - T0) // T) for a in ocp if a > T0 + PERTE * T]; b["crêtes, consigne perdue (A)"] = [round(pic(k), 2) for k in ks]; r = []
            for k in ks:
                m = (t > T0 + k * T) & (t < T0 + (k + 1) * T); tt, ii, q = t[m], v["im"][m], v["q1"][m]
                a = tt[np.argmax(ii >= 0.92697 / 0.11)]; e = tt[(tt > a) & (q < .5)][0]; r.append(round(1e9 * (e - a)))
            b["retard seuil -> Q1 ouvert (ns)"] = r
        m = (t > z[0] + 100e-9) & (t < T2) if len(z) else np.zeros(len(t), bool)
        b["Q1 ou grille actifs pendant le défaut"] = bool((v["q1"][m] > .5).any() or (v["gate"][m] > .5).any())
        k = 5; mm = (t > T0 + k * T) & (t < T0 + (k + 1) * T); b["V_RAMPE crête, résidu (V)"] = [round(v["vr"][mm].max(), 3), round(v["vr"][np.searchsorted(t, T0 + (k + 1) * T) - 1], 5)]
        b["SOMME_REG max (V)"] = round(v["som"].max(), 3); pf, lf = front(t, v["pwm"] / 3.3), front(t, v["lebl"]); b["masquage, 1er cycle puis établi (ns)"] = [round(1e9 * (lf[0] - pf[0])), round(1e9 * (lf[4] - pf[4]))]
        att = {"alterne": len(z) == 0 and len(ocp) == len(SATS), "double": len(z) == 1 and 13 < b["FAULT monte au cycle"][0] < 14}.get(c, len(z) == 1 and (not SATS or 12 < cy(ocp)[0] < 13) and len(ocp) >= 2 and int(cy(z)[0]) == int(cy(ocp)[-1]) and int(cy(ocp)[-2]) == int(cy(ocp)[-1]) - 1)
        b["CONFORME"] = bool(att and not b["Q1 ou grille actifs pendant le défaut"] and v["z"][-1] < .5 and v["im"][t > FIN - 2 * T].max() > 3); print(c, json.dumps(b, ensure_ascii=False))
    (ICI / "chaine.json").write_text(json.dumps(bilan, ensure_ascii=False, indent=1), encoding="utf-8")
    t, v = W["typ"]; np.savez_compressed(d / "chaine.npz", t=t, **v)
    print("TOUT CONFORME" if all(b["CONFORME"] for b in bilan.values()) else "NON CONFORME")


if __name__ == "__main__":
    main()
