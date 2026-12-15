"""Étape 7 : la grille de l'étape 6, correcteurs réglés en R2.

Réutilise tel quel le banc et les scripts de l'étape 6 (gen, lance, mesure,
figures, vide_partiel, garde_blocage) : ce module les importe, ajoute les
correcteurs réglés en R2 (étape 0, discrétisés comme à l'étape 3 bis : Tustin
précompensé à 2 kHz, forme modale) et redirige tous les chemins vers
etape7/. Rien d'autre ne change : même banc, mêmes ajouts posés, mêmes
scénarios, mêmes fenêtres.

Importer ce module AVANT d'appeler quoi que ce soit des scripts de l'étape 6.
"""
import json
import math
import pathlib
import sys

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
E6 = ICI.parent / "etape6"
sys.path.insert(0, str(E6))

import gen_etape6 as g6            # noqa: E402
import lance_etape6 as l6          # noqa: E402
import mesure_etape6 as m6         # noqa: E402
import figures_etape6 as f6        # noqa: E402
import vide_partiel as vp          # noqa: E402

E3B = g6.e3b
COR0 = json.loads((ICI.parent / "etape0" / "etape0_pcmc_correcteurs.json")
                  .read_text(encoding="utf-8"))["correcteurs"]

DISCRET = {}
for nc in ("vmc_R2", "pcmc_R2"):
    c = COR0[nc]
    num, den = E3B.continu(nc, c)
    numd, dend, A, B, C, D = E3B.discret(num, den)
    z = np.exp(2j * math.pi * E3B.F_PREWARP * g6.T)
    hd = np.polyval(numd, z) / np.polyval(dend, z)
    hc = np.polyval(num, 2j * math.pi * E3B.F_PREWARP) / np.polyval(den, 2j * math.pi * E3B.F_PREWARP)
    hm = sum(B[i] / (z - A[i, i]) for i in range(len(B))) + D
    assert abs(hm / hd - 1) < 1e-9, (nc, hm, hd)
    DISCRET[nc] = dict(num_s=list(map(float, num)), den_s=list(map(float, den)),
                       num_z=list(map(float, numd)), den_z=list(map(float, dend)),
                       A=A.tolist(), B=B.tolist(), C=C.tolist(), D=D,
                       ecart_2kHz_db=float(20 * math.log10(abs(hd / hc))),
                       ecart_2kHz_deg=float(math.degrees(np.angle(hd / hc))))
    g6.A["correcteurs"][nc] = DISCRET[nc]          # forme discrète (netlist)
    g6.g3.ATT["correcteurs"][nc] = c                # forme continue (valeur attendue)

g6.REGLAGE = "R2"
g6.ETAPE = "7"
for m in (g6, l6, m6, f6, vp):
    m.ICI = ICI
