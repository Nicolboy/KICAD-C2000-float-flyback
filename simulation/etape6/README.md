# Étape 6 : grille réduite, boucle fermée en grand signal

Plan : [`doc/plan-simulation-comparaison-regulation.md`](../../doc/plan-simulation-comparaison-regulation.md), §7, étape 6.

## La question

Les étapes 0 à 4 ont validé les deux lois (VMC et PCMC) en **petit signal** :
gain de boucle, marges, effet de chaque ajout réaliste. L'étape 6 les met à
l'épreuve en **grand signal**, sur les situations qu'un filament rencontre :
- une charge qui change ;
- une tension d'entrée qui saute ;
- un démarrage ;
- un passage à vide.

**Sur 8 points de la grille, avec les correcteurs réglés en R1, quelle loi
tient le mieux Vout, et laquelle sollicite le moins l'étage de puissance ?**

## La méthode

### Le banc

C'est le banc cumulé de l'étape 4, sous ngspice
([`gen_etape6.py`](gen_etape6.py)) :
- correcteur numérique échantillonné (étape 3 bis), réglé en R1 ;
- C_nœud 2 nF, écrêteur SMCJ43A, fuite du transformateur (4a) ;
- commande au pas du HRPWM, 310 ps (4b) ;
- en PCMC : chaîne de coupure réelle (4b) et consigne par PWM filtré (4c) ;
- interrupteur à fronts de 2 ns (4c), pour les deux lois.

### Ce que le grand signal oblige à ajouter

Ces éléments n'ont pas d'effet en petit signal. Leurs valeurs sont **posées**
et déclarées dans chaque fiche du gendarme :

| Ajout | Pourquoi | Valeur |
|---|---|---|
| Saturation de la commande | un correcteur sans bornes demande un rapport cyclique négatif ou supérieur à 1 | VMC : 0 ≤ D ≤ 0,75 ; PCMC : 0 ≤ d_ref ≤ 1 |
| Anti-emballement | sans lui, l'intégrateur continue de monter pendant la saturation, puis Vout dépasse longtemps | état intégrateur borné aux mêmes bornes |
| Protection fixe | §6.3 du plan : armée dans les deux lois | 8,43 A sur la sortie de U14, blanking commun de 200 ns, coupure en 78 ns |
| Saut de cycle (PCMC) | à commande nulle, le PCMC ferait quand même une impulsion minimale (blanking + retard) | le PWM n'ouvre pas le cycle si d_ref = 0 |
| Charge à vide | le filament débranché | pont de mesure R13 + R14 = 61 kΩ, présent en permanence |

### Les 8 points

| Point | Vin | Vout | Charge | Mode | Rôle |
|---|---|---|---|---|---|
| R1 | 15 V | 12,6 V | 8,4 Ω | CCM | point de réglage |
| R2 | 25 V | 5,5 V | 8,4 Ω | DCM | second point de réglage du plan |
| coin | 11 V | 12,6 V | 8,4 Ω | CCM | seul point où D > 0,5 |
| ser25_12V6 | 25 V | 12,6 V | 8,4 Ω | CCM | coin haut, série |
| par11_6V3 | 11 V | 6,3 V | 2,1 Ω | CCM | courant crête maximal |
| par25_6V3 | 25 V | 6,3 V | 2,1 Ω | CCM | coin haut, parallèle |
| front_ccm | 11 V | 5,5 V | 8,4 Ω | CCM | frontière, côté CCM |
| front_dcm | 15 V | 5,5 V | 8,4 Ω | DCM | frontière, côté DCM |

### Les 4 scénarios (choix du concepteur, 2026-12-14)

