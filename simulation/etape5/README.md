# Étape 5 : modèles constructeur, quelques points

Plan : [`doc/plan-simulation-comparaison-regulation.md`](../../doc/plan-simulation-comparaison-regulation.md), §7, étape 5.

## La question

Jusqu'à l'étape 4, les semi-conducteurs du flyback sont idéaux. On les
remplace par les vrais composants de la carte, un à la fois, aux 4 points
de l'étape 4 (R1, R2, par_11V_6V3, ser_25V_12V6), en boucle ouverte.

**Les résultats de l'étape 4 tiennent-ils ?** Critères du plan :

- Ipk à 5 % de l'étape 4 ;
- Vds crête comparé aux enveloppes existantes (`results/envelope_18w9_*.csv`).

## La méthode

Une fonction de la carte par sous-étape, chacune comparée à la précédente
et à une valeur attendue calculée à part :

| sous-étape | ce qui change | script |
|---|---|---|
| 5a | moteur : LTspice à la place de ngspice, même netlist | [`lance_5a.py`](lance_5a.py) |
| 5b | côté primaire, trois éléments ensemble : Q1 = IPD050N10N5 (Infineon), son pilote réel (UCC27517 + R11), écrêteur SMCJ43A avec sa capacité ; la capacité de nœud posée des étapes 0-4 est retirée | [`lance_5b.py`](lance_5b.py) |
| 5c | côté secondaire, ensemble : Q2 + D4 (SMCJ54A), redresseur passé côté bas comme sur la carte, diode idéale | [`lance_5c.py`](lance_5c.py) `--variante diode` |
| 5d | transformateur en schéma en T (fuites explicites), puis pertes fer : deux runs séparés | [`lance_5d.py`](lance_5d.py) |

En 5b et 5c, plusieurs éléments changent à la fois : l'effet de chacun
n'est séparé que pour l'amortissement de la résonance (voir 5b).

Les valeurs des fiches sont lues sur image (`composants-datasheets/evidence/`)
et rassemblées par [`etape5_attendu.py`](etape5_attendu.py).

