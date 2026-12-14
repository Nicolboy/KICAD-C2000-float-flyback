"""Étape 4c-2 : contrôle en boucle fermée du PCMC avec la consigne réelle.

Banc cumulé : étape 3 bis (correcteur échantillonné, R1, mesure sur vC)
+ 4a (C_nœud, clamp, fuite) + 4b (commande quantifiée au pas HRPWM 310 ps ;
U14 τ = 46 ns sur le courant, retards 43 ns à l'allumage et 78 ns à la
coupure) + 4c : la consigne n'est plus une tension continue proportionnelle
à d_ref, mais le vrai PWM de 200 kHz, de rapport cyclique d_ref (comparé à
une dent de scie de phase φ, retard ISO7710 18,5 ns), filtré par les deux
pôles à fp.

Variantes : fp = 5, 15 et 20 kHz (φ = 0) ; φ = T/2 à 15 kHz ; et, à 15 kHz,
la même chaîne avec une consigne continue (pour isoler l'effet du PWM).

Valeur attendue (différentielle) : le correcteur est réglé pour fp = 15 kHz.
Changer fp change le retard de groupe du filtre ; le modèle de l'étape 0
(retard 1 T, comme le modèle de comparaison de l'étape 3 bis) donne
ΔL(f) = L_modèle(f, fp) / L_modèle(f, 15 kHz), appliqué au L mesuré à
15 kHz. Tolérance : ±0,5 dB et ±3° par point. Le PWM lui-même (ondulation)
ne doit pas changer L à 15 kHz de plus que ±0,5 dB et ±3° par rapport à la
consigne continue.

Interrupteur : l'interrupteur `SW` de ngspice (1 MΩ → 1 mΩ d'un coup) ne
converge pas ici. C_nœud et la fuite résonnent pendant tout le blocage
(Q ≈ 280, 5,6 MHz) ; le courant de la diode secondaire passe par zéro, et
avec les 43 ns de retard à l'allumage ce passage tombe sur la fermeture de
Q1 (« timestep too small » à chaque fois à k·T + 43 ns). Il est remplacé
par une conductance qui suit la grille, 1 µS bloquée et 1000 S passante,
avec des fronts de grille de 2 ns (POSÉ, proche d'un MOSFET réel ; ≈ 1 ns
de retard, négligeable devant T). Contrôle : la variante en consigne
continue est comparée à la mesure de 4b-2 (interrupteur `SW`, retard pur
124 ns, même quantification), à ±0,5 dB et ±3°.

Usage : python boucle_etape4c.py [--mesure]
Sortie : etape4c_boucle_resultats.json.
"""
import functools
import json
import math
import pathlib
import re
import sys
import time
import tomllib

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
SIM = ICI.parent
SKILLS = pathlib.Path(r"C:/Users/Nicolas/workspace_ccstheia/.claude/skills")
sys.path.insert(0, str(SKILLS / "sim-spice" / "scripts"))
sys.path.insert(0, str(SKILLS / "sim-commun"))
for d in ("etape0", "etape3", "etape3bis", "etape4a", "etape4b"):
    sys.path.insert(0, str(SIM / d))
from ngspice_run import lance, lance_parallele        # noqa: E402
import gendarme as gd                                    # noqa: E402
import gen_etape3 as g3                                  # noqa: E402
import gen_etape3bis as g3b                              # noqa: E402
from lance_etape3 import phaseurs, cpx, interpole        # noqa: E402
import hrpwm_etape4b as h4                               # noqa: E402

print = functools.partial(print, flush=True)
T = g3b.T
A = g3b.ATT
I_FS = A["V_FS"] / A["GAIN_I"]
NB = "pcmc_R1_R1_vC"
B = h4.B[NB]
N_INJ = tuple(i["n"] for i in B["injection"])
VARS = [("fp5k", 5e3, 0.0, True), ("fp15k", 15e3, 0.0, True), ("fp20k", 20e3, 0.0, True),
        ("fp15k_phi05", 15e3, 0.5, True), ("fp15k_continu", 15e3, 0.0, False)]
N_VAR = {"fp15k_phi05": (118, 100, 84), "fp15k_continu": N_INJ}
TEMOIN = ("fp15k", 100)
PAS_DECALE = {("fp15k_continu", 118): 1.84e-9}


