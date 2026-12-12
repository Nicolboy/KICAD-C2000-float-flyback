# Étape 0 : analytique (partie non bloquée)

Plan : [`doc/plan-simulation-comparaison-regulation.md`](../../doc/plan-simulation-comparaison-regulation.md), §7.
Script : [`etape0_analytique.py`](etape0_analytique.py). Sorties :
[`etape0_grille.csv`](etape0_grille.csv), [`etape0_resultats.json`](etape0_resultats.json).
Daté du 2026-11-28, complété le 2026-12-12 (§H). **Aucune simulation SPICE** : uniquement des formules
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
| Ondulation de consigne : PWM à 200 kHz, RC-RC passif, d_ref = 0,5 | **16, 36 et 64 mA crête** avec des pôles à 10, 15 (retenu) et 20 kHz. Lue à t_trip, elle dépend de D, de d_ref et de φ : ce n'est pas un décalage fixe |
| Coût du filtre de consigne dans la boucle à 1 kHz | **11, 7,6 et 5,7°** avec des pôles à 10, 15 et 20 kHz ; retard de groupe de 32, 21 et 16 µs. À 2 kHz, la coupure retenue (§H.3), le coût double à peu près |
| ESR, 1× et 0,5× le max | zéro à 74 kHz et 148 kHz |

**Le clamp mérite une remarque.** Vc est pris égal à Vbr, qui est mesuré à
1 mA. À environ 6 A, la tension de clamp réelle est plus haute, donc la
puissance un peu plus faible : le chiffre est **conservateur**. Les 1,9 W
représentent environ 10 % de la puissance de sortie. Ils pèsent dans le rendement de 0,85 posé. Le chiffre
dépend de la fuite typique de 0,40 µH et ignore la part d'énergie que la
résonance restitue. **La valeur mesurée à l'étape 5, avec les modèles
constructeur, fera foi.**

## H. Procédé PCMC, correcteurs et carte des marges (révision 4)

Script : [`etape0_pcmc_correcteurs.py`](etape0_pcmc_correcteurs.py).
Sorties : [`etape0_pcmc_correcteurs.json`](etape0_pcmc_correcteurs.json),
[`etape0_marges.csv`](etape0_marges.csv),
[`etape0_boucles.png`](etape0_boucles.png). Daté du 2026-12-12.

### H.1 Méthode : un modèle échantillonné exact

Le circuit est celui de l'étape 1 :
- interrupteur et diode idéaux, k = 1 ;
- Rp et Rs ;
- Cout et son ESR ;
- charge R, Vin raide.

Sur une période, il est affine par morceaux (conduction, démagnétisation,
repos en DCM). Chaque morceau s'intègre exactement par une exponentielle
de matrice. On obtient l'application d'un cycle au suivant :

$$\Large x_{n+1} = F(x_n, u_n), \qquad x = \left[\,i_{vallée},\ v_{C}\,\right]$$

La commande u est le rapport cyclique en VMC, et la consigne de courant
i_c en PCMC. En PCMC, Q1 s'ouvre quand $i(t) + S_e t = i_c$, après le
blanking, puis un retard pur $t_d$ = 124 ns. Le modèle est linéarisé
autour du régime établi. Ce régime est trouvé par Newton, qui converge
aussi quand il est instable :

$$\Large G(z) = C\,(zI - A)^{-1} B, \qquad z = e^{j\omega T}$$

Ce modèle porte d'office l'échantillonnage du PCMC (la sous-harmonique) et
le passage CCM/DCM, sans formule de Ridley à choisir. En DCM, le courant
est nul à chaque début de cycle. La ligne du courant dans A et B est donc
nulle, et G se réduit à $b_1/(z-d)$ : la non-différentiabilité au
passage du DCM n'entre pas dans la linéarisation.

**Prémisses du modèle :**
- **la sortie est la tension du condensateur $v_C$, pas $v_{out}$.** Le
  zéro d'ESR (74,2 kHz) n'est pas dans G ; c'est aussi la grandeur mesurée
  par la boucle. L'ondulation ESR·iL, repliée par l'échantillonnage de la
  mesure, n'y est donc pas non plus ;
- η n'est pas modélisé, seules les pertes Rp et Rs le sont. Au coin 11 V /
  12,6 V, Ipk vaut 4,71 A ici, contre 5,22 A sur la grille du §A ;
- blanking 200 ns et Dmax = 0,75, POSÉS. Ni l'un ni l'autre ne mord sur la
  grille : t_on vaut au moins 0,76 µs (plancher 0,32 µs), et D au plus
  0,54 ;
- Se = 0,63 A/µs, rampe linéaire qui démarre à l'allumage, POSÉ ;
- second étage du RC-RC à impédance ×10, donc deux pôles quasi
  indépendants, POSÉ.

