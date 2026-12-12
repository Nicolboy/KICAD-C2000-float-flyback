"""Tests du banc SANS matériel : analyse du drain sur données synthétiques,
puis chaque défaut injecté doit provoquer son arrêt de sécurité.

    py -3.12 banc/test_banc.py
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
from analyse import analyse_drain, synthese_drain  # noqa: E402

echecs = 0
for d, vout in [(0.03, 25), (0.05, 45.7), (0.075, 63), (0.10, 81.6), (0.125, 103), (0.13, 110)]:
    for retard in (0.0, 120e-9):
        t, v = synthese_drain(100e6, 8192, 100e3, d, 5.0, vout, dt_retard=retard,
                              rng=np.random.default_rng(1))
        r = analyse_drain(t, v, 100e3, d)
        ok = r["ok"] and abs(r["vout"] - vout) < 1.0 and abs(r["ton"] - (d * 1e-5 + retard)) < 30e-9 \
            and abs(r["vin"] - 5.0) < 0.1 and r["v_cond"] < 0.3
        echecs += not ok
        print(f"{'ok ' if ok else 'ÉCHEC'} analyse D={d:.3f} retard={retard * 1e9:.0f} ns : "
              f"VOUT {r.get('vout', float('nan')):.2f}/{vout} V, t_on {r.get('ton', 0) * 1e9:.0f} ns")

ATTENDU = {
    "fb_mort": "lectures incohérentes",
    "surtension": "VOUT",
    "pic_drain": "pic drain",
    "homme_mort_hs": "HOMME MORT INOPÉRANT",
    "sonde_x1": "saturée",
    "vin_bas": "V_prim au repos hors tolérance",
}
procs = {d: subprocess.Popen([sys.executable, str(ICI / "etalonnage.py"), "--simulation", "--defaut", d,
                              "--sans-multimetre", "--stabilisation", "1"],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
         for d in ATTENDU}
ident = subprocess.Popen([sys.executable, str(ICI / "identification.py"), "--simulation", "--sans-balayage",
                          "--sans-multimetre", "--multimetre-j5", "non"],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
regul = subprocess.Popen([sys.executable, str(ICI / "regulation.py"), "--simulation", "--court"],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
# charge fixe déclarée mais absente : le plafond de D doit rester à D_MAX et l'essai s'arrêter à 5 %
absente = subprocess.Popen([sys.executable, str(ICI / "identification.py"), "--simulation", "--defaut",
                            "charge_absente", "--charge-fixe", "50", "--sans-balayage", "--sans-multimetre",
                            "--sans-decharge"],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
regul_ch = subprocess.Popen([sys.executable, str(ICI / "regulation.py"), "--simulation", "--court",
                             "--charge-fixe", "50"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
# étude de rendement : scénario court sans arrêt, puis t_on plafonné avec 50 kΩ (18 kHz doit être sauté)
rend = subprocess.Popen([sys.executable, str(ICI / "rendement.py"), "--simulation", "--court"],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
rend_ch = subprocess.Popen([sys.executable, str(ICI / "rendement.py"), "--simulation", "--charge-fixe", "50",
                            "--sans-a", "--frequences", "18", "--stabilisation", "0.5"],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
for d, p in procs.items():
    out = p.communicate(timeout=300)[0].decode("utf-8", "replace")
    coupe = "PWM COUPÉ" in out or "PWM interdit" in out or "arrêt de sécurité" in out
    # surtension : arrêt de montée à 105 V OU arrêt dur à 120 V, les deux sont acceptables
    ok = p.returncode == 2 and ATTENDU[d] in out and coupe
    if d == "surtension":
        ok = coupe and ("montée arrêtée" in out or ATTENDU[d] in out)
    echecs += not ok
    derniere = [l for l in out.splitlines() if "!!" in l or "montée arrêtée" in l][:1]
    print(f"{'ok ' if ok else 'ÉCHEC'} défaut {d} : {derniere[0] if derniere else out[-300:]}")
# identification en simulation : le faux AD2 a tau = R·C/2, C = 2,00 µF
import json  # noqa: E402
from simulateur import C_SORTIE, R_CHARGE  # noqa: E402
p = ident.communicate(timeout=300)[0].decode("utf-8", "replace")
dossiers = sorted((ICI.parent / "mesures").glob("simulation-identification-*"), key=lambda x: x.stat().st_mtime)
sy = json.loads((dossiers[-1] / "resultats.json").read_text(encoding="utf-8"))["synthese"] if dossiers else {}
ok = ident.returncode == 0 and abs(sy.get("tau_echelons", 0) - R_CHARGE * C_SORTIE / 2) < 0.008 \
    and abs(sy.get("c_depuis_decharge", 0) - 2.0e-6) < 0.1e-6 and abs(sy.get("rapport_tau", 0) - 0.5) < 0.03
echecs += not ok
print(f"{'ok ' if ok else 'ÉCHEC'} identification simulée : tau {sy.get('tau_echelons', 0) * 1e3:.1f} ms, "
      f"C {sy.get('c_depuis_decharge', 0) * 1e6:.2f} µF, rapport {sy.get('rapport_tau', 0):.3f}")
# régulation en simulation : pas d'arrêt, chaque échelon établi, erreur finale < 0,5 V
out = regul.communicate(timeout=300)[0].decode("utf-8", "replace")
dossier_r = next((l.split("Données : ", 1)[1].strip() for l in out.splitlines() if "Données : " in l), None)
perf = json.loads((Path(dossier_r) / "resultats.json").read_text(encoding="utf-8"))["performances"] \
    if dossier_r else []
ok = regul.returncode == 0 and "!!" not in out and len(perf) >= 2 \
    and all(abs(p["erreur_moy_V"]) < 0.5 and p["depassement_pct"] < 10 for p in perf)
echecs += not ok
print(f"{'ok ' if ok else 'ÉCHEC'} régulation simulée : " + ", ".join(
    f"{p['consigne']:.0f} V err {p['erreur_moy_V']:+.2f} V dép {p['depassement_pct']:.1f} %" for p in perf))
out = absente.communicate(timeout=300)[0].decode("utf-8", "replace")
ok = "charge ABSENTE" in out and "charge déclarée non vérifiée" in out and "PWM COUPÉ" in out \
    and "plafond de D porté" not in out
echecs += not ok
print(f"{'ok ' if ok else 'ÉCHEC'} défaut charge_absente : "
      + next((l for l in out.splitlines() if "charge ABSENTE" in l), out[-300:]))
out = regul_ch.communicate(timeout=300)[0].decode("utf-8", "replace")
dossier_ch = next((l.split("Données : ", 1)[1].strip() for l in out.splitlines() if "Données : " in l), None)
res = json.loads((Path(dossier_ch) / "resultats.json").read_text(encoding="utf-8")) if dossier_ch else {}
perf = res.get("performances", [])
ok = regul_ch.returncode == 0 and "!!" not in out and "Charge vérifiée" in out and len(perf) >= 2 \
    and all(abs(p["erreur_moy_V"]) < 0.5 and p["depassement_pct"] < 10 for p in perf)
echecs += not ok
print(f"{'ok ' if ok else 'ÉCHEC'} régulation simulée chargée 50 kohm : " + ", ".join(
    f"{p['consigne']:.0f} V err {p['erreur_moy_V']:+.2f} V dép {p['depassement_pct']:.1f} %" for p in perf))
out = rend.communicate(timeout=300)[0].decode("utf-8", "replace")
dossier_e = next((l.split("Données : ", 1)[1].strip() for l in out.splitlines() if "Données : " in l), None)
res = json.loads((Path(dossier_e) / "resultats.json").read_text(encoding="utf-8")) if dossier_e else {}
pts = res.get("points", [])
ok = rend.returncode == 0 and "!!" not in out and len(pts) == 4 and all(p["tenu"] for p in pts) \
    and len(res.get("repos_mA", [])) == 2
echecs += not ok
print(f"{'ok ' if ok else 'ÉCHEC'} rendement simulé : " + ", ".join(
    f"{p['essai']} {p['f_kHz']:.1f} kHz VOUT {p['vout']:.2f} V" for p in pts))
out = rend_ch.communicate(timeout=300)[0].decode("utf-8", "replace")
ok = rend_ch.returncode == 0 and "18 kHz sauté" in out and "PWM COUPÉ" in out
echecs += not ok
print(f"{'ok ' if ok else 'ÉCHEC'} plafond de t_on : " + next((l for l in out.splitlines() if "kHz sauté" in l), out[-300:]))
# garde-fous de regle_frequence, appelés directement
from securite import ArretSecurite, Banc  # noqa: E402
import securite as S  # noqa: E402
for nom, f_dem, attendu in (("facteur > 2", 40e3, "facteur"), ("hors bornes", 10e3, "hors"),
                            ("avant homme mort", 90e3, "avant le test homme mort")):
    msg = ""
    try:
        with Banc(simulation=True, journal=lambda s: None) as b:
            if nom != "avant homme mort":
                b.test_homme_mort()
                b.rampe_vers(S.D_DEMARRAGE)
            b.regle_frequence(f_dem)
    except ArretSecurite as e:
        msg = str(e)
    ok = attendu in msg
    echecs += not ok
    print(f"{'ok ' if ok else 'ÉCHEC'} regle_frequence {nom} : {msg or 'AUCUN ARRÊT'}")
# vérification de charge sur un rail de 3,3 V : une charge absente doit être détectée
for defaut, attendu in ((None, True), ("charge_absente", False)):
    with Banc(vin_attendu=3.3, simulation=True, defaut=defaut, charge_fixe=50e3, journal=lambda s: None) as b:
        b.test_homme_mort()
        ok = b.verifie_charge() == attendu
    echecs += not ok
    print(f"{'ok ' if ok else 'ÉCHEC'} charge {'absente' if defaut else 'présente'} sur 3,3 V : "
          f"{'refusée' if not attendu else 'acceptée'} attendu")

# arrondi hors 100 kHz : un pas demandé de +PAS_D_MAX ne doit jamais dépasser PAS_D_MAX une fois arrondi
pire = 0.0
with Banc(simulation=True, journal=lambda s: None) as b:
    b.test_homme_mort()
    b.rampe_vers(S.D_DEMARRAGE)
    for _ in range(6):
        b.regle_D(b.d + 0.008 / 2 if b.d + 0.004 < 0.13 else b.d)
    for f in (104.17e3, 95.24e3, 70e3, 49.5e3, 141.4e3):
        while abs(f / b.fsw - 1) > 1e-3:
            b.regle_frequence(b.fsw * min(1.8, f / b.fsw) if f > b.fsw else b.fsw * max(1 / 1.8, f / b.fsw))
        for signe in (1, -1, 1):
            n = b.code_borne(b.d + signe * S.PAS_D_MAX)
            pire = max(pire, abs(b.d_du_code(n) - b.d))
            b.regle_D(b.d_du_code(n))
ok = pire <= S.PAS_D_MAX + 1e-9
echecs += not ok
print(f"{'ok ' if ok else 'ÉCHEC'} pas de D arrondi hors 100 kHz : pire {pire * 100:.3f} % (max {S.PAS_D_MAX * 100:.1f} %)")
print("TOUT EST OK" if not echecs else f"{echecs} ÉCHEC(S)")
sys.exit(1 if echecs else 0)
