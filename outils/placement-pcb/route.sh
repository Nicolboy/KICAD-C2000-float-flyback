# usage : route.sh entree sortie graine   — refait le routage en remontant les nets en échec
cd "$(dirname "$0")"; PY="/c/Program Files/KiCad/10.0/bin/python.exe"; prio=""
for tour in 1 2 3 4 5 6; do
  PRIORITE="$prio" "$PY" -B df2.py "$1" "$2" "$3" > "$2.log" 2>&1
  grep -q "^échecs" "$2.log" || { echo "graine $3 : plantage"; grep -v "duplicate image" "$2.log" | tail -3; exit 1; }
  n=$(grep -o "ÉCHEC [^{]*{[^}]*}" "$2.log" | sed 's/.*{\(.*\)}/\1/' | head -1)
  [ -z "$n" ] && { echo "graine $3 : réussi au tour $tour (priorité '$prio') $(grep -E '^échecs' $2.log)"; exit 0; }
  case ",$prio," in *",$n,"*) echo "graine $3 : $n échoue même en tête"; exit 1;; esac
  prio="$n${prio:+,$prio}"
done
echo "graine $3 : abandon ($(grep ÉCHEC $2.log | tr '\n' ' '))"
