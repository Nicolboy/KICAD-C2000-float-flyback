# Étape 0 : analytique (partie non bloquée)

Plan : [`doc/plan-simulation-comparaison-regulation.md`](../../doc/plan-simulation-comparaison-regulation.md), §7.
Script : [`etape0_analytique.py`](etape0_analytique.py). Sorties :
[`etape0_grille.csv`](etape0_grille.csv), [`etape0_resultats.json`](etape0_resultats.json).
Daté du 2026-11-28. **Aucune simulation SPICE** : uniquement des formules
fermées.

**Ce qui est couvert :**
- la carte des modes ;
- la frontière DCM/CCM pendant la montée de Vout ;
- le procédé petit signal du VMC ;
- la chaîne de mesure de Vout ;
- la table des constantes de temps ;
- les valeurs attendues de l'étape 4.

**Ce qui attend un arbitrage :**
- les correcteurs, qui attendent les points de réglage (§9.1) ;
- le procédé du PCMC et des hybrides, qui attend la chaîne de consigne
  (§9.5).

**Revue du gendarme (2026-11-28) : IRRECEVABLE**, pour deux points de
prémisse et de rédaction. Les calculs ont tous été reproduits. Les deux
points sont corrigés ci-dessous, et le §G en garde la trace.

> **Défaut du schéma actuel, trouvé par cette revue.** Les entrées REFIN
> (broche 6) des quatre amplis isolés U7 (Vout), U9 et U22 (courant) et U11
> (polarisation) sont câblées à `GND_CTRL`. Le constat vient de la netlist
> exportée le 2026-11-28 avec `kicad-cli`.
>
> Or la fiche AMC0311R exige V_REFIN ≥ 2,7 V (SBASAR1A p.4 tbl 6.3, relu
> sur image), et l'AMC0302R aussi (SBASB40A p.5). Leur sortie est
> ratiométrique, proportionnelle à V_REFIN. **Câblés ainsi, aucun des
> quatre ne fournit de mesure.**
>
> La ligne 497 de l'intention (« REFIN=GND ») date de l'AMC0311S : elle est
> périmée pour les versions R.
>
> **Schéma corrigé le 2026-11-28 :** REFIN est relié à `3V3_ISO` (= VDD2)
> sur les quatre amplis. Le PCB n'est pas encore resynchronisé. Ce banc
> suppose REFIN = 3,3 V.

