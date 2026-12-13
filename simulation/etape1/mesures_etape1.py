"""Mesures de l'étape 1, communes au lancement et aux campagnes de convergence.

Toutes les mesures portent sur la fenêtre enregistrée, qui commence à
t_debut = t_fin - N_FEN périodes (.tran ... tstart) et compte un nombre entier
de périodes :
  - Vout moyen sur les N_MESURE dernières périodes (intégrale temporelle) ;
  - ΔI = max - min du courant magnétisant im = I(L1) + I(L2), SUR LA
    DERNIÈRE PÉRIODE ;
  - courant de vallée = min de im sur la dernière période ;
  - oscillation lente : crête à crête des moyennes de Vout par période, sur
    les N_FEN périodes, par intégrale cumulée interpolée aux bornes exactes ;
  - durée de conduction effective, par les franchissements de v(ns) au
    milieu de l'excursion (Vout - Vin)/2, interpolés : résolution limitée à
    l'espacement des échantillons autour du front : sous la ps à 20 ns de
    pas, plusieurs centaines de ps à 5 et 2 ns (trou de 500 ps après le front) ;
  - chute de la diode au pic du courant secondaire ;
  - bilan de puissance avec le terme de stockage, passé à gendarme.bilan_ferme
    et à gendarme.apres_mesure.
"""
import pathlib
import sys

import numpy as np

SKILLS = pathlib.Path(r"C:/Users/Nicolas/workspace_ccstheia/.claude/skills")
sys.path.insert(0, str(SKILLS / "sim-spice" / "scripts"))
sys.path.insert(0, str(SKILLS / "sim-commun"))
from simcommun import lire                     # noqa: E402
from simcommun.mesures import moyenne           # noqa: E402
import gendarme as gd                            # noqa: E402

N_FEN = 200      # périodes enregistrées en fin de run
N_MESURE = 100   # périodes de la moyenne de Vout


def _tr(r, nom):
    return np.real(r.trace(nom))


def _cum(t, y):
    return np.concatenate(([0.0], np.cumsum(0.5 * (y[1:] + y[:-1]) * np.diff(t))))


def _croisements(t, y, niveau, sens):
    s = np.sign(y - niveau)
    if sens == "descendant":
        k = np.nonzero((s[:-1] > 0) & (s[1:] <= 0))[0]
    else:
        k = np.nonzero((s[:-1] < 0) & (s[1:] >= 0))[0]
    return t[k] + (niveau - y[k]) * (t[k + 1] - t[k]) / (y[k + 1] - y[k])


def _marches(t, ys, instants, gap=1e-11):
    """Insère une marche aux instants de commutation commandés.

    Quand ngspice n'enregistre pas d'échantillon juste après un front (500 ps
    de trou constatés à 5 et 2 ns de pas), les trapèzes traversent la
    commutation comme une rampe : 0,5·Δt·V·I par front, soit 0,018 % de Pin
    sur R1. On coupe chaque intervalle qui contient un instant commandé :
    valeur de gauche jusqu'à l'instant, valeur de droite juste après.
    Sert au bilan seulement ; la durée de conduction est mesurée sur les
    échantillons bruts, pour ne pas supposer ce qu'on mesure."""
    j = np.searchsorted(t, instants, side="right") - 1
    ok = (j >= 0) & (j < len(t) - 1)
    j, te = j[ok], np.asarray(instants)[ok]
    ok = (t[j + 1] - t[j] > gap) & (te > t[j]) & (te < t[j + 1])
    j, te = j[ok], te[ok]
    tn = np.concatenate((t, te, te + 1e-15))
    ordre = np.argsort(tn, kind="stable")
    out = []
    for y in ys:
        yn = np.concatenate((y, y[j], y[j + 1]))
        out.append(yn[ordre])
    return tn[ordre], out


