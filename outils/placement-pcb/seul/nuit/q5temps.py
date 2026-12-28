"""Tension de grille de Q5 et temps d'ouverture/fermeture avec une résistance grille-source.
Sources : VODA1275 p.2 (VF, ISC), p.4 fig.3, p.5 fig.7 et 8 ; IPD050N10N5 p.4 tables 4-6, p.8 diag.11, p.9 diag.14."""
import numpy as np
RQ4=2.0                                   # MMBF170 passant, ordre de grandeur (5 ohm max à VGS=10 V)
vf25=lambda i:np.interp(np.log10(i),np.log10([.1,1,3,5,10,20,50]),[2.36,2.52,2.61,2.65,2.70,2.79,3.01])   # fig.3, 25 °C
isc=lambda i:np.interp(i,[0,5,10,15,20,30],[0,10,20,33,45,70])                                         # µA typ, table p.2 et fig.7
def courant(R35,dvf=0):
    lo,hi=.05,60
    for _ in range(60):
        m=(lo+hi)/2; lo,hi=(m,hi) if 3.3-vf25(m)-dvf>m*1e-3*(R35+RQ4) else (lo,m)
    return m
crss=lambda v:np.interp(v,[0,4,10,20,30,40],[850,340,250,130,75,35])*1e-12     # diag.11
CGS=16e-9/4.55; VT=3.0; K=2.2                                                  # VGS(th) typ ; plateau à 3 A ~ VT + 3/gm(faible courant)
def pv(v,I): return I if v<18 else I*max(0,1-(v-18)/2)                          # fig.7 : coude à 18 V, zéro vers 20 V
def commute(I,Rgs,V0,Rch,sens,Ioff=0):
    """charge résistive ; VGS intégré, VDS déduit du courant de saturation limité par la charge"""
    dt=2e-6; vg=0 if sens>0 else min(I*Rgs,19.0); t=0; vd=V0 if sens>0 else 0; T=[];VG=[];VD=[];E=0
    vfin=min(I*Rgs,19.)
    while t<.2:
        i=min(60*max(0,vg-VT)**2,V0/Rch); vd=V0-i*Rch                         # loi quadratique : ~3 A à VT+0,22 V
        g=120*max(0,vg-VT) if 0<i<V0/Rch else 0; cg=crss(vd)*(1+g*Rch)+CGS   # effet Miller
        ig=(pv(vg,I) if sens>0 else -Ioff)-vg/Rgs; vg=max(0,vg+ig*dt/cg); E+=vd*i*dt; T.append(t);VG.append(vg);VD.append(vd); t+=dt
        if sens>0 and vg>.98*vfin or sens<0 and vg<1: break
    T,VG,VD=map(np.array,(T,VG,VD)); c=lambda x:T[np.argmax(x)]*1e3 if x.any() else float("nan")
    if sens>0: return c(VD<.9*V0),c(VD<.1*V0),c(VG>6),E*1e3
    return c(VD>.1*V0),c(VD>.9*V0),c(VG<1.1),E*1e3
if __name__=="__main__":
    for R35,Rg in ((150,1.2e6),(150,1.0e6),(56,560e3),(56,470e3)):
        i0=courant(R35); Ityp=isc(i0); lo=isc(courant(R35,+.3))*.6; hi=isc(courant(R35,-.3))*1.5
        lo2,hi2=Ityp*.6,Ityp*1.5
        print("\nR35 = %d ohm, RGS = %.0f kohm : IF %.1f mA, courant pilote %.1f µA"%(R35,Rg/1e3,i0,Ityp))
        print("  VGS typ %.1f V | pilote mini/maxi %.1f / %.1f V | avec aussi la LED mini/maxi %.1f / %.1f V (plafond Voc 24)"%(min(19,Ityp*Rg*1e-6),lo2*Rg*1e-6,min(24,hi2*Rg*1e-6),lo*Rg*1e-6,min(24,hi*Rg*1e-6)))
        for V0,I in ((6.3,3.),(12.6,1.5)):
            a=commute(Ityp*1e-6,Rg,V0,V0/I,1); b=commute(Ityp*1e-6,Rg,V0,V0/I,-1,90e-6); c=commute(Ityp*1e-6,Rg,V0,V0/I,-1,0)
            print("  %.1f V %.1f A | mise en conduction : début %.2f, fini %.2f, VGS>6 V à %.2f ms, %.1f mJ | blocage pilote+R : début %.2f, fini %.2f ms, %.2f mJ | blocage R seule : début %.1f, fini %.1f ms, %.1f mJ"%((V0,I)+a+b[:2]+(b[3],)+c[:2]+(c[3],)))
