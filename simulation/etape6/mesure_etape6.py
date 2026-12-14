"""Étape 6 : dépouillement des scénarios (fichiers .npz à 0,5 µs).

Grandeurs, sur la moyenne par cycle de vC (v(nesr)), cycles alignés sur kT :
  - charge, vin : écart extrême à la consigne après chaque échelon, temps
    d'établissement à ±1 % (dernier cycle hors de la bande), écart final ;
    ordre de grandeur attendu du creux de charge ΔI/(2π·fc·Cout) ;
  - démarrage : Ipk max, déclenchements, instant où vC atteint 99 %,
    dépassement, établissement à ±1 % compté depuis la fin de la rampe ;
  - vide : crête de vC après la perte de charge (dépassement, instant), et si
    elle est atteinte (vC n'a plus monté de 0,05 % sur la dernière ms). Le
    filament débranché, seul le pont de 61 kΩ décharge la sortie : vC ne
    redescend pas dans la fenêtre, il n'y a pas de régime à vide à mesurer.
    Fichier : vide.npz (complet), sinon vide_court.npz (complet, 9 ms),
    sinon vide_partiel.npz (interrompu par un blocage de ngspice) ;
  - partout : alternance de Ipk d'un cycle au suivant sur les 100 derniers
    cycles de chaque palier (sous-harmonique).
"""
import json
import math
import pathlib
import sys

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import gen_etape6 as g6                                  # noqa: E402

T = g6.T
N = round(T / 0.5e-6)            # échantillons par cycle
BANDE = 0.01


def fichier(c):
    """.npz du scénario, et son statut (complet / court / interrompu)."""
    if c["sc"] != "vide":
        f = c["cir"].with_suffix(".npz")
        return (f, "complet") if f.exists() else (None, None)
    for nom, statut in (("vide.npz", "complet"), ("vide_court.npz", "court"), ("vide_partiel.npz", "interrompu")):
        f = c["cir"].parent / nom
        if f.exists():
            return f, statut
    return None, None


def charge(c):
    z = np.load(fichier(c)[0])
    r = json.loads(str(z["resume"]))
    n = len(z["t"]) // N
    cyc = lambda v: v[:n * N].reshape(n, N).mean(axis=1)      # noqa: E731
    return z, r, np.arange(n) * T, cyc(z["nesr"]), cyc(z["ph"]), z["ph"][:n * N].reshape(n, N)[:, -1]


def alternance(ph):
    p = ph[-100:]
    m = p.mean()
    s = np.where(np.arange(len(p)) % 2, -1.0, 1.0)
    return float(abs(np.mean(s * (p - m))) / m) if m > 0 else float("nan")


def palier(tc, v, ph, cible, ta, tb):
    k = (tc >= ta) & (tc < tb)
    e = (v[k] - cible) / cible
    i = int(np.argmax(abs(e)))
    hors = np.nonzero(abs(e) > BANDE)[0]
    t_etab = float(tc[k][hors[-1]] + T - ta) if len(hors) else 0.0
    fin = float(np.mean(e[-40:]))
    return dict(ecart_max_pct=float(100 * e[i]), t_ecart_ms=float((tc[k][i] - ta) * 1e3),
                t_etab_ms=t_etab * 1e3, etabli=bool(t_etab < (tb - ta) - 0.2e-3),
                ecart_fin_pct=100 * fin, ipk_fin=float(np.mean(ph[k][-40:])),
                alternance_pct=100 * alternance(ph[k]))


def raie(x, fs, fmin=20.0, fmax=20e3):
    x = x - x.mean()
    w = np.hanning(len(x))
    X = np.abs(np.fft.rfft(x * w)) * 2 / w.sum()
    f = np.fft.rfftfreq(len(x), 1 / fs)
    k = (f >= fmin) & (f <= fmax)
    i = int(np.argmax(X[k]))
    return float(f[k][i]), float(X[k][i])


def mesure(c):
    b = c["b"]
    fe = g6.FEN[b["mode"]]
    t1, p = fe["t1"], fe["palier"]
    z, r, tc, v, ph, phc = charge(c)
    cible = b["vc0"]
    out = dict(ipk_max=r["ipk_max"], n_trip=r["n_trip"])
    if c["sc"] in ("charge", "vin"):
        k0 = tc < t1
        out["avant"] = dict(derive_pct=float(100 * (v[k0][-20:].mean() - v[k0][:20].mean()) / cible),
                            ecart_pct=float(100 * (v[k0].mean() / cible - 1)),
                            ipk=float(phc[k0].mean()), ipk_modele=b["ipk"])
        out["echelon1"] = palier(tc, v, phc, cible, t1, t1 + p)
        out["echelon2"] = palier(tc, v, phc, cible, t1 + p, t1 + 2 * p)
        if c["sc"] == "charge":
            di = 0.5 * b["vout"] / b["r"]
            out["creux_attendu_pct"] = 100 * di / (2 * math.pi * b["attendu"]["1T"]["fc"] * g6.A["C"]) / cible
        else:
            out["vin_vers"] = 25.0 if b["vin"] <= 15.0 else 11.0
    elif c["sc"] == "demarrage":
        tr = g6.T_RAMPE
        k = np.nonzero(v >= 0.99 * cible)[0]
        out["t99_ms"] = float(tc[k[0]] * 1e3) if len(k) else None
        apres = tc >= tr
        out["depassement_pct"] = float(100 * (v[apres].max() / cible - 1))
        out["fin"] = palier(tc, v, phc, cible, tr, tc[-1] + T)
    elif c["sc"] == "vide":
        k = tc >= t1
        i = int(np.argmax(v[k]))
        der = tc >= tc[-1] - 1e-3
        montee = float(v[der][-1] - v[der][0]) / cible * 100
        out.update(statut=fichier(c)[1], t_fin_ms=float((tc[-1] + T) * 1e3),
                   vc_crete=float(v[k][i]), depassement_pct=float(100 * (v[k][i] / cible - 1)),
                   t_crete_ms=float((tc[k][i] - t1) * 1e3), crete_atteinte=bool(montee < 0.05),
                   vc_fin=float(v[-1]), cycles_sautes_fin_pct=float(100 * np.mean(phc[-200:] < 0.05)))
    return out


def main():
    res = {}
    for c in g6.cas():
        if c["sc"] == "etab" or fichier(c)[0] is None:
            continue
        m = mesure(c)
        res.setdefault(f"{c['mode']}_{c['point']}", {})[c["sc"]] = m
        print(c["mode"], c["point"], c["sc"], json.dumps(m, ensure_ascii=False)[:400])
    (ICI / "etape6_resultats.json").write_text(json.dumps(res, indent=1, ensure_ascii=False),
                                               encoding="utf-8")


if __name__ == "__main__":
    main()
