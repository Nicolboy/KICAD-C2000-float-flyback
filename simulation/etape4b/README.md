# Étape 4b : chaîne de coupure réelle et quantification de la commande

Plan : [`doc/plan-simulation-comparaison-regulation.md`](../../doc/plan-simulation-comparaison-regulation.md), §7, étape 4.

## Les questions

1. **4b-1.** Jusqu'ici, la coupure suivait le comparateur d'un retard pur de
   124 ns. La vraie chaîne est faite d'éléments différents (un filtre, puis
   des retards). **Le dépassement de courant et la stabilité de la boucle
   de courant (α) restent-ils ceux du retard pur ?**
2. **4b-2.** Le C2000 ne peut régler le rapport cyclique (VMC) ou la
   consigne (PCMC) que par pas. **Ces pas changent-ils le gain de boucle,
   et créent-ils une oscillation lente (cycle limite) ?**

## 4b-1 : la chaîne de coupure, élément par élément

### Le banc

Celui de l'étape 2 ([`chaine_etape4b.py`](chaine_etape4b.py)) : boucle de
courant seule, consigne fixe, Vout tenue par une source raide de 12,6 V,
k = 1, rampe de compensation linéaire. On injecte une perturbation de
±0,2 A sur le courant de vallée et on mesure son rapport α d'un cycle au
suivant.

**Écart à la décision des bancs cumulés.** Ce banc n'a pas les ajouts de
4a (C_nœud, clamp, fuite). α et le dépassement se lisent cycle par cycle,
et la formule fermée qui les prédit suppose des pentes nettes ; la fuite
les déforme. La chaîne réelle est reprise avec les ajouts de 4a dans le
banc cumulé de la 4c (contrôle en boucle fermée, 4c-2).

Le retard pur de 124 ns est remplacé par la chaîne du plan §2.2 :

| Élément | Modèle |
|---|---|
| U14, TSV791 | passe-bas du 1er ordre, τ = 46 ns, sur le **courant seul** (la rampe s'ajoute après, sur COMP_REG) |
| LMV7219, 3 portes, UCC27517, coupure de Q1 | retards purs : 20 + 3 × 5 + 23 + 20 = 78 ns à la coupure, dont 35 ns POSÉS (portes 15 ns, Q1 20 ns) ; à l'allumage, 43 ns (UCC27517 23 ns, faute d'un retard à la montée sourcé, + Q1 20 ns POSÉ) |

Cette étape valide le **mécanisme** (filtre puis retards), pas les valeurs
POSÉES.

Les retards purs sont regroupés après la bascule. C'est équivalent tant
que la coupure tombe loin de l'horloge suivante (ici D ≤ 0,75) ; ça ne
l'est plus près de l'impulsion minimale ou de la fin de période (plan
§4.3). (Placés avant elle, les tampons
partaient dans un état initial inconnu et faisaient sauter le premier
cycle.)

Points : R1 (15 V / 12,6 V) et le coin 11 V / 12,6 V, sans et avec rampe
(Se = 0,63 A/µs).

### Les valeurs attendues

- **α** = −(m₂ − Se)/(m₁ + Se), inchangé : un retard ne change pas les
  pentes. Tolérance ±0,03 (étape 2).
- **Dépassement** : sur une rampe de courant de pente m₁, le filtre de U14
  retarde le courant de τ. Mais il ne retarde pas la rampe de
  compensation, qui s'ajoute après lui. Le basculement est donc décalé de
  moins que τ :

$$\Large \Delta I = m_1\left(78\ \text{ns} + \tau\,\frac{m_1}{m_1 + S_e}\right)$$

  soit 124 ns sans rampe, 110 ns à 15 V et 107 ns à 11 V avec rampe.

Un premier attendu, 124 ns dans tous les cas, oubliait que la rampe n'est
pas filtrée. Avec rampe, il dépassait la mesure de 12 % (15 V) et 15 %
(11 V) ; la formule ci-dessus a été écrite après avoir vu cet écart. Elle
n'est confrontée qu'à ces deux points avec rampe.

