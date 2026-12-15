"""Étape 7 : mesures et figures, avec les scripts de l'étape 6 (correcteurs R2)."""
import cadre7
import figures_etape6 as f6
import mesure_etape6 as m6

if __name__ == "__main__":
    if not (cadre7.ICI / "etape7_resultats.json").exists():
        m6.main()
        (cadre7.ICI / "etape6_resultats.json").replace(cadre7.ICI / "etape7_resultats.json")
    for sc in f6.g6.SCENARIOS:
        f6.figure(sc)
