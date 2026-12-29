# Étape 8 — court-circuit, démarrage, pic d'allumage et CEM, avec le cuivre du PCB

Le but : vérifier la carte dessinée, pas seulement le schéma. Les inductances et
les capacités du cuivre sont **calculées à partir du `.kicad_pcb`**, puis placées
dans une simulation LTspice complète (étage de puissance, chaîne de protection,
régulation en courant crête).

Rien n'est encore mesuré sur une carte. Résultats illustrés :
[`resultats.html`](resultats.html), à télécharger puis à ouvrir dans un navigateur.

## Méthode

1. **Inductance T1** (`inductance.py`). La courbe L(I) de Coilcraft est extraite
   du PDF et ajustée par une loi de flux. Au-delà de 20 A, la courbe n'existe
   plus : le modèle est extrapolé, avec une variante haute et une basse.
2. **Cuivre** (`cuivre.py`, `raster.py`, `peec.py`, `extrait.py`). Les quatre
   couches sont découpées en mailles de 0,25 à 0,5 mm. La méthode PEEC donne
   la répartition du courant et l'inductance entre les pastilles. Le solveur est
   comparé à trois cas dont la solution est connue : ruban seul (0,0 %), ruban
   au-dessus d'un plan (1,8 % au pire), boucle carrée (0,0 %).
3. **Capacités du cuivre** (`capa.py`) : calcul électrostatique, mêmes mailles.
4. **Banc LTspice** (`banc8.py`), avec les modèles constructeur de Q1, Q2 et des
   écrêteurs. La chaîne de protection est comparée au modèle ngspice de
   [`../protection`](../protection) (`t_chaine.py`), l'étage de puissance à
   l'étape 5 (`t_banc.py`) et la convergence est vérifiée (`t_conv.py`, moins de
   0,05 % d'écart).
5. **Émissions conduites** (`cem.py`, `mes_cem.py`) : une RSIL 50 µH / 50 Ω sur
   chaque fil d'alimentation. Raies relevées sur 40 périodes, après 10 périodes
   d'établissement. Le mode différentiel est recoupé par une formule, à partir de l'ondulation sur C9
   (`controle_cem.py`) : 0,0 dB d'écart à 200 kHz, 0,9 dB à 2 MHz.
6. **Champ magnétique proche** (`boucles.py`, `fig_champ.py`) : le courant simulé est
   appliqué aux courants calculés dans le cuivre.
7. **Champ électrique et champ à 3 m** (étude décrite dans `rayonnement.toml`, calculée
   par le skill `sim-emi-rayonnee`). Les charges du cuivre, FR4 compris, donnent le
   champ électrique. À 3 m, les câbles sont des fils minces au-dessus d'un sol
   conducteur, excités par les tensions simulées entre les masses. Le calcul est
   vérifié sur 17 cas connus (dipôle demi-onde, ligne au-dessus d'un sol, bilan de
   puissance…).

## Ce que donne le cuivre

| Grandeur | Valeur |
|---|---|
| Boucle primaire C9 – T1 – Q1 – R19 | 4,8 nH |
| Boucle de l'écrêteur Q1 – D1 | 3,0 nH |
| Boucle de grille de Q1 | 11,2 nH |
| Boucle secondaire par C3 | 6,1 nH |
| Couplage de la boucle de puissance vers la mesure du shunt | 0,06 nH |
| Capacité primaire – secondaire | 19 à 20 pF |
| Capacité primaire – commande | 2,1 pF |

Ces deux capacités tiennent compte du FR4 réel. Les simulations CEM ont utilisé 23 et
6,4 pF, calculées en supposant du FR4 partout (`capa.py`) : le mode commun y est un
peu surestimé. Elles n'ont pas été refaites, car la capacité supposée de T1 (30 pF)
pèse davantage.

