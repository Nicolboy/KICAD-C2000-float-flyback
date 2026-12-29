# Protection de courant et limitation cycle par cycle : justification

**En bref.** Trois raisons peuvent couper Q1 : la régulation, le dépassement de 8,43 A et le défaut franc. Elles passent toutes
par le même chemin, `~PRE` puis `Q_TRIP`. Le calcul et la simulation s'accordent : Q1 s'ouvre 134 ns après le seuil avec
des retards typiques, 203 ns avec les retards maximaux des fiches. Un dépassement isolé coupe le cycle en cours et rien de plus ;
deux dépassements de suite verrouillent l'arrêt.

Rien n'est encore mesuré sur une carte. Schéma : feuille `limitation-courant`. Chiffres : [`calculs.py`](../simulation/protection/calculs.py)
et [`chaine.py`](../simulation/protection/chaine.py) (ngspice, chaîne complète).

## 1. Le principe

```mermaid
flowchart LR
  SH[Shunt 10 mΩ] --> U14[U14 ampli x11] -->|ISNS_AMP| U16{U16 : dépasse 8,43 A ?}
  U14 --> S((somme)) ; RP[Rampe R16 C17] --> S
  S -->|SOMME_REG| U2{U2 : atteint la consigne ?}
  U16 -->|COMP| U17[U17 NAND masquage] -->|~PRE_OCP| U13[U13 ET]
  U2 -->|REG_TRIP| U8[U8 NAND masquage] -->|~PRE_REG| U26[U26 ET]
  U17 --> D[U21 U23 U24 : 2 de suite ?] -->|~FAULT| U13
  U13 -->|~PRE_PROT| U26 -->|~PRE| U18[U18 bascule] -->|Q_TRIP| U1[U1 driver] --> Q1
```

À gauche des comparateurs U2 et U16, tout est **analogique** (des tensions qui varient). À droite, tout est **logique** (0 ou 3,3 V).

Un cycle normal :

1. `PWM_PRI_OUT` monte : U1 ferme Q1, le courant monte.
2. Pendant 0,4 µs, les deux NAND ignorent les comparateurs (pic de commutation).
3. La somme atteint la consigne : `~PRE` passe à 0, U18 mémorise `Q_TRIP` = 1, U1 ouvre Q1.
4. `PWM_PRI_OUT` descend : U18 est remise à 0. Le cycle suivant repart.

La mémoire U18 est nécessaire : dès que Q1 s'ouvre, le shunt ne voit plus de courant et le comparateur retombe.
Sans elle, Q1 se refermerait aussitôt.

![cycle](../simulation/protection/figures/cycle_regulation.png)

*Sur les traces logiques, un palier à mi-hauteur veut dire « entre les deux seuils d'entrée » : la porte n'a pas encore changé d'avis.*

## 2. Le doute sur la rampe : `PWM_PRI_OUT` et la porte 1G07

**Le montage est correct, parce que `V_RAMPE` n'est pas un signal logique.** C'est la tension d'un condensateur.

| `PWM_PRI_OUT` | Sortie de U6 (74LVC1G07) | C17 |
|---|---|---|
| haut | **drain ouvert, donc débranchée** | se charge par R16 : la rampe monte |
| bas | tire à la masse par R17 | se vide : la rampe revient à 0 |

La sortie à drain ouvert ne pousse jamais vers le haut : elle ne se bat donc jamais contre R16. Les deux signaux ne sont pas
« mélangés », ils agissent chacun leur tour sur C17.

**Pourquoi la rampe ?** En courant crête, au-delà de 50 % de rapport cyclique, une petite erreur grandit d'un cycle à l'autre.
Ajouter une rampe l'amortit (démonstration et tolérances : [`simulation/rampe`](../simulation/rampe/README.md)).

**Charge.** C17 voit R16 vers 3,3 V, et R20 + R36 vers `ISNS_AMP` :

$$\Large \tau = C_{17}\,\big(R_{16} \parallel (R_{20}+R_{36})\big) = 1\,\text{nF} \times 4{,}98\,\text{k}\Omega = 5{,}0\,\mu\text{s}$$

