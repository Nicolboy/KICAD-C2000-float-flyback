# Étape 7 : la grille de l'étape 6, correcteurs réglés en R2

Plan : [`doc/plan-simulation-comparaison-regulation.md`](../../doc/plan-simulation-comparaison-regulation.md), §6.1.
Étape 6 : [`../etape6/README.md`](../etape6/README.md).

## La question

Le plan règle chaque loi en deux points (§6.1) :
- **R1** : 15 V / 12,6 V, en CCM ;
- **R2** : 25 V / 5,5 V, en DCM.

Il n'accepte une conclusion sur la robustesse d'une loi **que si elle tient
avec les deux réglages**. L'étape 6 a utilisé les correcteurs réglés en R1.
L'étape 7 rejoue la même grille avec ceux réglés en R2.

**La conclusion de l'étape 6 tient-elle avec l'autre réglage ?**

## La méthode

**Rien ne change, sauf le correcteur.** Même banc, mêmes ajouts posés
(saturation, anti-emballement, protection 8,43 A, saut de cycle), mêmes
8 points, mêmes 4 scénarios, mêmes fenêtres.
- [`cadre7.py`](cadre7.py) importe les scripts de l'étape 6, ajoute les
  correcteurs réglés en R2 et redirige les chemins vers ce dossier.
- Les correcteurs R2 sont ceux de l'étape 0, discrétisés comme à l'étape
  3 bis (Tustin précompensé à 2 kHz, forme modale). L'écart entre le
  correcteur discret et le continu est nul à 2 kHz (< 1e-13 dB).
- `gen_etape6.py` a reçu un paramètre `REGLAGE`, qui vaut R1 par défaut. Les
  netlists R1 régénérées sont identiques à celles de l'étape 6.

| Correcteur | Réglé en R2 (étape 0) |
|---|---|
| VMC, type III | zéros 204 Hz et 3 kHz, pôles 2 et 80 kHz ; fc 1,99 kHz, MP 62° en R2 |
| PCMC, PI avec pôle | zéro 37 Hz (54 Hz en R1), pôle 80 kHz ; fc 1,99 kHz, MP 63° en R2 |

Le PCMC réglé en R2 diffère très peu de celui réglé en R1. Le VMC réglé en R2
est très différent : l'étape 0 l'annonce **instable sur tous les points
CCM** (MP de −36 à −49°). Son gabarit est d'ailleurs dégénéré (pôle à 2 kHz
sous le zéro à 3 kHz).

### Un contrôle de stabilité en plus

Un établissement n'enregistre que sa dernière période : il ne dit pas si la
boucle est stable. Pour la VMC, on refait donc les 8 établissements en
enregistrant les 24 ms ([`trace7.py`](trace7.py),
[`figure_traces.py`](figure_traces.py)). Ils partent du régime du modèle de
l'étape 0. Le banc en diffère de 1 à 5 % sur Ipk, ce qui suffit à révéler
une instabilité.

Critère, sur les 4 dernières ms et en moyenne par cycle : vC varie de
moins de 0,5 %, Ipk de moins de 5 % du modèle, et la protection ne se
déclenche pas.

**Les scénarios ne sont lancés qu'à partir d'un établissement stable.**
Partir d'une oscillation entretenue ne mesurerait rien.

Coût : témoin de 81 s (PCMC en R1), même rythme qu'à l'étape 6. Au total,
16 établissements, 8 trajectoires et 44 scénarios, environ 50 min sur 7
processus.

## Résultats

Données : [`etape7_resultats.json`](etape7_resultats.json),
[`comparaison_R1_R2.json`](comparaison_R1_R2.json) (étapes 6 et 7 côte à
côte), [`stabilite_vmc.json`](stabilite_vmc.json). Figures :
[`figures/`](figures/), VMC en bleu, PCMC en orange.

### En une phrase

