"""Chaîne de consigne : pont, filtre RC-RC et budget de l'ATL431, une fois la
rampe choisie. Pleine échelle visée : 10,12 A, celle des étapes 0 à 7, pour que
les correcteurs restent valables sans retouche."""
import cmath, math
from rampe import Rampe, G_I, T, point
q = Rampe(1.8e3, 6.8e3, 5.6e3, 1.5e-9)
gv = q.a * G_I
print(f"gain au comparateur {1e3*gv:.1f} mV/A ; pleine échelle visée {10.12*gv:.3f} V")
RH, RB, R2 = 3.3e3, 1.8e3, 10e3
k = RB / (RH + RB); rth = RH * RB / (RH + RB)
print(f"pont {RH:g}/{RB:g} : {2.5*k:.3f} V, soit {2.5*k/gv:.2f} A ; Rth {rth:.0f} ohm")
def H(f, c1, c2):
    s = 2j * math.pi * f
    z2 = R2 + 1 / (s * c2); z1 = 1 / (s * c1 + 1 / z2)
    return z1 / (rth + z1) / (s * c2 * z2)
ref = lambda f: 1 / (1 + 1j * f / 15e3) ** 2
print("idéal 2 x 15 kHz", [f"{math.degrees(cmath.phase(ref(f))):.1f}° |{abs(ref(f)):.4f}|" for f in (2e3, 200e3)])
for c1, c2 in ((8.2e-9, 1e-9), (10e-9, 1e-9)):
    a = c1 * rth * R2 * c2; b = c1 * rth + (rth + R2) * c2
    d = math.sqrt(b * b - 4 * a); p = [(b - d) / (2 * a) / 2 / math.pi, (b + d) / (2 * a) / 2 / math.pi]
    h = H(200e3, c1, c2)
    print(f"C1 {c1*1e9:g}n C2 {c2*1e9:g}n : pôles {p[0]/1e3:.1f} et {p[1]/1e3:.1f} kHz, phase à 2 kHz {math.degrees(cmath.phase(H(2e3,c1,c2))):.1f}°, "
          f"ondulation crête à d=0,5 : {2.5*k*(2/math.pi)*abs(h)/gv*1e3:.0f} mA")
ib = 2e-6
print(f"courant d'entrée LMV7219 (2 µA max) : {ib*(R2+rth)*1e3:.1f} mV côté consigne, {ib*1.423e3*1e3:.1f} mV côté mesure, soit {ib*(R2+rth-1423)/gv*1e3:.0f} mA")
for r30 in (1e3, 820, 680):
    # pire cas : MCP1703 -3 % (fiche p.3), ATL431 +1 %, R30 +1 % ; tampon 74LVC1G17 :
    # 4 µA statiques (p.5) + (C_PD 16,6 pF (p.8) + 10 pF de charge, POSÉ) x 2,5 V x 200 kHz
    i = (3.3 * 0.97 - 2.525) / (1.01 * r30); br = 2.525 / 8.9e3
    cs = 2.525 / (RH + RB) + 4e-6 + 26.6e-12 * 2.525 * 200e3
    print(f"R30 {r30:g} : dispo {1e3*i:.2f} mA, R31/R32 {1e3*br:.2f}, pont de consigne à D=1 et tampon {1e3*cs:.2f}, reste ATL431 {1e6*(i-br-cs):.0f} µA (min 35)")
for v, o, r in ((11, 6.3, 2.1), (11, 12.6, 8.4), (11, 13, 8.4), (15, 12.6, 8.4)):
    p = point(v, o, r)
    lim = 2.5 * k / gv - q.eq_A(p["t_trip"], p["ival"], p["m1"])
    print(f"{v} V / {o} V : courant max commandable {lim + p['m1']*124e-9:.2f} A (crête nominale {p['ipk']:.2f} A)")
