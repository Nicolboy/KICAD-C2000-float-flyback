#!/bin/bash
# Route la version de base puis une variante par net de signal à 3 broches ou plus (hors nets rapides),
# 4 à la fois, et garde le meilleur bilan : échecs, vias de signal, défauts, longueur des signaux.
# usage : variantes.sh entree.kicad_pcb sortie.kicad_pcb "NET1 NET2 ..."
ENT=$1; SOR=$2; NETS=$3
PY="/c/Program Files/KiCad/10.0/bin/python.exe"; export PYTHONIOENCODING=utf-8
D=$(dirname "$0"); cd "$D"
cas=("base" $NETS); i=0
for c in "${cas[@]}"; do
  v=""; [ "$c" != "base" ] && v=$c
  ( VARIANTE=$v timeout 900 "$PY" -u df2.py "$ENT" "var_$c.kicad_pcb" 0 > "var_$c.log" 2>&1 ) &
  i=$((i+1)); [ $((i % 4)) -eq 0 ] && wait
done; wait
best=""; bestk=""
for c in "${cas[@]}"; do
  l=$(grep "^BILAN" "var_$c.log"); echo "$c : $l"
  [ -z "$l" ] && continue
  k=$(echo "$l" | awk '{printf "%03d %03d %03d %09.2f", $3, $5, $7, $9}')
  if [ -z "$bestk" ] || [[ "$k" < "$bestk" ]]; then bestk=$k; best=$c; fi
done
echo "RETENU : $best"; cp "var_$best.kicad_pcb" "$SOR"
