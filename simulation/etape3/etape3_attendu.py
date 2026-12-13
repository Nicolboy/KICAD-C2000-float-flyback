"""Étape 3 : valeurs attendues des boucles externes, tirées du modèle de l'étape 0.

Pour chaque boucle (correcteur × point), on reprend le modèle échantillonné
exact de l'étape 0 (etape0_pcmc_correcteurs.py) :
  - régime établi : courant de vallée, tension de Cout, commande u (D en VMC,
    seuil de courant ic en PCMC), qui servent de conditions initiales ;
  - gain de boucle L(f) = G(z)·h_mesure·correcteur (·h_cons en PCMC), avec le
    retard numérique de 1,5 T et les pôles du RC-RC à 15 kHz, comme au
    réglage (§H.4) ;
  - fc et MP par etape0_pcmc_correcteurs.marges ;
  - L aux fréquences d'injection, choisies sous-multiples entiers de fsw
    (f = fsw/N) : une fenêtre d'un nombre entier de périodes d'injection
    contient alors un nombre entier de périodes de découpage, et l'ondulation
    ne fuit pas dans la projection de Fourier.

Boucles : correcteurs VMC et PCMC réglés en R1, aux points R1 (CCM), R2
(DCM) et coin 11 V / 12,6 V (CCM, D > 0,5).

Sortie : etape3_attendu.json.
"""
import json
import math
import pathlib
import sys

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / "etape0"))
import etape0_analytique as e0              # noqa: E402
import etape0_pcmc_correcteurs as pc        # noqa: E402

T = pc.T
FSW = 1 / T
T_DIG = 1.5 * T
FP = 15e3
POINTS = {"R1": (15.0, 8.4, 12.6), "R2": (25.0, 8.4, 5.5), "coin": (11.0, 8.4, 12.6)}
CORRECTEURS = ("vmc_R1", "pcmc_R1")
FACTEURS = (0.7, 0.85, 1.0, 1.2, 1.4)


def v_fs():
    """Pleine échelle de consigne, même calcul que etape0_pcmc_correcteurs.main()."""
    res0 = [e0.point(v, r, o) for (cab, r, o) in e0.GRILLE for v in e0.VINS]
    ton_max = max(p["d"] for p in res0) * T
    return e0.I_PROT * e0.GAIN_I + pc.SE * e0.GAIN_I * ton_max


def corr_fn(nom, c):
    k, par = c["k"], c["params"]
    if nom.startswith("vmc"):
        return lambda f: pc.corr_typeIII(f, k, *par)
    return lambda f: pc.corr_pi(f, k, *par)


def frequences(fc):
    ns = sorted({max(2, round(FSW / (fc * a))) for a in FACTEURS}, reverse=True)
    return [(n, FSW / n) for n in ns]


def main():
    pc.V_FS = v_fs()
    cor = json.loads((ICI.parent / "etape0" / "etape0_pcmc_correcteurs.json")
                     .read_text(encoding="utf-8"))["correcteurs"]
    sortie = dict(
        T=T, t_dig=T_DIG, fp_cons=FP, V_FS=pc.V_FS, GAIN_I=e0.GAIN_I,
        K_FB=e0.K_FB, F_DIV=e0.F_DIV, F_AMC=e0.F_AMC, F_RC=e0.F_RC, T_AMC=e0.T_AMC,
        L=pc.L, C=pc.C, RP=pc.RP, RS=pc.RS, ESR=pc.ESR, SE=pc.SE, T_D=pc.T_D,
        T_BLANK=pc.T_BLANK, D_MAX=pc.D_MAX,
        correcteurs={n: cor[n] for n in CORRECTEURS}, boucles=[])
    for nc in CORRECTEURS:
        mode = "vmc" if nc.startswith("vmc") else "pcmc"
        corr = corr_fn(nc, cor[nc])
        for np_, (vin, r, vout) in POINTS.items():
            p = e0.point(vin, r, vout)
            lin = pc.lineaire(p, mode)
            fp = FP if mode == "pcmc" else None
            m = pc.marges(pc.boucle(pc.F, lin, mode, corr, T_DIG, fp))
            finj = frequences(m["fc"])
            fs = np.array([f for _, f in finj])
            h = pc.boucle(fs, lin, mode, corr, T_DIG, fp)
            b = dict(
                boucle=f"{nc}_{np_}", correcteur=nc, mode=mode, point=np_,
                vin=vin, r=r, vout=vout, ccm=bool(lin["ccm"]),
                u0=float(lin["u"]), ival0=float(lin["x"][0]), vc0=float(lin["x"][1]),
                t_on=float(lin["t_on"]), ipk=float(lin["ipk"]),
                fc=float(m["fc"]), pm=float(m["pm"]), mg=m["mg"], n_croisements=m["n_croisements"],
                injection=[dict(n=n, f=f, mag_db=float(20 * math.log10(abs(hh))),
                                phase_deg=float(math.degrees(np.angle(hh))))
                           for (n, f), hh in zip(finj, h)])
            if mode == "pcmc":
                b["d_ref0"] = b["u0"] * e0.GAIN_I / pc.V_FS
            sortie["boucles"].append(b)
            print(f"{b['boucle']:13s} {'CCM' if b['ccm'] else 'DCM'}  u0 {b['u0']:.5f}"
                  f"  ival {b['ival0']:.4f}  vc {b['vc0']:.4f}  fc {b['fc']:7.1f} Hz"
                  f"  MP {b['pm']:5.2f}°  N {[n for n, _ in finj]}")
    (ICI / "etape3_attendu.json").write_text(json.dumps(sortie, indent=1, ensure_ascii=False),
                                             encoding="utf-8")


if __name__ == "__main__":
    main()