**Classification des modes sans η.** Elle diffère du §A sur trois points,
tous à la frontière CCM/DCM :

| Point | §A (avec η) | Modèle (sans η) |
|---|---|---|
| série 15 V / 5,5 V | CCM, Ival 41 mA | DCM |
| série 25 V / 9 V | CCM, Ival 50 mA | DCM |
| série 20 V / 9 V | CCM, Ival 266 mA | CCM, Ival 4 mA |

Le petit signal n'y vaut que pour des perturbations de quelques mA. Ces
trois points sont marqués **frontière** : ils comptent dans la carte des
marges, mais n'entrent dans aucune conclusion de régime. Ils ne servent
pas de point de test à l'étape 1. Ailleurs, la carte compte 4 points DCM
(série 15, 20 et 25 V / 5,5 V, série 25 V / 9 V), contre 2 au §A.

### H.2 Recoupements contre des formules fermées

| Grandeur | Modèle | Formule | Écart |
|---|---|---|---|
| Valeur propre du courant, coin 11 V / 12,6 V, sans rampe | −1,155 | $-m_2/m_1$ = −1,145 | 0,8 % (chutes Rp, Rs) |
| Même, avec Se = 0,63 A/µs | −0,369 | $-(m_2 - S_e)/(m_1 + S_e)$ = −0,364 | 0,005 |
| Pôle BF du PCMC en R1 (CCM) | 59,5 Hz | 59,4 Hz (ci-dessous) | 0,2 % |
| Gain statique du PCMC en R1 | 2,183 V/A | $(1-D)/(C\,\omega_p)$ = 2,194 V/A | 0,5 % |
| Pôle BF du PCMC en R2 (DCM) | 57,3 Hz | $2/(2\pi R C)$ = 57,4 Hz | 0,2 % |
| Procédé VMC en R1, de 10 Hz à 1 kHz | — | modèle moyen du §C | ≤ 0,4 dB, ≤ 0,2° |
| Procédé VMC en R2 (DCM), de 10 Hz à 1 kHz | — | modèle moyen du §C | 0,64 dB : le §C inclut η, donc D = 0,165 au lieu de 0,152, soit 20·log(0,165/0,152) = 0,67 dB |

Le pôle du PCMC en CCM vient d'un bilan de charge moyen, avec
$i_L = i_c - S_e D T - \Delta I/2$ :

$$\Large \omega_p = \frac{1+D}{RC} + \frac{(1-D)^3\,T}{C}\left(\frac{1}{2L} + \frac{S_e}{V_{in}}\right)$$

D y est pris égal à $t_{on}/T$ du régime établi du modèle. Avec
$D = V_{out}/(V_{in}+V_{out})$, il varie de 0,5 %.

Le premier terme seul, la formule courante, donne 41,9 Hz. Le second, dû
à l'ondulation et à la rampe, ajoute 17,5 Hz. Le modèle sans rampe donne
51,5 Hz, et la formule aussi. Sur les 17 points CCM de la grille, la
formule et le modèle s'accordent à 0,4 % près (contrôle du gendarme). Ce
recoupement valide la linéarisation et le calcul, pas les hypothèses
physiques, qui sont communes aux deux.

À 5 kHz, le modèle échantillonné et le modèle moyen du VMC s'écartent de
5,8° en R1 et de 8,3° en R2. Ces écarts se décomposent ainsi :
- **3,9° viennent du zéro d'ESR**, présent dans le modèle moyen (sortie
  $v_{out}$) et absent du modèle échantillonné (sortie $v_C$) ;
- **il reste 1,9° en R1 et 4,4° en R2.** C'est l'ordre de grandeur du
  retard d'échantillonnage (T/2 vaut 4,5° à 5 kHz), mais ce n'est pas
  vérifié.

Ni le module, ni la phase, ni l'effet du retard $t_d$ du PCMC n'ont de
recoupement indépendant au-delà de α, du pôle et du gain statique. Cela se
tranche à l'étape 3, par injection.

### H.3 La coupure commune de 1 kHz était impossible

En CCM, le procédé du VMC a une résonance LC de 0,9 à 1,06 kHz, avec Q
voisin de 2 à 2,4 (§C). Une coupure à 1 kHz tombe dessus. Aucun correcteur
de type III n'y donne un croisement unique : la recherche s'arrêtait sur
un croisement à 200 Hz, avec une remontée au-dessus de 0 dB à la
résonance.

**Décision du concepteur (2026-12-12) :**
- coupure commune à **2 kHz**, au-dessus de la résonance ;
- **MP = 60°** pour les deux lois ;
- pôles du RC-RC de consigne à **15 kHz** : à 10 kHz, le PCMC plafonne à
  environ 55° à 2 kHz.

