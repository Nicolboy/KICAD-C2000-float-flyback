# Placeur-routeur écrit de zéro (2026-12-22)

Essai demandé par le concepteur : reprendre « PCMC comparateur et rampe » sans ses règles ni les outils précédents.
Différence de principe : `placeroute.cs` **route réellement** chaque placement essayé, au lieu d'estimer les longueurs.

1. Recuit sur un modèle simple (élastiques droits), 60 à 150 départs au hasard.
2. Les meilleurs sont routés pour de bon à chaque essai (chemin le plus court à 45°, vias compris) ; le recuit continue
   sur le tracé obtenu. Environ une minute en tout.

Critères électriques, dans `circuit.txt` (écrit à la main d'après le schéma, propre à ce bloc) :

- boucle de découplage de chaque CI, comparateur rapide en tête ; le via 3,3 V arrive au condensateur avant la broche ;
- boucle de décharge de la rampe C17 - R17 - U6, retour de masse compris ;
- filtre de consigne C11 contre l'entrée du comparateur, masse proche de la sienne ;
- SOMME_REG le plus court possible, et loin des signaux à fronts raides ;
- puis longueur, coudes, aire, place des références.

```
python-kicad lit.py carte.kicad_pcb bloc.txt circuit.txt
csc -o+ -platform:x64 placeroute.cs
placeroute bloc.txt a 60 90000 2200 8 1            # départs, iterations 1 et 2, fils, graine
placeroute bloc.txt b 8 0 2200 8 5 a0.txt          # affiner un résultat
python-kicad pose.py carte.kicad_pcb b0.txt sortie.kicad_pcb
```

`finition_pcmc.py` : alignements finaux de ce bloc, faits à la main. Le dernier crochet de REG_TRIP est aussi redressé à la main.

Limites : une seule face, pas d'isolement, blocs voisins ignorés, couplage estimé par un modèle simple (ni mesuré ni simulé).

## Remarques du concepteur : écarter, et sortir les vias (même jour)

- 0,3 mm au moins entre les contours des composants (`ecart` dans `circuit.txt`), soit 10 à 20 % de pas en plus.
- Chaque liaison vers un autre bloc finit par un via **au bord du bloc**, jamais sous un composant.

Résultat dans `resultat-ecarte.png` : 65,2 mm de pistes et 24,7 x 10,4 mm (vias compris), contre 52,7 mm et 10,6 x 18,9 mm serré.
La masse C17 - U6 reste courte (1,9 mm). La première version est dans `resultat.png`.

# Cartes entières (nuit du 2026-12-22) : `nuit/`

Deux cartes, faites avec ces seuls outils :

- **A**, `KICAD-HT-nuit-A.kicad_pcb` : blocs déjà placés conservés, blocs restants placés et routés, carte agrandie à 85 x 90 mm ;
- **B**, devenue la carte principale `KICAD-HT.kicad_pcb` le 2026-12-28 (A et l'ancienne carte restent dans l'historique git) : refaite depuis le schéma (composants et nets seulement), 100 x 98 mm, tout sur une face.

Chaîne : `blocs.py` (description électrique) -> `lit2.py` -> `bloc.cs` (place et route un bloc) -> `monteA.py` / `monteB.py`
(pose sur la carte) -> `exporte.py` -> `routeur.cs` (routage entre blocs : grille 0,05 mm, 45°, arrachage et reprise) -> `importe.py`
-> `finit.py` (raccords, bouts en l'air, références) -> `coud.py` (vias de couture, B seulement) -> `isol.py` (isolement mesuré).
`passe.sh` / `passeB.sh` enchaînent routage et DRC. Les scripts attendent un dossier de travail avec la carte de départ `base.kicad_pcb`.

| | départ | A | B |
|---|---|---|---|
| dimensions | 85 x 70 mm | 85 x 90 mm | 100 x 98 mm |
| composants dessous | 90 | 90 | 0 |
| liaisons manquantes | 90 | 0 | 0 |
| boucle primaire (tour) | 85 mm | 85 mm | 62 mm |
| boucle secondaire (tour, aire) | 66 mm, 237 mm2 | 66 mm, 237 mm2 | 59 mm, 121 mm2 |
| ISNS_AMP | 50 mm | 95 mm, 10 vias | 26 mm, 2 vias |
| commande de grille Q1 (net entier) | 9 mm | 9 mm | 26 mm |

Les longueurs de la carte de départ sont celles d'un routage incomplet.

## Règles d'isolement : trou trouvé dans le `.kicad_dru`

`A.Parent != B.Parent` et `A.Reference != B.Reference` sont faux entre deux pistes, vias ou zones, et `A.Layer == 'F.Cu'` est faux
pour un via. La règle 90 V (1,1 mm) et la barrière (4 mm) ne contrôlaient donc que les paires avec une pastille.
Mesuré sur la carte de départ : 0,2 à 0,5 mm entre le 90 V et l'autre domaine. `nuit.kicad_dru` corrige ces conditions ;
A et B sont routées avec. `isol.py` mesure les distances sans passer par KiCad.
`KICAD-HT.kicad_dru` est corrigé depuis le 2026-12-28, barrière comprise pour les paires avec une pastille (`B.Pin_Type` est faux
face à une piste, un via ou une zone). Barrière ramenée de 4 à 3,6 mm partout (choix du concepteur : les ISO77xx n'ont que 3 mm
entre leurs broches). A et B utilisent la même règle et n'ont aucun écart.
Exception ajoutée : HV_BIAS_OUT / HV_BIAS_RECT (séparés par 1 kohm) à 0,2 mm.

## Carte B retenue : revue du 2026-12-28

La carte B est la base de travail. Revue des chemins rapides, puis quatre corrections (chiffres : centres de pastilles) :

| Point | Avant | Après |
|---|---|---|
| Boucle primaire par C9 (céramique 1 µF) | 70 mm | 54 mm |
| Boucle primaire par C1 (réservoir 470 µF) | 62 mm | 65 mm |
| R7 (rappel de grille) à Q1 | 13,6 mm | 3,3 mm |
| Écart moyen de la paire ISNS_KP / ISNS_KN | 7,1 mm | 1,1 mm |

En contrepartie, ISNS_AMP passe de 2 à 4 vias. DRC : 0 erreur électrique, 0 liaison manquante, parité au schéma 0.

### Version prototype (même jour)

Durée de vie : celle des mesures et des essais, sans boîtier. Vias thermiques : 48 dans les pastilles de Q1, Q2 et Q5 remplacés
par 18 posés à côté (8, 4 et 6), donc rien à faire boucher et pas de soudure aspirée. Cuivre de dissipation agrandi au dos.
DRC : 0 avertissement restant, 4 écarts avec la bibliothèque déclarés et commentés dans `KICAD-HT.kicad_pro` (réglages
voulus des pastilles de In1, Out1 et J2 ; sérigraphie de T2 coupée au droit des pastilles).

**Q5 remplacé** (accord du concepteur) : IPD050N10N5 (5 mohm max, 100 V) au lieu de IPD60R360P7 (0,300 ohm typ à 25 °C, 0,702 typ à
150 °C, fiche p. 5), au schéma et sur la carte B, même empreinte. Q5 est en série avec la sortie : à 3 A, l'ancien n'avait pas de
température stable avec 35 à 45 °C/W ; le nouveau dissipe environ 0,1 W (calcul). Les autres `.kicad_pcb` gardent l'ancienne valeur.

**R73 = 1 Mohm, grille-source de Q5** (choix du concepteur, plutôt qu'une zener). U20 est une source de courant jusqu'à 18 V environ
(VODA1275, fig. 7), donc VGS = courant x R73. Calcul `nuit/q5temps.py`, R35 = 150 ohm, 25 °C, à vérifier par une mesure :

| | mini | typ | maxi |
|---|---|---|---|
| VGS, dispersion du pilote seul | 5,2 V | 8,7 V | 13,0 V |
| VGS, avec en plus la dispersion de la LED | 3,2 V | 8,7 V | 18,5 V |
| Mise en conduction finie (6,3 V, 3 A) | 4,9 ms | 2,2 ms | 1,3 ms |
| Blocage fini, circuit interne de U20 (estimé) | 0,1 ms | 0,3 ms | 0,5 ms |
| Blocage fini, R73 seule | 3,2 ms | 5,4 ms | 7,2 ms |

Le courant du circuit interne de blocage (90 µA) est déduit de toff = 40 µs sous 200 pF : ordre de grandeur, pas une valeur de fiche.
Critère à la mesure : VGS entre 6 V (RDS(on) garantie par la fiche) et 20 V.

**Portes et points de test** : U13 (74LVC1G11) remplacée par deux 74LVC1G08, U13 et U26, avec un condensateur chacune (C81, C22).
16 points de test ajoutés, TP7 rapproché de U1. Les pastilles de 1 mm (`TestPoint_serre`, bibliothèque commune) servent aux zones denses.
Rôle de chaque point : `doc/justification-protection-courant.md`, lexique. DRC : 0 écart actif, mêmes 4 exceptions.

**Raccords au centre** : KiCad accepte une piste qui effleure seulement une pastille ou une zone. `nuit/centre.py` mesure la part de
chaque bout de piste posée sur du cuivre du même net et signale tout ce qui est sous 90 %. Lancer après chaque routage, en plus du DRC.
`nuit/recentre.py` corrige les 10 bouts trouvés (VIN au fusible F1, VREF_ADC à R47, J2...). Résultat : 0 bout sur 1560.

**Sérigraphie** : références retirées, points de test nommés, trait de rappel quand le nom ne tient pas à côté (`nuit/serig.py`).
Les références restent sur `F.Fab`.

Limites : rien n'est simulé ni mesuré (CEM, thermique) ; sur B les connecteurs et les trous de fixation ont changé de place.