| Scénario | Ce qui change | Durée VMC / PCMC |
|---|---|---|
| Échelon de charge | R passe à 2R (50 % de la puissance) à 0,5 ms, revient à R un palier plus tard | 20,5 / 6,5 ms |
| Échelon de Vin | Vin va vers 25 V (si Vin ≤ 15 V) ou vers 11 V (sinon) en 10 µs (posé), puis revient | 20,5 / 6,5 ms |
| Démarrage, filament chaud | tout part de zéro ; la consigne monte en rampe sur 5 ms, charge nominale | 15 / 8 ms |
| Passage à vide | la charge disparaît à 0,5 ms (reste le pont de 61 kΩ) | 20,5 / 12,5 ms |

Le démarrage à froid n'est pas simulé. Le concepteur le fera à courant
constant, ou par un autre moyen de limitation.

**Paliers plus longs en VMC.** Dès que la charge baisse, le VMC passe en DCM.
Sa boucle y coupe vers 70 à 95 Hz (étape 0), au lieu de 2 kHz. Le PCMC garde
environ 2 kHz partout.

### Le départ : un régime établi par point

Chaque scénario (sauf le démarrage) part d'un régime établi. On l'obtient
par un run d'**établissement**, lancé depuis l'état du modèle de l'étape 0 :
24 ms en VMC, 8 ms en PCMC. On en relit tous les états (condensateurs et
inductances) au dernier instant, qui est un multiple entier de T. Le
scénario repart de ces états.

### Les mesures ([`mesure_etape6.py`](mesure_etape6.py))

Toutes portent sur la **moyenne par cycle** de vC, la tension du
condensateur de sortie, que la boucle régule :
- **écart extrême** à la consigne après un échelon ;
- **temps d'établissement** : le dernier instant où vC sort de la bande de ±1 % ;
- **courant crête** de L1, cycle par cycle, et nombre de **déclenchements**
  de la protection ;
- à vide : **crête de vC** après la perte de charge, et son instant. Le
  filament débranché, seul le pont de 61 kΩ décharge la sortie
  (τ = 61 kΩ × 660 µF ≈ 40 s) : vC ne redescend pas dans la fenêtre, il n'y
  a pas de régime à vide à mesurer, seulement un dépassement. La crête est
  dite **atteinte** si vC n'a plus monté de 0,05 % sur la dernière ms ;
- **sous-harmonique** : alternance de Ipk d'un cycle au suivant, sur les
  100 derniers cycles de chaque palier.

### Valeur attendue

L'ordre de grandeur du creux après un échelon de charge ΔI, pour une boucle
qui coupe à fc avec une capacité de sortie C :

$$\Large \Delta V \approx \frac{\Delta I}{2\pi\, f_c\, C}$$

En R1 : ΔI = 0,75 A, fc ≈ 2 kHz, C = 660 µF, soit ΔV ≈ 91 mV (0,7 %).