[kicad2ems](https://github.com/lowprocess/kicad2ems), un solveur indépendant, donne les
mêmes inductances de boucle et la même capacité de `SW_PRI` à 5 % près, à contact égal
(1 mm au centre des pastilles). Répartir le courant sur toute la pastille, comme dans le
tableau, change l'inductance de 10 à 20 %.

Le raffinement des mailles change ces inductances de 2 à 5 % (jusqu'à 9 % pour
les accès de C43 et C44).

Ces valeurs sont calculées à 10 MHz, pour les oscillations. Pour la décharge d'un
court-circuit, qui est lente, le banc prend la résistance du cuivre à 1 kHz :
elle est environ cinq fois plus faible dans le chemin de sortie.

## Court-circuit en sortie

![Court-circuit](figures/court_circuit.png)

- **La protection évite la saturation.** Sans elle, à 15 V, le courant de la self
  atteint 63 A et Vds de Q1 dépasse 100 V, sa limite. Avec elle, il reste sous
  10 A dans tous les cas simulés (saturation : −10 % à 13,4 A, fiche à 25 °C).
- **À 15 et 25 V, l'arrêt verrouillé se produit**, 45 à 100 µs après le
  court-circuit, sur toute la dispersion du seuil (7,95 à 8,91 A). Si U12 n'est plus
  alimenté, il arrive plus tard : 245 µs à 15 V.
- **À 11 V, il n'est pas garanti.** La crête plafonne à 8,0 A : le défaut ne se
  verrouille que si le seuil réel est bas. Sinon, environ 6,8 A continuent de
  passer dans le court-circuit. Le programme du C2000 doit donc couper quand la
  tension de sortie s'effondre.
- **La décharge des condensateurs échappe à la protection.** Les 660 µF de sortie
  se vident dans le court-circuit, à travers Q5 : environ 360 A au ras du
  connecteur (5 mΩ, Q5 supposé ohmique), pour 320 A admis par Q5 en impulsion. Au bout de 0,5 m de
  câble (15 mΩ, 0,5 µH), la pointe retombe à 202 A.

## Démarrage

![Démarrage](figures/demarrage.png)

Rampe de 5 ms, consigne bornée à 8,1 A. Aucun déclenchement dans les cas simulés,
filament froid compris (1,4 Ω, figé). La crête la plus haute est 7,3 A (25 V,
pires tolérances), sous le seuil le plus bas (7,95 A). Sans la borne, elle monte à
8,1 A : la borne est donc nécessaire. Les parasites du cuivre ne sont pas dans ces
calculs, et le réchauffement du filament n'est pas simulé.

## Pic d'allumage face aux seuils

![Pic d'allumage](figures/pic_allumage.png)

- Avec 0,5 nH supposé pour le shunt, le pic reste 46 à 66 % sous le seuil nominal,
  et il est masqué pendant 0,42 µs.
- **L'inductance du shunt n'est pas dans sa fiche.** À 2 nH, la régulation est
  perturbée. À 5 nH, la carte se verrouille en marche normale. C'est la première
  chose à mesurer.
- La fuite de T1 oscille vers 7 MHz avec la capacité de Q2. Dans le modèle, à 15 et
  25 V, la durée de conduction varie de plus de 100 ns d'un cycle à l'autre (3 ns à
  11 V).
- Un amortisseur de 22 Ω + 1 nF aux bornes de Q2 ramène cette variation à moins de
  25 ns, pour 0,2 à 0,4 W. La marge du pic baisse un peu (46 à 37 % à 25 V / 6,3 V). Le modèle ne contient pas les pertes HF de T1 : la
  vraie oscillation sera plus faible. À décider à l'oscilloscope.

## Choisir R27 d'après l'inductance du shunt

L'inductance de R19 ajoute une tension qui ressemble à du courant. Le filtre
R27 – C47 l'annule quand sa constante de temps égale celle du shunt :

$$\Large R_{27}\,(C_{47} + C_{D5}) = \frac{L_{R19}}{R_{19}}$$

Avec $C_{47} + C_{D5}$ ≈ 110 pF. Simulé à 25 V, le pire point (`shunt_r27.py` en
marche normale à 6,3 V / 3 A, `court_r27.py` en court-circuit, seuil haut) :

| Shunt | R27 | Marge du pic, sans / avec amortisseur | Court-circuit : verrouillage, crête |
|---|---|---|---|
| 0,5 nH | 220 Ω | 46 / 37 % | 70 µs, 10,2 A |
| 0,5 nH | 470 Ω | 51 / 46 % | 70 µs, 10,2 A |
| 0,5 nH | 1,8 kΩ | – / 65 % | **aucun en 89 µs, 13,0 A** |
| 1 nH | 220 Ω | 33 % / – | – |
| 1 nH | 470 Ω | 42 / 29 % | – |
| 2 nH | 220 Ω | 32 / −29 % | – |
| 2 nH | 1,8 kΩ | 49 / 44 % | 70 µs, 10,3 A |
| 5 nH | 220 Ω | verrouillé en marche normale / −25 % | – |
| 5 nH | 4,7 kΩ | 50 / 46 % | – |

- **Trop faible**, R27 laisse passer un faux pic : arrêts intempestifs.
- **Trop forte**, elle fait lire un courant trop bas : la protection réagit trop tard.
- 470 Ω convient jusqu'à 1 nH et ne retarde pas la protection. Même avec un shunt
  sans inductance, le verrouillage a lieu en 75 µs, à 10,8 A.
- Au-delà de 1 nH, il faut mesurer le shunt avant de choisir.

**La carte porte 470 Ω depuis le 2026-12-29.** Les autres résultats de cette page ont
été calculés avec 220 Ω, la valeur précédente.

## Émissions conduites

![Émissions conduites](figures/cem_conduite.png)

![Courants et champ](figures/champ_proche.png)

Le repère est la limite CISPR 32 classe B en valeur moyenne. Ce n'est **pas** un
essai de conformité. Tous ces chiffres sont à 15 V → 12,6 V / 1,5 A. À 25 V, le
modèle à consigne figée n'est pas périodique : un relevé raie par raie n'y vaut pas.

- **Carte sur table, secondaire flottant** : jusqu'à 47 dB au-dessus du repère, vers
  6,8 MHz. C'est du mode commun : la capacité entre enroulements de T1 pousse le
  secondaire, qui revient par la terre.
- **Montage final, `VOUT_N` reliée à `GND`** : ce mode commun tombe de 97 à
  55 dBµV vers 7 MHz. Il reste un maximum de mode différentiel vers 2 MHz, 34 dB
  au-dessus. Il dépend sans doute de l'inductance supposée de C1.
- **Même montage, avec un filtre d'entrée** (4,7 µH + 10 µF, amorti par 47 µF et
  0,7 Ω) **et l'amortisseur sur Q2** : 11 dB au-dessus, vers 26 MHz (9,5 dB avec
  10 nF à la place de la liaison).
