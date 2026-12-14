"""Étape 6, recoupement LTspice : démarrage filament chaud en R1, VMC et PCMC,
avec l'étage de puissance de l'étape 5d (fuites explicites).

Étage de puissance (étape 5d, `runs/5d_fuite_R1`) : IPD050N10N5 (modèle
Infineon) avec son pilote UCC27517 + R11, SMCJ43A avec sa capacité de
jonction, T-modèle du MSD1514 (2 × 0,202 µH de fuite, 9,798 µH magnétisante),
Q2 bloqué et diode idéale Vfwd 50 mV (décision du concepteur, 2026-12-14),
D4 SMCJ54A. Pas de C_nœud de 2 nF : Coss et Cj sont dans les modèles.

Commande : celle de la netlist ngspice du même scénario (correcteur
échantillonné, chaîne de mesure, consigne PWM, rampe, protection, saut de
cycle), dont les éléments XSPICE sont traduits en portes LTspice :
  - comparateurs : sources B u(·), sorties 0/1 ;
  - bascules SR : deux NOR croisés (borne 6 = sortie inversée), Td = 1 ns ;
  - retard 43 ns à l'allumage / 78 ns à la coupure : OU de deux BUF retardés.
La grille (0/1) est lissée par 1 Ω / 1 nF puis portée à 8,25 V, comme le
générateur de l'étape 5.

Démarrage tout à zéro : le point de repos (Vout = 0, Q1 bloqué) se calcule
sans .ic ni uic (refus D1 du gendarme avec un modèle encapsulé).
"""
import json
import pathlib
import re
import sys
import time

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import gen_etape6 as g6                                  # noqa: E402
from ltspice_run import lance_lot                         # noqa: E402
from simcommun import lire                                # noqa: E402

MODELE = "C:/Users/Nicolas/workspace_ccstheia/KICAD-HT/simulation/models/IPD050N10N5.lib"
LOG = "Vhigh=1 Vlow=0 Trise=1n"
CAS = [("pcmc", "R1"), ("vmc", "R1")]

PUISSANCE = """.include "{modele}"
V1   vin 0 DC {vin}
Rp   vin nl 0.029
Vl1  nl nl1 DC 0
L1   nl1 n1 2.020400e-07 ic=0
Lm1  n1 np 9.797960e-06 ic=0
Lm2  nd n2 9.797960e-06 ic=0
L2   n2 ns 2.020400e-07 ic=0
K1   Lm1 Lm2 1
* grille : commande 0/1 lissée, 8,25 V ; pilote UCC27517 + R11 (étape 5)
Rgf  gc gf 1
Cgf  gf 0 1n
Bgd  g 0 V = 8.25 * v(gf)
Bdrv g ngd I = (v(g)-v(ngd)) * (0.645161 + (0.166667-0.645161) * (0.5+0.5*tanh((v(g)-v(ngd))/0.05)))
R7   ngd nsw 100k
X1   np ngd nsw IPD050N10N5
Vsh  nsw 0 DC 0
Vcl  np ncl DC 0
Dcl  0 ncl DCL
Rs   ns nout 0.019
X2   nd ngd2 0 IPD050N10N5
Rd4  nd nd4 1.566
Dd4  0 nd4 D54
* U12 remplacé par une diode idéale (Q2 bloqué, Coss conservée)
Vg2  ngd2 0 0
Dsr  0 nd DSR
.model DSR D(Ron=5m Roff=100Meg Vfwd=0.05)
.model D54 D(BV=60.0 IBV=0.001 CJO=1.2022e-09 VJ=0.7 M=0.3584)
.model DCL D(BV=47.8 IBV=0.001 RS=1 CJO=1.476e-09 VJ=0.7 M=0.3604)
Rc   nout nesr 0.00325
C1   nesr 0 0.00066
Rdiv nout 0 61000
Vld  ld 0 DC 1
Bl   nout 0 I = v(nout) * v(ld) / {r:g}
"""

