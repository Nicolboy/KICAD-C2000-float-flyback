"""Étape 4c-1 : ondulation de la consigne PCMC, boucle de courant seule.

Banc : celui de la 4b-1, variante « chaîne » (banc de l'étape 2 : Vout raide
12,6 V, k = 1 ; U14 en passe-bas τ = 46 ns sur le courant, retards purs
regroupés après la bascule : 43 ns à l'allumage, 78 ns à la coupure).
La consigne continue Ic est remplacée par la chaîne réelle du plan §2.3 :

  PWM de période T, amplitude I_FS = V_FS/GAIN_I (pleine échelle, en A),
  rapport cyclique d_ref, phase φ par rapport à EPWM3 (le début de la
  fenêtre de conduction), retard de l'ISO7710 18,5 ns, puis le filtre de
  l'étape 0 : deux pôles réels confondus à fp (RC-RC découplé, comme aux
  étapes 0 et 3 bis), puis COMP_REG (son retard de 20 ns est déjà dans les
  78 ns).

Balayage : φ sur 8 valeurs (k·T/8), fp = 5, 15 et 20 kHz, deux d_ref
(Ic de l'étape 2, et Ic + 1,5 A), sans et avec rampe (R1, 15 V / 12,6 V).
Chaque cas existe aussi en consigne continue (référence, même moyenne).

Valeurs attendues (série de Fourier, 3 000 harmoniques) :
  c(t) = I_FS·d_ref + Σ 2·Re(P_k·H_k·e^{jkωt}),
  P_k = I_FS·(e^{−jkωt₀} − e^{−jkω(t₀ + d_ref·T)})/(j2πk), t₀ = φ + 18,5 ns,
  H_k = 1/(1 + jkω/ωp)².
  Le filtre part de son régime périodique (conditions initiales calculées
  par la même série), donc :
  - cycle 0, vallée imposée : la coupure se décale de
        Δt_trip = r(t_b)/(m₁ + Se − c′(t_b))     (plan §7 : r/(m₁ + Se))
    avec r = c − moyenne, c′ la pente de la consigne, et t_b l'instant de
    basculement du cycle 0 de la référence en consigne continue, MESURÉ
    (sa vallée de départ, celle de l'étape 2, le fait basculer environ 36 ns
    après t_trip₀ ; lire r à t_trip₀ laissait 1 à 2 ns d'écart sans rampe,
    proportionnel à c′) ;
  - régime établi : D est fixé par l'équilibre des volts-secondes (Vin et
    Vout raides), donc t_trip ne bouge plus et c'est la vallée qui se
    décale : ΔI_pk = r(t_trip₀), t_trip₀ = D·T + 43 ns − 78 ns ;
  - rapport α : la pente de la consigne s'ajoute à la rampe,
        Se_eff = Se − c′(t_trip₀),  α = −(m₂ − Se_eff)/(m₁ + Se_eff).
Tolérances : ΔI_pk et Δt_trip à 10 % ou 1 mA / 1 ns près (le plus large) ;
α à ±0,03 (plan, étape 2).

Usage : python ondulation_etape4c.py [--mesure]
Sortie : etape4c_ondulation_resultats.json.
"""
import functools
import json
import math
import pathlib
import sys
import time
import tomllib

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
SIM = ICI.parent
SKILLS = pathlib.Path(r"C:/Users/Nicolas/workspace_ccstheia/.claude/skills")
sys.path.insert(0, str(SKILLS / "sim-spice" / "scripts"))
sys.path.insert(0, str(SKILLS / "sim-commun"))
for d in ("etape2", "etape4b"):
    sys.path.insert(0, str(SIM / d))
from ngspice_run import lance, lance_parallele        # noqa: E402
from simcommun import lire                              # noqa: E402
import gendarme as gd                                    # noqa: E402
import gen_etape2 as g2                                  # noqa: E402
import chaine_etape4b as ch                              # noqa: E402
from lance_etape2 import croise, alpha                   # noqa: E402

print = functools.partial(print, flush=True)
T = g2.T
A3B = json.loads((SIM / "etape3bis" / "etape3bis_attendu.json").read_text(encoding="utf-8"))
I_FS = A3B["V_FS"] / A3B["GAIN_I"]            # pleine échelle de consigne, en A
T_ISO = 18.5e-9
T_ON_RET, T_OFF_RET = 43e-9, 78e-9
FP = (5e3, 15e3, 20e3)
PHI = tuple(k / 8 for k in range(8))
D_IC = (0.0, 1.5)
CAS2 = ("R1_15V_sans_rampe", "R1_15V_rampe")
NPER = 80
PAS = 2e-10
NH = 3000
N_FIN = 10
TEMOIN = ("R1_15V_rampe", 0.0, 20e3, 0.0, "ref")


