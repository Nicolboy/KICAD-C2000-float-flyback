# Étape 3 : boucles externes

Plan : [`doc/plan-simulation-comparaison-regulation.md`](../../doc/plan-simulation-comparaison-regulation.md), §7.

## Ce que l'étape valide

Le gain de boucle L(f) calculé à l'étape 0, avec un modèle échantillonné
exact du procédé et des chaînes continues, contre le même gain mesuré par
injection sur le circuit commuté. Tolérances du plan : fc à ±10 %, MP à ±5°.

Boucles : les correcteurs VMC (type III) et PCMC (PI) réglés en R1, chacun
aux points R1 (15 V / 12,6 V, CCM), R2 (25 V / 5,5 V, DCM) et coin
(11 V / 12,6 V, CCM, D > 0,5). Retard numérique 1,5 T, RC-RC de consigne à
15 kHz, comme au réglage.

## Le banc

[`gen_etape3.py`](gen_etape3.py), valeurs attendues dans
[`etape3_attendu.py`](etape3_attendu.py).

- **Puissance :** circuit de l'étape 0, commuté. Interrupteur R_on 1 mΩ et
  diode N = 0,01 de l'étape 1, Rp 30 mΩ, Rs 20 mΩ, Cout 660 µF et ESR
  maximale, charge 8,4 Ω, Vin raide, k = 1.
- **Retour :** comme `h_mesure` de l'étape 0, sur la tension de Cout vC
  (prémisse de l'étape 0) : K_FB, pôles du diviseur, de l'AMC0311R et du RC,
  puis l'écart à la consigne, retardé de 3,2 + 7,5 µs par une ligne de
  transmission sans perte.
- **Correcteurs :** ceux de l'étape 0, en éléments continus (intégrateur,
  avance-retard). Tous les états partent du régime établi de l'étape 0.
- **Modulateurs :** en VMC, la commande est comparée à une dent de scie
  (échantillonnage naturel, front arrière). En PCMC, c'est la chaîne de
  l'étape 2 (comparateur, bascule, retard de 124 ns, D_max 0,75), avec en
  plus le blanking de 200 ns et la rampe linéaire de 0,63 A/µs.
- **Injection en série :** x = y + v_inj, où y est l'écart retardé et x
  l'entrée du correcteur. On a alors

$$\Large L(f) = -\frac{Y(f)}{X(f)}$$

- **Fréquences :** cinq par boucle, de 0,7 à 1,4 fc, toutes sous-multiples
  entiers de fsw. La fenêtre de mesure couvre un nombre entier de périodes
  d'injection, donc aussi de découpage, et l'ondulation ne fuit pas dans la
  projection.
- **Amplitude :** 0,5 % de Vout. À 2 kHz, le PCMC a peu de gain : 0,5 % de
  vC demande déjà ±0,9 A de consigne.
- **Projection :** X et Y sont intégrés dans ngspice, par des sources B dans
  des condensateurs de 1 F, sur toute la fenêtre et sur sa première moitié.
  La fenêtre dure au moins 5 ms, après 10 ms d'établissement (16 ms pour le
  VMC en DCM).
- **Lecture :** fc est interpolée en log|L|/log f entre les deux fréquences
  qui encadrent |L| = 1, et MP par la phase à fc.

## Résultats (2026-12-13)

[`lance_etape3.py`](lance_etape3.py) :
- gendarme sur les 48 netlists ;
- témoin (PCMC en R1 à 2 kHz, 142 s ; |L| 0,00 dB pour 0,00 attendu,
  phase −118,2° pour −118,9°) ;
- lot de 47 cas en parallèle, en 28 min.

Résultats dans `etape3_resultats.json`. La première exécution a planté à
l'écriture du JSON (booléen numpy) ; le dépouillement a été refait sur les
mêmes `.raw` par `lance_etape3.py --mesure` (durées à `null` dans le JSON ;
journaux locaux, non versionnés).

| Boucle | fc étape 0 | fc mesurée | MP étape 0 | MP mesurée |
|---|---|---|---|---|
| VMC, R1 | 1 994 Hz | 1 988 Hz (−0,3 %) | 61,4° | 63,8° (+2,4°) |
| VMC, R2 (DCM) | 94,3 Hz | 94,4 Hz (+0,1 %) | 61,0° | 61,5° (+0,5°) |
| VMC, coin | 1 584 Hz | 1 586 Hz (+0,1 %) | 62,5° | 65,4° (+2,9°) |
| PCMC, R1 | 1 994 Hz | 2 000 Hz (+0,3 %) | 61,2° | 61,8° (+0,7°) |
| PCMC, R2 (DCM) | 2 040 Hz | 2 027 Hz (−0,7 %) | 61,8° | 62,3° (+0,5°) |
| PCMC, coin | 1 711 Hz | 1 713 Hz (+0,2 %) | 64,5° | 65,2° (+0,7°) |

**Les six boucles sont conformes.** fc est à 0,7 % près au plus, contre
±10 %, et MP à 2,9° près au plus, contre ±5°. Point par point, le module
mesuré est à 0,1 dB près de celui de l'étape 0, sauf à 1,4 kHz en VMC R1
(−0,44 dB, près du pic de résonance LC).

