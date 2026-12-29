"""R27 adaptée à l'inductance du shunt : R27 x (C47 + D5) = L / R19 annule la surtension inductive. python shunt_r27.py [temoin | mesure]
Mêmes cas et mêmes mesures que pic.py, au pire point (25 V, 6,3 V / 3 A). Résultats dans runs/r27, pic.json n'est pas touché."""
import sys; mode = sys.argv[1:]; sys.argv = sys.argv[:1]
import pic as P
P.d = P.ICI / "runs/r27"; P.d.mkdir(parents=True, exist_ok=True); P.ICI = P.d; P.chrono.calcul = lambda *a: None
p, s = P.P25, P.SN
P.CAS = {"2nH_1k8": {**p, "lsh": 2e-9, "r27": 1800}, "2nH_1k8_amorti": {**p, **s, "lsh": 2e-9, "r27": 1800}, "2nH_220_amorti": {**p, **s, "lsh": 2e-9},
         "5nH_4k7_amorti": {**p, **s, "lsh": 5e-9, "r27": 4700}, "5nH_4k7": {**p, "lsh": 5e-9, "r27": 4700}, "5nH_220_amorti": {**p, **s, "lsh": 5e-9},
         "0n5_1k8_amorti": {**p, **s, "r27": 1800}, "1nH_470_amorti": {**p, **s, "lsh": 1e-9, "r27": 470}, "1nH_470": {**p, "lsh": 1e-9, "r27": 470}, "2nH_1k8_amorti_11V": {**P.V11, **s, "lsh": 2e-9, "r27": 1800}}
P.CHOIX = ["2nH_1k8_amorti"] if "temoin" in mode else [k for k in P.CAS if not (P.d / f"{k}.raw").exists()]      # ne recalcule pas un cas déjà fait
if "temoin" in mode: P.CAS = {k: P.CAS[k] for k in P.CHOIX}
if __name__ == "__main__":
    if "mesure" not in mode: P.main()
    P.mesure()
