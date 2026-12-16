"""Réseau de la rampe de compensation RC (PCMC), forme fermée.

Montage (côté primaire) :

    PWM_PRI_OUT  --R_R--+---- v_C ----R_B----+---- COMP_REG, entrée +
                        |                    |
                       C_R                  R_A
                        |                    |
                       GND              ISNS_AMP (U14, 110 mV/A)

    v_C est ramenée à 0 V, à travers R_D, par une porte à drain ouvert
    (74LVC1G07, entrée PWM_PRI_OUT) tant que le PWM est bas.

Pendant la conduction, v_C suit un RC du 1er ordre. R_A + R_B charge C_R :
sans tampon (tampon=True pour la variante du plan §4.6), la charge entre dans
le calcul. L'entrée du comparateur voit

    v_P = a·v_I + (1 − a)·v_C,     a = R_B/(R_A + R_B)

soit, ramené en ampères (v_P / (a·g)), i + (R_A/R_B)·v_C/g, g = 0,11 V/A.
"""
import math

G_I = 0.110            # V/A : R19 10 mΩ × 11
L, T = 10e-6, 5e-6
TD = 124e-9            # retard de coupure total (plan §2.2)
D_MAX = 0.75
I_PROT = 8.43


class Rampe:
    def __init__(self, ra, rb, rr, cr, rd=47.0, vcc=3.3, v0=0.0, tampon=False):
        self.ra, self.rb, self.rr, self.cr, self.rd, self.vcc, self.v0 = ra, rb, rr, cr, rd, vcc, v0
        self.a = rb / (ra + rb)
        self.k = ra / rb
        self.gs = 0.0 if tampon else 1.0 / (ra + rb)     # charge vue par C_R
        self.rp = 1.0 / (1.0 / rr + self.gs)
        self.tau = self.rp * cr

    def vc(self, t, ival, m1):
        e = math.exp(-t / self.tau)
        vi0, s = G_I * ival, G_I * m1
        return (self.v0 * e + self.rp * (self.vcc / self.rr + vi0 * self.gs) * (1 - e)
                + self.rp * s * self.gs * (t - self.tau * (1 - e)))

    def eq_A(self, t, ival, m1):
        """Rampe ramenée en ampères."""
        return self.k * self.vc(t, ival, m1) / G_I

    def se(self, t, ival, m1):
        """Pente locale ramenée en A/s."""
        e = math.exp(-t / self.tau)
        vi0, s = G_I * ival, G_I * m1
        d = ((self.rp * (self.vcc / self.rr + vi0 * self.gs) - self.v0) * e / self.tau
             + self.rp * s * self.gs * (1 - e))
        return self.k * d / G_I

    def alpha(self, t, ival, m1, m2):
        c = self.k * self.rp * self.gs * (1 - math.exp(-t / self.tau))
        return 1 - (1 + c) * (m1 + m2) / (m1 + self.se(t, ival, m1))

    def v_p(self, t, ival, m1):
        return self.a * G_I * (ival + m1 * t + self.eq_A(t, ival, m1))


def point(vin, vout, r, l=L):
    """CCM, sans pertes : D, vallée, crête. Retourne None en DCM."""
    d = vout / (vin + vout)
    i_moy = (vout / r) / (1 - d)          # courant moyen magnétisant
    di = vin * d * T / l
    ival = i_moy - di / 2
    if ival <= 0:
        return None
    return dict(vin=vin, vout=vout, r=r, l=l, d=d, t_trip=d * T - TD, ival=ival,
                ipk=ival + di, m1=vin / l, m2=vout / l)