### Résultats (2026-12-13)

24 netlists, gendarme sans refus, 24 cas en 6 s.

![chaîne](figures/fig1_chaine.png)

| Cas | Dépassement mesuré / attendu | α mesuré / attendu |
|---|---|---|
| R1 sans rampe | 186,3 / 186,0 mA | −0,842 / −0,840 |
| R1 avec rampe | 165,8 / 165,6 mA | −0,295 / −0,296 |
| 11 V sans rampe | 136,7 / 136,4 mA | −1,147 / −1,145 |
| 11 V avec rampe | 118,2 / 118,0 mA | −0,367 / −0,364 |

Le coin 11 V sans rampe est instable (α < −1) : la perturbation grandit
d'un cycle à l'autre, et la vallée finale n'est pas celle des autres cas
(3,03 A contre 1,74 A). Les deux variantes, retard pur et chaîne, le sont
pareillement.

**La chaîne réelle se comporte comme un retard pur**, de 124 ns sans
rampe et de 107 à 110 ns avec rampe : dépassement à 0,2 % près, α à
±0,003 près. Le retard pur de 124 ns des étapes 2 et 3 était donc
pessimiste de 10 à 14 % avec rampe.

## 4b-2 : quantification de la commande

### Le banc

Celui de l'étape 3 bis (correcteur réellement échantillonné, R1, gain de
boucle mesuré sur vC), **plus les ajouts de 4a** (C_nœud, clamp, fuite)
([`hrpwm_etape4b.py`](hrpwm_etape4b.py)). La commande chargée à chaque
période est tronquée au pas q, comme le fait `floor()` :

$$\Large u_q = q\,\left\lfloor \frac{u}{q} \right\rfloor$$

Deux pas (« faire les deux ») :

- **HRPWM** : 310 ps au pire (SPRSP85D p.174), soit q = 6,2·10⁻⁵ ;
- **sans HRPWM** : un coup d'horloge de 6,67 ns (150 MHz), soit
  q = 1/750. Le plan exige le HRPWM (§4.3, à cause de la largeur
  minimale) et laisse ouvert son usage sur la voie de consigne du PCMC ;
  ce cas montre l'effet du pas grossier sur la boucle.

Le plan place la quantification après l'ondulation de consigne (4c) ;
elle est faite ici sur une consigne sans ondulation, puis gardée dans le
banc cumulé de la 4c.

### Les valeurs attendues

