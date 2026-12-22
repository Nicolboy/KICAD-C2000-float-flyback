#!/bin/bash
# passe.sh entree nom budget raffinage [viaCost In2] : remplit, route, remet, DRC
KP="/c/Program Files/KiCad/10.0/bin/python.exe"; export PYTHONIOENCODING=utf-8
bash jeu.sh $1 d_$2e > /dev/null; bash lance.sh d_$2e/KICAD-HT.kicad_pcb $2 $3 $4 ${5:-1.6} ${6:-2.6} > $2.log; tail -${LIG:-2} $2.log
"$KP" importe.py d_$2e/KICAD-HT.kicad_pcb $2.txt $2.res $2.kicad_pcb 2>&1 | grep -v duplicate; bash jeu.sh $2.kicad_pcb d_$2 > /dev/null; python bilan.py d_$2 ${MONTRE:-shorting_items,clearance,courtyards_overlap,unconnected_items,hole_clearance,hole_to_hole,tracks_crossing,copper_edge_clearance} | cut -c1-230
"$KP" plan.py d_$2/KICAD-HT.kicad_pcb $2.json 2>&1 | grep -v duplicate
