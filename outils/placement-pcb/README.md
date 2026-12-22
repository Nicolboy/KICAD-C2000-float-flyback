# Placement et routage par blocs — scripts d'essai

À lancer KiCad **fermé**, sur une copie, avec le Python de KiCad
(`C:/Program Files/KiCad/10.0/bin/python.exe`). `dessin.py` demande le Python habituel (matplotlib).

| Ordre | Commande | Rôle |
|---|---|---|
| 1 | `kicad-cli sch export netlist --format kicadsexpr -o outils/placement-pcb/schema.net KICAD-HT.kicad_sch` | netlist du schéma |
| 2 | `compare.py carte.kicad_pcb` | écarts schéma / PCB |
| 3 | `importe.py entree sortie` | équivalent de F8 |
| 4 | `sansvias.py entree sortie` | retire les vias GND et GND_CTRL qui ne touchent aucune piste ni pastille |
| 5 | `routeur.py entree sortie [bloc…]` | place et route les blocs décrits dans `blocs_pcb.py` |
| 6 | `vide.py carte.kicad_pcb carte.json` puis `dessin.py carte.json image.png x0 y0 x1 y1` | image de contrôle |

`importe.py` ne se lance qu'une fois : il suppose les pièces absentes de la carte.
Après chaque étape : `kicad-cli pcb drc --refill-zones --save-board --schematic-parity`.

**Placement :** écrit à la main dans `blocs_pcb.py`, en partant des broches critiques
(boucles de courant, découplages, nœuds sensibles). **Routage :** recherche de chemin sur une
grille de 0,1 mm, deux couches, avec 0,2 mm d'isolement courant, 1,1 mm en haute tension et
4 mm entre commande et puissance.

**Pour en faire un skill :** comparer ce placement (commit « nouveaux blocs placés ») à celui
corrigé par le concepteur, et transformer chaque correction en règle.

## Routeur de groupe sur B.Cu (`df2.py` + `methode.py`)

Mis au point sur le groupe « Défaut franc », d'après les corrections du concepteur (2026-12-20).
Python de KiCad, KiCad fermé.

| Commande | Rôle |
|---|---|
| `df2.py entree sortie 0` | route tout le groupe : découplages, vias GND/RAIL, puis les signaux |
| `variantes.sh entree sortie "NET1 NET2"` | route la version de base et une variante par net (premier couloir évité), 4 à la fois, garde la meilleure |
| `reroute.py entree sortie NET1,NET2` | refait seulement les nets nommés, le reste reste en place |

Méthode des signaux (`methode.py`) :
- **ordre** : nets courts et simples d'abord, plutôt au centre, rapides avant lents ; les plus longs en dernier
  (`PRIORITE=NET` en tête de liste pour un essai) ;
- **3 broches ou plus** : point de jonction qui rend la somme des 3 branches minimale, puis chaque broche
  restante, la plus proche d'abord, accrochée à l'arbre ;
