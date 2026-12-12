# Étude : à quels instants commuter pour le meilleur rendement

Deux temps. D'abord un modèle, tiré des quatre formes d'onde du drain de l'[étalonnage](../mesures/etalonnage-20261211-2027) (rail primaire 5 V, charge 142 kΩ), script [`banc/analyse_rendement.py`](../banc/analyse_rendement.py). Puis un [essai sur le banc](#essai-du-12122026) qui le confronte à la mesure, script [`banc/rendement.py`](../banc/rendement.py).

## Ce que montre le drain

<p align="center"><img src="rallumage.png" width="850" alt="Drain de Q1 entre deux conductions à 5, 7,5, 10 et 12,5 % : plateau de démagnétisation, résonance amortie, rallumage"></p>

- À la fin de la démagnétisation, la capacité du drain et $L_p$ résonnent vers 1 MHz : $C \approx$ 1,0 nF, $Q \approx$ 22. La résonance part avec l'énergie qui suit. À 100 kHz, il en reste 5 à 10 % au rallumage : le reste a été dissipé.

$$\Large E_{res} = \frac{1}{2}\,C\left(\frac{V_{OUT}+V_F}{n}\right)^2 \approx 40\ \text{nJ à 80 V}$$

- Au rallumage, Q1 décharge cette capacité, soit $\tfrac12 C V_{on}^2$, de 7 à 21 nJ selon l'instant de la résonance où il tombe. L'instant de rallumage n'est pas choisi aujourd'hui : il résulte de la période de 10 µs.
- À 68 V de sortie et au-delà, le premier creux descend à −0,6 V, car la diode de Q1 conduit (à 47 V, il s'arrête à +0,5 V). Un rallumage à cet instant se fait sous tension nulle (ZVS) et renvoie l'énergie de résonance à l'alimentation au lieu de la dissiper.

À 80 V sur 142 kΩ, une période transporte 450 nJ. Les quelque 50 nJ perdus à chaque période représentent donc plus de 10 % de la puissance de sortie.

## Les deux instants

$$\Large P = \frac{1}{2}\,L_p\,\Delta I^2 f_{sw}, \qquad E_{cond} = \frac{\Delta I^2}{3}\left(t_{on}\,R_1 + t_{dem}\,\frac{R_2}{n^2}\right), \qquad \Delta I = \frac{V_{prim}\,t_{on}}{L_p}$$

- **Le blocage**, à la fin de $t_{on}$, fixe $\Delta I$, donc l'énergie de chaque période.
  - Les pertes par période (résonance, rallumage, grille) poussent vers des périodes peu nombreuses et chargées.
  - La conduction, qui croît comme $\Delta I^3$ par période, pousse dans l'autre sens.
  - Le modèle place l'optimum vers $\Delta I \approx$ 0,3 à 0,4 A, avec $t_{on}$ de 1,4 à 2,1 µs. Aujourd'hui, à vide, $\Delta I$ ne vaut que 0,2 A.
- **Le rallumage** :
  - Au premier creux, il se fait en ZVS et l'énergie de résonance est récupérée.
  - Aux creux suivants, il épargne $\tfrac12 C\,(V_{sommet}^2 - V_{creux}^2)$, au plus 15 nJ.
  - Ce gain disparaît à basse fréquence, où la résonance est éteinte avant le rallumage.

<p align="center"><img src="pertes-modele.png" width="900" alt="Modèle de pertes en fonction de la fréquence de découpage à 80 V, pour 142 kΩ et 37 kΩ"></p>

| À 80 V | Pertes à 100 kHz (creux → sommet) | Optimum du modèle | $\Delta I$, $t_{on}$ | Pertes à l'optimum |
|---|---|---|---|---|
| 142 kΩ, 45 mW | 13,6 à 19,0 % | 20 kHz | 0,42 A, 2,1 µs | 8,8 % |
| 37 kΩ, 173 mW | 8,0 à 9,8 % | 185 kHz (courbe plate) | 0,27 A, 1,4 µs | 7,8 % |

Avec 50 kΩ ajoutés, le banc tourne déjà près de l'optimum. À vide, il est loin du sien : le modèle prévoit 5 à 10 points de rendement à gagner.

## Conséquence pour la régulation

La régulation actuelle, à fréquence fixe et D variable, est la moins favorable à faible charge : elle réduit l'énergie par période au lieu de réduire le nombre de périodes. Ce que le modèle suggère :

1. tenir $t_{on}$ près de l'optimum (courant crête constant) ;
2. régler la puissance par la période, arrondie pour que le rallumage tombe dans un creux ;
3. quand la charge monte, raccourcir la période jusqu'au premier creux (fonctionnement quasi résonant, en ZVS), puis seulement allonger $t_{on}$.

C'est le principe des contrôleurs quasi résonants avec saut de vallée. La boucle PI reste la même, seule la grandeur commandée change. L'AD2 règle la période au pas de 10 ns, soit un centième de période de résonance.

## Ce que le modèle ne sait pas

- $R_{ds(on)}$ et $Q_g$ de Q1 sont **supposés** (0,1 Ω et 2,5 nC). La fiche IRLML0060 n'est pas encore lue, et $Q_g$ pèse lourd au-dessus de 100 kHz.
- Les pertes fer ne sont pas comptées. Elles croissent avec $\Delta I$, ce qui repousserait l'optimum vers les hautes fréquences.
- Les DCR sont des maxima de fiche.
- Sous 20 kHz, le transformateur peut devenir audible.

## Essai du 12/12/2026

### Montage

- **OKI retiré**, rail primaire alimenté directement par une alimentation de laboratoire, avec le multimètre en mA en série. La puissance d'entrée vaut $V_{prim}\,I$, au-dessus de la consommation PWM coupé (environ 5 mA : ISO7710, 74LVC1G17, AMC0311R).
- **PWM sur W1**, le générateur analogique de l'AD2. D et f y changent en marche, sans relance.
- VOUT régulé à 80 V par le PI de l'étape 3, sur le pont de 142 kΩ seul : $P_{out}$ = 45,1 mW.

Trois essais précédents n'ont pas donné de lecture exploitable : 10 à 16 mA PWM actif, malgré un condensateur, un shunt et le retrait de l'OKI. La cause était le PWM lui-même : `ad2.py` relançait le générateur numérique de l'AD2 à chaque changement de D, toutes les 40 ms au plus, et chaque relance coupe le PWM pendant plus de 500 µs. Sur W1, aucun trou n'apparaît pendant les changements de D ou de f ([essais de W1](../mesures/essai-w1-20261212-0857)). L'homme mort est réarmé par une relance toutes les 2 s, avec un trou d'environ 1,2 ms, et passe de 1 à 3 s.

Les lectures sont stables au pas d'affichage près : 0,05 mA, soit 0,24 mW. L'alimentation a dérivé de 4,86 à 4,70 V pendant les 13 minutes de l'essai. Le script lit $V_{prim}$ au drain pendant les deux relevés de repos et interpole la tension et la puissance de repos dans le temps. La correction est de 1 à 2 mW. Elle augmente les écarts entre points sans en changer le sens.

### Résultats

<p align="center"><img src="../mesures/rendement-20261212-0901/rendement.png" width="900" alt="A : puissance d'entrée en fonction de la période autour de 10 µs, minimum quand le rallumage tombe au creux de la résonance. B : puissance d'entrée en fonction de la fréquence au creux, de 18 à 145 kHz, décroissante vers les basses fréquences"></p>

| Essai | f (kHz) | Rallumage | $t_{on}$ (µs) | $\Delta P_{in}$ (mW) | $P_{out}/\Delta P_{in}$ |
|---|---|---|---|---|---|
| A | 105,3 | sommet | 0,93 | 59,8 | 0,754 |
| A | 100,0 | creux | 0,96 | 57,1 | 0,789 |
| A | 95,2 | sommet | 0,97 | 59,2 | 0,761 |
| B | 145,6 | creux | 0,87 | 59,7 | 0,754 |
| B | 99,2 | creux | 1,01 | 57,4 | 0,786 |
| B | 69,9 | creux | 1,18 | 56,6 | 0,796 |
| B | 51,2 | creux | 1,43 | 55,3 | 0,814 |
| B | 35,0 | résonance éteinte | 1,74 | 54,5 | 0,826 |
| B | 25,0 | résonance éteinte | 2,07 | 54,1 | 0,833 |
| B | 18,0 | résonance éteinte | 2,46 | 53,9 | 0,836 |

Données complètes : [`mesures/rendement-20261212-0901`](../mesures/rendement-20261212-0901).

- **Rallumer au creux plutôt qu'au sommet économise 2,1 à 2,7 mW à 100 kHz**, soit 4 % de l'entrée. Le modèle prévoyait 1,7 mW :

$$\Large \Delta P = \frac{1}{2}\,C\left(V_{sommet}^2 - V_{creux}^2\right) f_{sw} = \frac{1}{2}\cdot 1\,\text{nF}\cdot\left(6{,}7^2 - 3{,}3^2\right)\cdot 100\ \text{kHz} \approx 1{,}7\ \text{mW}$$

- **Baisser la fréquence en rallumant au creux économise encore 3,5 mW** entre 100 et 18 kHz, et 145 kHz coûte 2,3 mW de plus que 100 kHz. Le sens et la forme sont ceux du modèle. L'écart entre 25 et 18 kHz ne vaut que 0,2 mW, à peine le pas de lecture.
- **La mesure se reproduit** : au creux vers 100 kHz, les essais A et B, faits à 4 minutes d'intervalle, donnent 57,1 et 57,4 mW.
- **Le modèle sous-estime les pertes d'environ 4 mW, presque autant à 18 qu'à 100 kHz** : 16 % de pertes mesurées à 18 kHz pour 9 % prévues, et 21 à 25 % à 100 kHz pour 14 à 19 %. Une perte qui ne dépend presque pas de la fréquence, à puissance égale, n'est ni la résonance, ni la grille, ni le rallumage. Les candidats, non vérifiés : la consommation de l'ISO7710, du buffer et de l'AMC qui changerait PWM actif, une charge au secondaire autre que le pont, ou les pertes de la diode de sortie.

### Ce que l'essai ne dit pas encore

- **Le minimum est au bord de ce qui a été exploré.** La courbe s'aplatit vers 18 kHz, mais rien n'a été mesuré en dessous. Il faut descendre jusqu'à 15 kHz, la limite basse du banc, avant de parler d'optimum. Le prix à payer : un courant crête de 0,46 A à 18 kHz, plus d'ondulation sur VOUT, et un transformateur qui peut devenir audible.
- Une seule tension (80 V) et une seule charge (142 kΩ). Le modèle prévoit une courbe plate à 37 kΩ : c'est l'essai suivant, avec la charge de 50 kΩ.
- Les essais de régulation des étapes 3 et 4 ont tourné avec les trous du PWM. Leurs conclusions sont à revérifier sur W1.

### Reproduire

```powershell
py -3.12 banc\rendement.py --rail-direct --vprim 5.0
```

Pour recalculer un essai déjà fait :

```powershell
py -3.12 banc\rendement.py --retraite mesures\rendement-20261212-0901
```

## Suite

- Descendre B jusqu'à 15 kHz, puis refaire A et B avec la charge de 50 kΩ.
- Essai du premier creux (fonctionnement quasi résonant, ZVS au-delà de 68 V de sortie), maintenant que la période se règle en marche sans trou.
- Garde-fous en place : $t_{on} \le$ 4 µs, soit $\Delta I \le$ 0,8 A pour un Isat de 1,3 A ; D réel ≤ 30 % ; f dans [15, 200] kHz ; arrêts à 35 V de pic au drain et à 120 V de sortie.
