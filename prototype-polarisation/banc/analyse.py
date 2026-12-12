"""Lecture de la forme d'onde du drain de Q1 en mode discontinu (DCM).

Ici « vin » désigne la tension du rail primaire de T1 (RAIL_3V3_DIG, sortie de
l'OKI-78SR, 5 V aujourd'hui), pas VIN = entrée de l'OKI sur J3 (10,5 V).

Fonctions pures (numpy seul), testées sur données synthétiques avant tout
usage sur le banc (voir `test_banc.py`).

Pourquoi le repliement sur la période : en DCM, après la démagnétisation, le
drain résonne autour de Vin avec une amplitude qui vaut au départ
(plateau - Vin). Les creux de cette résonance descendent sous le seuil de
conduction et un simple détecteur de seuil les confond avec des t_on. Le PWM
et l'oscilloscope de l'AD2 sont cadencés par la même horloge : la conduction
est la zone basse la plus LONGUE du profil replié, d'une durée ~ D·T, alors
qu'un creux de résonance dure moins d'une demi-période de résonance.
"""
from __future__ import annotations

import numpy as np

N_SPIRES = 10        # rapport secondaire/primaire de T1 (LPR6235-253LMR, 1:10)
VF_BAS20 = 0.7       # chute directe retenue pour le BAS20


def vout_depuis_plateau(plateau, vin, n=N_SPIRES, vf=VF_BAS20):
    """Plateau de démagnétisation : Vdrain = Vin + (VOUT + Vf)/n."""
    return n * (plateau - vin) - vf


def _frequence_hysteresis(r, dt, h):
    """Fréquence par passages à zéro avec hystérésis ±h (le bruit sur une
    résonance déjà amortie multiplierait les passages)."""
    etat, bascules = 0, []
    for i, x in enumerate(r):
        if x > h and etat <= 0:
            etat = 1
            bascules.append(i)
        elif x < -h and etat >= 0:
            etat = -1
            bascules.append(i)
    if len(bascules) < 4:
        return np.nan
    return (len(bascules) - 1) / 2 / ((bascules[-1] - bascules[0]) * dt)