La rampe monte à 1,09 V en 3,75 µs (simulé). R16 ne prend que 0,4 mA sur `PWM_PRI_OUT`.

**Décharge.** Il reste 1,25 µs au plus court (rapport cyclique de 75 %) :

$$\Large \tau_d = C_{17}\,(R_{17}+R_{on}) \approx 1\,\text{nF} \times 59\,\Omega = 59\,\text{ns} \quad\Rightarrow\quad \frac{1{,}25\,\mu\text{s}}{\tau_d} = 21$$

C17 est vide à chaque départ (0,03 mV simulé). **Sans U6**, C17 garderait 78 % de sa charge : la rampe ne repartirait jamais de 0.
R17 limite le courant de décharge à 19 mA environ ($R_{on}$ = 12 Ω posé, pas lu dans une fiche).

**Somme.** R20 et R36 font la moyenne pondérée des deux tensions :

$$\Large V_{SOMME} = \frac{R_{20}}{R_{20}+R_{36}}\,V_{ISNS} + \frac{R_{36}}{R_{20}+R_{36}}\,V_{RAMPE} = 0{,}79\,V_{ISNS} + 0{,}21\,V_{RAMPE}$$

En marche normale, `SOMME_REG` reste sous 0,95 V, loin de la limite d'entrée de U2 (environ 2,0 V). Le premier signal logique est `REG_TRIP`, sortie de U2.

## 3. Dimensionnement

### Valeurs retenues

Règle : condensateurs MLCC en décades (100 pF, 1 nF, 10 nF…), résistances en E12. Origine des changements et effets :
[`condensateurs-decades.md`](condensateurs-decades.md).

| Fonction | Composants | Constante de temps |
|---|---|---|
| Filtre du courant | R27 470 Ω, C47 100 pF | 47 ns |
| Rampe : charge | R16 8,2 kΩ, C17 1 nF, chargé par R20 + R36 | 5,0 µs |
| Rampe : décharge | R17 47 Ω, C17 | 59 ns |
| Somme courant + rampe | R20 10 kΩ, R36 2,7 kΩ | – |
| Seuil de protection | R31 5,6 kΩ, R32 3,3 kΩ, C50 1 nF | 2,1 µs |
| Masquage | R33 5,6 kΩ, C52 100 pF | 0,56 µs |
| Filtre de consigne | R3 3,3 kΩ, R4 1,8 kΩ, C8 10 nF, puis R6 8,2 kΩ, C11 1 nF | 11,1 et 23,9 kHz |
| Référence 2,5 V | R30 680 Ω, C7 1 nF | – |
| Présence du PWM | R39 470 Ω, R38 100 kΩ, C30 1 nF | 0,5 µs et 100 µs |

### Mesure du courant (R19, R27, C47, U14)

$$\Large G = 1+\frac{R_{29}}{R_{28}} = 11 \qquad k = G \times 10\,\text{m}\Omega = 0{,}11\,\text{V/A}$$

L'ampli sature à 30 A : il reste de la marge au-dessus du seuil. R27·C47 (470 Ω, 100 pF) filtre à 47 ns. La diode de
protection D5 ajoute 10 à 20 pF sur le même nœud, soit 52 à 56 ns en tout. Ce
filtre annule la surtension d'un shunt de 0,5 nH (50 ns) : le choix est expliqué dans
[`simulation/etape8`](../simulation/etape8/README.md). La bande de U14 ajoute 35 ns.

### Seuil de protection (U15, R31, R32, C50)

$$\Large V_{TH} = 2{,}5 \times \frac{3{,}3}{5{,}6+3{,}3} = 0{,}927\,\text{V} \qquad I_{TH} = \frac{V_{TH}}{k} = 8{,}43\,\text{A}$$

