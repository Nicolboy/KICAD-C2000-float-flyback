# Rampe de compensation RC et chaîne de consigne (PCMC)

Plan : [`doc/plan-simulation-comparaison-regulation.md`](../../doc/plan-simulation-comparaison-regulation.md), §2.3 et §4.6.

**La rampe idéale des étapes 2 à 7 se réalise avec quelques passifs et une
porte à drain ouvert, sans tampon. La boucle de courant reste stable aux
tolérances calculées, et les correcteurs restent valables sans retouche.**

## Le montage

```
PWM_PRI_OUT ──R_R 5,6k──┬──── v_C ────R_B 6,8k────┬──── COMP_REG, entrée +
                        │                         │
                   C_R 1,5 nF                R_A 1,8k
                        │                         │
                       GND                   ISNS_AMP (U14)

v_C ──R_D 47 Ω── sortie du 74LVC1G07 (drain ouvert), entrée = PWM_PRI_OUT
```

- **PWM haut** : C_R se charge, la rampe monte. **PWM bas** : le drain
  ouvert vide C_R. Alimenter R_R par le PWM, et non par le rail, évite un
  talon de tension pendant la remise à zéro.
- **Sans tampon** (concepteur, 2026-12-16). R_A + R_B
  charge C_R ; cette charge est dans le calcul. Un tampon sur v_C amortirait
  un peu mieux (α = −0,31 au lieu de −0,41 au coin 11 V / 12,6 V, calculé),
  au prix d'un circuit de plus. Les deux conviennent.
- **U16 (protection) reste branché sur ISNS_AMP brut** : son seuil de 8,43 A
  ne bouge pas.

| Repère | Valeur | Remarque |
|---|---|---|
| R_A, R_B | 1,8 kΩ, 6,8 kΩ, 1 % | divise le courant par 1,26 : 87 mV/A à COMP_REG |
| R_R | 5,6 kΩ, 1 % | 0,6 mA au plus sur PWM_PRI_OUT |
| C_R | 1,5 nF, **C0G 5 %** | tolérance prise dans le calcul du pire cas |
| R_D | 47 Ω | limite le courant de décharge ; remise à zéro en 11 constantes de temps sur 1,25 µs |

## Ce que ça donne

La rampe ramenée en ampères vaut $\frac{R_A}{R_B}\,\frac{v_C}{g}$, avec
$g$ = 0,11 V/A, et l'amortissement d'un cycle au suivant :

$$\Large \alpha = 1 - (1+c)\,\frac{m_1+m_2}{m_1+S_e(t)}$$

$S_e(t)$ est la pente locale au basculement ; $c$ (au plus 0,1) vient de la
charge de C_R par R_A + R_B ([`rampe.py`](rampe.py)). Il faut |α| < 1.

Vérification ngspice, banc de l'étape 4b (chaîne de coupure réelle), réseau
réel à la place de la rampe idéale ([`verifie_rampe.py`](verifie_rampe.py)) :

| Point | α calculé | α simulé | Rampe idéale (étape 2) |
|---|---|---|---|
| 11 V / 12,6 V | −0,421 | −0,424 | −0,364 |
| 15 V / 12,6 V | −0,315 | −0,318 | −0,296 |
| 25 V / 12,6 V (premier rapport) | −0,187 | −0,195 | — |
| **11 V / 13 V, L −20 %** | −0,555 | −0,559 | — |

![rampe](figures/fig_rampe.png)

La perturbation de vallée vaut ±0,2 A, et ±0,1 A à 25 V : la vallée n'y est
que de 0,24 A, il faut rester en CCM. L'écart s'y éteint en deux cycles : α
est lu sur le premier rapport, et non par régression.

- **Tolérances** (L ±20 %, C ±5 %, R ±1 %, alimentation ±5 %, gain de mesure
  ±3 %, retard de coupure de 80 à 124 ns, grille CCM de 11 à 25 V et 5,5 à
  13 V) : le pire α calculé vaut −0,60, à 11 V / 13 V.
- **Boucle de tension** : modèle échantillonné de l'étape 0, correcteurs R1
  et R2 inchangés, 24 points ([`dimensionne.py`](dimensionne.py)). Les
  marges montent partout : MP de 0,1 à 2,1°, MG de 0,1 à 0,7 dB. La fréquence
  de coupure baisse de 1 à 7 %. Les minima restent 50,2° et 8,0 dB.