LOGIQUE_PCMC = f"""* logique PCMC (portes LTspice)
Bdcmp dcmp 0 V = u(v(cmpa))
Bdprt dprt 0 V = u(v(cmpp))
Bdok  dok  0 V = u(v(okv))
Aou  dcmp dprt 0 0 0 x_ou dcp 0 OR {LOG}
Aet  dcp bl 0 0 0 x_et drst 0 AND {LOG}
Atr  dprt bl 0 0 0 x_tr dtrp 0 AND {LOG}
Aset st dok 0 0 0 x_se dset 0 AND {LOG}
Aq1  drst qn 0 0 0 arm x_q1 0 OR {LOG} Td=1n
Aq2  dset arm 0 0 0 qn x_q2 0 OR {LOG} Td=1n
Ad1  arm 0 0 0 0 x_d1 a43 0 BUF {LOG} Td=43n
Ad2  arm 0 0 0 0 x_d2 a78 0 BUF {LOG} Td=78n
Ad3  a43 a78 0 0 0 x_d3 varm 0 OR {LOG}
At1  st trln 0 0 0 vtr x_t1 0 OR {LOG} Td=1n
At2  dtrp vtr 0 0 0 trln x_t2 0 OR {LOG} Td=1n
Bg   gc 0 V = v(win) * v(varm)
"""

LOGIQUE_VMC = f"""* logique VMC (portes LTspice) : protection seule
Bdprt dprt 0 V = u(v(cmpp))
Atr  dprt bl 0 0 0 x_tr dtrp 0 AND {LOG}
Aq1  dtrp qn 0 0 0 arm x_q1 0 OR {LOG} Td=1n
Aq2  st arm 0 0 0 qn x_q2 0 OR {LOG} Td=1n
Ad2  arm 0 0 0 0 x_d2 a78 0 BUF {LOG} Td=78n
Ad3  arm a78 0 0 0 x_d3 varm 0 OR {LOG}
At1  st trln 0 0 0 vtr x_t1 0 OR {LOG} Td=1n
At2  dtrp vtr 0 0 0 trln x_t2 0 OR {LOG} Td=1n
Bg   gc 0 V = u(v(dcmd) - v(saw)) * v(varm)
"""

RETIRE = {"V1", "Rp", "Vl1", "L1", "L2", "K1", "B1", "Vsh", "Cn", "Vcl", "Dcl", "Rs", "D1", "Rc",
          "C1", "Rdiv", "Vld", "Bl", "Bg", "Rgf", "Cgf", "Rvarm", "Rvtr", "Bok"}


def traduit(c):
    """Netlist LTspice du scénario `c` à partir de sa netlist ngspice."""
    b = c["b"]
    src = c["cir"].read_text(encoding="utf-8")
    garde = []
    for l in src.splitlines()[1:]:
        s = l.split()
        if not s or l.startswith("*"):
            continue
        if s[0][0] in "Aa" or s[0] in RETIRE:
            continue
        if s[0].lower() in (".save", ".tran", ".end", ".options"):
            continue
        if s[0].lower() == ".model" and s[1] not in ("SHM", "SRZ"):
            continue
        l = re.sub(r"\s+ic=\S+$", "", l)               # point de repos calculé
        if s[0].startswith("T"):
            l = l.replace("Z0=", "Zo=").replace("TD=", "Td=")
        garde.append(l)
    txt = [f"* Étape 6, recoupement LTspice : {b['mode']} {b['point']} {c['sc']} ; étage de puissance de l'étape 5d"]
    txt.append(PUISSANCE.format(modele=MODELE, vin=b["vin"], r=b["r"]))
    if b["mode"] == "pcmc":
        txt.append("Bok  okv 0 V = v(uh) - 1e-6")
    txt += garde
    txt.append(LOGIQUE_PCMC if b["mode"] == "pcmc" else LOGIQUE_VMC)
    fin = float(re.search(r"^\.tran \S+ (\S+)", src, re.M).group(1))
    txt += [".options reltol=1e-5 plotwinsize=0",
            ".save v(nout) v(nesr) v(uh) v(ph) v(vtr) v(ld) v(ref) v(np) v(nd) i(Vl1)",
            f".tran 20n {fin:.9e} 0 1.85e-09", ".end"]
    return "\n".join(txt) + "\n"