- **Le cuivre du PCB** agit sur le mode différentiel : +4,5 dB à 200 kHz et
  environ +13 dB au-dessus de 7 MHz, par rapport à un cuivre parfait. Il ne change presque pas le mode
  commun. Comparaison faite avec l'amortisseur, les deux cas étant périodiques.
- La capacité de T1 est une hypothèse (30 pF). De 10 à 100 pF, le maximum passe de
  40 à 52 dB au-dessus du repère.
- Diviser le pas de calcul par deux change le spectre de 0,4 dB au plus.

## Champ électrique proche

![Champ électrique](figures/champ_electrique.png)

À 15 V → 12,6 V / 1,5 A, secondaire flottant : 230 V/m efficaces au plus fort, 10 mm
au-dessus de Q1. La zone secondaire suit, parce que sa masse bouge de 17 V crête à
crête par rapport à la terre. Cette tension dépend de la capacité supposée de T1.

## Champ à 3 m

![Champ à 3 m](figures/champ_lointain.png)

Ordre de grandeur seulement, à ±10 dB au mieux : aucune mesure ne le confirme. Le
classement, lui, est net.

| Cas | Câbles, maximum à 3 m |
|---|---|
| Carte sur table, commande reliée à un PC par USB | 66 dBµV/m à 53 MHz |
| `VOUT_N` reliée à `GND` | 66 dBµV/m à 44 MHz |
| Même montage, filtre d'entrée et amortisseur | 66 dBµV/m à 44 MHz |

Repère CISPR 32 classe B : 40 dBµV/m. Les boucles de puissance seules donnent
−12 dBµV/m au plus.

- **Les câbles dominent.** Retoucher les boucles du PCB ne changerait rien à 3 m.
- **La liaison des masses et le filtre d'entrée n'y changent rien** : la tension entre
  le primaire et le côté commande, relié au PC, reste.
- Une ferrite de mode commun sur les câbles est une piste, non simulée.
- Les câbles sont supposés : alimentation 0,8 m puis RSIL au sol, USB 0,5 m puis la
  terre, filament 0,5 m à bout libre, table de 80 cm. L'alimentation entre 0,5 et 1,2 m
  change le maximum de 3 dB.
- Le courant commun du câble d'alimentation est environ 10 dB plus faible que dans
  LTspice, qui suppose 0,8 µH par fil : un câble à 80 cm du sol a une inductance de
  mode commun environ trois fois plus grande.
- Ne sont pas comptés : le champ de fuite de T1, les boucles d'écrêteur et de grille.

## Valeurs posées, à mesurer

| Valeur | Prise à | Pèse sur |
|---|---|---|
| Inductance du shunt R19 | 0,5 nH | pic d'allumage, arrêts intempestifs |
| Capacité entre enroulements de T1 | 30 pF | mode commun |
| Pertes HF des enroulements | nulles | oscillations trop peu amorties, donc pessimistes |
| Q5 en court-circuit | 5 mΩ constants | courant de décharge |
| Câble et filament vers la terre | 50 pF | mode commun |
| ESL des condensateurs | 0,6 à 5 nH | pics, CEM au-dessus de 5 MHz |
| Câble d'alimentation | 0,8 µH par fil | CEM |
| Redressement synchrone | diode idéale | court-circuit |

Le banc a été relu par l'agent `gendarme-simulation` **après** les calculs. Le
contrôle préalable par une fiche de banc n'a pas été fait. Les défauts trouvés ont
été corrigés et recalculés.

## Refaire les calculs

`cuivre.py` se lance avec le Python de KiCad, sur une copie de la carte. Ensuite :

```
python inductance.py
python extrait.py primaire 0.25 10e6      (puis secondaire ; puis les deux à 1000 Hz)
python extrait.py entree 0.5 10e6
python capa.py 0.5
python t_chaine.py ; python t_banc.py ; python t_conv.py
python court.py ; python demarre.py ; python mes_demarre.py ; python pic.py
python shunt_r27.py ; python court_r27.py
python cem.py ; python mes_cem.py ; python boucles.py
python fig_court.py ; python fig_demarre.py ; python fig_pic.py ; python fig_cem.py ; python fig_champ.py
```

Champ électrique et champ à 3 m, avec le skill `sim-emi-rayonnee` (il n'est pas dans ce
dépôt) :

```
python <skill>/scripts/etude_emi.py rayonnement.toml
python <skill>/scripts/controle_kicad2ems.py rayonnement.toml
```