def netlist(n, fp, phi, pwm):
    t = h4.netlist(B, n, "q310ps")
    t = t.replace("* Étape 4b-2 (3 bis + 4a, quantification q310ps),",
                  f"* Étape 4c-2 (3 bis + 4a + 4b, consigne {'PWM' if pwm else 'continue'} fp {fp:g} phi {phi:g}),", 1)
    # 4b-1 : U14 sur le courant seul, retards de la chaîne
    a = "Bcs  cs 0 V = i(Vsh) + v(rmp)"
    assert t.count(a) == 1
    t = t.replace(a, "B14  i14 0 V = i(Vsh)\nR14  i14 cf 1\n"
                     f"C14  cf 0 46n ic={B['ival0']:.6f}\nBcs  cs 0 V = v(cf) + v(rmp)")
    a = "Adl  arm armd retard"
    assert t.count(a) == 1
    t = t.replace(a, "Adl  arm armd chaine_m")
    t = t.replace(".model haut d_pullup",
                  ".model chaine_m d_buffer(rise_delay=43e-9 fall_delay=78e-9)\n.model haut d_pullup")
    # filtre de consigne à fp
    c15, cfp = f"{g3.wc(A['fp_cons']):.6e}", f"{g3.wc(fp):.6e}"
    for nom in ("Cq2  q2 0 ", "Cq3  ic 0 "):
        assert t.count(nom + c15) == 1, nom
        t = t.replace(nom + c15, nom + cfp)
    if pwm:
        m = re.search(r"^Bq1  q1b 0 V = [0-9.eE+-]+ \* v\(uh\)$", t, re.M)
        assert m
        t0 = (phi * T + 18.5e-9) % T
        t = t.replace(m.group(0),
                      f"Vscs sawc 0 PULSE(0 1 {t0:.9e} {T - 1e-12:.9e} 1e-12 1e-15 {T:.6e})\n"
                      f"Bq1  q1b 0 V = {I_FS:.9g} * u(v(uh) - v(sawc))")
    # interrupteur à conductance continue (voir l'en-tête)
    a = ".model dac1 dac_bridge(out_low=0 out_high=1 t_rise=1e-12 t_fall=1e-12)"
    assert t.count(a) == 1
    t = t.replace(a, ".model dac1 dac_bridge(out_low=0 out_high=1 t_rise=2e-9 t_fall=2e-9)")
    a = "S1   np nsw g 0 SWM"
    assert t.count(a) == 1
    t = t.replace(a, "B1   np nsw I = v(np,nsw) * (1e-6 + 1000 * min(max(v(g), 0), 1))")
    return t


def fiche(var, fp, phi, pwm):
    f = h4.fiche(B, "q310ps")
    f = f.replace("quantification de la commande (q310ps)", f"consigne réelle ({var})")
    f = f.replace('commande = "', 'commande = "chaîne de coupure réelle (U14 46 ns, 43/78 ns) ; consigne '
                  + (f"PWM 200 kHz phase {phi:g} T, ISO7710 18,5 ns, " if pwm else "continue, ")
                  + f"2 pôles à {fp / 1e3:g} kHz ; ", 1)
    for x, y in (("interrupteur idéal R_on 1 mΩ", "conductance pilotée par la grille (1 µS bloquée, R_on 1 mΩ, fronts de grille 2 ns),"),
                 ("étape 4b-2 du plan", "étape 4c-2 du plan"),
                 ("dvdt_v_ns = 27600", "dvdt_v_ns = 13.8               # 27,6 V (Vin + Vout) en 2 ns"),
                 ('k_couplage  = "POSEE"           # 1 à cette étape, 0,9798 à l\'étape 4',
                  'k_couplage  = "datasheet"       # 0,9798, fuite 0,40 µH typ. MSD1514 p.2\ncommutation = "POSEE"           # fronts de grille de 2 ns'),
                 ("retard pur de 124 ns", "U14 46 ns puis retards 43 ns (allumage) / 78 ns (coupure)"),
                 ("interrupteur idéal, comme aux étapes 1 à 3 : allumage sur un point de rupture (front de 1 ps)",
                  "fronts de grille de 2 ns POSÉS : l'interrupteur SW abrupt ne converge pas avec la fuite et le retard d'allumage de 43 ns")):
        assert f.count(x) == 1, x
        f = f.replace(x, y)
    import re
    f = re.sub(r'^reference = ".*"$', 'reference = "' + ("mesure à fp = 15 kHz × L_modèle(f, fp) / L_modèle(f, 15 kHz), modèle de l\'étape 0 à retard 1 T"
               if var in ("fp5k", "fp20k") else "mesure à fp = 15 kHz, φ = 0, consigne PWM (même banc)") + '"', f, flags=re.M)
    f = re.sub(r'^controles = ".*"$', 'controles = "écart à la référence à ±0,5 dB et ±3° par point ; consigne continue : écart à 4b-2 à ±0,5 dB et ±3°"',
               f, flags=re.M)
    f = f.replace("tolerance = 0.10", "tolerance = 0.5                 # dB par point (et ±3° en phase)")
    if var == "fp15k_continu":
        f = f.replace("pas_max_s = 1.850e-09", "pas_max_s = 1.850e-09            # 1,84e-9 pour n = 118 (relancé, voir boucle_etape4c.py)")
    return f