L'ondulation de consigne passe à environ 36 mA crête (§F).

### H.4 Correcteurs

Ils sont réglés au retard numérique de 1,5 T. La recherche sur grille
retient les gabarits qui donnent fc = 2 kHz ± 10 %, MP = 60° ± 3°, un seul
croisement et MG ≥ 6 dB. Parmi eux, elle garde celui qui a la plus grande
marge de gain.

| Correcteur | Gabarit | fc | MP | MG |
|---|---|---|---|---|
| VMC réglé en R1 | type III : zéros 204 et 949 Hz, pôles 60 et 80 kHz | 1,99 kHz | 61° | 19,0 dB |
| VMC réglé en R2 | type III : zéros 204 Hz et 3 kHz, pôles 2 et 80 kHz | 1,99 kHz | 62° | 18,8 dB |
| PCMC réglé en R1 | PI, zéro 54 Hz, pôle 80 kHz | 1,99 kHz | 61° | 11,3 dB |
| PCMC réglé en R2 | PI, zéro 37 Hz, pôle 80 kHz | 1,99 kHz | 63° | 11,9 dB |

**Les bords de la grille :**
- **VMC réglé en R1 : les pôles hauts sont une contrainte de faisabilité**,
  pas seulement un choix de marge de gain. Avec des pôles limités à
  20 kHz, aucun gabarit ne tient fc, la MP et MG ≥ 6 dB. Limités à 30 kHz,
  il en reste 13, et la meilleure MG tombe de 19,0 à 16,5 dB. Des pôles à
  60 et 80 kHz, soit 0,3 à 0,4 fsw, ne sont pas réalisables tels quels par
  un correcteur numérique à 200 kHz (étape 3 bis).
- **VMC réglé en R2 : le gabarit est dégénéré.** Son pôle à 2 kHz est
  sous son zéro à 3 kHz, et tous deux sont aux bords de la grille. Il
  n'a aucune valeur de conception. Il sert à montrer qu'aucun type III
  réglé en DCM ne tient en CCM (§H.5).
- **PCMC : pas de biais notable.** Le zéro est intérieur à la grille
  (5 Hz à 1 kHz). Quand le pôle passe de 18 à 80 kHz, la meilleure MG ne
  varie que de 1,4 dB.

Le gain de boucle du VMC réglé en R1 redescend à +4 dB vers 300 Hz, puis
remonte de 12 dB à la résonance (figure). Sur 7 points CCM de la grille,
la boucle repasse sous 0 dB avant la résonance, ce qui donne **deux
croisements** : à 135 à 314 Hz, puis à 1,8 à 2,7 kHz.

### H.5 Carte des marges : 21 points (la grille plus le coin), retard de 1 et 1,5 T

Les marges sont calculées à tous les croisements de |L| = 1 :
- **fc** est le dernier croisement descendant ;
- **MP** est la plus petite marge de phase sur tous les croisements ;
- **MG** est lue au premier passage de la phase par −180° au-delà de fc.
  Pour une boucle instable, cette MG n'a pas de sens et n'est pas citée.

Deux critères sont comptés :
- **marges** : MP ≥ 45° et MG ≥ 6 dB, ce qui vaut stabilité avec marges.
  Le critère de Nyquist du gendarme, appliqué à la version précédente du calcul, donnait les mêmes comptes, et ces comptes n'ont pas changé ;
- **conforme** : les marges, avec en plus un seul croisement, pour que fc
  ne soit pas ambiguë.

| Correcteur | Marges | Conformes | MP | MG min | fc sur la grille |
|---|---|---|---|---|---|
| VMC réglé en R1 | **42 / 42** | **28 / 42** : 14 lignes à deux croisements (7 points CCM × 2 retards) | 58 à 72° | 14,9 dB | **CCM : 1,6 à 3,1 kHz. DCM : 82 à 94 Hz** (67 Hz au point frontière série 15 V / 5,5 V) |
| VMC réglé en R2 (DCM) | **8 / 42** : **instable sur les 34 lignes CCM** | 8 / 42 | CCM : −36 à −49° à 1 T, −41 à −57° à 1,5 T | — | — |
| PCMC réglé en R1, pôles à 15 kHz | **42 / 42** | 42 / 42 | 50 à 67° | 7,9 dB | **1,7 à 2,9 kHz** |
| PCMC réglé en R2, pôles à 15 kHz | **42 / 42** | 42 / 42 | 51 à 68° | 8,2 dB | 1,7 à 2,9 kHz |
| PCMC, pôles à 10 kHz | 37 et 39 / 42 : échecs à 20 et 25 V en parallèle (MP 42 à 44°) | idem | — | — | — |
| PCMC, pôles à 20 kHz | 42 / 42 | 42 / 42 | 55 à 71° | 8,7 dB | — |