| Source d'écart | Écart |
|---|---|
| Référence ATL431, ±1 % | 0,08 A |
| R31, R32, ±1 % | 0,11 A |
| R28, R29, ±1 % | 0,15 A |
| Shunt, ±1 % | 0,08 A |
| Décalage du comparateur, 6 mV | 0,06 A |
| **Tous dans le même sens** | **±0,48 A** |

La tolérance de 1 % des résistances est supposée. Le seuil réel est donc entre 7,95 et 8,91 A.

### Masquage du pic de commutation (R33, C52)

$$\Large \tau = 5{,}6\,\text{k}\Omega \times 100\,\text{pF} = 0{,}56\,\mu\text{s} \qquad t = \tau\,\ln\frac{V_{CC}-V_{reste}}{V_{CC}-V_{T+}}$$

Avec $V_{T+}$ = 1,87 V au maximum, t = 0,47 µs au premier cycle et 0,41 µs ensuite, car C52 garde 0,35 V. Ce reste est sous le
seuil bas de U8 et U17 (0,84 V) : le masquage se réarme donc bien à chaque cycle.

### Consigne (U5, R3, R4, C8, R6, C11)

$$\Large V_{CONS,max} = 2{,}5 \times \frac{1{,}8}{3{,}3+1{,}8} = 0{,}882\,\text{V}$$

Cela fait 10,2 A sans la rampe, et 8,2 à 8,8 A avec elle selon le point de fonctionnement. C'est proche du seuil de 8,43 A : le
logiciel doit limiter la consigne à 80 % (environ 8,15 A), voir [`simulation/defaut`](../simulation/defaut/README.md).

**Filtre.** Le PWM de consigne à 200 kHz passe par deux étages RC : 11,1 et 23,9 kHz. Il reste 43 mA crête d'ondulation à rapport cyclique
de 50 %, pour un retard de phase de 15,0° à 2 kHz. Les correcteurs avaient été calculés avec 15,2°.

### Référence de 2,5 V (U15, R30, C7)

R30 doit alimenter l'ATL431, le pont R31/R32 et la consigne à pleine échelle. Au pire cas (3,3 V −3 %, référence et R30 +1 %) :

$$\Large I_{R30} = \frac{3{,}20-2{,}525}{687\,\Omega} = 0{,}98\,\text{mA} \qquad I_{ATL431} = 0{,}98-0{,}28-0{,}51 = 0{,}19\,\text{mA}$$

L'ATL431 en demande 0,035 mA au moins : la marge est suffisante. **C7 reste à 1 nF** : de 10 nF à quelques µF, l'ATL431 est instable
(fiche p. 7, fig. 5-14).

### Retard entre le seuil et l'ouverture de Q1

| Étape | Typique | Maximum |
|---|---|---|
| Filtre R27 C47, avec D5 (shunt supposé sans inductance) | 52 ns | 56 ns |
| Ampli U14 | 35 ns | 35 ns |
| Hystérésis de U16 (à 1,5 A/µs) | 23 ns | 23 ns |
| Comparateur U16 | 10 ns | 20 ns |
| U17, U13, U26, U18 | 10 ns | 19 ns |
| Driver U1 | 13 ns | 30 ns |
| Grille de Q1 (posé, à mesurer) | 20 ns | 50 ns |
| **Total calculé** | **163 ns** | **233 ns** |
| Avec l'ancienne R27 de 220 Ω : calculé | 135 ns | 203 ns |
| Avec l'ancienne R27 de 220 Ω : simulé | 134 ns | 201 à 203 ns |
| Crête du courant à 1,5 A/µs (15 V, 10 µH), simulée | 8,63 A | 8,74 A |
| Crête à 3,1 A/µs (25 V, L −20 %), simulée | – | 9,04 A |

Les crêtes ci-dessus ont été simulées avec 220 Ω. Les 470 Ω ajoutent au plus 30 ns, soit 0,05 A à 1,5 A/µs et 0,09 A à 3,1 A/µs.

