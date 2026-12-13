# Étape 3 bis : correcteur réellement échantillonné

Plan : [`doc/plan-simulation-comparaison-regulation.md`](../../doc/plan-simulation-comparaison-regulation.md), §7.

## La question

Les étapes 0 et 3 modélisent le correcteur numérique comme un correcteur
continu suivi d'un retard. Le vrai correcteur, lui, lit la mesure une fois
par période, calcule, et garde sa commande constante jusqu'au calcul
suivant.

**Le modèle continu à retard donne-t-il la même marge de phase que le vrai
correcteur échantillonné ?** Critère du plan : à ±5° près. Sinon, on
abandonne le modèle continu.

## La séquence simulée

Choisie par le concepteur :

1. l'ADC échantillonne la mesure à mi-période, en nT + T/2 ;
2. le correcteur calcule ;
3. la nouvelle commande est chargée au début de la période suivante,
   en (n+1)T, et tenue toute cette période.

La commande part 0,5 T après la mesure, puis elle est tenue pendant une
période, ce qui équivaut en moyenne à 0,5 T de retard de plus. Le modèle
continu de comparaison prend donc **un retard de 1 T**.

## Le banc

C'est celui de l'étape 3 ([`gen_etape3bis.py`](gen_etape3bis.py)), avec
deux changements :

- **Le correcteur est discret.** Les correcteurs VMC et PCMC de l'étape 0,
  réglés en R1, sont discrétisés par Tustin avec précompensation à 2 kHz.
  À 2 kHz, le correcteur discret et le continu ont exactement le même gain
  et la même phase ([`etape3bis_attendu.py`](etape3bis_attendu.py)).
- **Le calcul est fait par des échantillonneurs-bloqueurs** cadencés à
  200 kHz : un condensateur prend la mesure à mi-période, d'autres
  calculent l'état suivant du correcteur, un dernier charge la commande en
  début de période. Le correcteur est écrit pôle par pôle (forme modale),
  pour garder des tensions de l'ordre de la commande.

Le retard continu de la chaîne ne porte plus que l'AMC0311R (3,2 µs).

On mesure le gain de boucle par injection, comme à l'étape 3, en deux
variantes :

- **sur vC**, la tension du condensateur, comme aux étapes 0 et 3 : seul le
  numérique change ;
- **sur vout**, la vraie sortie : s'y ajoutent l'ESR du condensateur et
  l'ondulation à 200 kHz, que l'échantillonnage pourrait replier.

Points : R1 (15 V / 12,6 V, CCM) et R2 (25 V / 5,5 V, DCM).

## Résultats (2026-12-13)

[`lance_etape3bis.py`](lance_etape3bis.py) : gendarme sur les 50 netlists,
témoin en 129 s, puis 49 cas en parallèle en 20 min, sans échec.
Résultats dans `etape3bis_resultats.json`.

| Boucle | MP modèle 1 T | MP mesurée sur vC | MP mesurée sur vout |
|---|---|---|---|
| VMC, R1 | 63,2° | 63,9° (+0,7°) | 65,7° (+2,5°) |
| VMC, R2 | 61,1° | 61,6° (+0,5°) | 61,6° (+0,5°) |
| PCMC, R1 | 62,9° | 63,5° (+0,5°) | 65,2° (+2,3°) |
| PCMC, R2 | 63,6° | 64,1° (+0,5°) | 66,2° (+2,5°) |

**Les huit boucles sont dans la tolérance : le modèle continu à retard de
1 T est gardé.** fc est à 1,5 % près du modèle, le module à 0,15 dB près
point par point.

Ce que disent les chiffres :

- **Sur vC, le correcteur échantillonné et le modèle continu ont la même
  MP à 0,7° près.** Point par point, l'écart de phase monte jusqu'à 1,5° à
  2,8 kHz en VMC R1.
- **Le test ne distingue pas 0,5 T de 1,5 T.** Les modèles à 0,5 T et à
  1,5 T sont à ±1,8° de celui à 1 T (figure 3), donc dans la tolérance eux
  aussi. L'étape valide « un modèle continu à retard », pas la valeur 1 T à
  mieux que ±0,5 T près. Exemple : en VMC R1, la séquence échantillonnée
  donne 63,9°, autant que le banc de l'étape 3 avec un retard continu de
  1,5 T (63,8°).
