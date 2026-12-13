# Étape 1 : commutation idéale, boucle ouverte

Plan : [`doc/plan-simulation-comparaison-regulation.md`](../../doc/plan-simulation-comparaison-regulation.md), §7.

## Ce que l'étape valide

Le banc idéal en boucle ouverte doit rendre le Vout de la formule fermée, à
2 % près :

$$\Large \text{CCM} : \frac{D}{1-D} = \frac{V_{out}}{V_{in}} \qquad \text{DCM} : V_{out} = V_{in}\,D\,\sqrt{\frac{R}{2\,L\,f}}$$

Contrôles supplémentaires :
- l'ondulation du courant, $\Delta I = V_{in} D T / L$, à 2 % ;
- le mode de conduction : courant de vallée positif en CCM, nul pendant le
  repos en DCM.

## Le banc

- interrupteur et diode idéaux, $R_{on}$ = 1 mΩ chacun (POSÉ) ;
- transformateur 1:1, 10 µH, k = 1 ;
- 660 µF, ESR 3,25 mΩ (max) ;
- charge R à chaud ;
- Vin raide.

Il n'y a ni Rds, ni R19, ni DCR, ni η.

## Les points de test

Aucun point de frontière CCM/DCM (étape 0, §H.1). Le mode est tranché par le
critère $K = 2L/(RT)$ contre $(1-D)^2$.

| Fiche | Mode | D imposé | Vout attendu | Marge au critère | τ de l'enveloppe | Q |
|---|---|---|---|---|---|---|
| [`banc_R1_ser_15V_12V6.toml`](banc_R1_ser_15V_12V6.toml) | CCM | 0,45652 | 12,6 V | (1−D)²/K = 0,62 | 4,4 ms | 14,6 |
| [`banc_coin_ser_11V_12V6.toml`](banc_coin_ser_11V_12V6.toml) | CCM, D > 0,5 | 0,53390 | 12,6 V | 0,46 | 4,6 ms | 13,3 |
| [`banc_par_11V_6V3.toml`](banc_par_11V_6V3.toml) | CCM, plus fort courant | 0,36416 | 6,3 V | 0,21 | 1,9 ms | 7,6 |
| [`banc_R2_ser_25V_5V5.toml`](banc_R2_ser_25V_5V5.toml) | DCM | 0,15181 | 5,5 V | 1,51 | 2,8 ms | pôle réel |
| [`banc_ser_20V_5V5.toml`](banc_ser_20V_5V5.toml) | DCM | 0,18977 | 5,5 V | 1,38 | 2,8 ms | pôle réel |

[`etape1_attendu.py`](etape1_attendu.py) calcule ces valeurs, ainsi que le
régime établi exact du même banc, avec le modèle échantillonné de l'étape 0
et $R_{on}$ à la place de Rp et Rs. Ce régime établi sert à deux choses :
- **conditions initiales** de la netlist (courant de vallée et tension de
  Cout) ;
- **contrôle de la formule** : il s'en écarte de 0,03 à 0,21 %, à cause de
  $R_{on}$, bien sous la tolérance de 2 %.

[`gen_fiches.py`](gen_fiches.py) écrit une fiche par point : le gendarme ne
lit qu'un Vin, un Vout et un mode par fiche.

## Fenêtre et tolérances

- **Fenêtre ≥ 3 τ de l'enveloppe** (7 à 15 ms), en plus des conditions
  initiales exactes. τ vient de la valeur propre la plus lente du banc. Il
  est déclaré au gendarme par `r_boucle_ohm` = L/τ.
- **reltol = 1e-5** : Q > 10 en CCM. L'étude de convergence se fait à 1e-4,
  1e-5 et 1e-6.
- **Pas maximal 20 ns** (T/250), pour lire Ipk et ΔI sur des crêtes.
- **Fronts de commande 10 ns** (POSÉ) : sans Coss ni capacité de nœud, le
  Vout moyen n'en dépend pas.

## Contrôle du mode par le gendarme

Le contrôle A2 du gendarme recalcule le mode à partir du rapport cyclique de
la netlist. Il utilisait jusqu'ici la formule du **boost**,
$D_{CCM} = 1 - V_{in}/V_{out}$, négative pour un flyback : tout était
classé CCM, et les deux fiches DCM étaient refusées à tort. Corrigé le
2026-12-12 : le champ `[montage].topologie = "flyback 1:1"` des fiches
sélectionne la formule du flyback,

$$\Large D_{CCM} = \frac{V_{out}}{n\,V_{in} + V_{out}}$$

avec trois auto-tests de plus (`test_gendarme.py`, 23/23). Les cinq fiches
passent ; il ne reste que la note sur les valeurs POSÉES.