Le calcul et la simulation partent des mêmes hypothèses : leur accord vérifie le câblage et le modèle, pas les valeurs des fiches.
À ces crêtes s'ajoute l'écart du seuil, ±0,48 A : **compter 9,6 A au pire**, hors saturation du cœur. Le retard maximal de U16 est donné
par la fiche pour un signal qui dépasse franchement le seuil ; sur une rampe lente il peut être un peu plus long.

Remplacer la porte à 3 entrées par deux portes à 2 entrées ajoute **au plus 3,6 ns, sur la protection seulement** : 0,01 A. La
régulation entre directement dans U26 et ne traverse qu'une porte, comme avant.

### Présence du PWM et réarmement (R39, D3, C30, R38, U25)

C30 se charge en 0,5 µs dès que le PWM arrive, et se vide en 100 µs par R38. Entre deux impulsions elle ne perd que 1,2 % : `ARM`
reste à 1. PWM arrêté, `ARM` retombe après :

$$\Large t = R_{38}C_{30}\,\ln\frac{2{,}8}{0{,}88} = 116\,\mu\text{s}\quad(117\,\mu\text{s simulé})$$

**Pour réarmer, arrêter le PWM au moins 200 µs.**

## 4. Le défaut franc : deux dépassements de suite

| Bascule | Rôle | Question posée |
|---|---|---|
| U21 | `OCP_CYCLE` | ce cycle a-t-il dépassé ? |
| U23 | `OCP_PREC` | le cycle précédent avait-il dépassé ? |
| U24 | `FAULT` | les deux ? Alors je verrouille |

Au début de chaque cycle, U23 recopie U21, et U21 est remise à 0. Si U21 remonte alors que U23 est à 1, U24 verrouille : Q1 reste
ouvert, la LED D6 s'allume et U19 prévient le C2000 (`I_Shunt_ht_comp`).

![défaut](../simulation/protection/figures/defaut_franc.png)

![séquence](../simulation/protection/figures/sequence.png)

Pour suivre les signaux pas à pas : [`chronogramme.html`](../simulation/protection/chronogramme.html), à ouvrir dans un navigateur.

**Point fin, vérifié par les fiches seulement.** U23 doit lire U21 au moment même où U21 s'efface. Ça marche si U21 change après le temps de maintien de U23 :
2,2 ns au minimum contre 1,2 ns demandés (fiche SN74LVC1G74, p. 7). La marge est de 1 ns, soit environ 15 cm de piste d'écart entre
les deux horloges ; sur la carte B, elles sont à quelques millimètres.

Essais simulés, tous conformes :

| Essai | Résultat |
|---|---|
| Un dépassement isolé | coupe le cycle, pas de verrouillage |
| Un cycle sur deux, six fois | coupe à chaque fois, **ne verrouille jamais** |
| Deux de suite, cœur saturé | verrouille au 2e |
| Consigne perdue, 15 V puis 25 V | verrouille au 2e |
| Arrêt puis reprise du PWM | réarme et repart |

Deux conséquences à connaître :

- un défaut qui revient un cycle sur deux n'allume pas la LED et ne prévient pas le C2000 ;
- arrêter le PWM **efface** le défaut. Le C2000 doit donc le noter avant de l'arrêter, et ne pas relancer en boucle.

## 5. Table de vérité

U13 et U26 forment un ET à trois entrées. Tous les signaux d'entrée sont **actifs à 0** : une seule entrée à 0 suffit à couper.

| `~FAULT` | `~PRE_OCP` | `~PRE_REG` | `~PRE` | Q1 |
|---|---|---|---|---|
| 1 | 1 | 1 | 1 | suit le PWM |
| 1 | 1 | **0** | 0 | coupé jusqu'à la fin du cycle (régulation) |
| 1 | **0** | x | 0 | coupé jusqu'à la fin du cycle (8,43 A) |
| **0** | x | x | 0 | coupé jusqu'au réarmement |

En défaut franc, U18 reçoit à la fois « mets à 1 » (`~PRE`) et « remets à 0 » (PWM bas). Sa sortie reste alors à 1 : Q1 reste
ouvert, sans impulsion parasite au front suivant du PWM (vérifié en simulation).