## La chaîne de consigne, adaptée à cette rampe

Le pont R_A/R_B réduit le gain. Pour garder la pleine échelle de 10,12 A des
étapes 0 à 7, donc les mêmes correcteurs, il faut 0,880 V
([`consigne.py`](consigne.py)).

| Élément | Valeur | Résultat |
|---|---|---|
| Pont après le tampon 2,5 V | 3,3 kΩ / 1,8 kΩ | 0,882 V, soit 10,14 A |
| Filtre RC-RC | 8,2 nF sur le pont, puis 10 kΩ et 1 nF | −14,8° à 2 kHz (−15,2° pour l'idéal 2 × 15 kHz) ; ondulation 42 mA crête |
| **R30** | **680 Ω au lieu de 1 kΩ** | à pleine consigne, 1 kΩ ne laisse plus rien à l'ATL431 ; 680 Ω lui laisse 0,19 mA au pire cas, tampon compris, pour 35 µA requis |
| Découplage du tampon sur V_REF25 | **moins de 10 nF** (4,7 nF) | au-delà, et jusqu'à quelques µF, l'ATL431 est instable (fiche p.7, fig. 5-14) |

- La consigne à fond commande 8,2 à 8,8 A selon le point : c'est proche du
  seuil de protection de 8,43 A. Les deux viennent de la même référence, donc
  une dérive de l'ATL431 les déplace ensemble.
- Le courant d'entrée du LMV7219 (2 µA max de −40 à 85 °C,
  fiche p.5, tbl 6.5, lu sur l'image) décale
  la consigne de 0,22 A au plus. La boucle de tension le corrige. C'est ce
  qui interdit un second étage de filtre à plus de 10 kΩ.

## Les connecteurs ajoutés

Feuille `isolation` :

| | Signal | Destination |
|---|---|---|
| **J2 broche 5** (ex-`PWM_EN`) | `PWM_consigne` | U4, isolateur de la chaîne de consigne |
| **J4**, barrette mâle 2x1 au pas de 2,54 mm, `GND_CTRL` en broche 2 | `VREF_ADC` | REFIN de U7, U9, U11 et U22, par 10 Ω + 100 nF chacun |

**Côté shield, la broche 5 s'appelle toujours `PWM_EN`** : elle mène à
GPIO11 du C2000, à configurer en EPWM6_B (HRPWM), par 100 Ω + 100 pF. Rien
à modifier sur le shield. Le réseau sort aussi sur sa nappe générique J4,
broche 11 : ne pas y brancher une autre carte qui utilise `PWM_EN`.

R37 tire la consigne à 0 quand la nappe est débranchée : courant nul. La
coupure du convertisseur se fait en mettant `PWM_ht` à 0.

**J4 doit être câblé** : sans `VREF_ADC`, les quatre mesures isolées n'ont
plus de référence.

## Sur le schéma (feuille `limitation-courant`)

| Fonction | Composants |
|---|---|
| Consigne | U4 (ISO7710F), U5 (tampon), R3, R4, C8, R6, C11, C7 sur V_REF25 |
| Rampe et sommation | R16, C17, R17, U6 (remise à zéro), R20, R36 |
| COMP_REG et portes | U2, U8 (porte de masquage), U13 et U26 (réunion des trois coupures) |
| Défaut franc | U21, U23, U24, U25 : voir [`../defaut/README.md`](../defaut/README.md) |

R30 est passée à 680 Ω.

## Limites

- **POSÉS** : R_on du 74LVC1G07 25 Ω, capacité d'entrée du comparateur et de
  la piste 5 pF, PWM haut à 3,3 V, 10 pF de charge du tampon. Le
  74LVC1G07 n'a pas encore de fiche dans `composants-datasheets`.
- Banc de vérification : k = 1, Vout raide, interrupteur idéal (étape 2).
  **Le bruit de commutation au comparateur n'est pas simulé** : c'est le
  routage qui en décidera.
- Les scénarios grand signal des étapes 6 et 7 ne sont pas rejoués avec la
  rampe RC.
- Les colonnes « calculé » et « simulé » partagent les mêmes valeurs de
  composants : la simulation valide la formule et le câblage, pas les
  valeurs POSÉES.