def modele(f, fp):
    import etape0_analytique as e0
    import etape0_pcmc_correcteurs as pc
    import etape3_attendu as ea
    pc.V_FS = A["V_FS"]
    lin = pc.lineaire(e0.point(15.0, 8.4, 12.6), "pcmc")
    h = pc.boucle(np.atleast_1d(f), lin, "pcmc", ea.corr_fn("pcmc_R1", g3.ATT["correcteurs"]["pcmc_R1"]),
                  1.0 * pc.T, fp)
    return complex(np.atleast_1d(h)[0])


def cas():
    l = []
    for var, fp, phi, pwm in VARS:
        fp_ = ICI / f"banc_boucle_{var}.toml"
        fp_.write_text(fiche(var, fp, phi, pwm), encoding="utf-8")
        for n in N_VAR.get(var, N_INJ):
            d = ICI / "runs" / "boucle" / f"{var}_n{n}"
            d.mkdir(parents=True, exist_ok=True)
            p = d / f"{NB}.cir"
            txt = netlist(n, fp, phi, pwm)
            if (var, n) in PAS_DECALE:
                # ce cas s'enlisait (pas minuscules, > 24 min contre 250 s pour
                # ses voisins) : pas maximal décalé de 0,5 %, sans effet à 2 kHz
                old = " 1.85e-09 uic"
                assert txt.count(old) == 1
                txt = txt.replace(old, f" {PAS_DECALE[(var, n)]:.3g} uic")
            p.write_text(txt, encoding="utf-8")
            l.append(dict(var=var, fp=fp, phi=phi, pwm=pwm, n=n, cir=p, fiche=fp_))
    return l