Les prémisses sont celles du §2 du plan. Les valeurs **POSÉES** utilisées
ici sont :
- η = 0,85 ;
- C_nœud = 2 nF ;
- **REFIN = 3,3 V**, sur `3V3_ISO` depuis la correction du schéma (voir
  l'encadré) ;
- ADC à 12 bits sur 3,3 V ;
- retard numérique de 1 à 1,5 T ;
- blanking de 150 à 250 ns ;
- règles indicatives de fréquence de coupure (§C).

Les résistances de conduction viennent des fiches : Rds 5 mΩ max (p.4),
R19 10 mΩ, DCR 15 mΩ typ. Elles servent seulement à corriger D ; le
rendement reste η.

## A. Carte des modes

Le flyback est 1:1 et la charge est résistive. Le mode critique se calcule
avec :

$$\Large D_b = \frac{V_{out}}{V_{in}+V_{out}} \qquad P_{in,b} = \tfrac{1}{2}\,L\,f_{sw}\left(\frac{V_{in}\,D_b\,T}{L}\right)^2$$

Le point est en DCM si $P_{in} = P_{out}/\eta < P_{in,b}$.

**En CCM**, D se calcule par le bilan volt-seconde avec les chutes
résistives :

$$\Large D\,(V_{in}-I_p R_p) = (1-D)\,(V_{out}+I_s R_s)$$

**En DCM**, on a $I_{pk} = \sqrt{2P_{in}/(L f_{sw})}$.

![Carte des modes](etape0_carte_modes.png)

| Câblage | Vout | Pout | 11 V | 15 V | 20 V | 25 V |
|---|---|---|---|---|---|---|
| Parallèle | 5,5 V | 14,4 W | CCM, D 0,339, Ipk 5,46 A | CCM 0,273 / 5,16 | CCM 0,219 / 4,96 | CCM 0,183 / 4,85 |
| Parallèle | 6,3 V | 18,9 W | CCM 0,371 / **6,45** | CCM 0,301 / 6,05 | CCM 0,243 / 5,78 | CCM 0,204 / 5,63 |
| Série | 5,5 V | 3,6 W | CCM 0,335 / 2,07 | CCM, Ival 0,04 A | **DCM**, Pin/Pb = 0,91 | **DCM**, 0,83 |
| Série | 9,0 V | 9,6 W | CCM 0,453 / 3,52 | CCM 0,377 / 3,41 | CCM 0,312 / 3,37 | CCM, Ival 0,05 A |
| Série | 12,6 V | 18,9 W | CCM, **D = 0,538** / 5,22 | CCM 0,459 / 4,94 | CCM 0,388 / 4,80 | CCM 0,337 / 4,74 |

**Ce que la grille établit :**
- Tous les points restent sous la protection à 8,43 A et sous Isat
  (13,4 A).
- **La compensation de pente n'est obligatoire qu'au point 11 V /
  12,6 V**, le seul où D dépasse 0,5. Avec les pertes, D vaut 0,538 au
  lieu de 0,534 sans pertes.
- **R1 (15 V / 12,6 V) : D = 0,459** avec les pertes. Ce point reste sous
  0,5, comme le gendarme le demandait de vérifier.
- **R2 (25 V / 5,5 V) : Pin/Pb = 0,83.** Le DCM y est franc.

## B. Montée progressive : deux constats qui modifient le plan

### B.1 Le câblage parallèle n'est jamais en DCM

Avec une charge résistive, le critère de DCM du flyback 1:1 s'écrit :

$$\Large K = \frac{2L}{R\,T} < (1-D)^2$$

- **En parallèle**, R = 2,1 Ω et K = 1,9. Comme (1 − D)² ≤ 1, la
  condition n'est jamais remplie : **le convertisseur reste en CCM à tout
  Vout, même proche de 0**.
- **En série**, R = 8,4 Ω et K = 0,48. Sans pertes, le DCM apparaît sous
  Vout ≈ 0,45 × Vin, pour (1 − D)² = K. Avec η = 0,85, qui rapproche la
  frontière du CCM, il apparaît sous **≈ 0,34 × Vin** : **3,7 V à Vin =
  11 V et 8,4 V à Vin = 25 V**. Ce sont les valeurs du tableau B.

Ces conclusions valent pour une **charge résistive à L constante**, avec R
à chaud. Un filament froid, de résistance plus faible, renforce encore le
CCM.

**Conséquences pour le plan, à arbitrer :**
- En parallèle, la vallée n'existe jamais. L'**hybride par mode** (§4.7)
  y est identique au PCMC.
- Le §4.5 dit que le passage de mode se fait en DCM par construction.
  **C'est faux en parallèle**, et la linéarisation (valable en DCM
  seulement) n'y assure pas la continuité.

### B.2 Le vrai plancher du PCMC est un Vout minimal, pas une puissance

Le PCMC ne règle plus dès que la conduction demandée D·T passe sous le
temps de conduction minimal t_min. Ce t_min vaut le blanking plus le retard
de coupure (124 ns).

| Vout minimal régulable en PCMC | 11 V | 15 V | 20 V | 25 V |
|---|---|---|---|---|
| Parallèle, blanking 150 ns | 0,63 V | 0,86 V | 1,15 V | 1,43 V |
| Parallèle, blanking 250 ns | 0,88 V | 1,20 V | 1,60 V | 2,00 V |
| Série, blanking 150 ns | 0,81 V | 1,10 V | 1,46 V | 1,83 V |
| Série, blanking 250 ns | 1,10 V | 1,50 V | 2,00 V | 2,50 V |

