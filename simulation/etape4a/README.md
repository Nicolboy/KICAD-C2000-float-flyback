# Étape 4a : capacité du nœud, clamp et fuite

Plan : [`doc/plan-simulation-comparaison-regulation.md`](../../doc/plan-simulation-comparaison-regulation.md), §7, étape 4.

## La question

Jusqu'ici, l'étage de puissance était idéal : couplage parfait (k = 1),
aucune capacité sur le nœud de commutation. On ajoute, un élément à la fois :

1. **C_nœud = 2 nF** sur SW_PRI, avec le **clamp SMCJ43A** entre SW_PRI et
   la masse ;
2. **la fuite** : k = 0,9798, soit 0,40 µH de fuite (MSD1514, fiche p.2).

Pour chaque ajout : **la mesure colle-t-elle à sa formule fermée ?** Puis un
contrôle en boucle fermée en R1 : **fc et MP bougent-ils ?**

Le corps de diode du redresseur, prévu aussi à l'étape 4 (plan §7, l.560),
n'est pas traité : l'étape 0 ne lui a écrit aucune valeur attendue, alors
que le plan l'exigeait pour chaque ajout de l'étape 4 (manquement de
l'étape 0), et aucune fiche du redresseur n'est encore dans
`composants-datasheets/data`. Il est reporté à l'étape 5, qui remet les
modèles constructeur du secondaire (plan §7, l.561) ; sa valeur attendue
sera écrite avant.

## Limites du banc (à lire avant les résultats)

- **La résonance de la fuite n'est pas amortie** : pas de pertes fer, pas
  de résistance dans la maille. Elle sonne jusqu'à l'allumage suivant, donc
  la tension à l'allumage V_on (18 à 35 V) dépend de la phase où tombe cet
  allumage. Tout ce qui dépend de V_on (perte d'allumage, gain du VMC) est
  une valeur de banc, pas une valeur de carte.
- **Le redresseur est quasi idéal** (diode N = 0,01, RS = 1 mΩ : ni seuil,
  ni Rds, ni capacité).
- **C_nœud = 2 nF est POSÉE** (non mesurée) ; la perte d'allumage lui est
  proportionnelle, l'énergie du clamp en dépend d'environ 10 %.

L'étape 5 (modèles constructeur, pertes fer) fixera les valeurs réelles.

## Les bancs

- **Commande fixe** ([`gen_etape4a.py`](gen_etape4a.py),
  [`lance_etape4a.py`](lance_etape4a.py)) : le banc de puissance de
  l'étape 3, rapport cyclique imposé, régime établi en 3 τ, mesure sur les
  130 dernières périodes. Les énergies (clamp, interrupteur) sont intégrées
  dans le simulateur.
- **Boucle fermée** ([`boucle_etape4a.py`](boucle_etape4a.py)) : le banc de
  l'étape 3 (correcteurs réglés en R1, retard 1,5 T) avec les mêmes ajouts.

## Les valeurs attendues

[`etape4a_attendu.py`](etape4a_attendu.py) :

- **vallée en DCM** : C_nœud résonne avec L,
  $\Large f = \frac{1}{2\pi\sqrt{L\,C}} = 1{,}125\ \text{MHz}$ ;
- **résonance de la fuite** : $\Large f = \frac{1}{2\pi\sqrt{L_f\,C}} = 5{,}627\ \text{MHz}$ ;
- **perte d'allumage** : C_nœud se vide dans l'interrupteur à chaque
  allumage, $\Large P = \tfrac12\,C\,V_{on}^2\,f$, avec la tension V_on
  mesurée à l'allumage ;
- **puissance du clamp** : l'énergie de la fuite part dans le clamp.

### Une correction de l'étape 0 sur le clamp

L'étape 0 supposait que la fuite se vide sous Vc − Vout. Or le clamp est
monté **entre SW_PRI et la masse**, pas aux bornes du primaire : pendant la
démagnétisation de la fuite, il y a Vc d'un côté et Vr = Vin + Vout de
l'autre. La fuite se vide donc sous Vc − Vr, une tension bien plus petite,
donc plus lentement, et le clamp absorbe plus d'énergie :

$$\Large E = L_f \int_0^{i_1} \frac{v_{cl}(i)\; i}{v_{cl}(i) - V_r}\,di$$

avec $\Large i_1^2 = I_{pk}^2 - \frac{C}{L_f}(BV - V_r)^2$ (le courant
restant quand le nœud atteint le seuil du clamp) et
$\Large v_{cl}(i) = BV + V_t \ln(1 + i/I_{BV}) + R_S\, i$ (modèle du clamp).

## Résultats en commande fixe (2026-12-13)

Gendarme sur les 7 netlists, témoin en 8 s, puis le lot en 271 s.

![formes d'onde](figures/fig1_formes_onde.png)

*En haut : la vallée de la résonance L–C_nœud en DCM. En bas : en R1 avec
la fuite, le clamp écrête le nœud vers 52 V (47,8 V à 1 mA, plus RS·i à
près de 4 A), puis la fuite sonne à 5,6 MHz jusqu'à l'allumage suivant.*

![valeurs](figures/fig2_valeurs.png)

| Grandeur | Mesure | Attendu |
|---|---|---|
| Vallée (DCM) | 1,122 à 1,124 MHz | 1,125 MHz |
| Résonance de la fuite | 5,60 à 5,63 MHz | 5,627 MHz |
| Interrupteur, 7 cas | à 5 % près | ½·C·V_on²·f + conduction, V_on mesuré |

**Clamp.** Le rapport cyclique est imposé, calculé avec le modèle k = 1 :
avec la fuite, le point dérive (Vout et Ipk ne sont plus ceux visés). On
compare donc deux attendus : celui écrit avant la mesure (au point visé,
fiches `banc_*_fuite.toml`, tolérance 10 %) et la même formule évaluée à
l'Ipk et au Vout mesurés.

| Point | Vout visé / mesuré | Mesure | Écrit avant | Formule à Ipk, Vout mesurés | Formule de l'étape 0 |
|---|---|---|---|---|---|
| R1 | 12,6 / 12,39 V | 1,597 W | 1,600 W (−0,2 %) | 1,622 W (−1,5 %) | 1,122 W |
| R2 | 5,5 / 5,67 V | 0,266 W | 0,227 W (**+17 %**) | 0,260 W (+2 %) | 0,177 W |
| 11 V / 6,3 V parallèle | 6,3 / 5,66 V | 1,357 W | 1,752 W (**−23 %**) | 1,356 W (0 %) | 1,257 W |
| 25 V / 12,6 V série | 12,6 / 12,48 V | 2,925 W | 2,866 W (+2 %) | 2,976 W (−1,7 %) | 1,089 W |

Deux points sur quatre sortent de la tolérance écrite avant la mesure, à
cause de la dérive du point, pas de la formule : à Ipk et Vout mesurés, les
quatre tiennent à 3 % près. La formule elle-même intègre le modèle SPICE du
clamp ; avec un seuil de clamp constant (formule fermée pure), elle
s'écarte de 8 à 24 %. Ce test valide donc la comptabilité de l'énergie dans
le simulateur, pas le SMCJ43A réel.

**Ce que ça dit :**

- **Le clamp chauffe jusqu'à 2,7 fois plus que ne le disait l'étape 0.**
  À 25 V / 12,6 V en série, il dissipe environ 3 W au lieu de 1,1 W.
- **La perte d'allumage n'est pas ½·C·Vin²·f.** L'étape 0 prenait
  V_on = Vin. L'interrupteur se ferme en fait sous la tension laissée par
  la résonance, de 18 à 35 V selon le point : la perte vaut de 1 à 4 fois
  celle de l'étape 0 (254 contre 125 mW à 25 V / 12,6 V, 98 contre environ
  25 mW à 11 V / 6,3 V). Ces chiffres dépendent de la résonance non amortie
  (voir les limites) : seule la comptabilité ½·C·V_on²·f est validée ici.
- **Sans la fuite, le clamp ne conduit jamais** : le nœud plafonne à
  Vin + Vout (28 à 31 V), sous les 47,8 V du clamp.

## Résultats en boucle fermée, R1 (2026-12-13)

![boucles](figures/fig3_boucles_R1.png)

| Boucle | Étape 3 | Étape 4a (banc non amorti) |
|---|---|---|
| PCMC | fc 2 000 Hz, MP 61,8° | **fc 1 819 Hz (−9 %), MP 63,8° (+2°)** |
| VMC | fc 1 988 Hz, MP 63,8° | **fc vers 150 Hz (÷13), MP vers 117°** |

L'attendu écrit avant la mesure (`boucle_etape4a.py`) était « fc et MP
inchangées ».

**Le PCMC le respecte** : environ −0,8 dB, dans les tolérances du plan
(±10 % sur fc, ±5° sur la MP).

**Le VMC le contredit d'un facteur d'environ 13.** La boucle reste stable,
mais sa fc tombe de 2 kHz à environ 150 Hz. Le chiffre de fc est mal
conditionné : |L| est presque plat près de fc (+0,8, +0,1, −0,6 dB à 125,
143 et 160 Hz), et 0,5 dB d'erreur déplacent fc d'environ 10 %. Et c'est
une borne de banc : sans amortissement de la fuite, ce n'est pas la valeur
à retenir pour la carte.

**La cause est la fuite, pas C_nœud** ([`controle_etape4a.py`](controle_etape4a.py),
`etape4a_controles_resultats.json`). Même boucle VMC, C_nœud et clamp
gardés, mais k = 1 (sans fuite) :

| Fréquence | C_nœud + clamp seuls | Modèle de l'étape 0 | Avec la fuite (4a) |
|---|---|---|---|
| 143 Hz | +6,1 dB, −52° | +6,2 dB, −51° | +0,1 dB, −63° |
| 500 Hz | +4,4 dB, −17° | +4,7 dB, −12° | −5,3 dB, −51° |
| 2 kHz | −0,3 dB, −112° | 0,0 dB, −119° | −11,6 dB, −73° |

Sans la fuite, le VMC retrouve le modèle de l'étape 0. Le mécanisme
proposé :

- le correcteur VMC réglé à l'étape 0 tire son gain d'une **résonance LC**
  du procédé (la bosse vers 1 kHz du modèle, courbe pleine) ;
- à chaque cycle, l'énergie de la fuite est perdue (clamp, allumage) ;
  ces pertes amortissent la résonance, qui disparaît ;
- le PCMC ne s'appuie pas sur cette résonance.

Le modèle de l'étape 0 auquel on ajoute une résistance de pertes en série
de 0,55 Ω, **ajustée sur les mesures 4a** (écart rms 1,8 dB), reproduit
l'allure (plus de bosse), mais pas les valeurs : fc ≈ 214 Hz contre
environ 150 Hz, et 15 à 20° d'écart en phase à basse fréquence. C'est un
repère, pas un modèle. Dans le panneau PCMC, les 0,50 Ω sont posés, pas
ajustés.

**Contrôles du banc** (même script) :

- stationnarité : L sur chaque moitié de la fenêtre contre L sur toute la
  fenêtre, de 125 à 200 Hz : à ±0,1 dB et ±0,5° ;
- linéarité : amplitude d'injection ×0,5 et ×2 à 143 et 160 Hz : à
  ±0,2 dB et ±0,6°.

**Conséquence pour la comparaison.** Le réglage VMC de l'étape 0 suppose
une résonance que la fuite efface. Tel quel, le VMC n'est pas comparable au
PCMC à fc égale : il faudra le régler à nouveau, une fois l'amortissement
réel connu (étape 5). Le correcteur n'est pas modifié ici.

## Ce que l'étape permet de conclure

- La vallée et la résonance de la fuite tombent sur leurs formules à 0,5 %
  près.
- La puissance du clamp dépasse celle de l'étape 0 jusqu'à ×2,7 (×1,1 à ×2,7 selon le point ; 1 à 3 W
  selon le point).
- Le PCMC est insensible à C_nœud, au clamp et à la fuite.
- Le VMC réglé à l'étape 0 perd l'essentiel de son gain dès que la fuite
  dissipe de l'énergie : fc divisée par 10 environ.

Ce qu'elle ne permet pas : une valeur de fc ou de perte d'allumage pour la
carte réelle, ni une comparaison VMC / PCMC à fc égale.

## Fichiers

| Fichier | Rôle |
|---|---|
| `etape4a_attendu.py` / `.json` | valeurs attendues, dont la formule du clamp corrigée |
| `gen_etape4a.py`, `lance_etape4a.py` | bancs en commande fixe, mesures |
| `boucle_etape4a.py` | contrôle en boucle fermée en R1 |
| `controle_etape4a.py` | stationnarité, linéarité, cas sans fuite |
| `figures_etape4a.py`, `figures/` | figures |
| `etape4a_resultats.json`, `etape4a_boucle_resultats.json`, `etape4a_controles_resultats.json` | résultats |
| `lance_etape4a.log` (simulation), `lance_etape4a_mesure.log` (mesure refaite : attendu du clamp nul sans fuite), `boucle_etape4a_bas*.log`, `controle_etape4a.log` | journaux |
| `banc_*.toml` | fiches du gendarme |
