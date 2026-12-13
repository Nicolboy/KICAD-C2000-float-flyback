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

- interrupteur et diode idéaux, $R_{on}$ = 1 mΩ chacun ;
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
  $R_{on}$ et de l'ESR, bien sous la tolérance de 2 %.

[`gen_fiches.py`](gen_fiches.py) écrit une fiche par point : le gendarme ne
lit qu'un Vin, un Vout et un mode par fiche.

## Fenêtre et tolérances

- **Fenêtre ≥ 3 τ de l'enveloppe** (7 à 15 ms), en plus des conditions
  initiales exactes. τ vient de la valeur propre la plus lente du banc. Il
  est déclaré au gendarme par `r_boucle_ohm` = L/τ.
- **reltol = 1e-5** : Q > 10 en CCM.
- **Pas maximal 20 ns** (T/250), pour lire Ipk et ΔI sur des crêtes.
- **Fronts de commande de 1 ps.** Pour un interrupteur idéal, seul compte
  l'instant où la commande franchit Vt. Avec des fronts de 1 ps, cet instant
  est à 0,5 ps d'un point de rupture de la source, que ngspice calcule
  toujours : la conduction dure D·T, quel que soit le pas. Avec des fronts
  de 10 ns, l'instant tombe au milieu du front, entre deux points de
  rupture, et ngspice le place au pas près : l'erreur, de 0,1 à 0,9 ns,
  change au cours de la simulation, et chaque saut (5 à 10 mV de Vout par
  ns selon le point) relance la résonance LC de sortie. Le témoin à 10 ns
  (voir Résultats) montre que réduire le pas jusqu'à 2 ns ou reltol jusqu'à
  1e-6 ne supprime pas cet effet. Le mécanisme du point de rupture est
  cohérent avec ces mesures ; il n'est contrasté qu'entre deux valeurs de
  front, 1 ps et 10 ns.

## Contrôle du mode par le gendarme

Le contrôle A2 du gendarme recalcule le mode à partir du rapport cyclique de
la netlist. Il utilisait jusqu'ici la formule du **boost**,
$D_{CCM} = 1 - V_{in}/V_{out}$, négative pour un flyback : tout était
classé CCM, et les deux fiches DCM étaient refusées à tort. Corrigé le
2026-12-12 : le champ `[montage].topologie = "flyback 1:1"` des fiches
sélectionne la formule du flyback,

$$\Large D_{CCM} = \frac{V_{out}}{n\,V_{in} + V_{out}}$$