**Pendant la montée de 0 à quelques volts, le PCMC seul ne peut pas
réguler sans sauter de cycles**, quel que soit le câblage. Sauter des
cycles reste possible en repli : ce n'est pas une impossibilité, mais
c'est ce que tu as écarté pour le bruit audible.

Le calcul suppose que D·T = t_on,min en régime établi, sur charge
résistive. Pendant la rampe elle-même, la consigne varie : les seuils du
tableau sont des ordres de grandeur. Le mode largeur d'impulsion, ou un
repli en fréquence, est nécessaire sur cette plage. **Le critère de bascule
de l'hybride doit donc porter sur la largeur demandée**, D·T face à t_min,
et non sur le DCM. Pour l'hybride au plancher (§4.5), c'est déjà le cas
dans le principe ; c'est l'hypothèse « en DCM » qui tombe.

### B.3 La mesure de Vout n'est pas linéaire sous 0,71 V

Le tampon de sortie de l'AMC0311R a besoin de **150 mV de marge** au-dessus
de GND2. D'où un seuil de linéarité à l'entrée (SBASAR1A p.20, §7.3.3,
éq. 2) :

$$\Large V_{INP,min} = \frac{150\ mV \times V_{Clipping}}{V_{REFIN}}$$

**Le 0,077 V de la p.4 vaut pour REFIN = 5 V.** Avec REFIN = 3,3 V, le
seuil vaut 116 mV à l'entrée. Ramené par le diviseur R13/R14 (0,1639), cela
donne **0,71 V de Vout**. La limite haute reste 2,25 V, soit 13,7 V de
Vout.

**Sous 0,71 V, la sortie suit encore l'entrée**, mais avec une linéarité
non spécifiée, et elle reste au-dessus d'environ 150 mV. La mesure n'est
donc **pas aveugle**, mais **non garantie**. La simulation doit représenter
cette zone non linéaire au début de la montée, au lieu de supposer une
mesure exacte. Un « aveuglement » total, lui, n'est pas établi.

## C. Procédé petit signal du VMC

**En CCM** (1:1, charge R) :

$$\Large G_{vd}(s) = \frac{V_{in}}{(1-D)^2}\cdot\frac{\left(1-\frac{s}{\omega_{RHP}}\right)(1+s\,R_{ESR}C)}{1+\frac{s}{Q\omega_0}+\frac{s^2}{\omega_0^2}}$$

$$\Large \omega_0 = \frac{1-D}{\sqrt{LC}} \qquad \omega_{RHP} = \frac{(1-D)^2 R}{D\,L}$$

L'amortissement compte la charge, l'ESR et les chutes résistives ramenées
(approximation du 1er ordre). **Le Q de 2,4 en R1 dépend de ces chutes
résistives** : R_p = 30 mΩ et R_s = 20 mΩ, prises avec le Rds max à 25 °C
et la DCR typique. Sans elles, Q vaudrait environ 37. **Ces valeurs sont à
balayer**, avec un Rds à chaud d'environ 2×, avant de concevoir le
correcteur. **En DCM** :

$$\Large G_{vd}(s) = \frac{V_{out}}{D}\cdot\frac{1+s\,R_{ESR}C}{1+\frac{s\,RC}{2}}$$

Le pôle et le zéro à partie réelle positive proches de fsw sont négligés.

| Point | Mode | Gd0 (V/unité) | f0 | Q | fRHP | pôle | zéro d'ESR |
|---|---|---|---|---|---|---|---|
| R1, 15 V / 12,6 V série | CCM | 51,3 | 1,06 kHz | 2,4 | 85 kHz | — | 74 kHz |
| R2, 25 V / 5,5 V série | DCM | 33,4 | — | — | — | 57 Hz | 74 kHz |

La grille complète est dans `etape0_grille.csv`.

![Bode VMC](etape0_bode_vmc.png)

### Ce qui limite la bande passante du VMC : la chaîne, pas le zéro RHP

La chaîne de mesure et le numérique coûtent en phase à la fréquence fc :

