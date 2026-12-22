#!/bin/bash
# lance.sh carte_remplie sortie budget raffinage viaCost coucheIn2 : export + routage
export PYTHONIOENCODING=utf-8; python exporte.py $1 $2.txt "fixe=${FIXE:-PCMC comparateur et rampe,PCMC consigne,Rail 3,3 V polarisation,Élévateur polarisation}" "carte=${CARTE:-A}" && ./routeur.exe $2.txt $2.res $3 $4 $5 $6
