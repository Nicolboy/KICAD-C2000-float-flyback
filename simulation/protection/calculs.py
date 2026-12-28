"""Dimensionnement de la chaîne de courant (valeurs du schéma) : imprime chaque chiffre cité dans doc/justification-protection-courant.md"""
from math import log, exp
VCC, T, L, RS = 3.3, 5e-6, 10e-6, 10e-3
G = 1 + 10e3 / 1e3; k = G * RS
print(f"gain {G:.0f}, {1e3*k:.0f} mV/A ; pleine échelle ampli {VCC/k:.0f} A ; bande {50/G:.1f} MHz -> {1e9/(2*3.1416*50e6/G):.0f} ns ; filtre R27 C47 {1e3*22e-12*1e9:.0f} ns, 32 à 42 ns avec D5 (10 à 20 pF)")
Vth = 2.5 * 3.3 / (5.6 + 3.3); Ith = Vth / k
e = dict(ATL431=.01 * Ith, pont_1pc=.02 * 5.6 / 8.9 * Ith, gain_1pc=.02 * 10 / 11 * Ith, shunt_1pc=.01 * Ith, comparateur_6mV=6e-3 / k)
print(f"seuil {Vth:.3f} V = {Ith:.2f} A ; écarts (A) {({a: round(b, 3) for a, b in e.items()})} ; somme des pires cas ±{sum(e.values()):.2f} A, quadratique ±{sum(v*v for v in e.values())**.5:.2f} A")
tau = 5.6e3 * 100e-12; VTp, VTm, off = 1.87, .84, .25 * T
r = VCC * exp(-off / tau); t0 = tau * log(VCC / (VCC - VTp)); t1 = tau * log((VCC - r) / (VCC - VTp))
print(f"masquage : tau {1e9*tau:.0f} ns, {1e9*t0:.0f} ns depuis 0 V, {1e9*t1:.0f} ns en régime (reste {r:.2f} V, sous VT- {VTm} V)")
Rp = 5.6e3 * 8.6e3 / 14.2e3; tr = Rp * 1.5e-9; Vinf = VCC * 8.6 / 14.2
print(f"rampe : R équivalente {Rp/1e3:.2f} k, tau {1e6*tr:.2f} µs, vers {Vinf:.2f} V + 0,39 x ISNS ; à D=0,75 {Vinf*(1-exp(-.75*T/tr)):.2f} V (courant nul) ; I dans R16 {1e3*VCC/5.6e3:.2f} mA")
print(f"décharge par R17 : tau {1e9*1.5e-9*59:.0f} ns, {off/(1.5e-9*59):.0f} constantes de temps en {1e6*off:.2f} µs, courant {1e3*1.13/59:.0f} mA ; sans U6 : tau {1e6*5.6e3*1.5e-9:.1f} µs, il resterait {100*exp(-off/tr):.0f} %")
print(f"somme : {6.8/8.6:.3f} x ISNS_AMP + {1.8/8.6:.3f} x V_RAMPE, soit {1e3*k*6.8/8.6:.0f} mV/A")
Vc = 2.5 * 1.8 / 5.1; print(f"consigne pleine échelle {Vc:.3f} V = {Vc/(k*6.8/8.6):.2f} A sans rampe")
for n, f in (("typ", dict(filtre=32, ampli=35, hyst=3.75e-3 / (k * 1.5e6) * 1e9, comp=10, nand=3, et1=2, et2=2, bascule=3, driver=13, grille=20)), ("max", dict(filtre=42, ampli=35, hyst=3.75e-3 / (k * 1.5e6) * 1e9, comp=20, nand=6, et1=3.6, et2=3.6, bascule=5.9, driver=30, grille=50))):
    s = sum(f.values()); print(f"retard {n} : {({a: round(b, 1) for a, b in f.items()})} = {s:.0f} ns ; dépassement à 1,5 A/µs {1.5e-3*s:.2f} A, à 3,1 A/µs (25 V, L -20 %) {3.125e-3*s:.2f} A ; crête {Ith+1.5e-3*s:.2f} / {Ith+3.125e-3*s:.2f} A")
V0 = 2.8; print(f"présence PWM : charge {520*1e-9*1e6:.2f} µs, décharge 100 µs, de {V0} V à 0,88 V en {100*log(V0/.88):.0f} µs ; creux en 1,25 µs {100*(1-exp(-1.25/100)):.1f} %")
print(f"maintien U23 : 2,2 - 1,2 = 1,0 ns de marge, soit {1.0/6.7*100:.0f} cm de piste à 6,7 ns/m")
print(f"LED : {(VCC-1.8)/10e3*1e3:.2f} mA ; seuil de grille UCC27517 2,4 V, sortie LVC >= 2,9 V sous 100 µA")
