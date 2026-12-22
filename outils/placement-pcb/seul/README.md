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
