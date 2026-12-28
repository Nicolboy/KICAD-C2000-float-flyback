"""Spectres des tensions de RSIL : raies à n x 200 kHz (fenêtre à sommet plat, 40 périodes), en dBµV efficaces.
Vrai seulement si le signal est périodique (« entre raies » sous le repère) : crête, quasi-crête et moyenne sont alors égales, et on compare à la limite la plus basse (moyenne)."""
from cem import *; from scipy.signal.windows import flattop


def limite(f, moy=True):                                                                                     # CISPR 32 classe B, accès secteur ; donnée ici comme repère
    f = np.asarray(f, float); q = np.where(f < .5e6, 66 - 10 * np.log10(f / .15e6) / np.log10(.5 / .15), np.where(f < 5e6, 56, 60)); return q - 10 * moy


def spectre(k):
    w = lire(d / f"{k}.raw"); t = np.asarray(w.x, float); t = t - t[0]; dt = 1e-9; N = int(round(NM * T / dt)); x = np.arange(N) * dt; assert t[-1] > x[-1] * .9999, (k, t[-1])
    p, n_ = (np.interp(x, t, np.asarray(w.trace(q), float) - np.asarray(w.trace("v(pe)"), float)) for q in ("v(mp)", "v(mn)")); W = flattop(N, False); fr = np.fft.rfftfreq(N, dt); out = {"f": fr[NM::NM]}
    A = {q: np.abs(np.fft.rfft(y * W)) * 2 / W.sum() / np.sqrt(2) for q, y in (("p", p), ("n", n_), ("mc", (p + n_) / 2), ("md", (p - n_) / 2))}
    for q, a in A.items(): out[q] = 20 * np.log10(np.array([a[i - 2:i + 3].max() for i in range(NM, len(a) - 3, NM)]) / 1e-6 + 1e-9); 
    m = min(len(v) for v in out.values()); out = {q: v[:m] for q, v in out.items()}; b = A["p"]; f1 = (fr > 150e3) & (fr < 30e6); out["entre"] = 20 * np.log10(np.median(b[f1]) / 1e-6 + 1e-9); j = np.arange(len(fr)); h = np.minimum(j % NM, NM - j % NM) > 6; g = f1 & h; out["entre_max"] = float((20 * np.log10(np.maximum(A["p"], A["n"])[g] / 1e-6 + 1e-9) - limite(fr[g])).max()); return out                    # hors raies : > 0 = signal non périodique, raies seules insuffisantes


if __name__ == "__main__":
    out = {}
    for k in CHOIX:
        if not (d / f"{k}.raw").exists(): continue
        s = spectre(k); f = s["f"]; m = (f >= .15e6) & (f <= 30e6); pire = np.maximum(s["p"], s["n"])[m]; ec = pire - limite(f[m]); i = int(np.argmax(ec)); np.savez(d / f"{k}.npz", **s)
        out[k] = {"dépassement maxi (dB)": round(float(ec[i]), 1), "à (MHz)": round(float(f[m][i]) / 1e6, 2), "niveau 200 kHz (dBµV)": round(float(pire[0]), 1), "200 kHz : différentiel, commun": [round(float(s["md"][m][0]), 1), round(float(s["mc"][m][0]), 1)],
                  "raies au-dessus de la limite": int((ec > 0).sum()), "bosse 5-10 MHz : différentiel, commun": [round(float(s[q][(f > 5e6) & (f < 10e6)].max()), 1) for q in ("md", "mc")], "plancher entre raies": round(float(s["entre"]), 1), "entre raies, maxi par rapport au repère (dB)": round(s["entre_max"], 1)}; print(k, json.dumps(out[k], ensure_ascii=False))
    F = ICI / "cem.json"; F.write_text(json.dumps({**(json.loads(F.read_text(encoding="utf-8")) if F.exists() else {}), **out}, ensure_ascii=False, indent=1), encoding="utf-8")
