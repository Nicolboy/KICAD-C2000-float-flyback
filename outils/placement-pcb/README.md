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