## 6. Ce que la protection ne fait pas

- **Rien ne coupe pendant le masquage.** Avec un cœur très saturé (22 A/µs), le courant atteint 11 A au premier cycle et 15 A
  au deuxième, avant le verrouillage (simulé). Un court-circuit encore plus raide monterait plus haut.
  Le masquage pourra être raccourci (R33 plus petite) quand le vrai pic de commutation aura été mesuré.
- **Au-dessus de 18 A environ**, `ISNS_AMP` dépasse la plage d'entrée de U16 (2,0 V). Sa sortie reste juste tant que
  l'autre entrée (`V_TH`) est dans la plage ; seul son retard augmente (fiche LMV7219, p. 11).
- La simulation remplace l'étage de puissance par la pente du courant. Elle prouve la logique et les retards, pas la tenue de Q1
  ni l'immunité au bruit.

## 7. `VREF_ADC` : liée au MCU, isolée de la puissance

**Vis-à-vis du MCU, `VREF_ADC` n'est pas isolée.** Elle vient de la référence du C2000 par un simple suiveur (U8, TLV9151, sur le
powershield). Ce suiveur évite que les quatre amplis chargent la référence ; il n'apporte aucune isolation. `GND_CTRL` est la masse
du MCU, reliée par J2 et J4.

**Vis-à-vis de la puissance, la barrière est dans les amplis U7, U9, U11 et U22 :**

| Côté puissance | Barrière | Côté MCU |
|---|---|---|
| entrée, VDD1, GND1 (broches 1 à 4) | dans l'ampli | `REFIN` (6), sortie (7), `3V3_ISO` (8), `GND_CTRL` (5) |

`REFIN` et la sortie de mesure sont du même côté, avec la même masse, et la sortie va à l'ADC par de simples résistances. Isoler `VREF_ADC` du MCU ne
protégerait donc rien de plus : la sortie resterait reliée. Cela ajouterait en revanche un écart entre la référence des amplis et celle
de l'ADC, qui doivent être la même.

La sécurité repose sur la distance entre ce net et la puissance : sur la carte B, son cuivre est à plus de 7 mm du début de la
barrière, et les 3,6 mm entre les deux domaines sont contrôlés.

Attention au nom `3V3_ISO` : cette alimentation est isolée de l'entrée du powershield, **pas du MCU**, dont elle partage la masse.

## 8. Lexique des signaux

Un nom qui commence par `~` est **actif à 0** : au repos il vaut 1.

Sur la carte, les points de test portent leur nom, pas leur numéro. Noms abrégés : `BIAS_PRI` = TP24, `BIAS_SEC` = TP25,
`BIAS_SENS` = TP26, `I_CONS` = TP28, `ISNS_A_P` = TP29, `PWM_PRI` = TP33, `G_Q1` = TP7, `Bias` = TP4 (`HV_BIAS_OUT`).
Les références des composants ne sont plus imprimées ; elles restent sur la couche `F.Fab`.

### Logiques