**Moteur : LTspice.** Le modèle Infineon ne tourne pas sous ngspice en
transitoire (pas de temps qui s'effondre dans son réseau de grille), et
l'intégration de Gear, qui le ferait passer, amortit justement la
résonance qu'on mesure.

**Ipk « rampe ».** Avec Q2 et D4 au secondaire, une résonance s'ajoute à
l'allumage de Q1 (±1 A). Le maximum brut de i(L1) la mesure, elle, et non
le courant crête. On ajuste donc une droite sur i(L1) pendant la conduction
de Q1 et on la lit à la coupure. La même mesure est refaite sur les
résultats de l'étape 4.

## Résultats

### 5a : changement de moteur

Même netlist, LTspice contre ngspice : **écart ≤ 0,08 %** aux 4 points
(Ipk, Vout, écrêteur, Vds crête, fréquence de fuite). Les étapes suivantes
partent donc sans biais de moteur.

### 5b : Q1 et écrêteur réels

| point | Ipk / étape 4 | f de fuite | attendue : fiche / modèle | Vds Q1 crête / étape 4 | facteur Q (étape 4) |
|---|---|---|---|---|---|
| R1 | −2,9 % | 6,94 MHz | 6,36 / 7,01 MHz | 52,9 V (51,9) | 53 (270) |
| R2 | **−6,4 %** | 7,20 MHz | 6,58 / 7,26 MHz | 49,8 V (49,3) | 55 (non mesurable) |
| par | +0,3 % | 5,94 MHz | 5,68 / 6,05 MHz | 53,6 V (52,2) | 45 (271) |
| ser | −2,4 % | 7,65 MHz | 7,16 / 7,68 MHz | 53,1 V (52,2) | 57 (261) |

![Vds de Q1, étape 5b](figures/5b_vds.png)

- **La fréquence de la résonance de fuite est 5 à 10 % au-dessus de
  l'attendu calculé avec les fiches**, et à 1-2 % de celui calculé avec le
  modèle Infineon. L'écart vient du modèle : sa capacité de sortie est 16 à
  25 % sous la fiche entre 20 et 40 V, la zone où la résonance se joue
  ([`controle_modele_q.py`](controle_modele_q.py), `resultats_5b0.json`).
- **La résonance s'amortit environ 5 fois plus vite** (Q de 45 à 57,
  contre 260 à 270 à l'étape 4). À l'étape 4, l'amplitude ne décroît que de
  13 à 17 % dans la fenêtre : ces Q sont extrapolés, recoupés par le
  calcul $Z_0/R \approx 280$. À R2 elle ne décroît pas du tout, et le Q de
  l'étape 4 n'est pas mesurable. Deux résistances en série avec des
  capacités du nœud expliquent l'amortissement : 0,7 Ω dans le modèle
  Infineon, en série avec la diode de structure, qui porte l'essentiel de
  la capacité de sortie, et 1 Ω en série avec la capacité du SMCJ43A. Le
  calcul à la main donne 54, la simulation 52 :

$$\Large \frac{1}{Q} = Z_0 \sum_i (\omega C_i)^2 R_i + \frac{1}{Q_{4}}$$

- **R2 sort à −6,4 % sur Ipk.** Le temps de conduction est court à R2
  (763 ns) : les 20 ns de charge de la grille en retirent 2,6 %, et l'état
  de la vallée au moment de l'allumage, en conduction discontinue, fait le
  reste. C'est un effet du circuit, pas un défaut du banc.

### 5c : secondaire réel

Q2 (IPD050N10N5) côté bas comme sur la carte, D4 (SMCJ54A) entre son drain
et sa source. **Le redresseur synchrone est représenté par une diode
idéale** (chute 50 mV, la consigne de régulation de l'UCC24612, et 5 mΩ) ;
Q2 reste en place, grille à 0 V, pour garder sa capacité dans la résonance.
Voir « Limites » pour la raison.

| point | Ipk / étape 4 | Vout (étape 4) | Vds Q2 crête (limite D4) | pertes D4 |
|---|---|---|---|---|
| R1 | −2,8 % | 12,19 V (12,39) | 62,5 V (62,3) | 199 mW |
| R2 | +4,2 % | 5,72 V (5,67) | 55,4 V (60,5) | 10 mW |
| par | +2,2 % | 5,83 V (5,66) | 45,1 V (60,8) | 18 mW |
| ser | −2,1 % | 12,45 V (12,48) | 64,5 V (64,3) | 689 mW |

La limite de D4 est sa tension de claquage plus la chute dans sa
résistance au courant crête : $V_{BR} + R_S \cdot I_{D4}$.

![Secondaire, étape 5c](figures/5c_diode.png)

- **Ipk reste à 5 % de l'étape 4** aux 4 points.
- **D4 tient Q2 à 65 V au plus.** Avec le créneau idéal des enveloppes et
  D4 (`resultats_5c_ideal.json`), Vds Q2 monte aussi à 65 V à ser ; les
  enveloppes, calculées sans D4, montaient à 107 V. C'est donc bien D4 qui
  coupe la crête.
- **Pendant que Q1 conduit, le secondaire résonne** : la capacité de Q2 et
  celle de D4 oscillent avec la fuite. C'est ce courant qui passe en
  négatif sur la figure ; la diode, elle, ne conduit jamais en inverse.
- **Le créneau idéal des enveloppes est trompeur en conduction
  discontinue** (courbe bleue, R2) : en laissant Q2 passant après le zéro
  de courant, il crée un courant inverse et fait passer R2 en conduction
  continue (Ipk −12 %, Vout 4,83 V au lieu de 5,72 V).
- **D4 dissipe 0,69 W au plus** (ser), pour 5,0 W admis en continu à
  75 °C de broche (fiche Bourns, p.1) : marge ×7.

### 5d : fuites explicites, puis pertes fer

**Schéma en T.** Le transformateur couplé (10 µH, k = 0,9798) est remplacé
par 0,202 µH de fuite de chaque côté et 9,798 µH de magnétisante parfaitement
couplée. C'est le même composant écrit autrement : **écart ≤ 0,11 % sur
Vout, Ipk et Vds** aux 4 points (0,2 % sur le courant secondaire minimal,
0,5 % sur les pertes de D4, sous leur imprécision de calcul). Ce schéma
permet d'accrocher les pertes fer au bon endroit.

**Pertes fer.** Le calculateur Coilcraft (résultats fournis par le
concepteur) se comporte, à 1 % près, comme une résistance de 477 Ω en
parallèle sur la magnétisante, sous la forme d'onde qu'il suppose : une
tension carrée symétrique, sans tenir compte du rapport cyclique ni de la
conduction discontinue ([`pertes_fer.py`](pertes_fer.py)) :

| point | pertes fer simulées (Coilcraft) | Vout / sans pertes | Ipk / étape 4 | Vds Q1 | Vds Q2 |
|---|---|---|---|---|---|
| R1 | 422 mW (398) | +0,2 % | −1,4 % | 52,2 V | 62,4 V |
| R2 | 265 mW (122) | −1,2 % | +5,5 % | 41,1 V | 54,1 V |
| par | 185 mW (139) | −0,4 % | +2,3 % | 52,5 V | 44,6 V |
| ser | 658 mW (597) | 0,0 % | −0,6 % | 51,9 V | 64,4 V |

![Étape 5d](figures/5d.png)

- **L'effet sur Vout et Ipk est faible** : Vout bouge de 1,2 % au plus. Les
  pertes de D4 baissent de 7 à 18 % (R1, R2, par), et Vds Q1 de R2 de
  10 % (45,6 → 41,1 V) : la résistance amortit aussi la résonance de fuite,
  ce qui n'est pas acquis (voir « Limites »).
- **La résistance et le calculateur divergent** quand la forme d'onde
  s'éloigne du carré symétrique : ×2,2 à R2 (rapport cyclique 0,15,
  conduction discontinue), +33 % à par. Aucun des deux n'est une
  référence : le calculateur est hors de son domaine à R2, et les vraies
  pertes peuvent aussi bien être plus fortes.
- **À R2, Ipk dépend de cette hypothèse** : +4,2 % sans pertes fer, +5,5 %
  avec Rfe. Ce sont deux hypothèses, pas un encadrement.

### Comparaison aux enveloppes

Deux points sont communs avec les enveloppes à 18,9 W (nos points sont à
16-18 W) :

| point | Vds Q1 : enveloppe / 5d | Vds Q2 : enveloppe sync / 5d |
|---|---|---|
| 11V_6V3 / par | 55,5 / 52,5 V | 57,4 / 44,6 V |
| 25V_12V6 / ser | 51,9 / 51,9 V | 107,2 / 64,4 V |

Vds Q1 concorde : l'écrêteur SMCJ43A est dans les deux. À ser, Vds Q2
ne monte plus à 107 V parce que D4 est dans le banc (voir 5c). À par, D4
ne conduit pas (45 V, sous ses 60 V) : l'écart 57 → 45 V vient des autres
différences (redresseur, puissance), pas de D4. Avec une diode Schottky au
lieu du redresseur synchrone, les enveloppes donnent 18,9 et 43,0 V.

## Conclusion

Avec le redresseur représenté par une diode idéale de 50 mV, en boucle
ouverte :

- **Ipk tient à 5 % de l'étape 4 à R1, par et ser** (écart ≤ 2,9 %).
- **À R2, Ipk n'est pas déterminé à 5 % près** : −6,4 % en 5b, +4,2 % en
  5c, +5,5 % en 5d avec pertes fer. Le temps de conduction court (763 ns)
  rend Ipk sensible aux détails du modèle. Que la boucle fermée rattrape
  cet écart est une attente, pas un résultat : elle n'est pas simulée.
- **Vds reste sous 100 V partout** : Q1 à 54 V au plus, tenu par le
  SMCJ43A ; Q2 à 65 V au plus, tenu par D4. Ces crêtes sont calculées avec
  la tension de claquage minimale des écrêteurs. Les 107 V des enveloppes
  venaient de l'absence de D4.
- **D4 dissipe 0,69 W au plus** (±3 %), pour 5,0 W admis.
- **La résonance de fuite est environ 5 fois plus amortie** qu'avec les
  composants idéaux, grâce aux résistances internes des modèles
  constructeur.

Cette étape ne permet pas de conclure sur : l'UCC24612 réel, la fréquence
de fuite à mieux que 5 à 10 % de la fiche, les pertes fer réelles à R2,
la boucle fermée.

## Limites

- **L'UCC24612 n'est pas modélisé** (décision du concepteur). Son modèle
  TI est chiffré et ne tourne que sous SIMPLIS. Une émulation construite
  sur sa fiche n'a pas abouti : sa commande proportionnelle de grille est
  une boucle dont la fiche ne donne pas la dynamique. Ce qui est sûr, par
  la fiche : avec au plus 5,4 A dans 5 mΩ (RDS(on) maximal à 25 °C), la
  chute du canal reste sous 27 mV, en dessous des 50 mV que vise l'UCC.
  Il est donc toujours en mode proportionnel : il tient Vds vers −50 mV
  et éteint Q2 près du courant nul. C'est ce que représente la diode
  idéale à 50 mV. À chaud, RDS(on) augmente : ce point n'est pas vérifié.
- **La capacité de sortie du modèle Infineon est 16 à 25 % sous la fiche**
  entre 20 et 40 V. La fréquence de fuite simulée en hérite (5 à 10 % trop
  haute contre la fiche).
- **Tensions de claquage des écrêteurs** : les crêtes de Vds sont calculées
  avec la valeur minimale (47,8 V pour le SMCJ43A, 60 V pour le SMCJ54A).
  À la valeur maximale (52,8 V pour le SMCJ43A), elles montent d'autant ;
  la valeur maximale du SMCJ54A n'a pas été relue. Les inductances de
  câblage entre écrêteurs et MOSFET ne sont pas modélisées.
- **Les pertes fer par résistance fixe** ne valent que près de la forme
  d'onde du calculateur. Cette résistance amortit aussi la résonance de
  fuite (Vds Q1 de R2 : 45,6 → 41,1 V), alors qu'elle n'est pas valable à
  6-7 MHz : cet amortissement n'est pas acquis.
- **Les pertes de D4 sont à ±3 % près.** Elles ne dépendent que du sommet
  de la résonance, et sont sensibles à la tolérance de calcul (reltol
  1e-5 dans les runs ; étude dans [`pas_5c2.py`](pas_5c2.py)). Les autres
  grandeurs sont convergées à 0,1 %.
- **L'amortissement apporté par le SMCJ43A est posé** : sa résistance série
  est tirée de la pente de sa caractéristique d'avalanche, pas forcément
  celle que voit sa capacité.
- **Boucle ouverte** : la boucle fermée et le re-réglage du correcteur
  sont une sous-étape à part.

## Fichiers

- [`JOURNAL.md`](JOURNAL.md) : carnet de travail, avec les essais du
  modèle de l'UCC24612 (`lance_5c2.py`, abandonné).
- `resultats_5a.json`, `resultats_5b.json`, `resultats_5c_diode.json`,
  `resultats_5d_fuite.json`, `resultats_5d_fer.json` : mesures.
  `resultats_5c_ideal.json` : créneau idéal des enveloppes avec D4 (sert
  à isoler l'effet de D4). `resultats_5b0.json` : capacité du modèle
  Infineon contre la fiche.
- `figures/` : [`figure_5b.py`](figure_5b.py), [`figure_5c2.py`](figure_5c2.py)
  (5c), [`figure_5d.py`](figure_5d.py).
- [`controle_modele_q.py`](controle_modele_q.py) : capacité et résistance du
  modèle Infineon contre la fiche.