MONTAGE = {
    "inductance": "9.798 µH magnétisante + 2 × 0.202 µH de fuite : schéma en T de MSD1514-103ME 10 µH, 1:1, k = 0.9798",
    "diode": "redresseur synchrone : Q2 IPD050N10N5 (modèle Infineon), D4 SMCJ54A avec Cj (Bourns p.4) ; commande U12 : diode idéale Vfwd 50 mV, Ron 5 mΩ, Q2 bloqué (décision du concepteur 2026-12-14)",
    "interrupteur": "IPD050N10N5, modèle Infineon OptiMOS5 (models/IPD050N10N5.lib), piloté par UCC27517 sous 8,25 V via R11 = 1 Ω (ROH 5 Ω, ROL 0,55 Ω, fiche SLUSAY4D p.6), commande en boucle fermée de l'étape 6 (portes LTspice)",
}


def fiche_lt(c):
    """Fiche du démarrage ngspice, montage remplacé par celui de l'étape 5d."""
    f = c["fiche"].read_text(encoding="utf-8")
    out = []
    for l in f.splitlines():
        k = l.split("=")[0].strip()
        if k in MONTAGE and "[montage]" in "\n".join(out):
            l = f'{k:13s} = "{MONTAGE[k]}"'
        if k == "dvdt_v_ns":
            l = "dvdt_v_ns = 6"
        if k == "justification_vitesse":
            l = ('justification_vitesse = "fixée par le modèle de Q1 et le pilote réel (étape 5) : '
                 'Ipk / Coss ≈ 4,5 A / 0,8 nF ≈ 6 V/ns à la coupure"')
        out.append(l)
    txt = "\n".join(out).replace("grille réduite,", "grille réduite, recoupement LTspice (étage de l'étape 5d),", 1)
    return txt.replace('rp_rs         =', 'noeud         = "Coss de Q1 (modèle Infineon) et clamp SMCJ43A avec sa capacité de jonction ; pas de C_nœud POSÉE"\nrp_rs         =', 1) + "\n"


def main():
    import tomllib
    import gendarme as gd
    cs = {(c["mode"], c["point"], c["sc"]): c for c in g6.cas()}
    cirs = []
    for mode, pt in CAS:
        c = cs[(mode, pt, "demarrage")]
        d = ICI / "runs_lt" / f"{mode}_{pt}"
        d.mkdir(parents=True, exist_ok=True)
        p = d / "demarrage_lt.cir"
        p.write_text(traduit(c), encoding="utf-8")
        fp = d / "banc_demarrage_lt.toml"
        fp.write_text(fiche_lt(c), encoding="utf-8")
        r = gd.avant_vol(p.read_text(encoding="utf-8"), tomllib.loads(fp.read_text(encoding="utf-8")))
        if r.refuse:
            print(r.rapport())
            raise SystemExit(f"gendarme : refus sur {p}")
        cirs.append(p)
    if "--ecrit" in sys.argv:
        return
    t0 = time.time()
    res = lance_lot(cirs, procs=2, delai=7200.0)
    print(f"LTspice : {len(cirs)} cas en {time.time() - t0:.0f} s")
    for k, r in res.items():
        print(k, "OK" if r["ok"] else f"ECHEC : {r['diagnostic']}")


def comprime_lt(dossier):
    """.raw LTspice -> .npz au format des cas ngspice (grille de 0,5 µs)."""
    raw = pathlib.Path(dossier) / "demarrage_lt.raw"
    r = lire(raw)
    t = np.asarray(r.x, dtype=float)
    tg = np.arange(0.0, t[-1] + 0.25e-6, 0.5e-6)
    x = {k.lower(): np.asarray(v, dtype=float) for k, v in r.traces.items()}
    vtr = x["v(vtr)"] > 0.5
    resume = dict(ipk_max=float(x["v(ph)"].max()), n_trip=int(np.sum(vtr[1:] & ~vtr[:-1])),
                  t_fin=float(t[-1]), n_pas=int(len(t)), vout_max=float(x["v(nout)"].max()),
                  vout_t0=float(x["v(nout)"][0]), vtr_t0=float(x["v(vtr)"][0]))
    np.savez_compressed(raw.with_suffix(".npz"), t=tg,
                        **{k[2:-1]: np.interp(tg, t, v) for k, v in x.items()}, resume=json.dumps(resume))
    return resume


if __name__ == "__main__":
    main()