def consigne(t, dref, phi, fp):
    """c(t) et c′(t) en régime périodique (série de Fourier)."""
    w = 2 * math.pi / T
    k = np.arange(1, NH + 1)
    t0 = phi * T + T_ISO
    P = I_FS * (np.exp(-1j * k * w * t0) - np.exp(-1j * k * w * (t0 + dref * T))) / (2j * math.pi * k)
    H1 = 1 / (1 + 1j * k * w / (2 * math.pi * fp))
    t = np.atleast_1d(t)[:, None]
    e = np.exp(1j * k * w * t)
    c = I_FS * dref + 2 * np.real((P * H1 * H1 * e).sum(axis=1))
    a = I_FS * dref + 2 * np.real((P * H1 * e).sum(axis=1))         # sortie du 1er pôle
    dc = 2 * np.real((1j * k * w * P * H1 * H1 * e).sum(axis=1))
    return c, dc, a


def attendu(c2, dic, phi, fp):
    ic = c2["ic_seuil_A"] + dic
    dref = ic / I_FS
    D = c2["vout"] / (c2["vin"] + c2["vout"])
    t_trip0 = D * T + T_ON_RET - T_OFF_RET
    c, dc, _ = consigne(np.array([t_trip0]), dref, phi, fp)
    r, cp = float(c[0] - ic), float(dc[0])
    m1, m2, se = c2["m1_A_s"], c2["m2_A_s"], c2["se_A_s"]
    se_eff = se - cp
    return dict(ic=ic, dref=dref, t_trip0=t_trip0, r=r, c_prime=cp,
                dIpk=r, dt_trip_cycle0=r / (m1 + se_eff), dt_trip_plan=r / (m1 + se),
                alpha_dc=-(m2 - se) / (m1 + se), alpha=-(m2 - se_eff) / (m1 + se_eff))


def netlist(c2, dic, phi, fp, delta, pwm):
    c = dict(c2, ic_seuil_A=c2["ic_seuil_A"] + dic, ival_A=c2["ival_A"] + dic)
    t = ch.netlist(c, delta, "chaine")
    t = t.replace(f"* Étape 4b-1, chaîne de coupure réelle",
                  f"* Étape 4c-1, consigne {'PWM filtrée' if pwm else 'continue'} (phi {phi:g} T, fp {fp:g} Hz)", 1)
    lignes = t.splitlines()
    k = next(i for i, l in enumerate(lignes) if l.startswith(".tran"))
    lignes[k] = f".tran {PAS:g} {NPER * T:.6e} 0 {PAS:g} uic"
    t = "\n".join(lignes) + "\n"
    old = f"Bd   cmpa 0 V = v(cs) - {c['ic_seuil_A']:.6f}"
    assert t.count(old) == 1, old
    if not pwm:
        return t
    dref = c["ic_seuil_A"] / I_FS
    _, _, a0 = consigne(np.array([0.0]), dref, phi, fp)
    c0, _, _ = consigne(np.array([0.0]), dref, phi, fp)
    cf = 1 / (2 * math.pi * fp)
    t0 = (phi * T + T_ISO) % T
    blocs = ("* consigne : PWM (phase phi, ISO7710 18,5 ns), 2 pôles à fp, régime périodique au départ\n"
             f"Vpw  pw 0 PULSE(0 {I_FS:.9g} {t0:.9e} 1e-12 1e-12 {dref * T:.9e} {T:.6e})\n"
             f"Rf1  pw fa 1\nCf1  fa 0 {cf:.9e} ic={float(a0[0]):.9g}\n"
             f"Bf1  fab 0 V = v(fa)\nRf2  fab icf 1\nCf2  icf 0 {cf:.9e} ic={float(c0[0]):.9g}\n"
             "Bd   cmpa 0 V = v(cs) - v(icf)")
    t = t.replace(old, blocs)
    t = t.replace(".save v(csr)", ".save v(icf) v(csr)")
    if t0 + dref * T > T:
        # PULSE démarre à t0 : la partie qui déborde sur [0, t0 + dref·T − T] au
        # premier cycle est ajoutée par une seconde impulsion unique
        t = t.replace("Rf1  pw fa 1", f"Vpw0 pw0 0 PULSE(0 {I_FS:.9g} 0 1e-12 1e-12 {t0 + dref * T - T:.9e} 1)\n"
                      "Bpw  pws 0 V = v(pw) + v(pw0)\nRf1  pws fa 1")
    return t


