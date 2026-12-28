"""Recoupement du banc CEM par des formules fermées, à 200 kHz.
  différentiel : la moitié de l'ondulation relevée sur C9, à travers l'inductance des câbles et les 50 ohms de chaque RSIL
Part de la tension simulée sur C9 : contrôle la RSIL et le dépouillement, pas la source. Le mode commun n'est pas recoupé."""
from mes_cem import *
def raie(k, q, f0):
    w = lire(d / f"{k}.raw"); t = np.asarray(w.x, float); t = t - t[0]; x = np.arange(int(NM * T / 1e-9)) * 1e-9; y = np.interp(x, t, q(w)); return (y * np.exp(-2j * np.pi * f0 * x)).mean() * np.sqrt(2)
v = lambda a: (lambda w: np.asarray(w.trace(f"v({a})"), float)); dif = lambda a, b: (lambda w: v(a)(w) - v(b)(w))
for k in [a for a in sys.argv[1:]] or ["15V", "15V_relie"]:
    s = np.load(d / f"{k}.npz")
    for n_ in (1, 10):
        f0 = n_ * 2e5; vc = raie(k, dif(n("C9.1"), n("C9.2")), f0); z = 2j * np.pi * f0; ZL = 1 / (1 / (z * 50e-6) + 1 / (50 + 1 / (z * 100e-9))); att = ZL / (ZL + z * .8e-6) * 50 / (50 + 1 / (z * 100e-9))
        i = int(np.argmin(abs(s["f"] - f0))); print(k, f"{f0/1e6:.1f} MHz : différentiel simulé {s['md'][i]:.1f} dBµV, formule {20*np.log10(abs(vc / 2 * att) / 1e-6):.1f} dBµV")
