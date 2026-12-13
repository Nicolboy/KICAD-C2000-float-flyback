# Étape 2 : boucle de courant seule

Plan : [`doc/plan-simulation-comparaison-regulation.md`](../../doc/plan-simulation-comparaison-regulation.md), §7.

## Ce que l'étape valide

La commande en courant crête (PCMC), consigne fixe, sur le banc idéal de
l'étape 1, avec Vout tenue par une source raide de 12,6 V. En CCM, une
perturbation δ du courant de vallée suit une récurrence linéaire :

$$\Large \delta_{n+1} = \alpha\,\delta_n \qquad \alpha = -\frac{m_2 - S_e}{m_1 + S_e} \qquad m_1 = \frac{V_{in}}{L},\; m_2 = \frac{V_{out}}{L}$$

et le courant dépasse le seuil du comparateur pendant le retard $t_d$ :

$$\Large \Delta I = m_1\,t_d$$

Tolérances du plan : α à ±0,03, dépassement à 10 %.

## Le banc

- Étape 1 inchangée : interrupteur R_on 1 mΩ, diode N = 0,01, 1:1, k = 1.
- Cout remplacé par une source raide de 12,6 V : m₂ est connu.
- Commande ([`gen_etape2.py`](gen_etape2.py)) : fenêtre de conduction
  0…0,75·T à fronts de 1 ps ; mesure cs = courant de l'interrupteur + rampe
  (1 V/A) ; comparateur cs > Ic par un pont XSPICE ; bascule SR réarmée à
  chaque cycle ; **retard pur de 124 ns** sur le front de coupure seulement ;
  commande = fenêtre × bascule.
- Rampe : dent de scie linéaire de pente Se = 0,63 A/µs (m₂/2 au coin), ou
  nulle. La rampe RC exponentielle du montage (plan §4.6) n'est pas
  simulée ici.
- Seuil Ic choisi pour retrouver la crête de l'étape 1 au même point
  ([`etape2_attendu.py`](etape2_attendu.py)).
- Perturbation : condition initiale du courant de L1, δ₀ = 0, +0,2 et
  −0,2 A ; 24 cycles.

La bascule, le retard et le pont numérique/analogique placent leurs fronts
à la picoseconde. Seul l'instant où le comparateur bascule est arrondi au
pas d'intégration : le retard effectif mesuré vaut 124,0 à 124,5 ns à
0,5 ns de pas, 124,0 à 124,25 ns à 0,25 ns. Le lot est refait aux deux pas.

## Résultats (2026-12-13)

[`lance_etape2.py`](lance_etape2.py) : gendarme sur les 24 netlists, témoin
(1,2 s, vallée 1,0455 A pour 1,0461 attendu), lot de 23 cas en parallèle.
Résultats : `etape2_resultats.json`.

| Cas | α attendu | α mesuré, pas 0,5 ns | α mesuré, pas 0,25 ns | Dépassement (attendu) |
|---|---|---|---|---|
| R1 15 V, sans rampe | −0,840 | −0,841 | −0,841 | 0,186 A (0,186) |
| R1 15 V, rampe | −0,296 | −0,298 | −0,296 | 0,186 A (0,186) |
| coin 11 V, sans rampe | **−1,145 (instable)** | −1,147 | −1,147 | 0,137 A (0,136) |
| coin 11 V, rampe | −0,364 | −0,364 | −0,365 | 0,137 A (0,136) |

**Les quatre cas sont conformes**, à 0,002 près sur α et à 0,2 % près sur
le dépassement. Le α mesuré est la moyenne des ajustements à +0,2 et
−0,2 A, qui concordent à 0,006 près : la récurrence est linéaire.

- Sans rampe au coin, la perturbation croît de 1,146 par cycle jusqu'à la
  saturation par la fenêtre D_max (cycle 13 à 15) : l'oscillation
  sous-harmonique attendue pour D > 0,5. La rampe linéaire la ramène à
  −0,364.
- Le plancher de bruit de δ (0,2 à 1 mA, figure 1) est l'arrondi du
  basculement au pas ; il baisse avec le pas, et reste sous le seuil
  d'ajustement de 20 mA.

### Figures

![Perturbation de vallée](figures/fig1_perturbation_vallee.png)

![Six premiers cycles](figures/fig2_courant_cycles.png)

![Retard et dépassement](figures/fig3_retard_depassement.png)

[`figures_etape2.py`](figures_etape2.py) les trace depuis les `.raw`.

### Réserves

- **Rampe linéaire idéale.** −0,364 vaut pour Se linéaire ; la rampe RC du
  montage est exponentielle, et α dépend de sa pente locale au basculement,
  donc de τ (20 % de pente en moins déplacent α d'environ 0,05, plus que la
  tolérance). La valeur de α avec la rampe RC se calcule après le
  dimensionnement de R et C (reste de l'étape 0) et se vérifie à l'étape 3
  ou 4, avec la rampe réelle. L'étape 2 valide le mécanisme, pas la valeur
  du montage.
- Vout raide : la boucle de tension et Cout arrivent à l'étape 3.
- k = 1 POSÉ ; retard pur, remplacé élément par élément à l'étape 4.
- Pas de bilan de puissance : le mesurande est un rapport de courants, et
  les sources sont raides.
