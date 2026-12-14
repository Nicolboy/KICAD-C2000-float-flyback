"""Étape 6 : relance de l'établissement vmc front_dcm par le runner (journal
analysé). Le premier calcul a perdu son journal à l'arrêt du lanceur."""
import sys, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gen_etape6 as g6
from ngspice_run import lance
c = next(c for c in g6.cas() if (c["mode"], c["point"], c["sc"]) == ("vmc", "front_dcm", "etab"))
c["cir"].write_text(g6.with_minbreak(c["cir"].read_text(encoding="utf-8")), encoding="utf-8")
import lance_etape6 as l6
l6.gendarme(c)
t0 = time.time()
r = lance(c["cir"], c["dossier"], timeout=4 * 3600, verbose=False)
print(time.strftime("%H:%M:%S"), "FIN" if r["ok"] else "ECHEC", "vmc front_dcm etab en",
      round(time.time() - t0), "s", r.get("diagnostic", ""), flush=True)
