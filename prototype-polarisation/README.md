# Prototype de polarisation HT piloté par une Analog Discovery 2

Le prototype est un flyback isolé 1:10. Une Analog Discovery 2 (AD2) et quelques scripts Python génèrent le PWM à 100 kHz, mesurent le drain et la sortie isolée FB_EXT, et régulent VOUT entre 50 et 100 V avec un PI discret. Essais des 11 et 12 décembre 2026 : étalonnage, identification, régulation, puis rail primaire à 3,3 V.

Du fichier KiCad à la régulation :

| Étape | Durée |
|---|---|
| Routage sous KiCad 10 | 2 h |
| Carte maison double couche 0,8 mm : gravure et perçage | 3 |
| Soudure à la main des 44 composants | 3 h |
| Premiers tests | 1 h |
| Mesures et validation (cette note) | 4 h |

<p align="center"><img src="photos/banc-ad2.jpg" width="800" alt="Le prototype sur le banc : carte double couche gravée maison au premier plan avec le régulateur OKI-78SR et le condensateur film rouge, l'Analog Discovery 2 et son adaptateur BNC derrière, pinces de sonde et de multimètre"></p>

## Montage

| Élément | Rôle |
|---|---|
| Rail primaire (RAIL_3V3_DIG) | 5 V, par l'OKI-78SR depuis J3 ou par une alimentation de laboratoire ; 3,3 V à l'étape 5 |
| T1 LPR6235-253LMR | flyback 1:10, $L_p$ = 25 µH |
| Q1 IRLML0060 | interrupteur primaire, écrêteur SMBJ33A sur le drain |
| BAS20 | redresseur secondaire |
| 2 µF film + 100 nF | condensateurs de sortie (VOUT_HT) |
| 2×100 kΩ + pont de mesure | charge permanente ; pont **2×240 kΩ + 10 kΩ** (le schéma indique 2×270 kΩ, voir l'étape 1) |
| AMC0311R | amplificateur isolé, REFIN sur RAIL_3V3_ISO, sortie FB_EXT sur J2 |
| ISO7710F + 74LVC1G17 | isolation et mise en forme de la commande, depuis J4 |

Câblage de l'AD2 :

| AD2 | Prototype |
|---|---|
| V+ (3,3 V) | J1.1, RAIL_3V3_ISO (côté isolé et REFIN de l'AMC) |
| W1 | J4.1, PWM 100 kHz en impulsions 0/3,3 V, pas de 0,1 % ; D et f changent sans interrompre le PWM |
| Voie 1 | drain de Q1, sonde ×10 |
| Voie 2 | FB_EXT (J2) |
| Masse | GND et GND_EXT reliées en un seul point |

La haute tension n'est jamais reliée à l'AD2 : elle est lue par l'AMC isolé, ou indirectement par le plateau du drain.

## Sécurités du banc

Tous les scripts passent par [`banc/securite.py`](banc/securite.py), qui vérifie chaque limite dans le code. Le générateur de l'AD2 s'arrête seul en 3 s s'il n'est pas relancé, et il l'est toutes les 2 s ; D est borné à 13 % sur 5 V (25 % avec une charge déclarée, seulement si VOUT à 5 % la confirme) et monte par pas de 0,5 % au plus ; le PWM est coupé au-delà de 120 V ou de 35 V de pic au drain, et en toute circonstance à la sortie du script. Un [simulateur](banc/simulateur.py) permet de [tester](banc/test_banc.py) ces arrêts sans matériel.

## Étape 0 : deux pièges de mesure

- **Stabilisation de l'oscilloscope.** Sans attente après un changement de plage, le drain au repos était lu à 14 V au lieu de 5 V. Le pilote attend maintenant 2,5 s ([avant](mesures/repos-20261211-2000), [après](mesures/repos-20261211-2005)).
- **Sonde ×10 non compensée.** Elle réduisait les fronts d'un facteur 0,72 : VOUT déduit du plateau tombait à 33 V pour 46,6 V au multimètre ([essai](mesures/etalonnage-20261211-2012)). Le banc vérifie désormais que le drain est proche de 0 V pendant la conduction.

## Étape 1 : étalonnage et caractéristique statique

À chaque palier de D, le banc relève FB_EXT (moyenne sur 130 ms), cinq formes d'onde du drain à 100 Méch/s et VOUT au multimètre sur J5.

<p align="center"><img src="mesures/etalonnage-20261211-2027/etalonnage-formes-onde.png" width="900" alt="Formes d'onde du drain et de FB_EXT à 5, 7,5, 10 et 12,5 % : conduction, démagnétisation, résonance"></p>

Chaque période se découpe en trois phases :

1. **Conduction** : Q1 conduit, le drain est à 0 V et le courant primaire monte.
2. **Démagnétisation** : le drain se fixe sur un plateau, la tension de sortie ramenée au primaire, pendant que T1 se vide dans la sortie.
3. **Résonance** : quand T1 est vide, le drain oscille vers 1,04 à 1,10 MHz autour du rail primaire, jusqu'à la conduction suivante.

Le plateau donne donc une mesure de VOUT sans aucune liaison avec la haute tension :

$$\Large V_{OUT} = n\left(V_{plateau} - V_{prim}\right) - V_F \qquad n = 10,\ V_F \approx 0{,}7\ \text{V}$$

| D commandé | $t_{on}$ mesuré | FB_EXT | VOUT multimètre | VOUT par le plateau |
|---|---|---|---|---|
| 5 % | 540 ns | 1,2114 V | 46,7 V | 47,0 V |
| 7,5 % | 800 ns | 1,7756 V | 68,2 V | 69,1 V |
| 10 % | 1050 ns | 2,1234 V | 81,5 V | 83,4 V |
| 12,5 % | 1290 ns | 2,5977 V | 99,7 V | 101,5 V |

Le $t_{on}$ mesuré dépasse la commande de 40 à 50 ns (chaîne d'isolation de la commande).

**Étalonnage de FB_EXT.** L'ajustement sur le multimètre donne $V_{OUT} = 38{,}23\ V_{FB} + 0{,}36\ \text{V}$ (résidus ±0,04 V), conforme au pont réellement monté (**240 kΩ** au lieu des 270 kΩ du schéma, rapport mesuré 49,1) :

$$\Large V_{OUT} = \underbrace{\frac{R_{h}+R_{b}}{R_{b}}}_{2\times 240\,\text{k}+10\,\text{k}\ \to\ 49}\ \cdot\ \underbrace{\frac{V_{clip}}{V_{REFIN}}}_{2{,}56\,/\,3{,}29}\ \cdot\ V_{FB} = 38{,}1\ V_{FB}$$

<p align="center">
<img src="mesures/etalonnage-20261211-2027/etalonnage-gain-fb.png" width="440" alt="Étalonnage de FB_EXT contre le multimètre">
<img src="mesures/etalonnage-20261211-2027/etalonnage-vout-d.png" width="440" alt="VOUT en fonction de D, modèle DCM et mesures">
</p>

**Modèle DCM.** Le flyback fonctionne en conduction discontinue, loin de la limite : conduction et démagnétisation durent ensemble 1,3 à 2,1 µs sur une période de 10 µs. Chaque période transfère toute l'énergie stockée dans $L_p$. Sur une charge résistive $R$, on en déduit :

$$\Large V_{OUT} = D\,V_{prim}\,\sqrt{\frac{R\,T}{2\,L_p}}\ \sqrt{\eta}$$

Avec $R$ = 2×100 kΩ ∥ 490 kΩ = 142 kΩ, et $T$ = 10 µs, cela donne environ 8,4 V par % de D à 5 V. En polarisation inverse, le BAS20 voit $V_{OUT} + n\,V_{prim}$, soit environ 150 V à 100 V de sortie. C'est la raison pour laquelle la consigne est plafonnée à 100 V.

## Étape 2 : identification autour de 10 %

Trois essais, avec un seul paramètre changé à la fois ([`banc/identification.py`](banc/identification.py)).

**Balayage statique fin.** D monte de 5 à 12,5 % par pas de 0,5 %, puis redescend jusqu'à 10 %. Les points de la descente retrouvent ceux de la montée : pas d'hystérésis ni de dérive thermique. Le rendement apparent, rapport de la mesure au modèle sans pertes, n'est pas constant. Il vaut environ 1,10 vers 7 %, descend jusqu'à 0,85 vers 11,5 %. Le gain local va donc de 4,8 à 10 V par % de D.

<p align="center"><img src="mesures/identification-20261211-2045/identification-statique.png" width="700" alt="Caractéristique statique fine et rendement apparent"></p>

> **Piste non établie.** Q1 se rallume à un instant de la résonance qui dépend de $t_{on}$ ; le courant présent à l'allumage ($i_0 = C\,dv/dt$) ajoute ou retire de l'énergie. Le signe concorde, mais l'amplitude n'explique qu'environ ±4 % sur ±10 %. Test proposé : changer la fréquence de découpage à $t_{on}$ égal. L'essai chargé de l'étape 4 la renforce nettement.

**Échelons et décharge.** En DCM, la puissance transmise ne dépend que de D. Le bilan sur le condensateur de sortie s'écrit :

$$\Large C\,\frac{dV}{dt} = \frac{P(D)}{V} - \frac{V}{R} \quad\Longrightarrow\quad \tau_{echelon} = \frac{R\,C}{2}, \qquad \tau_{decharge} = R\,C$$

Autour d'un point de fonctionnement, l'équilibre impose $P(D) = V^2/R$. Linéarisé, le premier terme se comporte donc comme une seconde résistance $R$ : la sortie se recharge deux fois plus vite qu'elle ne se décharge. Le rapport des deux constantes de temps vérifie ce modèle sans dépendre de la valeur de C.

| Grandeur | Mesure | Modèle |
|---|---|---|
| τ des échelons 10 ↔ 10,5 % (4 échelons) | 138 ms (128 à 146) | 147 ms |
| τ de la décharge, PWM coupé | 295,5 ms | R·C = 298 ms avec C = 2,1 µF |
| C déduit de la décharge | 2,08 µF | 2,1 µF nominal |
| Rapport des deux τ (corrigé de la charge du multimètre) | 0,475 | 0,5 |
| Gain petit signal à 10 % | 5,55 V par % | 8,3 V par % sans pertes |

<p align="center"><img src="mesures/identification-20261211-2045/identification-echelons.png" width="900" alt="Réponses normalisées aux échelons et à la décharge, comparées au modèle"></p>

Le retard pur est plus court que la période d'échantillonnage de 16 ms : il n'est pas mesurable ici. Pour la commande, le procédé se résume donc à un premier ordre :

$$\Large G(s) = \frac{K}{1 + \tau s}, \qquad K \approx 5{,}5\ \text{V/\%}\ \ (4{,}8\ \text{à}\ 10), \qquad \tau \approx 140\ \text{ms}$$

## Étape 3 : régulation PI discrète

Toutes les 40 ms, [`banc/regulation.py`](banc/regulation.py) lit FB_EXT (16 ms filtrées), calcule le PI et applique D ; une forme d'onde du drain est relevée toutes les 5 périodes pour la surveillance.

Le réglage compense le pôle du procédé : avec $T_i = \tau$, la boucle fermée devient un premier ordre de constante de temps $\tau_{bf}$, choisie à 200 ms.

$$\Large T_i = \tau = 154\ \text{ms}, \qquad K_p = \frac{\tau}{K\,\tau_{bf}} = 0{,}146\ \%\ \text{de D par volt}$$

Ces valeurs viennent d'une seconde identification, sur un rail de 4,84 V ([identification-20261212-0941](mesures/identification-20261212-0941)) : τ = 154 ms et K = 5,28 V par %, en accord avec l'étape 2 aux dispersions près.

$$\Large I_{k} = I_{k-1} + K_p\,\frac{T_s}{T_i}\,e_k, \qquad u_k = K_p\,e_k + I_k, \qquad D_k = \mathrm{sat}\!\left(u_k\right)$$

La fonction $\mathrm{sat}$ borne $u_k$ entre 2 % et 13 %, limite sa variation à 0,5 % par période et refuse toute hausse au-delà de 105 V. Dès que l'une de ces limites agit, l'intégrale est recalée sur le D réellement appliqué ($I_k = D_k - K_p e_k$), ce qui l'empêche de se charger pendant une saturation.

Sur toute la plage de gain mesurée, et en comptant le retard d'une période et demie, la marge de phase estimée reste d'au moins 59°.

<p align="center"><img src="mesures/regulation-20261212-0946/regulation-complet.png" width="900" alt="VOUT et D pendant les rampes de 50 à 100 V et les échelons de consigne"></p>

| Échelon de consigne | Montée 10-90 % | Retour à ±1 V | Erreur finale | Bruit en régime établi |
|---|---|---|---|---|
| 100 → 80 V | 560 ms | 850 ms | +0,13 V | 0,14 V eff. |
| 80 → 90 V | 520 ms | 610 ms | 0,00 V | 0,05 V eff. |
| 90 → 70 V | 640 ms | 891 ms | 0,00 V | 0,06 V eff. |
| 70 → 80 V | 640 ms | 730 ms | 0,00 V | 0,04 V eff. |

Un premier ordre de 200 ms monterait en 440 ms. Le gain du procédé varie selon le point de fonctionnement, ce qui explique les montées un peu plus lentes. Le premier échelon, qui suit la descente depuis 100 V, n'a pas fini de s'établir à la fin de son palier de 4 s (+0,13 V), d'où son bruit plus élevé. Les dépassements affichés par le script (1,0 à 1,9 %) représentent au plus 0,19 V. Sur 736 périodes, la boucle a tenu 40,0 ms en moyenne (40,6 ms au plus), sans échéance manquée.

<p align="center"><img src="mesures/regulation-20261212-0946/regulation-echelons.png" width="900" alt="Détail des quatre échelons de consigne, VOUT et D"></p>

**Variation de charge.** À 80 V, 470 kΩ ont été branchés puis débranchés sur J5, ce qui fait passer la charge de 142 à 108 kΩ environ.

| Événement | Écart extrême | Retour à ±1 V | D en régime établi |
|---|---|---|---|
| Charge branchée | −4,0 V | 1,0 s | 9,75 → 11,33 % |
| Charge débranchée | +4,2 V | 0,5 s | 11,33 → 9,75 % |

L'amplitude de l'écart vient surtout du condensateur de sortie. Branchés sous 80 V, 470 kΩ tirent 170 µA, ce qui fait chuter les 2,1 µF d'environ 80 V/s, avant qu'une boucle réglée vers 0,8 Hz ait le temps d'agir. Au branchement, la pince a rebondi : on voit deux creux successifs, chacun rattrapé.

<p align="center"><img src="mesures/regulation-20261211-2107/regulation-charge.png" width="760" alt="Réponse de la boucle au branchement et au débranchement d'une charge de 470 kΩ"></p>

## Étape 4 : charge fixe de 50 kΩ

Deux 100 kΩ en parallèle sur J5 ramènent la charge à 37 kΩ, soit 173 mW à 80 V, l'ordre de grandeur du besoin réel. Le banc n'autorise D au-delà de 13 % qu'après avoir vérifié la charge : à 5 %, VOUT a valu 23,3 V pour 24,0 V attendus (47 V sans charge).

**Identification.** VOUT va de 23 V à 5 % jusqu'à 94,5 V à 22 % ; 80 V sont atteints à D = 19 %. La décharge ($\tau$ = 76,2 ms pour R·C = 77,4 ms) confirme la charge et redonne C = 2,07 µF. Le rendement apparent oscille entre 0,89 et 1,04 avec une période d'environ 10 % de D, soit environ 1 µs de $t_{on}$ : c'est l'ordre de grandeur de la période de la résonance du drain (0,91 à 0,96 µs), ce qui soutient la piste de l'étape 2.

<p align="center"><img src="mesures/identification-20261211-2202/identification-statique.png" width="700" alt="Caractéristique statique avec 50 kΩ : VOUT de 23 à 94,5 V et rendement apparent oscillant avec D"></p>

Les échelons autour de 19 % donnent $\tau$ = 30 ms (26 à 34 ms) et K = 5,75 V/%, alors que R·C/2 prévoit 39 ms. Le rapport des deux constantes de temps tombe à 0,39 (0,47 à vide). Si la puissance transmise dépend aussi de VOUT à D fixe, la linéarisation de l'étape 2 devient :

$$\Large \tau_{echelon} = \frac{C}{\dfrac{2}{R} - \dfrac{1}{V}\dfrac{\partial P}{\partial V}}$$

Le rapport mesuré correspond à une puissance qui baisse de 0,55 % quand VOUT monte de 1 %, contre 0,1 % à vide. C'est cohérent avec un rallumage dont l'instant, dans la résonance, dépend de VOUT par la durée de démagnétisation ; ce n'est pas encore démontré.

**Régulation.** Le PI est recalculé sur cette identification ($T_i$ = 30 ms, $K_p$ = 0,026 % de D par volt), avec la même boucle fermée visée à 200 ms.

| Échelon de consigne | Montée 10-90 % | Retour à ±1 V | Erreur finale | Bruit en régime établi |
|---|---|---|---|---|
| 100 → 80 V | 560 ms | 850 ms | 0,00 V | 0,18 V eff. |
| 80 → 90 V | 440 ms | 490 ms | +0,01 V | 0,20 V eff. |
| 90 → 70 V | 441 ms | 730 ms | 0,00 V | 0,16 V eff. |
| 70 → 80 V | 440 ms | 490 ms | 0,00 V | 0,18 V eff. |

Le procédé est 4,5 fois plus rapide qu'à vide, mais la réponse est la même : c'est l'effet de la compensation du pôle. Le bruit est plus fort qu'à vide, parce que la sortie lisse moins l'alternance de D entre deux pas voisins (un pas vaut maintenant 0,6 V). Ces chiffres sont sans doute surestimés : ils ont été mesurés avec une commande qui interrompait le PWM à chaque changement de D, et à vide la commande continue a divisé le bruit par deux. À 100 V, D atteint 24,5 %, presque au plafond : c'est la limite de ce montage sur 5 V.

<p align="center"><img src="mesures/regulation-20261211-2213/regulation-complet.png" width="900" alt="Régulation avec 50 kΩ : VOUT et D pendant les rampes de 50 à 100 V et les échelons"></p>

## Étape 5 : rail primaire à 3,3 V, charge de 50 kΩ

Le rail primaire passe à 3,3 V, la tension prévue pour la carte finale. La question est la plage de D nécessaire pour tenir 80 V sur 37 kΩ (173 mW). Les mesures sont rapportées au rail mesuré à chaque point, qui a varié entre 3,10 et 3,32 V.

<p align="center"><img src="mesures/identification-20261212-1005/identification-statique.png" width="700" alt="Caractéristique statique sur 3,3 V avec 50 kΩ : VOUT de 15 à 65 V pour D de 5 à 25 %, et rendement apparent"></p>

| D | V_prim | VOUT mesuré | VOUT ramené à 3,3 V | Rendement apparent |
|---|---|---|---|---|
| 5 % | 3,30 V | 14,9 V | 14,9 V | 0,99 |
| 10 % | 3,29 V | 29,1 V | 29,3 V | 1,02 |
| 15 % | 3,13 V | 39,4 V | 41,6 V | 0,93 |
| 20 % | 3,28 V | 55,6 V | 55,9 V | 0,95 |
| 25 % | 3,17 V | 65,0 V | 67,7 V | 0,90 |

En DCM, sans pertes, la sortie vaut :

$$\Large V_{out} = V_{prim}\,D_{eq}\,\sqrt{\frac{R}{2\,L_p\,f}} \approx 86\ V_{prim}\,D_{eq} \qquad (R = 37\ \text{k}\Omega)$$

Le rendement apparent, carré du rapport de la mesure au modèle, reste entre 0,89 et 1,02 comme sur 5 V. Pour 80 V sous 3,3 V, il faut donc :

$$\Large D \approx \frac{80}{86 \times 3{,}3\,\sqrt{\eta}} = 28\ \text{à}\ 30\ \%$$

C'est le plafond absolu du banc (30 %), qui n'a pas été franchi ; 80 V sur 37 kΩ restent extrapolés. Ce plafond est une limite de sécurité du banc, pas une limite physique : à 30 %, $t_{on}$ = 3 µs, le pic de courant vaut 0,4 A pour un Isat de 1,3 A, et la démagnétisation se termine à 4,2 µs sur une période de 10 µs. En revanche, la carte finale n'aurait aucune marge en D, et 100 V (environ 36 %) sortiraient de la plage explorée.

**Dynamique.** Les échelons autour de 20 % donnent τ = 31 ms et K = 3,0 V par % ; la décharge redonne C = 2,09 µF. Le rapport des deux constantes de temps vaut 0,41, comme sur 5 V à la même charge (0,39) : la puissance transmise baisse encore quand VOUT monte. Le PI correspondant ($T_i$ = 31 ms, $K_p$ = 0,052 % de D par volt) n'a pas été essayé.

## Limites et suites

- Avec le pont de 49, l'AMC0311R n'est linéaire que jusqu'à 110 V ; d'où la consigne plafonnée à 100 V.
- Le pas de 0,1 % sur D (0,5 à 1 V sur VOUT) laisse environ 0,1 V eff. en régime établi.
- L'ondulation du rendement apparent avec D vient de l'instant où Q1 se rallume dans la résonance du drain ([étude de rendement](etude-rendement/README.md)).
- Avec 37 kΩ, 100 V demandent déjà 24,5 % de D sur le rail de 5 V.
- Sur 3,3 V, 80 V sur 37 kΩ demandent 28 à 30 % de D (extrapolé). Pour retrouver de la marge sur la carte finale : une inductance primaire plus faible ou une fréquence fixe plus basse (VOUT varie comme $1/\sqrt{L_p f}$), ou le rail de 5 V.

## Reproduire

WaveForms fermé, depuis ce dossier : `py -3.12 banc\etalonnage.py`, puis `identification.py`, puis `regulation.py` (`--seulement-charge` pour la variation de charge, `--charge-fixe 50` pour une charge permanente de 50 kΩ, `--simulation` sans matériel). Chaque essai écrit dans `mesures/<essai>-AAAAMMJJ-HHMM/` son journal, ses données brutes (`.npz`, `.csv`), ses résultats (`resultats.json`) et ses figures, retraçables avec `banc\figures_<étape>.py`.