Un pas de commande déplace vC de q fois le gain statique du procédé (modèle
de l'étape 0, sans pertes et avec les 0,5 Ω équivalents à la fuite) :

| Boucle | Pas de vC, HRPWM 310 ps | Pas de vC, 6,67 ns |
|---|---|---|
| VMC | 2,6 à 3,1 mV | 57 à 67 mV |
| PCMC | 1,3 mV | 27 à 29 mV |

- **Avec injection** (0,5 % de Vout), la commande varie d'environ 24 pas
  HRPWM en VMC (50 en PCMC) : L(f) doit rester inchangé, à ±0,3 dB et ±2°.
  Au pas de 6,67 ns, elle ne varie que d'environ 1 pas en VMC (2 en PCMC) :
  aucune tolérance n'est écrite, on relève l'écart.
- **Sans injection**, l'ADC n'étant pas quantifié, l'intégrateur fait
  osciller la commande entre codes voisins : cycle limite d'un pas environ.

### Résultats (2026-12-13)

18 netlists, gendarme sans refus. Les 6 cas sans injection sont simulés
sur 40 ms (enregistrés de 10 à 40 ms).

![hrpwm](figures/fig2_hrpwm.png)

| Boucle | Commande | L à 1,4 kHz | L à 2 kHz |
|---|---|---|---|
| VMC | continue | −9,46 dB, −63,4° | −11,48 dB, −71,5° |
| VMC | HRPWM 310 ps | +0,01 dB, +0,1° | +0,01 dB, 0,0° |
| VMC | 6,67 ns | −0,11 dB, +0,6° | +0,32 dB, +0,4° |
| PCMC | continue | +2,34 dB, −108,7° | −0,81 dB, −117,0° |
| PCMC | HRPWM 310 ps | 0,00 dB, 0,0° | 0,00 dB, 0,0° |
| PCMC | 6,67 ns | −0,01 dB, 0,0° | 0,00 dB, 0,0° |

(Lignes quantifiées : écart à la commande continue.)

**À cette amplitude d'injection, le gain de boucle ne voit pas la
quantification**, même au pas de 6,67 ns (0,3 dB au plus en VMC). À plus
petit signal, ce n'est plus vrai : une commande bloquée sur un code a un
gain nul (voir ci-dessous).

**Sans injection**, la commande quantifiée alterne entre 2 ou 3 codes
voisins :

| Boucle | Commande | Codes utilisés | Vout crête à crête (moyenne par période, tendance retirée) |
|---|---|---|---|
| VMC | continue | — | 1,80 mV (fin d'établissement de la boucle) |
| VMC | HRPWM 310 ps | 3 | 1,98 mV |
| VMC | 6,67 ns | 2 | 2,06 mV |
| PCMC | continue | — | 0,36 mV |
| PCMC | HRPWM 310 ps | 3 | 0,38 mV |
| PCMC | 6,67 ns | 2 | 0,62 mV |

Conclusion, ligne par ligne :

- **PCMC, les deux pas** : alternance régulière de codes dès le début
  (13 à 15 changements par ms). L'effet sur Vout est de 0,02 mV (HRPWM) à
  0,26 mV (6,67 ns) crête à crête.
- **VMC, HRPWM** : pas de régime établi sur 40 ms. La commande alterne
  par salves, avec des maintiens sur un code jusqu'à 13,5 ms. Vout reste à
  ±0,5 mV de la commande continue.
- **VMC, 6,67 ns** : régime non établi à 40 ms. La commande reste sur un
  code **au moins 22 ms** (de 10 à 32 ms), puis se met à alterner, et Vout
  oscille alors d'environ 1 mV crête à crête. Pendant le maintien, Vout
  garde une erreur de 1,8 mV (mesurée). La borne de cette erreur est un pas
  de commande, 57 mV soit 0,45 % de Vout (calculée, jamais mesurée) : plus
  l'erreur est grande, plus l'intégrateur la résorbe vite, et c'est une
  petite erreur qui dure.

**Conclusion.** Le HRPWM rend la quantification invisible : 2,6 à 3,1 mV au plus
en VMC, 1,3 mV en PCMC. Sans HRPWM, le gain de boucle ne change pas à
0,5 % d'injection, mais le VMC peut garder une petite erreur statique
pendant des dizaines de ms, bornée par 0,45 % de Vout. En PCMC, le pas de
6,67 ns vaut 27 à 29 mV sur vC. Ces erreurs restent sous la précision utile
du filament (au %). Ce banc ne dit rien de l'impulsion minimale, qui est la
raison du HRPWM dans le plan.

## Fichiers

| Fichier | Rôle |
|---|---|
| `chaine_etape4b.py` | 4b-1 : bancs, mesures, `etape4b_chaine_resultats.json` |
| `hrpwm_etape4b.py` | 4b-2 : bancs, mesures, `etape4b_hrpwm_resultats.json`. Pour les cas de 40 ms, ngspice a ignoré l'interpolation demandée et écrit tous les pas (18 millions de points, nombre de points faux dans l'en-tête) : `lit_interp` lit le binaire directement |
| `figures_etape4b.py`, `figures/` | figures |
| `banc_*.toml` | fiches du gendarme |