| Net | Vient de | Va à | Signification | Au repos | Test |
|---|---|---|---|---|---|
| `PWM_PRI_OUT` | U3 | U1, U6, U18, U21, U23, R16, R33, R39 | PWM du C2000, côté puissance. 1 = Q1 a le droit de conduire | découpe | TP33 |
| `PWM_LEB` | R33, C52 | U8, U17 | PWM retardé de 0,4 µs : autorise l'écoute des comparateurs | découpe | – |
| `COMP` | U16 | U17 | 1 = courant au-dessus de 8,43 A | 0 | TP31 |
| `REG_TRIP` | U2 | U8 | 1 = la somme a atteint la consigne | impulsion à chaque cycle | – |
| `~PRE_OCP` | U17 | U13, U21 | 0 = dépassement, hors masquage | 1 | TP32 |
| `~PRE_REG` | U8 | U26 | 0 = la régulation demande la coupure | impulsion à chaque cycle | TP36 |
| `~PRE_PROT` | U13 | U26 | 0 = une protection demande la coupure (`~FAULT` ou `~PRE_OCP`) | 1 | – |
| `~PRE` | U26 | U18 | 0 = coupe Q1, quelle que soit la raison | impulsion à chaque cycle | TP37 |
| `Q_TRIP` | U18 | U1 (IN−) | 1 = Q1 maintenu ouvert jusqu'à la fin du cycle | 1 après chaque coupure | TP34 |
| `GATE_Q1` | U1 par R11 | Q1 | grille de Q1 | découpe | TP7 |
| `OCP_CYCLE` | U21 | U23, U24 | 1 = ce cycle a dépassé | 0 | – |
| `OCP_PREC` | U23 | U24 | 1 = le cycle précédent a dépassé | 0 | TP38 |
| `FAULT` | U24 | D6 | 1 = défaut franc verrouillé, LED allumée | 0 | – |
| `~FAULT` | U24 | U13, U19 | inverse de `FAULT` : coupe Q1 et prévient le C2000 | 1 | TP35 |
| `ARM` | U25 | U21, U23, U24 | 1 = PWM présent ; 0 = efface le défaut | 1 | – |
| `RAMPE_RAZ` | U6 | R17 | drain ouvert : vide la rampe quand le PWM est à 0 | découpe | – |
| `PWM_CONS_PRI`, `CONS_TAMPON` | U4, U5 | U5, R3 | PWM de consigne isolé, puis calibré à 2,5 V | découpe | – |
| `I_Shunt_ht_comp` | U19 | J2 | défaut franc, vu par le C2000 | 1 | TP18 |
| `BIAS_GATE` | U27 par R66 | Q8 | grille de l'élévateur 90 V | découpe | TP23 |

### Analogiques (à ne pas lire comme des 0 et des 1)

| Net | Signification | Ordre de grandeur | Test |
|---|---|---|---|
| `ISNS_AMP_P` | shunt filtré, entrée de U14 | 10 mV/A | TP29 |
| `ISNS_AMP` | courant de Q1 amplifié | 0,11 V/A | TP30 |
| `V_TH` | seuil de protection | 0,927 V | – |
| `V_RAMPE` | rampe de compensation | 0 à 1,1 V | – |
| `SOMME_REG` | courant + rampe | 0 à 0,95 V | – |
| `I_CONSIGNE` | consigne de courant crête | 0 à 0,88 V | TP28 |
| `VREF_ADC` | référence du C2000 pour les amplis, **côté MCU, non isolée de lui** (masse `GND_CTRL`) | tension de référence de l'ADC | TP27 |
| `BIAS_SENSE` | image de la polarisation | 1/48 de `HV_BIAS_OUT` | TP26 |
| `BIAS_SW_PRI`, `BIAS_SW_SEC` | nœuds de découpage de l'élévateur | **jusqu'à environ 50 V et 100 V** | TP24, TP25 |
| `HV_BIAS_OUT` | sortie de l'élévateur | **jusqu'à 90 V** | TP4 |

**À la sonde.** `ISNS_AMP_P` (TP29) est un point sensible : les 10 pF d'une sonde ralentissent le filtre d'environ 2 ns, donc
retardent la coupure. Préférer TP30. Ne jamais relier la masse d'une sonde à la fois à `GND` et à `GND_CTRL` : cela
court-circuite l'isolation.

## 9. À vérifier sur la carte

| Mesure | Où | Attendu |
|---|---|---|
| Masquage | `PWM_PRI_OUT` (TP33) et `~PRE_REG` (TP36), consigne à 0 | environ 0,4 µs |
| Seuil | `ISNS_AMP` (TP30) quand `COMP` (TP31) bascule | 0,927 V |
| Retard | `COMP` (TP31) à `GATE_Q1` (TP7) | 25 à 50 ns, hors temps de grille |
| Défaut franc | `OCP_PREC` (TP38), `~FAULT` (TP35) | verrouille au 2e dépassement |
| Réarmement | `~FAULT` après arrêt du PWM | environ 120 µs |
