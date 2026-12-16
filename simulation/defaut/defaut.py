"""Défaut franc après deux dépassements consécutifs : vérification logique (XSPICE).

  X (1G74) : preset par le dépassement (~PRE_OCP), D = 0, horloge = front
             montant du PWM -> X = 1 du dépassement au début du cycle suivant.
  Y (1G74) : D = X, même horloge -> Y = 1 si le cycle précédent a dépassé.
  Z (1G74) : D = Y, horloge = X    -> un dépassement alors que Y = 1 verrouille Z.
  Réarmement : nCLR de X, Y et Z = présence du PWM (470, diode, 100 k, 1 nF,
             Schmitt). X = U21, Y = U23, Z = U24, présence = U25 sur le schéma.
Z coupe Q1 (porte ET vers le preset de U18) et prévient le C2000.

Séquence : dépassement isolé, deux isolés séparés d'un cycle sain, rafale de 4,
PWM arrêté 400 µs, reprise saine. Dans ce banc, les dépassements sont imposés :
ils ne dépendent pas de Z.
"""
import json, pathlib, sys
import numpy as np
ICI = pathlib.Path(__file__).resolve().parent
SK = pathlib.Path(r"C:/Users/Nicolas/workspace_ccstheia/.claude/skills")
sys.path[:0] = [str(SK / "sim-spice/scripts"), str(SK / "sim-commun")]
from ngspice_run import lance      # noqa: E402
from simcommun import lire         # noqa: E402
T = 5e-6
OCP = [5, 10, 12, 20, 21, 22, 23]            # cycles avec dépassement
N1, ARRET, N2 = 40, 400e-6, 30                # cycles, arrêt, cycles
T2 = N1 * T + ARRET


def pwl(ev):
    p = [(0, 0)]
    for a, b in ev:
        p += [(a, 0), (a + 2e-9, 1), (b, 1), (b + 2e-9, 0)]
    return " ".join(f"{t:.10g} {v}" for t, v in p)


def main():
    deb = [1e-6 + k * T for k in range(N1)] + [T2 + k * T for k in range(N2)]
    pw = [(a, a + 0.75 * T) for a in deb]
    oc = [(1e-6 + k * T + 1.5e-6, 1e-6 + k * T + 1.6e-6) for k in OCP]
    net = f"""* Défaut franc après deux dépassements consécutifs
Vpwm pwm 0 PWL({pwl(pw)})
Voc  oc 0 PWL({pwl(oc)})
* présence du PWM : 470 ohms + 50 ohms de sortie, BAS20 (diode silicium POSÉE),
* 1 nF, 100 k, puis 74LVC1G17 (VT+ 1,71 V max, VT- 0,88 V min à 3 V, fiche p.6 tbl 8)
Bp   p33 0 V = 3.3*v(pwm)
Rp   p33 pd 520
D1   pd pr DS
Cpr  pr 0 1n ic=0
Rpr  pr 0 100k
.model DS D(IS=2.5e-9 N=1.75 RS=0.5)
Aw   [pwm] [dpwm] adc
Ao   [oc] [doc] adc
Ar   [pr] [dpr] schm
Ainv dpr dres inv
Azero dzero bas
Ax   dzero dpwm doc dres dx dxn ff
Ay   dx dpwm dzero dres dy dyn ff
Az   dy dx dzero dres dz dzn ff
Aout [dx dy dz dpr] [x y z arm] dac
.model adc adc_bridge(in_low=0.5 in_high=0.5 rise_delay=1e-9 fall_delay=1e-9)
.model schm adc_bridge(in_low=0.88 in_high=1.71 rise_delay=5e-9 fall_delay=5e-9)
.model inv d_inverter(rise_delay=1e-9 fall_delay=1e-9)
.model bas d_pulldown
.model ff d_dff(clk_delay=5e-9 set_delay=5e-9 reset_delay=5e-9 ic=0 rise_delay=1e-9 fall_delay=1e-9)
.model dac dac_bridge(out_low=0 out_high=1 t_rise=1e-9 t_fall=1e-9)
Rx x 0 1meg
Ry y 0 1meg
Rz z 0 1meg
Ra arm 0 1meg
.options reltol=1e-4
.save v(pwm) v(oc) v(pr) v(x) v(y) v(z) v(arm)
.tran 2e-8 {T2 + N2 * T:.6g} 0 2e-8 uic
.end
"""
    d = ICI / "runs"; d.mkdir(exist_ok=True)
    c = d / "defaut.cir"; c.write_text(net, encoding="utf-8")
    r = lance(c, d, timeout=100)
    if not r["ok"]:
        raise SystemExit(r["diagnostic"])
    w = lire(c.with_suffix(".raw")); t = np.asarray(w.x, float)
    v = lambda n: np.real(np.asarray(w.trace(n), float))
    z, pr, arm = v("v(z)"), v("v(pr)"), v("v(arm)")
    up = t[1:][(z[1:] > .5) & (z[:-1] <= .5)]; dn = t[1:][(z[1:] <= .5) & (z[:-1] > .5)]
    cyc = [(a - 1e-6) / T for a in up]
    fin_pwm = deb[N1 - 1] + 0.75 * T
    print("Z monte au cycle", [round(q, 2) for q in cyc], "(attendu 21,3 : 2e dépassement de la rafale)")
    print("Z retombe", [f"{1e6*(q-fin_pwm):.0f} µs après l'arrêt du PWM" for q in dn])
    print("armement au départ après %.1f µs" % (1e6 * t[arm > .5][0]), "; présence min PWM actif %.2f V" % pr[(t > 5e-5) & (t < N1 * T)].min())
    ok = len(up) == 1 and 21 < cyc[0] < 22 and len(dn) == 1
    print("CONFORME" if ok else "NON CONFORME")
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    plt.style.use("dark_background"); f, ax = plt.subplots(figsize=(14, 6), dpi=130)
    for k, (n, l, col) in enumerate((("v(z)", "Z : défaut franc", "#ff6b6b"), ("v(y)", "Y : cycle précédent", "#8ce99a"),
                                     ("v(x)", "X : ce cycle", "#7fd1ff"), ("v(oc)", "dépassement", "#ffb454"), ("v(pwm)", "PWM", "#bbbbbb"))):
        ax.plot(t * 1e6, 0.75 * v(n) + k, color=col, lw=1.2); ax.text(-8, k + .3, l, color=col, ha="right", fontsize=10)
    ax.set(xlim=(0, t[-1] * 1e6), yticks=[], xlabel="temps (µs)", title="Défaut franc : les dépassements isolés passent, deux d'affilée verrouillent, l'arrêt du PWM réarme")
    ax.grid(alpha=.2, axis="x"); f.tight_layout(); (ICI / "figures").mkdir(exist_ok=True); f.savefig(ICI / "figures/fig_defaut.png", bbox_inches="tight")
    return ok


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