def main():
    cirs = cas()
    if "--mesure" not in sys.argv:
        ko = sum(gd.avant_vol(c["cir"].read_text(encoding="utf-8"),
                              tomllib.loads(c["fiche"].read_text(encoding="utf-8"))).refuse for c in cirs)
        print(f"gendarme : {len(cirs)} netlists, {ko} refus")
        if ko:
            c = cirs[0]
            print(gd.avant_vol(c["cir"].read_text(encoding="utf-8"),
                               tomllib.loads(c["fiche"].read_text(encoding="utf-8"))).rapport())
            raise SystemExit("refusé")
        tem = next(c for c in cirs if (c["var"], c["n"]) == TEMOIN)
        t0 = time.time()
        r = lance(tem["cir"], tem["cir"].parent, timeout=3600)
        dt = time.time() - t0
        if not r["ok"]:
            raise SystemExit(f"témoin en échec : {r['diagnostic']}")
        L = cpx(phaseurs(tem["cir"].with_suffix(".raw"))["L"])
        print(f"témoin {TEMOIN} : {dt:.0f} s ; |L| {L['mag_db']:+.2f} dB {L['phase_deg']:.1f}° "
              f"(4a à 2 kHz : −0,84 dB −118,8°) ; lot estimé {dt * (len(cirs) - 1) / 12 / 60:.0f} min")
        if abs(L["mag_db"] + 0.84) > 3:
            raise SystemExit("témoin à plus de 3 dB de 4a : banc à revoir")
        if dt * (len(cirs) - 1) / 12 > 7200:
            raise SystemExit("lot estimé à plus de 2 h")
        reste = [c for c in cirs if c is not tem]
        t0 = time.time()
        rs = lance_parallele([{"netlist": c["cir"], "dossier": c["cir"].parent, "timeout": 5400} for c in reste])
        print(f"lot : {len(reste)} cas en {time.time() - t0:.0f} s, {sum(not x['ok'] for x in rs)} échecs")
    mes = {(c["var"], c["n"]): phaseurs(c["cir"].with_suffix(".raw"))["L"] for c in cirs}
    res = dict(date=time.strftime("%Y-%m-%d"), variantes={})
    for var, fp, phi, pwm in VARS:
        pts = []
        for n in N_VAR.get(var, N_INJ):
            f = 200e3 / n
            L = mes[(var, n)]
            ref = mes.get(("fp15k", n))
            e = dict(n=n, f=f, **cpx(L))
            if ref is not None and var != "fp15k":
                d = L / ref
                e.update(ecart_db=20 * math.log10(abs(d)), ecart_deg=math.degrees(np.angle(d)))
                if var in ("fp5k", "fp20k"):
                    dm = modele(f, fp) / modele(f, 15e3)
                    e.update(attendu_db=20 * math.log10(abs(dm)), attendu_deg=math.degrees(np.angle(dm)))
                    e["ok"] = bool(abs(e["ecart_db"] - e["attendu_db"]) <= 0.5
                                   and abs(e["ecart_deg"] - e["attendu_deg"]) <= 3)
                else:
                    e["ok"] = bool(abs(e["ecart_db"]) <= 0.5 and abs(e["ecart_deg"]) <= 3)
            r4b = SIM / "etape4b" / "runs" / "hrpwm" / f"{NB}_q310ps_n{n}" / f"{NB}.raw"
            if var == "fp15k_continu" and r4b.exists():
                d = L / phaseurs(r4b)["L"]
                e.update(ecart_4b_db=20 * math.log10(abs(d)), ecart_4b_deg=math.degrees(np.angle(d)))
                e["ok_4b"] = bool(abs(e["ecart_4b_db"]) <= 0.5 and abs(e["ecart_4b_deg"]) <= 3)
            pts.append(e)
        s = res["variantes"][var] = dict(fp=fp, phi=phi, pwm=pwm, points=pts)
        if len(pts) == len(N_INJ):
            fs = np.array([p["f"] for p in pts])
            fc, pm, _ = interpole(fs, np.array([p["mag_db"] for p in pts]), np.array([p["phase_deg"] for p in pts]))
            s.update(fc=fc, pm=pm)
            mf = np.array([modele(x, fp) for x in fs])
            fcm, pmm, _ = interpole(fs, 20 * np.log10(np.abs(mf)), np.degrees(np.angle(mf)))
            s.update(fc_modele_1T=fcm, pm_modele_1T=pmm)
        print(f"{var:14s} " + (f"fc {s.get('fc') or 0:7.1f} Hz MP {s.get('pm') or 0:5.1f}° "
                               f"(modèle 1 T : {s.get('fc_modele_1T') or 0:.0f} Hz, {s.get('pm_modele_1T') or 0:.1f}°)  "
                               if "fc" in s else "")
              + "  ".join(f"{p['f']:.0f} Hz {p['mag_db']:+.2f} dB {p['phase_deg']:.1f}°"
                          + (f" [Δ {p['ecart_db']:+.2f} dB {p['ecart_deg']:+.1f}°"
                             + (f", att {p['attendu_db']:+.2f} {p['attendu_deg']:+.1f}°" if "attendu_db" in p else "")
                             + (" OK]" if p.get("ok") else " ÉCART]") if "ecart_db" in p else "")
                          + (f" [vs 4b-2 {p['ecart_4b_db']:+.2f} dB {p['ecart_4b_deg']:+.1f}° "
                             + ("OK]" if p["ok_4b"] else "ÉCART]") if "ecart_4b_db" in p else "")
                          for p in pts))
    (ICI / "etape4c_boucle_resultats.json").write_text(json.dumps(res, indent=1, ensure_ascii=False),
                                                     encoding="utf-8")


if __name__ == "__main__":
    main()