def fiche(c2, pwm):
    f = ch.fiche(c2, "chaine")
    f = f.replace("pas_max_s = 5.0e-10", f"pas_max_s = {PAS:.1e}")
    if pwm:
        f = f.replace('commande = "PCMC, consigne fixe',
                      'commande = "PCMC, consigne PWM 200 kHz filtrée (2 pôles à fp), ISO7710 18,5 ns ; moyenne', 1)
    f = f.replace("chaîne de coupure, variante chaine", "ondulation de la consigne PCMC")
    f = f.replace("étape 4b-1 du plan", "étape 4c-1 du plan")
    import re
    f = re.sub(r'^justification_pas = ".*"$',
               'justification_pas = "l\'instant de basculement est arrondi au pas : erreur sur le courant crête ≤ 0,2 ns × (m₁ + Se) ≈ 0,4 mA, '
               'sous la tolérance de 1 mA ; pas posé, non revérifié à un autre pas en 4c"', f, flags=re.M)
    if pwm:
        f = re.sub(r'^grandeur = ".*"$',
                   'grandeur = "décalage du courant crête établi ΔIpk, décalage de la coupure au cycle 0 Δt, rapport α, '
                   'dus à l\'ondulation de consigne (écart au même cas en consigne continue)"', f, flags=re.M)
        f = re.sub(r'^reference = ".*"$',
                   'reference = "série de Fourier de la consigne filtrée : ΔIpk = r(t_trip), Δt = r/(m₁ + Se − c′) au basculement '
                   'mesuré de la référence, α avec Se_eff = Se − c′"', f, flags=re.M)
        f = re.sub(r'^controles = ".*"$',
                   'controles = "ΔIpk et Δt à 10 % ou 1 mA / 1 ns (le plus large) ; α à ±0,03 ; mode CCM : vallée > 0"', f, flags=re.M)
    return f


def cas():
    l = []
    A = {c["cas"]: c for c in g2.ATT["cas"]}
    for nc in CAS2:
        c2 = A[nc]
        for pwm in (False, True):
            fp_ = ICI / f"banc_ond_{nc}_{'pwm' if pwm else 'dc'}.toml"
            fp_.write_text(fiche(c2, pwm), encoding="utf-8")
        for dic in D_IC:
            grille = [(None, None)] + [(phi, fp) for fp in FP for phi in PHI]
            for phi, fp in grille:
                for nd, d in g2.DELTAS.items():
                    nom = f"{nc}_di{dic:g}_" + ("dc" if phi is None else f"fp{fp / 1e3:g}k_phi{round(8 * phi)}") + f"_{nd}"
                    dd = ICI / "runs" / "ondulation" / nom
                    dd.mkdir(parents=True, exist_ok=True)
                    p = dd / "c.cir"
                    pwm = phi is not None
                    p.write_text(netlist(c2, dic, phi or 0.0, fp or 15e3, d, pwm), encoding="utf-8")
                    l.append(dict(cas=nc, dic=dic, phi=phi, fp=fp, delta=nd, cir=p,
                                  fiche=ICI / f"banc_ond_{nc}_{'pwm' if pwm else 'dc'}.toml"))
    return l


def cycles(raw, ic_ref):
    r = lire(raw)
    t = np.asarray(r.x, float)
    tr = lambda s: np.real(np.asarray(r.trace(s), float))     # noqa: E731
    im = tr("i(l1)") + tr("i(l2)")
    g = tr("v(g)")
    out = []
    for n in range(NPER):
        s = (t >= n * T) & (t <= (n + 1) * T)
        to = croise(t[s], g[s], 0.5, -1)
        out.append(dict(n=n, vallee=float(np.interp(n * T, t, im)), crete=float(im[s].max()),
                        t_off=float(to[0] - n * T) if len(to) else None,
                        par_fenetre=bool(not len(to) or to[0] - n * T > g2.DMAX * T - 1e-9)))
    return out


