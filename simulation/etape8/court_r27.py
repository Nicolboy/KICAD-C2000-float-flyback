"""Court-circuit selon R27 et l'inductance du shunt, aux cas défavorables de court.py. python court_r27.py [mesure] [cas...]
Un filtre plus lent que L / R19 lit trop bas : le défaut se verrouille plus tard. Résultats dans runs/court_r27, court.json n'est pas touché."""
import sys; mode = sys.argv[1:]; sys.argv = sys.argv[:1] + mode
import court as C
C.d = C.ICI / "runs/court_r27"; C.d.mkdir(parents=True, exist_ok=True); C.ICI = C.d; C.chrono.calcul = lambda *a: None
B, H, D = dict(C.CAS), "25V_bride_seuil_haut", "demarre_25V_pire"
C.CAS = {k: {**B[k], "r27": 1800} for k in (H, "15V_bride_seuil_haut", "11V_bride_seuil_bas", D)}
C.CAS |= {"470_0n5_" + H: {**B[H], "r27": 470}, "470_0nH_" + H: {**B[H], "r27": 470, "lsh": 0}, "470_0n5_" + D: {**B[D], "r27": 470}, "1k8_2nH_" + H: {**B[H], "r27": 1800, "lsh": 2e-9}}
C.FIN = {k: 40e-6 if D in k else 110e-6 if H in k else 140e-6 for k in C.CAS}
if __name__ == "__main__":
    if "mesure" not in mode: C.main()
    C.mesure()
