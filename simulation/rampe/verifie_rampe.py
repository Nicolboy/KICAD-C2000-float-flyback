"""Vérification ngspice de la rampe RC : banc de l'étape 4b (chaîne de coupure
réelle), rampe idéale remplacée par le réseau R_R, C_R, R_A, R_B et la porte à
drain ouvert.

Pour chaque point : run de référence, puis vallée perturbée de ±0,2 A (±0,1 A à 25 V). Le
rapport α mesuré est confronté à la forme fermée de rampe.py (±0,03).
Sortie : verif_rampe.json.  Usage : python verifie_rampe.py [--mesure]
"""
import functools, json, pathlib, sys, time, tomllib
import numpy as np
ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / "etape4b"))
import chaine_etape4b as c4                                # noqa: E402
from rampe import Rampe, point, G_I, T                     # noqa: E402
g2, gd, lire = c4.g2, c4.gd, c4.lire
print = functools.partial(print, flush=True)

RC = dict(ra=1.8e3, rb=6.8e3, rr=5.6e3, cr=1.5e-9, rd=47.0)
RON, CIN = 25.0, 5e-12          # POSÉS : R_on du 74LVC1G07, entrée du LMV7219 + piste
T_ON, T_OFF, TAU = 43e-9, 78e-9, 46e-9      # étape 4b
POINTS = {"coin_11V_12V6": (11, 12.6, 8.4, 10e-6), "R1_15V_12V6": (15, 12.6, 8.4, 10e-6),
          "vin_25V_12V6": (25, 12.6, 8.4, 10e-6), "pire_11V_13V_L08": (11, 13.0, 8.4, 8e-6)}
DELTAS = {"ref": 0.0, "plus": 1.0, "moins": -1.0}
AMPL = {"vin_25V_12V6": 0.1}     # vallée de 0,24 A : -0,2 A ferait passer en DCM
Q = Rampe(**RC)


def cas(nom):
    v, o, r, l = POINTS[nom]
    p = point(v, o, r, l)
    tb = p["d"] * T + T_ON - T_OFF                 # instant du basculement, depuis le PWM
    i_vu = p["ival"] + p["m1"] * (tb - T_ON - TAU)  # courant vu à travers U14
    c = dict(cas=nom, point=nom, vin=v, vout=o, se_A_s=0.0, m1_A_s=p["m1"], m2_A_s=p["m2"],
             duty=p["d"], ival_A=p["ival"], ipk_A=p["ipk"], l=l,
             ic_seuil_A=i_vu + Q.eq_A(tb, p["ival"], p["m1"]),
             se_loc=Q.se(tb, p["ival"], p["m1"]),
             alpha=Q.alpha(tb, p["ival"], p["m1"], p["m2"]))
    c["depassement_A"] = p["m1"] * 124e-9
    return c


def netlist(c, delta):
    t = c4.netlist(c, delta, "chaine")
    res = f"""* réseau de la rampe : R_R depuis PWM_PRI_OUT, C_R, porte à drain ouvert, sommation
Bisn isn 0 V = {G_I} * v(cf)
Vpwm pwm 0 PULSE(0 3.3 0 1e-09 1e-09 {g2.DMAX * T - 1e-9:.9e} {T:.6e})
RR   pwm vcr {RC['rr']:g}
CR   vcr 0 {RC['cr']:g} ic=0
RD   vcr od {RC['rd']:g}
Sod  od 0 0 pwm SWOD
RB   vcr p {RC['rb']:g}
RA   isn p {RC['ra']:g}
CIN  p 0 {CIN:g} ic={Q.a * G_I * (c['ival_A'] + delta):.6f}
Brmp rmp 0 V = v(vcr) * {Q.k / G_I:.9f}
Bcs  cs 0 V = v(p) / {Q.a * G_I:.9f}
.model SWOD SW(Ron={RON:g} Roff=100meg Vt=-1.65 Vh=0)"""
    for a, b in (("Vrmp rmp 0 DC 0", res), ("Bcs  cs 0 V = v(cf) + v(rmp)\n", ""),
                 ("Vo   nout 0 DC 12.6", f"Vo   nout 0 DC {c['vout']}"),
                 (".save v(csr)", ".save v(vcr) v(p) v(csr)"),
                 ("* Étape 4b-1, chaîne de coupure réelle", "* Rampe RC réelle, chaîne de coupure de l'étape 4b")):
        assert t.count(a) == 1, (a, t.count(a))
        t = t.replace(a, b)
    if c["l"] != 10e-6:
        for a in ("L1   vin np 10u", "L2   0 ns 10u"):
            assert t.count(a) == 1, a
            t = t.replace(a, a.replace("10u", f"{c['l'] * 1e6:g}u"))
    return t