- **PCMC :** la phase mesurée dépasse celle du modèle de 0,2 à 1,0°.
- **VMC en CCM :** elle la dépasse de 2,3 à 3,6°, et l'écart est plus grand
  près de la résonance. La cause n'est pas isolée. L'étape 0 signalait
  déjà, sans pouvoir le vérifier, un écart de 2 à 4° entre son modèle
  échantillonné et le modèle moyen. L'instant où le modulateur prend la
  commande (début de cycle dans le modèle, croisement de la dent de scie
  dans le circuit) est un suspect plausible par le signe. Il colle mal par
  la forme : un retard croîtrait avec f, or l'écart décroît (de 3,4 à 2,3°
  entre 1,4 et 2,8 kHz en R1). La cause n'est pas isolée. Le firmware prévu
  module en numérique (HRPWM), plus près du modèle de l'étape 0 que de la
  dent de scie du banc : l'écart vaut pour le banc, et ne se transpose pas
  au montage avant l'étape 3 bis (commande échantillonnée et bloquée en
  début de cycle).
- **Interpolation :** la même interpolation, appliquée au L de l'étape 0
  aux mêmes fréquences, retrouve fc à 0,7 % près et MP à 0,1° près. Les
  écarts du tableau sont donc ceux de la simulation, pas de la lecture.

### Contrôles

- **Stationnarité :** sur les deux moitiés de la fenêtre, L concorde à
  0,02 dB et 0,1° près.
- **Pas de 1 ns** au voisinage de fc : L change d'au plus 0,06 dB et 0,5°.
- **Amplitude ×0,5,** à la fréquence la plus proche de fc seulement : au
  plus 0,1 dB et 0,4° d'écart, sauf en VMC R2 (0,3 dB et 0,9°, au plus
  faible rapport signal sur bruit). Au voisinage de fc, fc et MP sont donc
  mesurées dans le domaine linéaire, avec une marge d'environ ×2 en VMC R1
  (vallée minimale 0,61 A à ×0,5, 0,14 A au nominal, 0 à ×2).
- **Amplitude ×2 (1 % de Vout) :** −2,0 dB et +12,5° en VMC R1. Le courant
  de vallée y descend à 0 : la boucle passe en DCM sur une partie de chaque
  période d'injection, et le VMC, dont le procédé change de nature entre
  CCM et DCM, sort du domaine linéaire. Le PCMC y est peu sensible : en R1
  et au coin, la vallée touche aussi 0, pour −0,6 dB et 0,0 dB d'écart. Le
  VMC au coin, où la vallée reste au-dessus de 0,12 A, ne bouge pas.
- **Mode :** sous l'injection nominale, la vallée oscille déjà de 0,1 à
  2 A en R1, autour de 1,06 A. En PCMC R1, à 2,4 et 2,8 kHz, elle effleure
  0 : c'est le « mode FAUX » du JSON. Ces deux points restent alignés sur
  leurs voisins (−0,01 et −0,07 dB, +0,9 et +1,0°), mais n'ont pas de
  contrôle d'amplitude. En R2, le courant s'annule à chaque période, sauf
  en PCMC à 2,4 et 2,9 kHz, où la vallée monte par moments à 19 et 68 mA
  (brèves excursions en CCM, que le drapeau `mode_verifie` ne détecte pas :
  il ne teste que la vallée minimale). Ces points sont hors de
  l'encadrement de fc (1,7 à 2,0 kHz). Le contrôle de mode ne porte que sur
  les 650 µs enregistrées, moins d'une période d'injection aux plus basses
  fréquences.

### Figures

![Gain de boucle, modèle contre mesure](figures/fig1_bode_boucles.png)

![Injection en R1, 2 kHz](figures/fig2_injection_temps.png)

![Écarts à l'étape 0](figures/fig3_ecarts.png)

[`figures_etape3.py`](figures_etape3.py) les trace.

### Réserves

- **Chaîne continue.** Le correcteur et le retard numérique de 1,5 T sont
  continus, comme à l'étape 0 : l'étape 3 valide le procédé échantillonné
  et sa mise en boucle, pas le correcteur numérique réel (étape 3 bis).
- **Grandeur mesurée.** C'est vC, pas vout. Le zéro d'ESR et l'ondulation
  repliée par l'échantillonnage n'entrent pas dans la boucle.
- **Valeurs nominales.** Ni L, ni C, ni l'ESR ne sont balayés. La rampe
  est linéaire. k = 1 et le retard numérique de 1,5 T sont POSÉS.
- **Domaine linéaire étroit en R1.** Au-delà d'environ 0,5 % de Vout à
  2 kHz, la boucle quitte la CCM. C'est une propriété du point, à garder
  pour l'étape 5 (réponses aux échelons).
- **Correcteurs réglés en R2.** Ils ne sont pas simulés ici : ils ne
  changent que le correcteur, sur des procédés déjà validés par cette
  étape.
- **Gendarme.** Sa règle D5 lit la fenêtre sur l'enregistrement (`.tran`
  tstart), alors que la mesure se fait par les intégrateurs, sur au moins
  5 ms, soit environ 25 τ, après 10 ms d'établissement. Les cas de base
  enregistrent 650 µs, plus de 3·L/R_boucle (585 µs) : la règle est
  satisfaite par l'enregistrement, pas par la mesure. La preuve de régime
  établi est la stationnarité des deux moitiés. Le gendarme devrait lire
  `fenetre_s` de la fiche quand la mesure se fait par intégrateurs.
- **Valeurs non tracées.** Cout, ESR, Rp et Rs ne figurent pas dans la
  provenance des fiches. C'est sans effet sur l'accord entre le modèle et
  le banc, qui partagent ces valeurs, mais les marges absolues restent à
  étayer avant l'étape 4.
