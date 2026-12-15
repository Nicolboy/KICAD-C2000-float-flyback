"""Étape 7 : garde contre le blocage de ngspice (celle de l'étape 6, sur etape7/runs)."""
import cadre7
import garde_blocage as gb

gb.RUNS = cadre7.ICI / "runs"

if __name__ == "__main__":
    gb.main()
