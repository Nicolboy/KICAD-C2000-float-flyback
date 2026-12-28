"""Émissions conduites : RSIL 50 µH / 50 Ω sur chaque fil d'alimentation, cuivre réel de l'entrée et de la boucle de puissance.
python cem.py cas... | python cem.py mesure
Terre = nœud pe. Le primaire, le secondaire et le côté commande n'y sont reliés que par des capacités (et par l'USB du PC pour la commande).

CALCULÉ : inductances du cuivre (L_entree), capacités du cuivre (capa.py).
POSÉ    : capacité entre enroulements de T1 (30 pF, varié de 10 à 100), câble + filament vers la terre (50 pF), isolateurs (5 pF), câble d'alimentation 0,8 m (0,8 µH par fil), ESL des condensateurs.
"""
import json, sys, time; from banc8 import *; from ltspice_run import lance_lot; from simcommun import lire
import chrono
d = ICI / "runs/cem"; d.mkdir(parents=True, exist_ok=True); NE, NM = (2, 4) if "essai" in sys.argv else (10, 40)                       # périodes d'établissement, de mesure
P = dict(prim="L_entree_0.5_10M"); u = Cuivre(True, **P); n = u.n
C45 = np.array(json.loads((ICI / "runs/C_0.5.json").read_text())["C"]["4.5"]); C1 = np.array(json.loads((ICI / "runs/C_0.5.json").read_text())["C"]["1.0"]); pf = lambda M, i, j: -M[i, j]; ext = C1.sum(1)


def rsil(vin, iin, cw=30e-12, terre=50e-12, usb=True, filtre=False, y=0., relie=False):
    t = ["* ---- alimentation et RSIL (CISPR 16-1-2, 50 uH / 50 ohms, simplifié)", f"V1   sp sn DC {vin}", "Cs1  sp pe 8u Rser=5", "Cs2  sn pe 8u Rser=5", "Rpe  sn pe 1meg"]
    for a, s in (("p", 1), ("n", -1)): t += [f"Lr{a}  s{a} l{a} 50u Rser=20m", f"Cr{a}  l{a} m{a} 100n", f"Rm{a}  m{a} pe 50", f"Lc{a}  l{a} {'fp' if (filtre and a == 'p') else 'In1_1' if a == 'p' else 'In1_2'} 0.8u Rser=10m{f' ic={iin}' if a == 'p' else ''}"]
    if filtre: t += [f"Lf   fp In1_1 4.7u Rser=15m Cpar=8p", f"Cf   fp In1_2 10u Rser=5m Lser=1n ic={vin}", f"Rfd  fp fd 0.7", f"Cfd  fd In1_2 47u Lser=5n ic={vin}"]
    t += [f"Rf1  F1_2 f1x 40m", f"Lf1  f1x F1_1 6n"]
    t += [f"Cwa  T1_1 T1_2 {cw/2:.4g} Rser=10", f"Cwb  T1_3 T1_4 {cw/2:.4g} Rser=10", f"Cps  0 Q2_3 {pf(C45,0,2)+5e-12:.4g}", f"Cpc  0 gc {pf(C45,0,4)+5e-12:.4g}", f"Csc  Q2_3 gc {pf(C45,2,4)+5e-12:.4g}", f"Cx1  T1_3 Q2_3 {pf(C45,1,2):.4g}", f"Cx2  T1_2 0 {pf(C45,0,3):.4g}",
          f"Ce0  0 pe {ext[0]:.4g}", f"Ce1  T1_3 pe {ext[1]:.4g}", f"Ce2  Q2_3 pe {ext[2]+terre:.4g}", f"Ce3  T1_2 pe {ext[3]:.4g}", f"Ce4  gc pe {ext[4]:.4g}", "Rgc  gc pe 100meg"]
    if usb: t += ["Lus  gc gcu 1u Rser=20m", "Rus  gcu pe 1"]
    if relie: t.append("Lrel 0 Q2_3 50n Rser=5m")                                                   # montage final : VOUT_N reliée à GND par un fil court
    if y: t.append(f"Cy   0 Q2_3 {y:g} Rser=0.1 Lser=2n")
    return "\n".join(t)


R1 = dict(vin=15., vout=12.6, r=8.4, im0=1.07, cons="0.55"); V25 = dict(vin=25., vout=12.6, r=8.4, im0=.16, cons="0.505"); P25 = dict(vin=25., vout=6.3, r=2.1, im0=2.2, cons="0.505")
CAS = {"15V": (R1, 1.37, {}), "25V": (V25, .82, {}), "25V_6V3": (P25, .85, {}), "15V_sans_cuivre": ({**R1, "parasites": False, "esl": True}, 1.37, {}), "15V_amorti_sans_cuivre": ({**R1, "parasites": False, "esl": True, "snub": (22, 1e-9)}, 1.37, {}),
       "15V_cw10": (R1, 1.37, dict(cw=10e-12)), "15V_cw100": (R1, 1.37, dict(cw=100e-12)), "15V_amorti": ({**R1, "snub": (22, 1e-9)}, 1.37, {}), "15V_sans_sonde": (R1, 1.37, dict(usb=False)), "15V_relie": (R1, 1.37, dict(relie=True)), "15V_Y": (R1, 1.37, dict(y=10e-9)),
       "15V_pas_fin": ({**R1, "pas": .25e-9}, 1.37, {}), "15V_filtre_Y_amorti": ({**R1, "snub": (22, 1e-9)}, 1.37, dict(filtre=True, y=10e-9)), "15V_relie_filtre_amorti": ({**R1, "snub": (22, 1e-9)}, 1.37, dict(filtre=True, relie=True))}
CHOIX = [a for a in sys.argv[1:] if a not in ("mesure", "essai")] or list(CAS)


def main():
    cirs = []
    for k in CHOIX:
        q, iin, o = CAS[k]; s = rsil(q["vin"], iin, **o); par = q.get("parasites", True)
        if not par:                                                                              # cuivre parfait : mêmes nœuds, confondus
            m = Cuivre(False, **P).n; s = re.sub(r"\b(In1|F1|T1|Q2)_(\d)\b", lambda g: m(f"{g[1]}.{g[2]}"), s)
        p = d / f"{k}.cir"; mm = Cuivre(par, **P).n
        p.write_text(netlist("CEM conduite " + k, fin=(NE + NM) * T, debut=NE * T, lisn=s, cuivre_primaire=P["prim"], masse_sec="Rsec Q2_3 0 100meg", save=f"v(mp) v(mn) v({mm('T1.3')}) v({mm('T1.2')}) v({mm('Q2.3')}) v({mm('C9.1')}) v({mm('C9.2')}) v({mm('C3.1')}) i(Vl1) i(Vs2) i(Vsh) i(Lm) v(pe) v(gc)", **{"pas": float(__import__("os").environ.get("PAS", .5e-9)), **q}), encoding="utf-8"); cirs.append(p)
    t0 = time.time(); r = lance_lot(cirs, procs=4, delai=float(__import__("os").environ.get("DELAI", 500))); dt = time.time() - t0; chrono.calcul(f"{len(cirs)} CEM conduite", dt); print(f"{dt:.0f} s"); [print(k, r[k]["diagnostic"][:300]) for k in r if not r[k]["ok"]]


if __name__ == "__main__" and "mesure" not in sys.argv: main()