Cette formule prend le fc du point à pleine charge. Or **en demi-charge, 5
points sur 8 sont en DCM** : R1, ser25_12V6 et front_ccm y passent, R2 et
front_dcm y sont déjà à pleine charge. Le fc de la VMC y vaut 51 à 83 Hz
(modèle linéaire de l'étape 0, même correcteur, `gen_etape6.boucle`). En
PCMC, il reste entre 1,2 et 2,9 kHz.

### La tenue numérique de ngspice

Sur ce banc, ngspice se **bloque** parfois : le temps ne progresse plus, et
des millions de points sont écrits au même instant, presque toujours au
début d'un cycle (kT). Deux parades, et une garde :

- **`.options minbreak=1e-11`** : les fronts de 1 ps des dents de scie posent
  au début de chaque cycle des points d'arrêt distants de moins de 10 ps ;
  l'option les fusionne. Elle lève le blocage du cas de reproduction
  ([`diag_blocage.py`](diag_blocage.py)) ; décaler les points d'arrêt de
  0,5 ps ne suffit pas.
- **fin de fenêtre décalée de 0,25 µs** : avec l'option, une fin de fenêtre
  posée pile sur kT fait échouer ngspice au dernier pas
  ([`diag_blocage2.py`](diag_blocage2.py)).
- **équivalence vérifiée** sur trois scénarios calculés avec et sans
  l'option :
  - échelon de charge en R1, VMC et PCMC : écart de vC ≤ 0,0014 %, de Ipk
    ≤ 0,11 % ([`equiv_minbreak.py`](equiv_minbreak.py),
    [`diag_blocage/equiv_minbreak.json`](diag_blocage/equiv_minbreak.json)) ;
  - passage à vide VMC en R1 (`vide_court` sans l'option, `vide` avec) :
    écart de vC ≤ 0,0003 %, de Ipk ≤ 1,6 mA.

  Ces trois cas n'ont aucun déclenchement de la protection. Le **nombre de
  déclenchements** n'est donc pas recoupé entre les deux réglages. Dans les
  tableaux, 27 scénarios sont calculés sans l'option. Les autres sont
  calculés avec, dont tous les passages à vide et l'ensemble du point
  front_dcm en VMC (établissement compris).
- **[`garde_blocage.py`](garde_blocage.py)** arrête tout calcul qui avance
  de moins de 1 µs simulée par minute.

Le blocage subsiste dans un cas : **le passage à vide, une fois le découpage
éteint**. En VMC, il survient pendant ou après l'extinction (4 à 18 ms). En
PCMC, il survient 8 à 11 ms après l'arrêt du découpage. Un décalage du seuil
du comparateur n'y change rien ([`diag_blocage3.py`](diag_blocage3.py)).

Hypothèse non vérifiée : 8 des 14 cas interrompus finissent avec un état du
filtre de consigne (`uh`) de l'ordre de $10^{-314}$. C'est un nombre
dénormalisé, atteint par une décroissance exponentielle de constante 10 µs
après environ 7 ms. Un plancher sur ces états permettrait de le tester.

La partie calculée avant le blocage est gardée, marquée « interrompue »
([`vide_partiel.py`](vide_partiel.py)). Elle suffit dès que la crête de vC
est passée.

## Le coût, chiffré sur le témoin

Témoin : établissement PCMC en R1. Il dure 93 s pour 8 ms simulées, soit
11,7 s par ms. Vout = 12,609 V pour 12,6 V de consigne. Ipk = 4,65 A contre
4,49 A au modèle : les 4 % viennent des pertes de la fuite et de
l'écrêteur, déjà vues à l'étape 4.

Coût réel d'un scénario : 2 à 4 min en PCMC, 4 à 6 min en VMC (fenêtres plus
longues), sur 7 processus en parallèle.

## Les états établis

| Point | vC VMC | vC PCMC | Ipk VMC | Ipk PCMC | Ipk modèle |
|---|---|---|---|---|---|
| R1 | 12,608 | 12,606 | 4,654 | 4,654 | 4,488 |
| R2 | 5,501 | 5,501 | 1,939 | 1,937 | 1,903 |
| coin | 12,609 | 12,607 | 4,935 | 4,942 | 4,711 |
| ser25_12V6 | 12,606 | 12,605 | 4,546 | 4,549 | 4,363 |
| par11_6V3 | 6,311 | 6,312 | 6,043 | 6,045 | 5,784 |
| par25_6V3 | 6,311 | 6,310 | 5,243 | 5,241 | 5,047 |
| front_ccm | 5,502 | 5,502 | 1,929 | 1,930 | 1,904 |
| front_dcm | 5,502 | 5,502 | 1,922 | 1,923 | 1,903 |

- vC est à la consigne à 0,05 % près.
- Ipk dépasse le modèle de 1 à 5 % : ce sont les pertes que le modèle de
  l'étape 0 ne compte pas (fuite, écrêteur, diode).
- **VMC et PCMC donnent le même Ipk à 0,4 % près** : les deux lois voient bien
  le même étage de puissance.

## Résultats

Données : [`etape6_resultats.json`](etape6_resultats.json). Figures :
[`figures/`](figures/), VMC en bleu, PCMC en orange.

### En une phrase

**La PCMC absorbe les échelons : ≤ 0,9 % sur un échelon de charge (2,7 % à
2,1 Ω), ≤ 1,7 % sur un échelon de Vin, sans déclencher la protection. La
VMC, avec son correcteur réglé en R1, s'écarte de 4,9 à 16 % quand la charge
baisse en DCM, et de 18 à 47 % quand Vin saute. À vide, le dépassement est
de +2 à +6 % en PCMC, contre +22 à +37 % en VMC.**

Ce classement tient sur des écarts de 5 à 40 fois. Il ne dépend pas des
réserves numériques ci-dessous. Les valeurs absolues de courant et les
nombres de déclenchements, elles, en dépendent (voir « Recoupement
LTspice »).

### Échelon de charge 100 % → 50 % → 100 %

![échelon de charge](figures/fig_charge.png)

| Point | VMC : écart extrême (%) | VMC : retour à ±1 % (ms) | PCMC : écart extrême (%) | PCMC : retour à ±1 % (ms) |
|---|---|---|---|---|
| R1 | +2,2 / −4,9 | 5,8 / 3,7 | +0,8 / −0,5 | 0 / 0 |
| R2 | +8,2 / −9,6 | > 10 / > 10 | +0,8 / −0,5 | 0 / 0 |
| coin | +1,9 / −2,5 | 2,2 / 2,0 | +0,9 / −0,6 | 0 / 0 |
| ser25_12V6 | +6,9 / −10,5 | > 10 / 5,1 | +0,7 / −0,5 | 0 / 0 |
| par11_6V3 | +4,4 / −2,7 | 2,6 / 2,1 | +2,7 / −1,7 | 2,9 / 1,4 |
| par25_6V3 | +3,0 / −2,3 | 2,3 / 2,3 | +2,3 / −1,5 | 2,1 / 0,7 |
| front_ccm | +11,3 / −16,2 | > 10 / > 10 | +0,9 / −0,6 | 0 / 0 |
| front_dcm | +12,9 / −12,9 | > 10 / 8,3 | +0,9 / −0,6 | 0 / 0 |

(premier échelon / second échelon ; « 0 » : vC ne sort pas de ±1 %)

- **PCMC** : le creux suit l'ordre de grandeur de la valeur attendue, à 30 %
  près sur tous les points. Par exemple, en R1 : 0,76 % mesuré, 0,72 % avec
  le fc de pleine charge, 1,1 % avec celui de demi-charge.
- **VMC, 3 points restés en CCM à demi-charge** (coin, par11, par25) :
  creux de 1,9 à 4,4 %, retour à ±1 % en 2 à 3 ms.
- **VMC, 5 points en DCM à demi-charge** : creux de 4,9 à 16,2 %, retour en
  3,7 ms (R1) à plus de 10 ms. C'est **cohérent avec** l'effondrement de fc
  en DCM : l'instant du creux vaut environ $1/(2\pi f_c)$ (R2 : 2,2 ms contre
  1,9 ms ; front_ccm : 2,9 contre 3,1 ms). Mais l'amplitude n'est pas
  prédite : la formule de la valeur attendue la surestime de 1,6 à 4,8 fois
  (tableau ci-dessous). R1 reste inexpliqué : son fc est voisin de celui de
  front_ccm, mais son creux est 3 fois plus petit.
