#!/bin/bash
# jeu.sh carte.kicad_pcb dossier : DRC complet (zones + parité schéma) dans un dossier de travail à part
H="C:/Users/Nicolas/workspace_ccstheia/KICAD-HT"; mkdir -p $2; cp "$H"/*.kicad_sch "$H"/fp-lib-table "$H"/sym-lib-table $2/ 2>/dev/null
cp $1 $2/KICAD-HT.kicad_pcb; cp ${3:-nuit}.kicad_pro $2/KICAD-HT.kicad_pro; cp ${3:-nuit}.kicad_dru $2/KICAD-HT.kicad_dru
cd $2 && "/c/Program Files/KiCad/10.0/bin/kicad-cli.exe" pcb drc --refill-zones --save-board --schematic-parity --format json -o drc.json KICAD-HT.kicad_pcb > drc.log 2>&1; tail -3 drc.log
