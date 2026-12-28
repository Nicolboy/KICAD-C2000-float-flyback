from demarre import *


def charge(k):
    F = d / f"{k}.npz"; r = d / f"{k}.raw"
    if not F.exists() or F.stat().st_mtime < r.stat().st_mtime:                                    # par période : crêtes et moyennes ; sur pas uniforme pour les moyennes
        w = lire(r); t = np.asarray(w.x, float); f = lambda q: np.asarray(w.trace(q), float); N = int(t[-1] / T + 1e-6); i = np.searchsorted(t, np.arange(N) * T); mx = lambda y: np.maximum.reduceat(y, i)
        moy = lambda y: np.diff(np.interp(np.arange(N + 1) * T, t, np.r_[0, np.cumsum(np.diff(t) * (y[1:] + y[:-1]) / 2)])) / T
        o = f("v(npreocp)"); o = t[1:][(o[1:] < .5) & (o[:-1] >= .5)]; z = f("v(fault)"); z = t[1:][(z[1:] > .5) & (z[:-1] <= .5)]
        np.savez_compressed(F, t=(np.arange(N) + .5) * T, vout=moy(f(f"v({n('C3.1')})") - f("v(q2_3)")), im=mx(f("i(Lm)")), sh=mx(f("i(Vsh)")), isns=mx(f("v(isns)")) / .11, ic=moy(f("v(ic)")), ref=moy(f("v(ref)")), vds=mx(f("v(T1_3)")), ocp=o, defaut=z, duree=t[-1])
    return np.load(F)


if __name__ == "__main__":
    out = {}
    for k in CHOIX:
        if not (d / f"{k}.raw").exists(): continue
        z = charge(k); v = CAS[k]; b = out[k] = {"durée simulée (ms)": round(float(z["duree"]) * 1e3, 2), "I magnétisant max (A)": round(float(z["im"].max()), 2), "I shunt max (A)": round(float(z["sh"].max()), 2), "ISNS_AMP max (A)": round(float(z["isns"].max()), 2), "consigne max (A)": round(float(z["ic"].max()), 2),
             "dépassements": len(z["ocp"]), "défaut franc (ms)": round(float(z["defaut"][0]) * 1e3, 3) if len(z["defaut"]) else None, "Vout max (V)": round(float(z["vout"].max()), 2), "Vout final (V)": round(float(z["vout"][-1]), 2), "Vds Q1 max (V)": round(float(z["vds"].max()), 1)}
        i = np.flatnonzero(z["vout"] > .98 * v.get("vout", 12.6)); b["98 % de Vout à (ms)"] = round(float(z["t"][i[0]]) * 1e3, 2) if len(i) else None; print(k, json.dumps(b, ensure_ascii=False))
    (ICI / "demarre.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