avec trois auto-tests de plus (`test_gendarme.py`, 23/23). Les cinq fiches
passent. Il ne reste que la note sur k = 1, POSÉ pour cette étape (0,9798 à l'étape 4).

**Choix du banc validés par le concepteur le 2026-12-13** : $R_{on}$ = 1 mΩ,
fronts de commande de 1 ps, pas maximal de 20 ns, et les cinq points de
test.

## Résultats (2026-12-13)

[`lance_etape1.py`](lance_etape1.py) : gendarme sur les 85 netlists, cas
témoin chronométré (2,1 s), puis le lot en parallèle (84 cas, 44 s) :
45 cas à fronts de 1 ps (fiches, convergence, ablation) et 40 cas témoins
à fronts de 10 ns.
Mesures : [`mesures_etape1.py`](mesures_etape1.py) ; résultats :
`etape1_resultats.json`.

Ce qui est mesuré, et sur quoi :
- **Vout** : moyenne sur les 100 dernières périodes ;
- **ΔI et courant de vallée** : sur la dernière période, courant magnétisant
  $i_m = i_{L1} + i_{L2}$ ;
- **oscillation lente** : crête-à-crête des moyennes exactes de chaque
  période (intégrale cumulée interpolée aux bornes de la période) ;
- **bilan de puissance** : sur les 200 périodes enregistrées, terme de
  stockage compris ;
- **dérive** : pente de Vout sur la fenêtre de mesure, au plus 0,8 mV/ms
  (coin), soit 0,003 % de Vout sur les 100 périodes. La fenêtre enregistrée
  (1 ms) ne vaut que 0,2 à 0,5 τ : le régime établi repose sur les
  conditions initiales exactes et le terme de stockage (note D5 du
  gendarme).

### Figures de contrôle

[`figures_etape1.py`](figures_etape1.py) les trace depuis les `.raw` et le
JSON.

**Formes d'onde des cinq points**, deux dernières périodes, avec la formule
et le régime exact :

![Formes d'onde](figures/fig1_formes_onde.png)

**Moyenne de Vout à chaque période**, écart au régime exact, sur les 200
périodes enregistrées. À fronts de 1 ps, pas 20 ns et pas 2 ns se
superposent ; à fronts de 10 ns, les courbes changent avec le pas :

![Vout par période](figures/fig2_vout_par_periode.png)

**Écart au régime exact de chaque cas du lot** :

![Écarts](figures/fig3_ecarts.png)

### Les cinq points, configuration des fiches

| Point | Vout | Écart à la formule | Écart au régime exact | ΔI (écart à $V_{in}DT/L$) | Vallée (exact) | Oscillation |
|---|---|---|---|---|---|---|
| R1, CCM | 12,5816 V | −0,146 % | −0,069 % | 3,4234 A (−0,016 %) | 1,046 A (1,046) | 0,77 mV |
| coin, CCM | 12,5782 V | −0,173 % | −0,070 % | 2,9356 A (−0,029 %) | 1,748 A (1,747) | 0,73 mV |
| par, CCM | 6,2779 V | −0,350 % | −0,140 % | 2,0020 A (−0,043 %) | 3,703 A (3,707) | 0,71 mV |
| R2, DCM | 5,4941 V | −0,107 % | −0,073 % | 1,8976 A (−0,004 %) | 0, repos à courant nul | 0,07 mV |
| ser 20 V, DCM | 5,4941 V | −0,107 % | −0,073 % | 1,8976 A (−0,005 %) | 0, repos à courant nul | 0,07 mV |

**Les cinq points sont conformes à 2 %**, avec le bon mode de conduction.
Le régime exact est celui du modèle échantillonné de l'étape 0
([`etape1_attendu.py`](etape1_attendu.py)), avec $R_{on}$ et l'ESR.

### Convergence

Six configurations par point : pas maximal 20, 5 et 2 ns, reltol 1e-5 et
1e-6. Écart entre la plus haute et la plus basse valeur, rapporté à la
configuration des fiches (20 ns, 1e-5) :

| Point | Vout | ΔI |
|---|---|---|
| R1 | 0,39 ppm | 0,19 ppm |
| coin | 0,42 ppm | 0,11 ppm |
| par | 0,07 ppm | < 0,01 ppm |
| R2 | 0,18 ppm | 0,05 ppm |
| ser 20 V | 0,15 ppm | 1,26 ppm |

La configuration des fiches est convergée, sur le pas comme sur reltol.

### Attribution de l'écart restant, par ablation

Le régime exact contient $R_{on}$ et l'ESR, mais pas la partie
exponentielle de la chute de la diode. Si l'écart restant vient d'elle, il
doit être proportionnel au coefficient N du modèle D. En CCM il vaut :

$$\Large \frac{\Delta V_{out}}{V_{out}} \approx -\frac{N\,V_T \ln(I_{pk}/I_S)}{V_{out}}$$

soit −0,067 % pour R1 et −0,139 % pour par (8,4 et 8,8 mV).

On réduit N, toutes choses égales par ailleurs :

| Point | N = 0,01 (fiches) | N = 0,002 | N = 0,0005 |
|---|---|---|---|
| R1 | −0,069 % | −0,014 % | −0,003 % |
| coin | −0,070 % | −0,014 % | −0,004 % |
| par | −0,140 % | −0,028 % | −0,007 % |
| R2 | −0,073 % | −0,015 % | exclu (1) |
| ser 20 V | −0,073 % | −0,015 % | −0,004 % |

(1) À N = 0,0005, le cas R2 est numériquement aberrant : i(L2) descend à
−5,7 mA pendant le repos DCM (−4e-11 A à N = 0,002), la tension inverse de
la diode atteint −108 V (−30 V), ΔI est à +29,8 % et la mesure de la durée
de conduction rend −506 ± 357 ns. Il reste dans `etape1_resultats.json`,
marqué non conforme, et il est écarté. Son bilan de puissance se ferme
pourtant (résidu 4,9e-4 % de Pin) : voir Bilan de puissance.

L'écart suit N dans le rapport 5 puis 4 : **il vient entièrement de la
chute exponentielle de la diode**.

Ce qui reste au plus petit N borne aussi toute erreur systématique sur la
durée de conduction, si on lui attribue tout l'écart. Sensibilité :
$V_{in}/((1-D)^2 T)$ en CCM, $V_{out}/(D\,T)$ en DCM.

| Point | Écart restant | Sensibilité | Borne sur la durée de conduction |
|---|---|---|---|
| R1 | 0,42 mV (N = 0,0005) | 10,2 mV/ns | 0,04 ns |
| coin | 0,45 mV (N = 0,0005) | 10,1 mV/ns | 0,045 ns |
| par | 0,43 mV (N = 0,0005) | 5,4 mV/ns | 0,08 ns |
| R2 | 0,82 mV (N = 0,002) | 7,2 mV/ns | 0,11 ns (1) |
| ser 20 V | 0,21 mV (N = 0,0005) | 5,8 mV/ns | 0,04 ns |

(1) R2 n'a pas de cas exploitable à N = 0,0005 : sa borne est celle de
N = 0,002, encore dominée par la diode.

L'écart sur ΔI est la chute de $R_{on}$ au primaire,
$R_{on}\,\bar I_{on}/V_{in}$ : 0,018 % pour R1, 0,043 % pour par.

L'oscillation lente restante (0,07 à 0,77 mV) est le transitoire laissé par
les conditions initiales, calculées sans cette même chute : elle tombe à
0,04 mV à N = 0,0005.

### Durée de conduction effective

Mesurée directement sur les franchissements de v(ns) à mi-excursion,
interpolés entre échantillons. Sa résolution dépend de l'espacement des
échantillons autour du front :
- à 20 ns de pas, les échantillons tombent sur les points de rupture :
  0,0 ± 0,0002 ns sur quatre points, −0,10 ± 0,29 ns sur par (non résolu) ;
- à 5 et 2 ns de pas, ngspice laisse jusqu'à 500 ps sans échantillon après
  le front : la mesure rend +0,09 à +0,22 ns ± 80 ps sur R1 et coin, ce qui
  est l'interpolation à travers le trou, pas un décalage réel (Vout ne
  bouge pas de 0,4 ppm).

La mesure directe ne résout donc pas la durée de conduction mieux que
quelques centaines de ps. Les bornes à retenir sont celles du tableau
précédent, point par point.

### Bilan de puissance

$$\Large P_{in} - \frac{\Delta E_{stockée}}{t_w} = P_{out} + P_{int} + P_{diode} + P_{ESR}$$

Sur les 44 cas retenus à fronts de 1 ps : résidu au plus 8,4e-6 % de Pin,
terme de stockage au plus 0,0083 % de Pin. Sur les 40 cas témoins à
fronts de 10 ns : résidu jusqu'à 1,3e-4 % et stockage jusqu'à 0,27 %.
Deux choix de mesure expliquent ce contraste :
- pertes de l'interrupteur intégrées comme $R_{on}\,i^2$ (passant) ou
  $v^2/R_{off}$ (bloqué), plutôt que $v\,i$ ;
- une marche insérée aux instants de commutation commandés. Sans elle, les
  trapèzes traversent une commutation de 1 ps comme une rampe quand ngspice
  laisse 500 ps sans échantillon après le front (pas de 5 et 2 ns) : jusqu'à
  0,017 % de Pin de résidu. Cette correction ne sert qu'au bilan ; elle
  suppose la commutation à l'instant commandé, et ne prouve donc rien sur
  la durée de conduction. Elle est réfutable : le résidu remonte quand
  l'hypothèse est fausse (fronts de 10 ns, cas aberrant de R2).

Ce que le bilan atteste : la conservation de l'énergie et la justesse de
l'intégration. Il n'atteste pas la physique : il se ferme à 4,9e-4 % sur le
cas aberrant de R2, dont la diode conduit −5,7 mA en inverse. Les seuils du
gendarme (0,5 % sur le bilan, 2 % sur sa fermeture) ne départagent aucun de
ces cas ; les valeurs ci-dessus sont des constats, pas un critère codé.

### Témoin : fronts de 10 ns

Fronts de 10 ns, mêmes huit couples (pas 20, 10, 5, 2 ns ; reltol 1e-5,
1e-6), ablation exclue :

| Point | Écart au régime exact (min … max) | Oscillation lente (min … max) | À 1 ps |
|---|---|---|---|
| R1 | −0,180 … −0,066 % | 0,96 … 33,7 mV | −0,069 %, 0,77 mV |
| coin | −0,136 … −0,059 % | 1,29 … 4,36 mV | −0,070 %, 0,73 mV |
| par | −0,143 … −0,131 % | 1,33 … 2,32 mV | −0,140 %, 0,71 mV |
| R2 | −0,189 … −0,078 % | 0,55 … 3,72 mV | −0,073 %, 0,07 mV |
| ser 20 V | −0,166 … −0,090 % | 0,22 … 2,35 mV | −0,073 %, 0,07 mV |

L'écart et l'oscillation changent avec le pas et reltol sans converger, y
compris à 2 ns et 1e-6. À la configuration des fiches, la vallée de R1 est
à 1,040 A au lieu de 1,046 A, et le décalage de conduction de coin est
constant à −0,86 ns, soit 8 mV, ce qui rend compte de son écart de
−0,136 %.

### Réserves

- k = 1 est POSÉ (0,9798 à l'étape 4).
- L'ESR est le maximum de la fiche.
- **Pointe de v(ns) à l'extinction de la diode en DCM** (ser 20 V, −2,3 V) :
  un seul échantillon de 50 ps, à courant nul, quand le solveur franchit
  l'extinction d'un pas de 1,5 ns. Sur R2, il raccourcit son pas et le
  front est propre. Cause : le nœud n'a aucune capacité (ni Coss ni Cj),
  sa tension est algébrique. Aucune énergie en jeu, aucun effet sur Vout.
  Le vrai nœud sonnera avec L contre Coss + Cj : c'est l'étape des
  parasites.

![Extinction de la diode](figures/fig4_extinction_diode.png)

- La diode garde sa chute exponentielle (10 à 15 mV au pic), dont l'effet
  est chiffré ci-dessus.
- **L'étape 1 ne valide qu'une commande imposée.** À l'étape 2, l'instant
  de commutation sera décidé par la boucle (comparateur en PCMC, rampe en
  VMC), plus par une source : il ne tombera plus sur un point de rupture.
  Sa résolution est à déclarer et à mesurer avant toute conclusion ; les
  fronts de 1 ps n'y changent rien.

### Conclusion

À commande imposée, le banc idéal reproduit la formule fermée à 0,35 % au
pire (0,18 % en moyenne sur les cinq points) et le régime exact à 0,14 %.
L'écart restant vient de la chute exponentielle de la diode, démontrée par
ablation. L'étape 1 ne dit rien d'un instant de commutation décidé par une
boucle, ni de k ≠ 1.