**La PCMC donne des résultats très proches avec ses deux réglages (1 point
d'écart au plus) : sa conclusion de l'étape 6 tient. La VMC change du tout
au tout : réglée en R1, elle est stable mais décroche en DCM ; réglée en R2,
elle est excellente là où elle est stable, mais en cycle limite sur 5 des 6
points CCM.**

### 1. Stabilité de la VMC réglée en R2

![stabilité VMC](figures/fig_stabilite_vmc.png)

| Point | Mode | MP prévue (étape 0) | Simulation | vC c-c (4 dernières ms) | Ipk max | Déclenchements |
|---|---|---|---|---|---|---|
| R1 | CCM | −43° | **instable** | 0,93 % | 7,53 A | 0 |
| R2 | DCM | +64° | stable | 0,00 % | 2,02 A | 0 |
| coin | CCM | −41° | **instable** | 1,23 % | 8,57 A | 468 |
| ser25_12V6 | CCM | −49° | **instable** | 0,28 % (Ipk : 1,5 A c-c) | 5,39 A | 0 |
| par11_6V3 | CCM | −42° | **instable** | 3,73 % | 8,57 A | 1 648 |
| par25_6V3 | CCM | −49° | **instable** | 3,40 % | 8,77 A | 1 177 |
| front_ccm | CCM | −36° | stable | 0,00 % | 2,01 A | 0 |
| front_dcm | DCM | +67° | stable | 0,00 % | 1,95 A | 0 |

- **5 points CCM sur 6 sont instables, comme prévu.** La boucle ne diverge
  pas : la saturation (0 ≤ D ≤ 0,75) et la protection la bornent, et elle
  tourne en **cycle limite**. À coin, par11 et par25, ce cycle s'appuie sur
  la protection des centaines de fois. En pratique, le convertisseur
  « chante » et le MOSFET voit sans cesse 8,5 A.
- **front_ccm est stable, contre la prévision** (MP −36° à l'étape 0).
  C'est le seul écart avec l'étape 0. Le banc y est bien en **CCM** : sur la
  dernière période, le courant des enroulements ne descend pas sous
  0,097 A (il s'annule aux points DCM). L'écart reste **inexpliqué**. C'est
  un contre-exemple mesuré à la phrase de l'étape 0, §H.5, « aucun type III
  réglé en DCM ne tient en CCM ».
- Les 3 points stables sont donc deux points DCM (R2, front_dcm) et un point
  CCM à la frontière (front_ccm).

### 2. Échelon de charge 100 % → 50 % → 100 %

![échelon de charge](figures/fig_charge.png)

| Point | VMC R1 (étape 6) | **VMC R2** | PCMC R1 (étape 6) | **PCMC R2** |
|---|---|---|---|---|
| R1 | +2,2 / −4,9 % | instable | +0,8 / −0,5 % | +0,8 / −0,4 % |
| R2 | +8,2 / −9,6 % | **+0,6 / −0,7 %** | +0,8 / −0,5 % | +0,8 / −0,4 % |
| coin | +1,8 / −2,4 % | instable | +0,9 / −0,6 % | +0,9 / −0,5 % |
| ser25_12V6 | +6,9 / −10,5 % | instable | +0,7 / −0,5 % | +0,8 / −0,4 % |
| par11_6V3 | +4,4 / −2,7 % | instable | +2,7 / −1,7 % | +2,7 / −1,4 % |
| par25_6V3 | +3,0 / −2,3 % | instable | +2,3 / −1,5 % | +2,3 / −1,3 % |
| front_ccm | +11,3 / −16,2 % | **+1,1 / −1,3 %** | +0,9 / −0,6 % | +0,9 / −0,5 % |
| front_dcm | +12,9 / −12,9 % | **+1,2 / −1,2 %** | +0,9 / −0,6 % | +0,9 / −0,5 % |

(« instable » : l'établissement est en cycle limite, le scénario n'est pas
simulé.)

- **VMC réglée en R2, là où elle est stable** : creux 10 fois plus petits
  qu'avec le réglage R1, retour à ±1 % en 0,5 ms au plus.
- **PCMC** : le premier creux est le même, à 0,03 point près. Le second
  diffère de 0,1 à 0,3 point (par11 : −1,74 contre −1,45 %). À par25, vC
  ne revient plus dans ±1 % avant la fin du palier avec le réglage R2.

### 3. Échelon de Vin (11 ↔ 25 V en 10 µs)

![échelon de Vin](figures/fig_vin.png)

| | VMC R1 (étape 6) | VMC R2 (3 points stables) | PCMC R1 | PCMC R2 |
|---|---|---|---|---|
| Écart extrême de vC | 18 à 47 % | 4,9 à 6,8 % | ≤ 1,7 % | ≤ 1,7 % |
| Déclenchements | 17 à 220 | 0 à 6 | 0 | 0 |

- **VMC R2** : une pointe brève de 5 à 7 % quand Vin monte, revenue en
  moins de 1 ms. Le courant monte quand même jusqu'à la protection
  (8,77 A, 6 déclenchements en R2 et front_ccm) : la VMC ne voit toujours
  pas Vin.
- **PCMC** : écarts ≤ 1,7 % dans les deux réglages. Une différence non
  expliquée : au point R2, le second échelon (retour de Vin à 25 V) donne
  +0,55 % avec le réglage R1, et −0,45 % avec le réglage R2. Le signe
  s'inverse : c'est le seul cas Vin où les deux échelons partent dans le
  même sens. Artefact de mesure ou effet du zéro à 37 Hz, non tranché.

### 4. Démarrage, consigne en rampe sur 5 ms

![démarrage](figures/fig_demarrage.png)

| | VMC R1 | VMC R2 (3 points stables) | PCMC R1 | PCMC R2 |
|---|---|---|---|---|
| vC à 99 % | 8,5 à 13,4 ms | 4,9 à 5,0 ms | 5,0 à 5,1 ms ; par25 : 7,3 ms ; par11 : non atteint | 5,1 à 5,2 ms ; front_ccm : 5,6 ms ; par11 et par25 : non atteint |
| Déclenchements | 0 | 0 | 0, coin : 38 | 0, coin : 29 |

- **VMC R2** : vC suit la rampe. Mais pendant la rampe, Ipk alterne d'un
  cycle à l'autre (2 à 4,9 A) : la tension monte depuis 0, le convertisseur
  traverse des points CCM où ce réglage est instable.
- **PCMC** : vC suit la rampe, mais rattrape la consigne un peu plus
  lentement avec le réglage R2. À 8 ms, l'écart est plus grand de 0,3 à
  0,8 point (par11 : −1,8 % contre −1,0 %). Aux deux points à 2,1 Ω, vC
  n'atteint pas 99 % dans la fenêtre, et à front_ccm il y arrive à 5,6 ms
  au lieu de 5,05 ms. Cohérent avec le zéro du PI, plus bas (37 Hz contre
  54 Hz).

### 5. Passage à vide

![passage à vide](figures/fig_vide.png)

| Point | VMC R1 | VMC R2 | PCMC R1 | PCMC R2 |
|---|---|---|---|---|
| R2 | ≥ +23,5 % | **+1,8 %** | +2,2 % | +2,3 % |
| front_ccm | ≥ +36,0 % | **+3,1 %** | +2,7 % | +2,8 % |
| front_dcm | +33,7 % | **+2,7 %** | +2,5 % | +2,6 % |
| 5 autres points | +22 à +37 % | instable | +2,2 à +6,2 % | +2,4 à +6,4 % |

- Tous les passages à vide de l'étape 7 sont **interrompus** par le blocage
  de ngspice (étape 6, « La tenue numérique de ngspice »), entre 9,9 et
  12,4 ms. Toutes les crêtes sont atteintes avant (montée < 0,003 %/ms sur
  la dernière ms) : ce sont des valeurs, pas des bornes.
- **VMC R2** : la boucle, rapide en DCM, coupe le découpage vite ; la
  crête arrive 0,9 à 1,2 ms après la perte de charge, comme en PCMC.
- **PCMC** : même dépassement qu'avec le réglage R1, à 0,3 point près.
  Toujours grâce au saut de cycle, posé.

## Ce que l'étape 7 conclut

1. **La PCMC dépend peu de son point de réglage.** Les deux PI ne
   diffèrent que par leur zéro (37 contre 54 Hz). Sur les 32 scénarios,
   l'écart le plus grand est d'environ 1 point (échelon de Vin au point
   R2), puis 0,8 point sur le démarrage. Le réglage R2 rattrape un peu
   plus lentement (démarrage, et retour après l'échelon de charge à
   2,1 Ω). Le classement de l'étape 6 ne change pas : le critère du §6.1
   est rempli pour la PCMC.
2. **La VMC dépend fortement de son point de réglage.** Le type III réglé
   en R1 est stable partout (étape 6), mais lent et très dépassant en DCM.
   Réglé sur le gabarit R2, dégénéré (étape 0, §H.4), il est excellent aux
   3 points où il est stable, mais en cycle limite sur 5 des 6 points CCM.
   Seuls ces deux réglages sont testés : un réglage adapté au mode
   (CCM/DCM) ne l'est pas.

## Limites

- Mêmes limites que l'étape 6 : banc idéalisé, ajouts du grand signal
  posés, valeurs absolues de Ipk et nombres de déclenchements en bornes
  basses.
- **La VMC réglée en R2 n'a de scénarios qu'à 3 points.** Aux 5 autres,
  seul l'établissement est simulé (cycle limite).
- **Le réglage VMC R2 est le gabarit dégénéré de l'étape 0** (pôle à 2 kHz
  sous le zéro à 3 kHz), qui n'a « aucune valeur de conception ». Un autre
  réglage en DCM pourrait se comporter autrement.
- **Le critère de stabilité sur 24 ms n'est appliqué qu'à la VMC réglée en
  R2.** La VMC réglée en R1 et la PCMC (deux réglages) ne sont jugées que
  sur leur établissement (dernière période) et sur leurs scénarios, où
  aucune oscillation entretenue n'apparaît.
- **front_ccm** : stable en CCM contre la prévision de l'étape 0. Inexpliqué.
- **Inversion de signe** du second échelon de Vin de la PCMC au point R2 :
  non expliquée.
- **Blocage de ngspice à vide** : les 11 cas bloqués finissent avec l'état
  `uh` à 0 (4 cas) ou dénormalisé (7 cas). Tous sont au bout de la même
  décroissance : la cause reste non tranchée.
- **Provenance** : commutation, saturation et saut de cycle restent POSÉS
  dans les fiches, comme à l'étape 6. Les conclusions de robustesse en
  dépendent.
- **Comparaison à la bande passante maximale de chaque loi** (seconde
  comparaison du §6.1) : non faite.