def mesure(raw, vin, vout_vise, r_charge, fsw, duty, r_esr, l=10e-6, c=660e-6,
           r_on=1e-3, r_off=1e6):
    T = 1 / fsw
    r = lire(raw)
    t = np.asarray(r.x, float)
    t_fin = t[-1]
    t0 = t_fin - N_FEN * T
    k = t >= t0 - 1e-15
    t = t[k]
    vo = _tr(r, "v(nout)")[k]
    vns = _tr(r, "v(ns)")[k]
    vnp = _tr(r, "v(np)")[k]
    vc = _tr(r, "v(nesr)")[k]
    i1 = _tr(r, "i(l1)")[k]
    i2 = _tr(r, "i(l2)")[k]
    iv = _tr(r, "i(v1)")[k]
    im = i1 + i2

    # Vout moyen, N_MESURE dernières périodes
    km = t >= t_fin - N_MESURE * T - 1e-15
    vo_moy = moyenne(t[km], vo[km])

    # dernière période
    kd = t >= t_fin - T - 1e-15
    di = float(im[kd].max() - im[kd].min())
    ival = float(im[kd].min())

    # oscillation lente : moyennes par période exactes
    bornes = t0 + np.arange(N_FEN + 1) * T
    pm = np.diff(np.interp(bornes, t, _cum(t, vo))) / T
    osc_pp = float(pm.max() - pm.min())
    pente = float(np.polyfit(np.arange(N_FEN), pm, 1)[0] / T)   # V/s

    # durée de conduction effective
    niv = 0.5 * (vout_vise - vin)
    tf = _croisements(t, vns, niv, "descendant")
    tr = _croisements(t, vns, niv, "montant")
    ton = []
    for a in tf:
        b = tr[tr > a]
        if len(b) and b[0] - a < T:
            ton.append(b[0] - a)
    ton = np.array(ton)
    ton_ecart_ns = float((ton.mean() - duty * T) * 1e9) if len(ton) else None
    ton_std_ps = float(ton.std() * 1e12) if len(ton) else None

    # chute de la diode au pic du courant secondaire
    kp = int(np.argmax(i2))
    vf = float(vns[kp] - vo[kp])

    # bilan de puissance, avec stockage, sur les N_FEN périodes
    kk = np.arange(int(np.floor(t[0] / T)), int(np.ceil(t[-1] / T)) + 1)
    inst = np.sort(np.concatenate((kk * T, kk * T + duty * T)))
    t, (vo, vns, vnp, vc, i1, i2, iv) = _marches(t, (vo, vns, vnp, vc, i1, i2, iv), inst)
    im = i1 + i2
    tw = t[-1] - t[0]
    m = lambda y: float(_cum(t, y)[-1] / tw)
    pin = -vin * m(iv)
    pout = m(vo ** 2) / r_charge
    ic = i2 - vo / r_charge
    # interrupteur : résistance R_on (passant) ou R_off (bloqué). On intègre
    # R_on·i² et v²/R_off plutôt que v·i : à travers une commutation de 1 ps,
    # les trapèzes sur v·i entre deux échantillons espacés laissent jusqu'à
    # 0,02 % de Pin de résidu (constaté à 5 et 2 ns de pas).
    passant = vnp < 0.5 * vin
    p_sw = np.where(passant, r_on * i1 ** 2, vnp ** 2 / r_off)
    pertes = {"interrupteur": m(p_sw), "diode": m((vns - vo) * i2),
              "esr": r_esr * m(ic ** 2)}
    stock = (0.5 * l * (im[-1] ** 2 - im[0] ** 2) + 0.5 * c * (vc[-1] ** 2 - vc[0] ** 2)) / tw
    g_bilan = gd.bilan_ferme(pin, pout, pertes, stockage=stock, tol=0.02)
    v_apres = gd.apres_mesure({"pin": pin - stock, "pout": pout, "pertes": pertes},
                              tol=0.005)
    residu = pin - pout - sum(pertes.values()) - stock
    return dict(
        vout_moy=vo_moy, delta_i=di, ival=ival,
        osc_pp_mV=1e3 * osc_pp, pente_mV_par_ms=pente,
        ton_ecart_ns=ton_ecart_ns, ton_std_ps=ton_std_ps, vf_diode_mV=1e3 * vf,
        pin=pin, pout=pout, pertes=pertes, stockage=stock,
        stockage_pct_pin=100 * stock / pin, residu_pct_pin=100 * residu / pin,
        bilan_griefs=[str(x) for x in g_bilan] + [str(x) for x in v_apres.griefs],
        bilan_ok=(not any("REFUS" in str(x) for x in g_bilan)) and not v_apres.refuse,
    )
