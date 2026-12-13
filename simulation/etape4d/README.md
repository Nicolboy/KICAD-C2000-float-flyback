# Étape 4d : ESR de Cout à 0,5×

Plan : [`doc/plan-simulation-comparaison-regulation.md`](../../doc/plan-simulation-comparaison-regulation.md), §7, étape 4 (« ESR à 0,5× et 1× »).

## La question

Les deux condensateurs de sortie (16SVPG330M) ont une ESR de 6,5 mΩ **au
plus** chacun, soit 3,25 mΩ à deux. Toutes les étapes précédentes ont pris
cette valeur maximale. Une pièce réelle peut avoir moitié moins (borne basse
POSÉE par le plan). **Le gain de boucle change-t-il ?**

## Le banc

Celui de la 4a en boucle fermée ([`boucle_etape4d.py`](boucle_etape4d.py)) :
étape 3 (correcteurs analogiques, point R1) + C_nœud 2 nF, clamp SMCJ43A et
fuite. Seule l'ESR change : 3,25 → 1,625 mΩ. La référence est la mesure
de 4a, sur la même netlist, aux mêmes fréquences d'injection : 143, 200,
1 400 et 2 000 Hz en VMC (autour de fc et à 1,4 et 2 kHz), 1 400 à
2 400 Hz en PCMC (autour de fc).

## La valeur attendue

Le rapport L(ESR/2)/L(ESR) du modèle de l'étape 0.

La boucle mesure vC, la tension du condensateur, et non Vout. Le zéro
d'ESR (74 kHz, puis 148 kHz) n'y apparaît donc pas. L'ESR n'agit que par
l'amortissement du filtre de sortie, et l'effet attendu est minuscule :

| Boucle | 143 Hz | 1,4 kHz | 2 kHz |
|---|---|---|---|
| VMC | 0,00 dB, +0,1° | +0,10 dB, −0,9° | +0,03 dB, −0,5° |
| PCMC | — | +0,01 dB, 0,0° | +0,01 dB, 0,0° |

En VMC, la boucle coupe près du double pôle du filtre de sortie, là où
l'ESR amortit. La 4a a montré que le banc a des pertes en plus (la fuite,
équivalente à environ 0,55 Ω). Un second attendu les ajoute : le pôle est
alors déjà amorti, et l'effet de l'ESR tombe à +0,03 dB et 0,0° à 1,4 kHz.

Tolérance : ±0,1 dB et ±0,5°, la stationnarité mesurée en 4a. La mesure
différentielle est en fait plus fine : ses points VMC se dispersent de
0,025 dB.

## Résultats (2026-12-14)

8 netlists, gendarme sans refus, témoin en 239 s, lot de 7 cas en 1 038 s.

![ESR](figures/fig1_esr.png)

| Boucle | f | Écart mesuré | Attendu (sans pertes ; avec pertes) |
|---|---|---|---|
| VMC | 143 Hz | −0,12 dB, +0,15° | 0,00 dB, +0,10° ; +0,01 dB, +0,09° |
| VMC | 200 Hz | −0,12 dB, +0,15° | 0,00 dB, +0,15° ; +0,01 dB, +0,10° |
| VMC | 1,4 kHz | −0,14 dB, 0,00° | +0,10 dB, −0,86° ; +0,03 dB, −0,02° |
| VMC | 2 kHz | −0,13 dB, +0,11° | +0,03 dB, −0,51° ; +0,03 dB, −0,04° |
| PCMC | 1,4 kHz | +0,007 dB, 0,00° | +0,006 dB, 0,00° |
| PCMC | 1,7 kHz | +0,004 dB, 0,00° | +0,006 dB, 0,00° |
| PCMC | 2 kHz | +0,007 dB, 0,00° | +0,006 dB, 0,00° |
| PCMC | 2,4 kHz | +0,005 dB, 0,00° | +0,006 dB, 0,00° |

**PCMC : conforme**, au millième de dB. La boucle de courant rend le
procédé insensible au filtre de sortie.

**VMC : hors tolérance, de peu.** La phase suit le modèle avec pertes à
0,15° près. Le gain, lui, baisse de 0,12 à 0,14 dB à toutes les
fréquences, alors que les deux modèles prévoient 0 à +0,03 dB. Le point de
fonctionnement n'a pas bougé : rapport cyclique à 0,007 point près
(0,47), vC à 0,2 mV près.

### Contrôle : l'effet passe-t-il par la fuite ?

Le même changement d'ESR sur le banc « C_nœud seul » de 4a (k = 1, sans
fuite) :

| f | Écart mesuré | Modèle sans pertes |
|---|---|---|
| 143 Hz | +0,002 dB, +0,10° | +0,001 dB, +0,10° |
| 2 kHz | +0,035 dB, −0,47° | +0,028 dB, −0,51° |

**Sans fuite, la mesure tombe sur le modèle.** L'effet n'apparaît donc
qu'avec la fuite, et avec le clamp, qui ne conduit qu'avec elle (4a).

Hypothèse, plausible mais non testée, et dont le signe n'avait pas été
prédit : la 4a a proposé que la résonance C_nœud / fuite (5,6 MHz)
agisse sur le VMC comme une résistance de pertes. L'ESR est en série dans
le chemin du secondaire et participe à l'amortissement de cette résonance
(environ 6 % de la résistance série, voir la limite plus bas). La diviser
par deux changerait ces pertes, et donc le gain du VMC. Le modèle de
l'étape 0 ne contient pas ce mécanisme.

## Conclusion

- **PCMC** : l'ESR est sans effet (0,007 dB).
- **VMC** : −0,13 dB (−1,5 %), qui n'existe qu'avec la fuite, sans
  changement de phase. Près de fc, |L| perd environ 0,04 dB par Hz : fc
  baisse d'environ 3 Hz (2 %, de 145 à environ 142 Hz), la marge de phase
  ne bouge pas. La fc du VMC est de toute façon mal conditionnée (4a).
  C'est très loin des 6 dB d'écart de la 4a entre le banc et le modèle
  sans pertes.
- Le choix entre ESR maximale et ESR moitié ne change aucune conclusion
  des étapes précédentes.

Limite : la résonance C_nœud / fuite n'a, dans ce banc, que les résistances
série comme amortissement : Z = √(0,4 µH / 2 nF) ≈ 14 Ω contre
Rp + Rs + ESR ≈ 48 + 3 mΩ, soit Q ≈ 280. Son amortissement réel (pertes fer,
diode, Q2) reste à l'étape 5. C'est lui qui fixe la sensibilité à l'ESR
trouvée ici.

## Fichiers

| Fichier | Rôle |
|---|---|
| `boucle_etape4d.py` | bancs, attendus, mesures, contrôle `--controle`, `etape4d_resultats.json` |
| `figures_etape4d.py`, `figures/` | figure |
| `banc_esr_*.toml` | fiches du gendarme |