- **L'excès de phase du VMC en R1 baisse.** Il valait +2,4° à l'étape 3 :
  il tombe à +0,7° quand la commande est échantillonnée et tenue sur la
  période. Cela va dans le sens du suspect de l'étape 3 (l'instant où le
  modulateur prend la commande), sans le prouver. Les trois autres boucles
  ne bougent pas (+0,5°).
- **Sur vout, on gagne jusqu'à 2° de phase** avec l'ESR maximale du banc.
  C'est le zéro de l'ESR, à 74 kHz, que le modèle sur vC ignore.
  Vérification : arctan(f/74 kHz) vaut 1,1 à 2,2° de 1,4 à 2,8 kHz, et
  l'écart mesuré entre vout et vC ne s'en éloigne que de 0,1 à 0,4°. Avec
  une ESR moitié moindre, le gain tombe vers 0,8°. En VMC R2, fc vaut
  95 Hz, ce zéro ne joue plus, et les deux mesures sont égales. En PCMC R2,
  fc est à 2 kHz, et on retrouve les +2°.
- **L'ondulation de vout ne perturbe pas la boucle.** C'est la mesure qui
  le montre : sur vout, on retrouve vC plus le zéro de l'ESR, à 0,4° près.
  L'ondulation de Vout vaut 16 mV crête à crête en R1 et 6 mV en R2. À
  mi-période, Vout est 6,7 mV au-dessus de sa moyenne en R1 (1,6 mV en
  R2). La chaîne de mesure filtre cette valeur, et l'ADC n'en voit
  qu'environ 2,4 mV ramenés sur Vout. L'intégrateur annule cette erreur
  lue, donc Vout moyen se décale d'autant, soit 0,02 %. Le plan visait une ondulation de 30 mV : le
  décalage doublerait, et resterait loin de 1 %.

La séquence numérique se lit sur la figure 2 : l'échantillon (orange) est
pris à mi-période, la commande (vert) change à la période suivante.

### Contrôles

- **Amplitude d'injection ÷2**, près de fc : au plus 0,4 dB et 0,9° d'écart
  (VMC R2). La mesure est dans le domaine linéaire.
- **Pas de calcul de 1 ns** au lieu de 2 ns, en R1 sur vC : au plus 0,04 dB
  et 0,1°.
- **Stationnarité** : les deux moitiés de la fenêtre donnent la même phase
  à 0,2° près.

### Figures

![Gain de boucle, échantillonné contre modèle continu](figures/fig1_bode_echantillonne.png)

![Séquence d'échantillonnage en R1](figures/fig2_echantillonnage.png)

![Écarts de marge de phase](figures/fig3_ecarts_mp.png)

[`figures_etape3bis.py`](figures_etape3bis.py) les trace.

### Réserves

- **Vallée de courant à zéro en PCMC R1** à 2,8 kHz, et presque à
  2,4 kHz (2 mA sur vC) : c'est le « mode FAUX » du JSON, comme à
  l'étape 3. Ces deux points n'ont pas de contrôle d'amplitude. La MP de
  PCMC R1 repose sur le point à 2 kHz, où la vallée reste à 0,14 A et où
  le contrôle ÷2 ne change rien.
- **En PCMC R2**, la vallée monte brièvement à 49 mA (vC) et 28 mA (vout)
  à 2,9 kHz : brève excursion en CCM, hors de l'encadrement de fc, que le
  drapeau `mode_verifie` ne voit pas.
- **Consigne PCMC filtrée en continu** (RC-RC à 15 kHz), sans le PWM qui la
  produit sur la carte : pour l'étape 4.
- **Correcteurs réglés en R1 seulement**, aux points R1 et R2 ; L et C
  nominaux, ESR maximale ; k = 1 (POSÉ).
- **Gendarme** : sa règle D5 lit la fenêtre sur l'enregistrement (650 µs),
  alors que la mesure se fait par les intégrateurs, sur au moins 5 ms.
- **Journal** `lance_etape3bis.log` local, non versionné.