- Aucun déclenchement de la protection. L'alternance de Ipk d'un cycle au
  suivant reste ≤ 0,37 %, au plus haut là où D > 0,5 (point coin, et
  ser25_12V6 au palier à 11 V).
- En VMC, le second échelon part parfois d'un état pas encore revenu à la
  consigne (R2 : −2,7 % ; front_ccm : +2,3 %). Les « > 10 ms » sont limités
  par la fenêtre.

| Point (DCM à demi-charge) | fc VMC à demi-charge (Hz) | Creux prédit (%) | Creux mesuré (%) |
|---|---|---|---|
| R1 | 61 | 23,5 | 4,9 |
| R2 | 83 | 17,3 | 9,6 |
| ser25_12V6 | 83 | 17,3 | 10,5 |
| front_ccm | 51 | 28,1 | 16,2 |
| front_dcm | 62 | 23,2 | 12,9 |

Prédiction : $\Delta I/(2\pi f_c C)$ avec le fc de demi-charge du modèle de
l'étape 0. Aux points restés en CCM, la même formule sous-estime au
contraire le creux d'un facteur 1,4 à 2,7.

### Échelon de Vin (11 ↔ 25 V en 10 µs)

![échelon de Vin](figures/fig_vin.png)

| | Écart extrême de vC | Déclenchements | Ipk max |
|---|---|---|---|
| VMC | +18 à +47 % ; −13 à −34 % | 17 à 220 par scénario | 8,77 A (bridé par la protection) |
| PCMC | ≤ 1,7 % | 0 | ≤ 6,8 A |