$$\Large \varphi_{chaîne} = 360\,f_c\,(t_{AMC}+t_{num}) + \arctan\frac{f_c}{f_{div}} + \arctan\frac{f_c}{f_{AMC}} + \arctan\frac{f_c}{f_{RC}}$$

avec :
- t_AMC = 3,2 µs (`amc0311r.yaml`, `tpd`) ;
- t_num = 1 à 1,5 T ;
- f_div = 190 kHz (C23 en parallèle sur R14) ;
- f_AMC = 120 kHz ;
- f_RC = 1,6 MHz (R15/C24).

**À 5 kHz**, la chaîne coûte :
- l'AMC0311R : 2,4° pour son pôle et 5,8° pour son retard ;
- le numérique : 9° à 1 T, 13,5° à 1,5 T.

**Elle atteint 30° à 6,4 kHz.** Le chiffre est légèrement pessimiste : le
retard maximal de 3,2 µs contient déjà une partie de l'effet du pôle à
120 kHz, que le calcul compte aussi à part (environ 1,6° de trop à 5 kHz). Au point R1, la règle usuelle fc < fRHP/5
autoriserait 17 kHz. **C'est donc la chaîne de mesure et le numérique qui
plafonnent le VMC**, autour de quelques kHz, et non le zéro RHP. Le budget
de 30° et le rapport fRHP/5 sont des règles de l'art **POSÉES**, pas une
conception de correcteur.

## D. Chaîne de mesure et quantification

Le gain de la chaîne vaut :
- diviseur 0,1639 × AMC0311R 1,289 (= 3,3 / 2,56), soit **0,2113 V/V** ;
- 1 LSB de l'ADC correspond donc à **3,81 mV de Vout**.

**La condition contre les cycles limites** demande que le pas du PWM, ramené
à Vout, soit plus fin que le pas de l'ADC.

| PWM | Pas de D | Pas de Vout au point R1 | Contre 1 LSB (3,81 mV) |
|---|---|---|---|
| HRPWM, MEP 310 ps max (SPRSP85D p.174) | 6,2·10⁻⁵ | 3,18 mV | **tenu**, de justesse au pire cas |
| PWM brut, 6,67 ns | 1,3·10⁻³ | 68 mV | **cycles limites certains** |

**En mode tension, le HRPWM est donc indispensable sur le PWM principal.**
Avec le pas typique de 150 ps, la marge double. Sur la grille, le pire cas
est 25 V / 12,6 V, avec environ 3,5 mV : la condition reste tenue.

**Trois réserves :**
- Cette condition est **nécessaire, pas suffisante** : le bruit de l'ADC et
  l'ondulation peuvent créer des cycles limites malgré tout.