- départ du **centre de la pastille**, sans sortie imposée (passer sous le boîtier si c'est plus court) ;
- **d'abord sans via**, avec via seulement si aucun chemin sur B.Cu ;
- léger surcoût près des broches des nets **pas encore routés**, pour leur laisser la place ;
- chaque net, sitôt routé, est **redressé** (coudes inutiles) puis **plaqué** contre la piste voisine à longueur
  égale, s'il reste des nets à router : les pistes se rangent et laissent la place aux suivantes ;
- pont entre deux broches voisines d'un même CI (rail 3,3 V, broches 7-8) en **0,25 mm**, pas 0,4 mm ;
- **finition** : glissement des segments contre l'obstacle voisin à l'isolement exact, segments tendus
  (H/V/45°), aucun segment de moins de 0,3 mm.

`variantes.sh` est nécessaire : seul, le routeur fait passer OCP_CYCLE au-dessus de U24 (plus court pour lui) et
ARM fait le tour (33,8 mm). La variante d'OCP_CYCLE, qui évite son premier couloir, passe sous U24 et laisse ARM
passer par-dessus : c'est elle qui l'emporte. Sur le groupe : ARM 25,7 mm (25,6 dans le tracé validé), 78,4 mm de
signaux contre 76,7, sans via ni défaut, DRC identique (`defaut-franc-routeur-complet.png`).

Essayés puis écartés : réserver le couloir idéal des nets suivants, négociation de type PathFinder
(`NEGOCIE=1`, ne converge pas sur la grille de 0,1 mm), finition complète après chaque net (`FINIR_PAR_NET=1`).

### Autre groupe, vias du concepteur gardés

```
GROUPE="PCMC consigne" GARDE_VIAS=1 PAS=.05 df2.py entree sortie 0
```

- `GARDE_VIAS=1` : les vias déjà posés restent ; chaque broche de masse rejoint **son** via (le plus proche encore
  libre), jamais une autre piste ; rail : condensateur -> via, puis broches du CI -> condensateur. Aucun via ajouté :
  un via hors de l'axe de sa pastille est signalé (`ÉCHEC ... n'est pas dans l'axe`).
- `PAS=.05` : grille de 0,05 mm ; les composants sont recalés de 0,025 mm au plus, les vias posés au pas de 0,05 restent dans l'axe.
- isolateur (broches de commande et de puissance sur le même boîtier) : ses pastilles gardent 0,2 mm, aucune piste ni via
  entre ses rangées ; ailleurs, 4 mm entre commande et puissance.
- recherche de chemin : si la recherche classique échoue, une seconde distingue le sens d'arrivée près des pastilles.

Premier essai sur « PCMC consigne » (`pcmc-consigne-routeur.png`) : tous les signaux sans via ; R4.2 non relié
(pastille à 0,025 mm de l'axe de son via) ; deux coudes de 0,28 mm vers les vias de U4.4 et U4.5 (0,18 mm hors axe).

### Placement des vias d'alimentation (`via_regle`, sans `GARDE_VIAS`)

- **V1** un via par broche de masse, un par condensateur de rail ; piste depuis le centre de la pastille ;
- **V2** dans l'axe long de la pastille, vers l'extérieur du composant (à égalité : loin du centre du groupe) ;
  à défaut l'axe court, puis 45° ;
- **V3** au plus près : couronne contre le bord de la pastille, dans l'axe exact de la pastille ;
- **V4** isolement des autres nets (0,2 mm ; 4 mm commande/puissance), jamais sous un composant ;
- **V5** à 0,9 mm au moins du centre des broches des autres nets.

`GROUPE="PCMC consigne" PAS=.05 df2.py entree sortie 0` : 13 vias posés, tous dans l'axe long, routage sans échec ni défaut.

## Essai de nuit du 2026-12-20 : placement, vias, routage, sérigraphie

Chaîne sur une copie : `place.py` (expérimental) → `df2.py` (alignement des passifs, vias, routage) →
`etiquettes.py` (références). Mesure d'un groupe : `mesure_grp.py`. Image : `vue_extrait.py` + `vue.py`.

| Bloc | Résultat | Image |
|---|---|---|
| Défaut franc | 77,8 mm de signaux, 0 via de signal, identique au routage validé ; références toutes placées | `nuit-defaut-franc.png` |
| PCMC consigne | variante B (C5/C6 écartés), 0 échec, isolement 4 mm respecté | `nuit-pcmc-consigne.png` |
| PCMC comparateur | 0 échec, DRC inchangé, mais 71,6 mm de pistes contre 53,0 mm pour le routage actuel  | `nuit-pcmc-comparateur.png`, `-avant.png` |

- **Déterminisme** : KiCad rend les éléments d'un groupe dans un ordre qui change à chaque lancement ;
  ARM sortait à 25,7 ou 30,7 mm. Tout passe désormais par `ITEMS()`, trié.
- **Via de sortie** : seulement pour une broche ENFERMÉE (ses deux voisines de rangée portent un même autre net,
  U4.2 entre U4.1 et U4.3) ; sur un bloc posé sur la carte, les autres signaux sortants n'en ont pas.
- **Placement automatique des passifs** (`place.py`, CI laissés en place) : P1 aligné exactement sur la broche,
  P2 pas de 0,25 mm, P3 découplage d'abord, P4 pas de chevauchement, P5 isolement 4 mm, P6-P8 longueur,
  vers l'extérieur, compacité, P9 masse du découplage vers l'extérieur. **Moins bon que le placement du
  concepteur** sur PCMC consigne (234 mm² contre 167, R4 éloigné) : il n'est pas utilisé, il reste à apprendre
  des placements corrigés (`nuit-pcmc-consigne-placement-auto.png`).
- **Références** : horizontales, gauche/droite puis dessus/dessous, glissement jusqu'à 2 mm, puis les coins.
  Taille 0,8 mm, épaisseur 0,12 mm (choix du concepteur, 2026-12-21) : toutes les références trouvent leur
  place sur les trois blocs (à 1 mm et plus, trois restaient sans place).

## Bloc fonctionnel posé de zéro (`place_bloc.py`, 2026-12-21)

Méthode du concepteur : le CI central d'abord, les autres CI autour, le découplage contre les broches
d'alimentation, les passifs et protections autour, le tout compact (rectangle ou carré) ; deux passifs d'un même
net de part et d'autre de ce net ; chaque liaison vers un autre bloc reçoit son via.

`place_bloc.py` traduit chaque règle en un terme de coût et cherche le placement par recuit simulé (grille 0,25 mm
relative au CI central, rotations 0/90/180/270), suivi d'une descente déterministe :

| Règle | Terme |
|---|---|
| B1 CI central = le plus relié dans le bloc (ici U2) ; il ne bouge pas | — |
| B2 découplage contre la broche de rail, masse vers l'extérieur | distance pastille-broche ×3 |
| B3 passif dans l'axe de sa broche | écart perpendiculaire |
| B4 compact, plutôt carré | périmètre + écart largeur/hauteur |
| B5 passifs d'un même net de part et d'autre | même direction depuis le nœud pénalisée |
| B6 place libre pour chaque via (masse, découplage, sortie) | via bloqué |
| B7 liaisons droites et sans croisement | composante oblique, croisements |
| B8 place pour la référence sérigraphiée | aucune des 4 places libre |
| B9 chemin libre : un trajet en L qui ne passe sur aucune pastille d'un autre net | liaison bloquée |
| B10 deux broches de CI face à face calées exactement dans l'axe | (après le recuit) |

Les pastilles sont mises sur la grille de routage (0,05 mm) par le placeur ; le routeur se lance alors avec
`RECALE=0`, sinon son propre recalage défait le calage B10. `VIAS_SORTIE=1` donne un via à toute liaison vers un
autre bloc. L'alignement des passifs du routeur refuse désormais un déplacement qui pose un corps sur un autre
(R16 et R17 se chevauchaient).

Le coût d'une graine varie beaucoup (90 à 113) : il faut en lancer plusieurs, 4 en parallèle prennent 2 min.

```
GRAINE=6 ITER=50000 GROUPE="PCMC comparateur et rampe" python place_bloc.py entree.kicad_pcb place.kicad_pcb
RECALE=0 VIAS_SORTIE=1 PAS=.05 GROUPE="..." python df2.py place.kicad_pcb route.kicad_pcb
GROUPE="..." python etiquettes.py route.kicad_pcb final.kicad_pcb
```

Résultat sur PCMC comparateur et rampe (`zero-pcmc-comparateur.png`, à comparer à `-avant.png`) :

| | placement du concepteur, routé par df2 | placé de zéro, routé par df2 |
|---|---|---|
| encombrement | 29,9 × 17,1 = 512 mm² | 15,9 × 19,2 = 305 mm² |
| signaux | 48,9 mm | 38,5 mm |
| pistes en tout | 71,6 mm | 62,3 mm |
| vias | 14 | 20 (dont 6 de sortie vers les autres blocs) |
| échecs / défauts | 0 / 0 | 0 / 0 |
| DRC | — | 6 vias de sortie en l'air (attendu), rien d'autre |

Reste à reprendre : le nœud V_RAMPE (4 passifs) entre en biais dans les pastilles de C17, R20 et R16 ; la
référence de R16 n'a pas de place ; le placement n'a pas encore été jugé par le concepteur.

## Placement optimisé d'un bloc (`optimise_bloc.py`, 2026-12-22)

Même but que `place_bloc.py`, en beaucoup plus rapide : le recuit est en C# (`optimise_bloc.cs`), compilé au premier
lancement avec le `csc.exe` livré avec Windows. Tous les composants bougent et tournent, le CI central compris.

```
GROUPE="PCMC comparateur et rampe" python optimise_bloc.py copie.kicad_pcb opt     # opt0 (le meilleur), opt1, opt2
GROUPE="..." GARDE_VIAS=1 VIAS_SORTIE=1 PAS=.05 python df2.py opt0.kicad_pcb route.kicad_pcb
GROUPE="..." python etiquettes.py route.kicad_pcb final.kicad_pcb
```

- **Coût** : longueur des liaisons à 45°, croisements et isolement entre pistes, pastilles et vias, place de chaque via,
  découplage contre son CI, aire, sorties au bord, place des références, coudes.
- **Déduit de la carte** : découplages (condensateur le plus proche de chaque CI), signaux, sorties, sous-blocs.
- **Reproductible** : même entrée et mêmes réglages, même résultat. 8 essais de 200 000 itérations : 85 s sur 8 fils.
- **Refus** : bloc sur deux faces ou à plusieurs masses. L'isolement commande/puissance n'est **pas** traité.
- **Non pris en compte** : les blocs voisins (simple avertissement s'il y a chevauchement) et la CEM.

Sur PCMC comparateur et rampe, placement retenu et appliqué à la carte de travail
(`optimise-pcmc-comparateur-0-nettoye.png`, pistes redressées à la main) : **54,5 mm** de pistes et **179 mm²**, contre
99,7 mm et 215 mm² pour le placement du concepteur routé par `df2.py` (`concepteur-pcmc-comparateur-route.png`).
Essayé aussi sur Défaut franc : le coût baisse (289 -> 197), mais 13 conflits restent estimés ; ce placement n'a pas été routé.

Autres ajouts :
- `aligne_bloc.py` : petits glissements d'un placement fait à la main, pour mettre les pastilles d'un même net dans l'axe ;
- `place_bloc.py` : `MOBILES="U2,C2" DMAX=1.5` ne déplace que ces composants, de 1,5 mm au plus ;
- `df2.py` : avec `GARDE_VIAS=1`, les vias suivent leur pastille lors du recalage et se calent dans son axe.
