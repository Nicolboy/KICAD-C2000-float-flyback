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
- **finition** : glissement des segments contre l'obstacle voisin à l'isolement exact, segments tendus
  (H/V/45°), aucun segment de moins de 0,3 mm.

Bilan imprimé en fin de passe : `BILAN échecs … vias_signaux … défauts … longueur_signaux …`.
Sur le groupe, le routeur seul fait 116 mm de pistes contre 107 mm pour le tracé validé
(`defaut-franc-routeur-complet.png`) : ARM y passe par le haut (33,9 mm contre 25,6 mm).
