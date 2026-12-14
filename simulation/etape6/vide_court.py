"""Étape 6 : scénario « à vide » raccourci, VMC en R1, cas unique validé.

Le scénario « vide » de 20,5 ms coûte en VMC plus de 2 h par cas (pas de
calcul ~7 fois plus cher que les autres scénarios, cause non identifiée).
Les calculs interrompus montrent que vC atteint son maximum vers 6 ms et
n'en redescend plus : D est saturé à 0 et seul le pont de 61 kΩ décharge la
sortie. La fenêtre est donc ramenée à 9 ms, et le mesurande est la crête de
vC, grandeur transitoire (régime déclaré « transitoire »).
"""
import pathlib
import re
import sys

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import lance_etape6 as l6                                 # noqa: E402

FIN = 9e-3
d = ICI / "runs" / "vmc_R1"
cir = d / "vide_court.cir"
fiche = d / "banc_vide_court.toml"
txt = (d / "vide.cir").read_text(encoding="utf-8")
txt, n = re.subn(r"^\.tran 5e-07 \S+ ", f".tran 5e-07 {FIN:.9e} ", txt, flags=re.M)
assert n == 1
cir.write_text(txt, encoding="utf-8")
f = (d / "banc_vide.toml").read_text(encoding="utf-8")
f, n1 = re.subn(r"^fenetre_s = .*$", f"fenetre_s = {FIN:.4e}", f, flags=re.M)
f, n2 = re.subn(r'^regime   = "etabli"', 'regime   = "transitoire"', f, flags=re.M)
assert n1 == 1 and n2 == 1
fiche.write_text(f, encoding="utf-8")
c = dict(mode="vmc", point="R1", sc="vide_court", cir=cir, fiche=fiche, dossier=d)
l6.gendarme(c)
if "--ecrit" in sys.argv:
    raise SystemExit(0)
c, r = l6.run(c)
print(l6.time.strftime("%H:%M:%S"), "FIN" if r["ok"] else "ECHEC", "vmc R1 vide_court en",
      round(r["duree_s"]), "s", r.get("diagnostic", ""), r.get("ipk_max", ""), r.get("vout_max", ""), flush=True)