- La résolution de l'ADC (12 bits sur 3,3 V) est **POSÉE**.
- Tout le calcul dépend de **REFIN = 3,3 V** (voir l'encadré en tête).

## E. Constantes de temps et pas maximal

| Phénomène | Durée |
|---|---|
| Résonance fuite / C_nœud (période) | 178 ns (5,6 MHz) |
| Résonance L / C_nœud, vallée (période) | 889 ns (1,12 MHz) |
| Coupure de Q1 (POSÉ) | 20 ns |
| Comparateur LMV7219 | 20 ns |
| ISO7710 (non vérifié) | 18,5 ns |
| Pilote UCC27517 | 23 ns |
| U14 (τ en boucle fermée) | 46 ns |
| Blanking (min, POSÉ) | 150 ns |
| AMC0311R (retard) | 3,2 µs |
| Période de découpage | 5 µs |
| R·Cout | 1,4 ms (parallèle), 5,5 ms (série) |

**Pas maximal : 1,85 ns**, soit le dixième de la plus courte constante
(l'ISO7710, 18,5 ns). Il faut le déclarer dans chaque `banc.toml` dès
qu'un de ces éléments est modélisé. Aux étapes 1 à 3, avec un interrupteur
idéal, le pas est fixé par les fronts imposés.

## F. Valeurs attendues de l'étape 4

| Ajout | Valeur attendue |
|---|---|
| C_nœud seule | vallée à 1,12 MHz |
| Fuite + C_nœud | résonance à la coupure à 5,6 MHz |
| Clamp SMCJ43A | **≈ 1,9 W** au pire Ipk (6,45 A, 11 V / 6,3 V parallèle), soit ½·L_fuite·Ipk²·f·Vc/(Vc − Vout), pour Vc de 47,8 à 52,8 V |
| Perte ½·C_nœud·Vin²·f | 0,125 W à 25 V |
| Pôle de l'AMC0311R | 2,4° à 5 kHz |
| Retard de l'AMC0311R | 5,8° à 5 kHz |
| Retard numérique | 9° (1 T) à 13,5° (1,5 T) à 5 kHz |
| Quantification HRPWM | pas de Vout de 3,2 mV en R1 |
| Retards de coupure (124 ns) | dépassement m₁·t_d de 0,14 A à 11 V, 0,31 A à 25 V |
| Pleine échelle de consigne, rampe comprise (révision 4) | **1,11 V** : 0,927 V pour 8,43 A, plus 0,19 V de rampe (69 mV/µs × 2,69 µs, le t_on le plus long de la grille) |
| Ondulation de consigne : PWM à 200 kHz, RC-RC passif, d_ref = 0,5 | **4 mA crête** avec des pôles à 5 kHz, **64 mA** avec des pôles à 20 kHz. Lue à t_trip, elle dépend de D, de d_ref et de φ : ce n'est pas un décalage fixe |
| Coût du filtre de consigne dans la boucle à 1 kHz | **23°** avec des pôles à 5 kHz, **6°** avec des pôles à 20 kHz ; retard de groupe 64 µs et 16 µs |
| ESR, 1× et 0,5× le max | zéro à 74 kHz et 148 kHz |

**Le clamp mérite une remarque.** Vc est pris égal à Vbr, qui est mesuré à
1 mA. À environ 6 A, la tension de clamp réelle est plus haute, donc la
puissance un peu plus faible : le chiffre est **conservateur**. Les 1,9 W
représentent environ 10 % de la puissance de sortie. Ils pèsent dans le rendement de 0,85 posé. Le chiffre
dépend de la fuite typique de 0,40 µH et ignore la part d'énergie que la
résonance restitue. **La valeur mesurée à l'étape 5, avec les modèles
constructeur, fera foi.**

## Ce qui reste de l'étape 0

| Élément | Attend |
|---|---|
| Correcteurs des deux lois en R1 et R2 (type III et PI, 1 kHz, MP ≥ 45°), carte des marges, vérification au coin 11 V / 12,6 V | rien : décisions prises le 2026-12-12 |
| Procédé du PCMC (modèle de Ridley avec rampe, et DCM pour R2), avec le retard du filtre RC-RC | rien : chaîne de consigne déclarée le 2026-12-12 |
| ~~Revoir §4.5 et §4.7~~ | sans objet : hybrides reportés (révision 4) |

## G. Revue du gendarme, 2026-11-28

| Point | Motif | Suite |
|---|---|---|
| P1 | REFIN posé à 3,3 V, sans dire que le schéma le met à GND_CTRL | Encadré en tête. Défaut confirmé sur la netlist pour U7, U9, U11 et U22, et sur la fiche (V_REFIN ≥ 2,7 V). **Schéma corrigé vers 3V3_ISO le 2026-11-28**, avec l'accord du concepteur |
| P2 | « aveugle sous 0,47 V » non établi | §B.3 réécrit d'après la section Analog Output (p.20) : linéarité non garantie sous 0,71 V avec REFIN = 3,3 V |
| Réserves | frontière 0,45 / 0,34 ; saut de cycles comme repli ; Q dépendant de R_p et R_s ; double comptage du pôle de l'AMC ; Vc conservateur ; pire cas du HRPWM | intégrées en §B.1, §B.2, §C, §D et §F |

La revue n'a trouvé **aucune faute de calcul** : tous les chiffres ont été
reproduits, et plusieurs recalculés à la main. La version corrigée n'a pas
été relue.