def analyse_drain(t, v, fsw, d, *, seuil_rel=0.35, saut_off=150e-9, fenetre_vin=3e-6):
    """Découpe le drain en phases et mesure Vin, plateau, t_on, t_démag, pic.

    t, v : temps [s] et tension drain [V] (déjà multipliée par la sonde).
    fsw  : fréquence de découpage [Hz] ; d : rapport cyclique commandé.

    Rend un dict ; `ok` faux avec `raison` si la conduction n'est pas
    trouvée. Les grandeurs sont des médianes sur les périodes complètes ;
    les tableaux par période sont rendus aussi pour juger de la dispersion.
    """
    v = np.asarray(v, float)
    dt = float(t[1] - t[0])
    p = int(round(1.0 / (fsw * dt)))
    nper = len(v) // p
    res = {"ok": False, "pic": float(v.max()), "moyenne": float(v.mean())}
    if d <= 0 or nper < 3:
        res["raison"] = "PWM à l'arrêt" if d <= 0 else "moins de 3 périodes"
        res["vin"] = float(np.median(v))
        return res

    pli = v[: nper * p].reshape(nper, p).mean(0)
    vmed = float(np.median(pli))
    seuil = seuil_rel * vmed
    lg = max(3, int(round(0.8 * d * p)))
    # moyenne glissante circulaire de longueur lg : minimum = conduction
    cum = np.concatenate([[0.0], np.cumsum(np.concatenate([pli, pli[:lg]]))])
    glisse = (cum[lg:lg + p] - cum[:p]) / lg
    phi = int(np.argmin(glisse))
    if glisse[phi] > seuil:
        res["raison"] = f"aucune zone basse de {lg * dt * 1e9:.0f} ns sous {seuil:.2f} V"
        res["vin"] = vmed
        return res

    # étend la zone basse du profil replié autour de son centre : l'argmin
    # de la moyenne glissante n'est pas forcément le début de la conduction
    c = (phi + lg // 2) % p
    deb, fin_c = c, c
    while pli[(deb - 1) % p] < seuil and (c - deb) < p // 2:
        deb -= 1
    while pli[(fin_c + 1) % p] < seuil and (fin_c - c) < p // 2:
        fin_c += 1
    marge = 10
    ons, offs = [], []
    for k in range(-1, nper + 1):
        a = k * p + deb - marge
        b = k * p + fin_c + 1 + marge
        if a < 0 or b >= len(v):
            continue
        bas = np.nonzero(v[a:b] < seuil)[0]
        if len(bas) < 3:
            continue
        ons.append(a + bas[0])
        offs.append(a + bas[-1] + 1)
    ons, offs = np.array(ons), np.array(offs)
    if len(ons) < 2:
        res["raison"] = "moins de 2 conductions complètes"
        res["vin"] = vmed
        return res

    i_saut = int(round(saut_off / dt))
    n_vin = int(round(fenetre_vin / dt))
    n_debut = max(3, int(round(80e-9 / dt)))
    lignes = []
    for k in range(len(ons) - 1):
        on, off, suivant = ons[k], offs[k], ons[k + 1]
        if suivant - off < i_saut + n_vin:
            continue
        vin_k = float(v[suivant - n_vin:suivant].mean())
        seg = v[off + i_saut:suivant]
        p0 = float(np.median(seg[:n_debut]))
        if p0 - vin_k < 0.3:
            continue
        sous = np.nonzero(seg < vin_k + 0.5 * (p0 - vin_k))[0]
        fin = int(sous[0]) if len(sous) else len(seg)
        plateau_k = float(np.median(seg[:max(2, int(0.8 * fin))]))
        # résonance : passages par Vin après la démagnétisation
        f_res = _frequence_hysteresis(seg[fin:] - vin_k, dt, 0.15 * (p0 - vin_k))
        # instant du rallumage dans la résonance : tension juste avant la chute,
        # creux et sommet de la dernière période de résonance, sens de variation
        n_av = max(2, int(round(30e-9 / dt)))
        i_av = suivant - n_av
        n_r = max(4, int(round((1 / f_res if np.isfinite(f_res) else 1e-6) / dt)))
        fen = v[max(off + i_saut + fin, i_av - n_r):i_av + 1]
        n_p = max(1, int(round(60e-9 / dt)))
        lignes.append(dict(
            v_on=float(v[i_av]), v_creux=float(fen.min()) if len(fen) > 3 else np.nan,
            v_sommet=float(fen.max()) if len(fen) > 3 else np.nan,
            pente=float((v[i_av] - v[i_av - n_p]) / (n_p * dt)),
            i_on=int(on), i_off=int(off), i_fin=int(off + i_saut + fin), i_suivant=int(suivant),
            ton=(off - on) * dt, tdemag=(i_saut + fin) * dt, vin=vin_k, plateau=plateau_k,
            pic=float(v[on:suivant].max()), f_res=f_res,
            v_cond=float(np.median(v[on + 2:off - 2])) if off - on > 6 else float(v[on:off].mean())))
    if not lignes:
        res["raison"] = "aucun plateau de démagnétisation lisible"
        res["vin"] = vmed
        return res

    par = {c: np.array([l[c] for l in lignes]) for c in lignes[0]}
    med = {c: float(np.nanmedian(par[c])) for c in ("ton", "tdemag", "vin", "plateau", "f_res", "v_cond",
                                                     "v_on", "v_creux", "v_sommet", "pente")}
    res.update(ok=True, n_periodes=len(lignes), par_periode=par, **med)
    res["d_eff"] = med["ton"] * fsw
    res["vout"] = float(vout_depuis_plateau(med["plateau"], med["vin"]))
    res["premiere"] = lignes[0]
    return res


def synthese_drain(fs, n, fsw, d, vin, vout, *, l_fuite_pic=26.0, f_res=1.0e6, q_res=6.0,
                   bruit=0.02, dt_retard=0.0, phase=0.37, rng=None):
    """Drain DCM synthétique (pour les tests et le mode simulation).

    Conduction ~0,1 V pendant d·T + dt_retard ; pointe de fuite amortie ;
    plateau Vin + (VOUT+Vf)/n ; démagnétisation ; résonance amortie autour
    de Vin, écrêtée à -0,7 V (diode de corps).
    """
    rng = rng or np.random.default_rng(0)
    t = np.arange(n) / fs
    T = 1.0 / fsw
    ton = d * T + dt_retard
    plateau = vin + (vout + VF_BAS20) / N_SPIRES
    tdem = ton * vin / max(plateau - vin, 1e-3)
    tau = q_res / (np.pi * f_res)
    tl = (t / T + phase) % 1.0 * T
    v = np.full(n, vin)
    if d > 0 and vout >= 0:
        cond = tl < ton
        v[cond] = 0.1
        u = tl - ton
        dem = (u >= 0) & (u < tdem)
        v[dem] = plateau + (l_fuite_pic - plateau) * np.exp(-u[dem] / 15e-9) * np.cos(2 * np.pi * 60e6 * u[dem])
        w = u - tdem
        res = (w >= 0) & ~cond
        v[res] = vin + (plateau - vin) * np.exp(-w[res] / tau) * np.cos(2 * np.pi * f_res * w[res])
        v = np.maximum(v, -0.7)
    return t, v + bruit * rng.standard_normal(n)