- **VMC** : la boucle ne voit Vin qu'à travers Vout. Quand Vin monte, le
  rapport cyclique reste trop grand pendant une à deux ms : le courant crête
  monte jusqu'à la protection, qui le coupe cycle par cycle, et Vout dépasse
  quand même de 18 à 47 %. Les 8,77 A sont le seuil de 8,43 A plus la montée
  du courant pendant les 78 ns de la chaîne de coupure.
- **PCMC** : la boucle de courant absorbe le saut de Vin dans le cycle même.
  C'est l'avantage attendu du mode courant.

### Démarrage, consigne en rampe sur 5 ms

![démarrage](figures/fig_demarrage.png)

| | vC à 99 % | Dépassement | Ipk max | Déclenchements |
|---|---|---|---|---|
| VMC | 8,5 à 13,4 ms | ≤ 3,3 % (R2) | 2,4 à 7,8 A | 0 |
| PCMC | 5,0 à 5,1 ms ; 7,3 ms (par25) ; −1,0 % à 8 ms (par11) | ≤ 0 % | 3,0 à 8,6 A | 0, sauf **coin : 38** |

- **PCMC** : vC suit la rampe. Aux deux points à 2,1 Ω, il la suit avec 1 %
  de retard, puis rattrape lentement la consigne.
- **PCMC au point coin** (11 V, 12,6 V) : à la fin de la rampe, le courant
  pour charger la sortie et alimenter le filament dépasse 8,43 A. La
  protection coupe 38 cycles, vC arrive quand même à l'heure (5,08 ms). Une
  rampe un peu plus lente l'éviterait.
- **VMC** : en retard de 3 à 8 ms sur la rampe, sans dépassement notable.

### Passage à vide

![passage à vide](figures/fig_vide.png)

| Point | VMC : dépassement de vC | PCMC : dépassement de vC |
|---|---|---|
| R1 | +23,4 % (atteint, run de 9 ms) | +2,4 % (run complet) |
| R2 | ≥ +23,5 % (interrompu à 4,5 ms) | +2,2 % |
| coin | +22,9 % | +2,5 % |
| ser25_12V6 | +22,0 % | +2,2 % |
| par11_6V3 | ≥ +37,4 % (interrompu à 6,7 ms) | +6,2 % |
| par25_6V3 | ≥ +31,1 % (interrompu à 4,2 ms) | +5,2 % |
| front_ccm | ≥ +36,0 % (interrompu à 7,0 ms) | +2,7 % |
| front_dcm | +33,7 % | +2,5 % |

« ≥ » : run interrompu avant la crête, la valeur est une borne basse. Les
autres valeurs sont des crêtes atteintes, runs interrompus compris (voir
« La tenue numérique de ngspice »).

- **PCMC** : la boucle coupe le découpage en 0,3 à 1 ms (sauts de cycle) ;
  la sortie garde l'énergie déjà stockée : +2 à +6 %. **Ce résultat repose
  sur le saut de cycle, posé** : le PWM du C2000 doit savoir ne pas ouvrir
  le cycle quand d_ref = 0. Sans lui, chaque cycle injecterait une impulsion
  minimale d'environ 0,3 µs (blanking + retards), soit environ 0,1 W, dans
  un pont qui n'en dissipe que 2,6 mW : vC monterait sans limite.