def main():
    cirs = cas()
    if "--mesure" not in sys.argv:
        ko = 0
        for x in cirs:
            if gd.avant_vol(x["cir"].read_text(encoding="utf-8"),
                            tomllib.loads(x["fiche"].read_text(encoding="utf-8"))).refuse:
                ko += 1
                if ko == 1:
                    print(gd.avant_vol(x["cir"].read_text(encoding="utf-8"),
                                       tomllib.loads(x["fiche"].read_text(encoding="utf-8"))).rapport())
        print(f"gendarme : {len(cirs)} netlists, {ko} refus")
        if ko:
            raise SystemExit("refusé")
        tem = next(x for x in cirs if (x["cas"], x["dic"], x["fp"], x["phi"], x["delta"]) == TEMOIN)
        t0 = time.time()
        r = lance(tem["cir"], tem["cir"].parent, timeout=900)
        dt = time.time() - t0
        print(f"témoin : {dt:.1f} s, ok={r['ok']} ; estimation du lot {dt * len(cirs) / 12 / 60:.1f} min")
        if not r["ok"]:
            raise SystemExit(r["diagnostic"])
        if dt * len(cirs) / 12 > 7200:
            raise SystemExit("lot estimé à plus de 2 h : à réduire")
        reste = [x for x in cirs if x is not tem]
        t0 = time.time()
        rs = lance_parallele([{"netlist": x["cir"], "dossier": x["cir"].parent, "timeout": 1800} for x in reste])
        print(f"lot : {len(reste)} cas en {time.time() - t0:.0f} s, {sum(not q['ok'] for q in rs)} échecs")
        for x, q in zip(reste, rs):
            if not q["ok"]:
                print("  échec", x["cir"].parent.name, q["diagnostic"][:200])
    A = {c["cas"]: c for c in g2.ATT["cas"]}
    run = {}
    for x in cirs:
        run[(x["cas"], x["dic"], x["phi"], x["fp"], x["delta"])] = cycles(x["cir"].with_suffix(".raw"), 0)
    res = []
    for nc in CAS2:
        c2 = A[nc]
        for dic in D_IC:
            ref = run[(nc, dic, None, None, "ref")]
            ipk_dc = float(np.mean([q["crete"] for q in ref[-N_FIN:]]))
            toff_dc = float(np.mean([q["t_off"] for q in ref[-N_FIN:]]))
            for fp in FP:
                for phi in PHI:
                    a = attendu(c2, dic, phi, fp)
                    # cycle 0 : la référence (consigne continue) ne bascule pas à t_trip0,
                    # sa vallée de départ étant celle de l'étape 2 : r et c′ sont lus à son
                    # instant de basculement mesuré (coupure − 78 ns)
                    tb0 = ref[0]["t_off"] - T_OFF_RET
                    cb, dcb, _ = consigne(np.array([tb0]), a["dref"], phi, fp)
                    a["t_bascule_cycle0_ref"] = tb0
                    a["r_cycle0"] = float(cb[0] - a["ic"])
                    a["dt_trip_cycle0"] = a["r_cycle0"] / (c2["m1_A_s"] + c2["se_A_s"] - float(dcb[0]))
                    a["dt_trip_plan"] = a["r_cycle0"] / (c2["m1_A_s"] + c2["se_A_s"])
                    rr = {nd: run[(nc, dic, phi, fp, nd)] for nd in g2.DELTAS}
                    ss = rr["ref"][-N_FIN:]
                    dI = float(np.mean([q["crete"] for q in ss])) - ipk_dc
                    dt0 = rr["ref"][0]["t_off"] - ref[0]["t_off"]
                    als = [f["alpha"] for f in (alpha(rr["ref"], rr["plus"]), alpha(rr["ref"], rr["moins"]))
                           if f["alpha"] is not None]
                    m = dict(cas=nc, dic=dic, dref=a["dref"], fp=fp, phi=phi, attendu=a,
                             dIpk=dI, dt_trip_cycle0=dt0, alpha=float(np.mean(als)) if als else None,
                             t_off_ss=float(np.mean([q["t_off"] for q in ss])), t_off_dc=toff_dc,
                             dispersion_ipk_ss=float(np.ptp([q["crete"] for q in ss])))
                    tolI = max(1e-3, 0.1 * abs(a["dIpk"]))
                    tolt = max(1e-9, 0.1 * abs(a["dt_trip_cycle0"]))
                    m["ok_dIpk"] = bool(abs(dI - a["dIpk"]) <= tolI)
                    m["ok_dt"] = bool(abs(dt0 - a["dt_trip_cycle0"]) <= tolt)
                    m["ok_alpha"] = bool(m["alpha"] is not None and abs(m["alpha"] - a["alpha"]) <= 0.03)
                    res.append(m)
                    print(f"{nc:18s} dref {a['dref']:.3f} fp {fp / 1e3:4.0f}k φ {phi:.3f}T  "
                          f"ΔIpk {1e3 * dI:+7.2f} mA (att {1e3 * a['dIpk']:+7.2f})  "
                          f"Δt0 {1e9 * dt0:+6.2f} ns (att {1e9 * a['dt_trip_cycle0']:+6.2f}, plan {1e9 * a['dt_trip_plan']:+6.2f})  "
                          f"α {m['alpha'] if m['alpha'] is None else round(m['alpha'], 3)} (att {a['alpha']:+.3f}, "
                          f"sans ondulation {a['alpha_dc']:+.3f})  "
                          f"{'OK' if m['ok_dIpk'] and m['ok_dt'] and m['ok_alpha'] else 'ÉCART'}")
    n_ok = sum(m["ok_dIpk"] and m["ok_dt"] and m["ok_alpha"] for m in res)
    print(f"conformes : {n_ok}/{len(res)} (ΔIpk {sum(m['ok_dIpk'] for m in res)}, "
          f"Δt {sum(m['ok_dt'] for m in res)}, α {sum(m['ok_alpha'] for m in res)})")
    (ICI / "etape4c_ondulation_resultats.json").write_text(json.dumps(dict(
        date=time.strftime("%Y-%m-%d"), I_FS=I_FS, cas=res), indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