def fiche(c):
    f = c4.fiche(c, "chaine")
    for a, b in (("vout_v = 12.6", f"vout_v = {c['vout']}"),
                 ("source de tension raide de 12,6 V", f"source de tension raide de {c['vout']} V"),
                 ("rampe Se = 0 A/s", f"rampe RC réelle, pente locale {c['se_loc']:.3g} A/s"),
                 ("# Se = m₂/2 au coin 11 V, plan §4.6", "# réseau RC de rampe.py")):
        assert f.count(a) == 1, a
        f = f.replace(a, b)
    if c["l"] != 10e-6:
        f = f.replace("MSD1514-103ME 10 µH, 1:1", f"MSD1514-103ME {c['l'] * 1e6:g} µH (borne basse -20 %), 1:1")
    return f


def main():
    cs = {n: cas(n) for n in POINTS}
    cirs = []
    for n, c in cs.items():
        fp = ICI / f"banc_{n}.toml"
        fp.write_text(fiche(c), encoding="utf-8")
        for nd, sg in DELTAS.items():
            d = sg * AMPL.get(n, 0.2)
            dd = ICI / "runs" / f"{n}_{nd}"
            dd.mkdir(parents=True, exist_ok=True)
            p = dd / f"{n}.cir"
            p.write_text(netlist(c, d), encoding="utf-8")
            cirs.append(dict(cas=n, delta=nd, cir=p, fiche=fp))
    if "--mesure" not in sys.argv:
        for x in cirs:
            a = gd.avant_vol(x["cir"].read_text(encoding="utf-8"), tomllib.loads(x["fiche"].read_text(encoding="utf-8")))
            if a.refuse:
                print(a.rapport()); raise SystemExit("gendarme : refusé")
        print(f"gendarme : {len(cirs)} netlists recevables")
        t0 = time.time()
        r = c4.lance(cirs[0]["cir"], cirs[0]["cir"].parent, timeout=100)
        print(f"témoin : {time.time() - t0:.1f} s, ok={r['ok']}")
        if not r["ok"]:
            raise SystemExit(r["diagnostic"])
        rs = c4.lance_parallele([{"netlist": x["cir"], "dossier": x["cir"].parent, "timeout": 100} for x in cirs[1:]])
        if not all(q["ok"] for q in rs):
            raise SystemExit(str([q["diagnostic"] for q in rs if not q["ok"]][:1]))
    out = []
    for n, c in cs.items():
        raw = {x["delta"]: x["cir"].with_suffix(".raw") for x in cirs if x["cas"] == n}
        run = {k: c4.cycles(v, c["ic_seuil_A"]) for k, v in raw.items()}
        # amorti en un cycle (25 V) : trop peu de cycles au-dessus de 20 mA pour la
        # régression de l'étape 2, on prend le premier rapport δ(1)/δ(0)
        d = lambda k, j: run[k][j]["vallee"] - run["ref"][j]["vallee"]
        reg = [c4.alpha(run["ref"], run[k])["alpha"] for k in ("plus", "moins")]
        als = [d(k, 1) / d(k, 0) if q is None else q for k, q in zip(("plus", "moins"), reg)]
        r = lire(raw["ref"])
        t = np.asarray(r.x, float)
        vcr = np.real(np.asarray(r.trace("v(vcr)"), float))
        resid = [float(np.interp(k * T - 1e-9, t, vcr)) for k in range(5, g2.N_PER)]
        m = dict(cas=n, methode="premier rapport" if None in reg else "régression",
                 alpha_mesure=float(np.mean(als)), alpha_deux=als, alpha_attendu=c["alpha"],
                 se_locale=c["se_loc"], crete_A=run["ref"][-1]["crete"], crete_attendue_A=c["ipk_A"],
                 vcr_fin_de_remise_V=max(resid), vcr_max_V=float(vcr.max()), consigne_A=c["ic_seuil_A"])
        out.append(m)
        print(f"{n:18s} α mesuré {m['alpha_mesure']:+.3f} (attendu {c['alpha']:+.3f}), crête {m['crete_A']:.3f} A "
              f"(attendu {c['ipk_A']:.3f}), consigne {c['ic_seuil_A']:.2f} A, v_C fin de remise {1e3*max(resid):.1f} mV, max {vcr.max():.2f} V")
    (ICI / "verif_rampe.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