- **VMC** : à vide, le convertisseur est en DCM profond et la boucle est
  quasi immobile. Le rapport cyclique met 4 à 8 ms à tomber à 0 (borne
  D ≥ 0, posée) et l'énergie continue d'arriver : +22 à +37 %.
- Ensuite, seul le pont de 61 kΩ décharge la sortie : vC baisse de 0,0025 %
  par ms, soit τ ≈ 40 s. Extrapolé hors fenêtre, et sans autre fuite, vC
  reste donc près de sa crête pendant des dizaines de secondes. **À la
  reconnexion du filament, il verrait cette tension.**

### Recoupement LTspice (démarrage en R1)

![recoupement LTspice](figures/fig_ltspice.png)

Même logique de commande, étage de puissance de l'étape 5d (modèles
constructeur, transformateur en T) :

| | Écart de vC max | Écart de vC final | Ipk max ngspice / LTspice | Ipk final ngspice / LTspice |
|---|---|---|---|---|
| VMC | 0,11 V | 0,02 V | 7,44 / 7,51 A | 4,66 / 5,15 A |
| PCMC | 0,04 V | 0,003 V | 7,94 / 8,46 A | 4,65 / 5,05 A |

- Les trajectoires de vC se suivent à 0,11 V près (0,9 %, en VMC à la fin
  de la rampe) et finissent à 0,02 V près. **Le banc ngspice décrit bien
  la régulation au démarrage en R1.** Les autres scénarios ne sont pas
  recoupés. La logique (saturation, anti-emballement, saut de cycle) est la
  même dans les deux bancs : elle n'est pas recoupée non plus.
- LTspice demande plus de courant crête : +8 à +11 % en régime final, +1 %
  (VMC) et +6,5 % (PCMC) au maximum de la rampe. L'étage de l'étape 5d a
  des pertes que le banc ngspice idéalise. Aucun bilan de pertes n'a été
  fait ici pour le confirmer.
- En PCMC à la fin de la rampe, LTspice atteint 8,46 A, au-delà du seuil de
  8,43 A, sans déclencher : le comparateur voit le courant à travers U14.
  La marge est nulle à ce point.
- Conséquence pour tous les tableaux : **les Ipk max et les nombres de
  déclenchements ngspice sont des bornes basses.** Avec un étage 6 à 11 %
  plus gourmand, des points PCMC aujourd'hui à 7,2-8,0 A au démarrage (R1,
  ser25_12V6, par11_6V3) pourraient aussi déclencher.

### Ce que cette étape ne dit pas

- **Correcteurs réglés en R1 seulement.** La VMC peut être améliorée :
  compensation de Vin (feedforward), gain adapté au mode CCM/DCM. Non testé.
- **Les ajouts du grand signal sont posés** : bornes de saturation,
  anti-emballement, saut de cycle, rampe de Vin de 10 µs (sévère).
- **Banc idéalisé** : interrupteur en conductance, diode idéale. Le
  recoupement LTspice ne porte que sur le démarrage en R1.
- **Passage à vide** : quatre dépassements VMC sont des bornes basses
  (blocage de ngspice une fois le découpage éteint). Les fiches du gendarme
  de ce scénario (`banc_vide.toml`) déclarent encore un régime établi et une
  ondulation à mesurer : c'est la prémisse d'avant le calcul. Ce qui est
  mesuré est un dépassement transitoire (voir « Les mesures »).
- **Amplitude des creux VMC en DCM** : cohérente avec la chute de fc, mais
  non prédite (facteur 1,6 à 4,8), et R1 reste inexpliqué.
- **Valeurs absolues de courant et nombres de déclenchements** : bornes
  basses (étage idéalisé), et non recoupés entre les deux réglages de
  ngspice.
- **PCMC au point coin** : la protection se déclenche en fin de rampe ; la
  pente de la rampe n'a pas été balayée.