Au coin 11 V / 12,6 V, avec des pôles à 15 kHz :
- VMC réglé en R1 : MP 63 à 64°, MG 21 à 22 dB ;
- PCMC réglé en R1 : MP 65 à 66°, MG 12 à 13 dB.

**À retenir, sur ce modèle nominal sans η, avec l'ESR maximale et Vin
raide :**
1. **Le PCMC tient sa bande sur toute la grille, avec un seul
   correcteur.** Sa coupure reste entre 1,7 et 2,9 kHz, en CCM comme en
   DCM, quel que soit le point de réglage (R1 ou R2).
2. **Le VMC réglé en CCM tient ses marges partout, mais pas sa bande.** En
   CCM, sa coupure va de 1,6 à 3,1 kHz. Aux deux points DCM hors
   frontière (série 20 et 25 V / 5,5 V), elle tombe à 82 et 94 Hz : c'est
   un saut d'un mode à l'autre, pas une dispersion continue. Les points
   frontière donnent 67 Hz (série 15 V / 5,5 V) et 94 Hz (série
   25 V / 9 V).
   Sur 7 points CCM, la coupure est ambiguë (deux croisements).
3. **Un VMC réglé en DCM est instable en CCM**, sur les 34 lignes CCM.
   C'est vrai pour la famille type III et les bornes de cette grille :
   sur les 62 gabarits recevables de la recherche en R2, aucun n'est
   conforme au coin 11 V / 12,6 V (contrôle du gendarme). La robustesse du
   VMC dépend donc du point de réglage (R1 : 42/42, R2 : 8/42), alors que
   le PCMC y est indifférent. Le correcteur fixe du VMC doit être réglé en
   CCM. Lui donner un réglage par mode supposerait de détecter le mode,
   ce qui est une hypothèse de conception, pas une mesure.
4. **Le VMC a plus de marge de gain** : 15 à 19 dB, contre 8 à 12 dB pour
   le PCMC. Le filtre de consigne et le retard de l'AMC0311R pèsent sur le
   PCMC. À pôles comparables (≤ 30 kHz), l'écart n'est plus que d'environ
   6 dB.

**Réserves :**
- **Valeurs nominales seulement.** Il n'y a pas de balayage de L ni de C,
  alors que le pic du VMC à 1 kHz est à moins d'une octave de la coupure.
  Il n'y a pas non plus le balayage Rds à chaud ×2 que le §C annonçait
  avant la conception du correcteur.
- **Le critère « MP ≥ 45°, MG ≥ 6 dB » ne contient pas de bande
  passante** : un VMC à moins de 100 Hz passe « marges ». La bande se lit dans la
  colonne fc.
- **La seconde comparaison du §6.1 n'est pas faite** : chaque loi à sa
  bande maximale.
- **La boucle est un procédé échantillonné G(z) combiné à une chaîne
  continue** (mesure, correcteur, filtre de consigne). C'est acceptable à
  fc = fsw/100, mais ce n'est pas la boucle réelle. À reprendre à
  l'étape 3 bis :
  - G(z) contient déjà environ T de latence. Le retard t_dig de 1 à 1,5 T
    peut compter deux fois le bloqueur du modulateur, ce qui est
    conservateur : 3,6° par T à 2 kHz. **Définir t_dig avant l'étape 3
    bis** (calcul seul, ou calcul plus bloqueur) ;
  - l'instant d'échantillonnage de la mesure n'est pas modélisé ;
  - la consigne continue est lue en t_trip : le bloqueur du PWM de
    consigne et le décalage D·T sont ignorés, soit environ 1,7° à 2 kHz en
    R1 ;
  - le correcteur doit passer en z (Tustin, avec la déformation des
    fréquences), avec le repliement par la chaîne de l'AMC à 120 kHz ;
  - la quantification HRPWM n'y est pas.

**Ce que ces chiffres ne disent pas encore :**
- la robustesse aux tolérances (L, C, Rds à chaud) ;
- l'effet du blanking et de Dmax en charge très légère ;
- l'ondulation de consigne lue à t_trip (étape 4) ;
- la rampe exponentielle ;
- le comportement réel du correcteur échantillonné (étape 3 bis) ;
- une supériorité de l'une des lois au-delà de ces marges.

## Ce qui reste de l'étape 0

| Élément | Attend |
|---|---|
| ~~Correcteurs des deux lois, carte des marges, vérification au coin~~ | **fait** (§H), à 2 kHz et 60° au lieu de 1 kHz (§H.3) |
| ~~Procédé du PCMC~~ | **fait** (§H) : modèle échantillonné exact, recoupé contre α et le pôle BF |
| Rampe exponentielle (valeurs R et C) et budget de courant de l'ATL431 | dimensionnement de la chaîne de consigne |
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
