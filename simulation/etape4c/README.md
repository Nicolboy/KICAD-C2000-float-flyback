# Étape 4c : ondulation de la consigne PCMC

Plan : [`doc/plan-simulation-comparaison-regulation.md`](../../doc/plan-simulation-comparaison-regulation.md), §2.3 et §7, étape 4.

## La question

En PCMC, la consigne de courant n'est pas une tension continue. Le C2000
sort un PWM de période T = 5 µs, filtré par deux pôles à fp. Il en reste
une ondulation à 200 kHz, qui s'ajoute à la consigne au moment où le
comparateur bascule.

**De combien cette ondulation décale-t-elle le courant crête, change-t-elle
la stabilité de la boucle de courant (α), et le gain de la boucle de
tension ?** Le filtre est essayé à fp = 5, 15 et 20 kHz (« faire les
deux », et le cas nominal entre les deux).

## 4c-1 : boucle de courant seule

### Le banc

Celui de la 4b-1, variante « chaîne » ([`ondulation_etape4c.py`](ondulation_etape4c.py)) :
U14 en passe-bas de 46 ns, 43 ns de retard à l'allumage et 78 ns à la
coupure. La consigne continue est remplacée par la chaîne du plan §2.3 :

- un PWM de période T, d'amplitude la pleine échelle (10,12 A), de rapport
  cyclique d_ref, déphasé de φ par rapport au début de la conduction ;
- le retard de l'ISO7710, 18,5 ns ;
- deux pôles réels confondus à fp (le RC-RC passif du plan, idéalisé en
  deux étages découplés, comme aux étapes 0 et 3 bis).

**Ce banc n'est pas cumulé** (écart à la décision des bancs cumulés) :
Vout est tenue par une source raide, k = 1, sans C_nœud, clamp, fuite ni
quantification. C'est ce qui rend les formules fermées ci-dessous exactes
(pentes nettes, rapport cyclique figé). ΔIpk, Δt et α avec ondulation ne
sont pas remesurés sur le banc cumulé ; la 4c-2 n'y mesure que le gain de
boucle. ΔIpk = r(t_trip) ne dépend ni de L ni de k : le résultat est
probablement transférable, sans que ce soit vérifié.

Balayage : φ sur 8 valeurs (k·T/8), fp = 5, 15 et 20 kHz, deux consignes
(celle de l'étape 2, et 1,5 A de plus), sans et avec rampe, au point R1.
Soit 96 cas, chacun comparé au même cas en consigne continue.

### Les valeurs attendues

La consigne filtrée se calcule exactement par sa série de Fourier :

$$\Large c(t) = I_{FS}\,d_{ref} + \sum_{k \geq 1} 2\,\mathrm{Re}\!\left(P_k\,H_k\,e^{jk\omega t}\right),\qquad H_k = \frac{1}{\left(1 + jk\omega/\omega_p\right)^2}$$

On note r l'ondulation (c moins sa moyenne) et c′ sa pente. Trois
grandeurs se prédisent :

- **Courant crête établi.** Vin et Vout sont raides, donc le rapport
  cyclique ne bouge pas. C'est la vallée qui se décale, et le crête suit
  la consigne à l'instant de coupure :

$$\Large \Delta I_{pk} = r(t_{trip})$$

- **Premier cycle.** La vallée est encore celle de départ : c'est
  l'instant de coupure qui bouge.

$$\Large \Delta t_{trip} = \frac{r}{m_1 + S_e - c'}$$

- **Stabilité.** La pente de la consigne s'ajoute à la rampe :

$$\Large \alpha = -\frac{m_2 - S_e + c'}{m_1 + S_e - c'}$$

Tolérances : 10 % (ou 1 mA, 1 ns, le plus large) sur ΔIpk et Δt ; ±0,03
sur α (étape 2). À 5 kHz, où ΔIpk ne dépasse pas 4 mA, ce plancher de
1 mA est large ; les écarts réels restent 25 fois plus petits.

### Résultats (2026-12-13)

300 netlists, gendarme sans refus. **96 cas sur 96 conformes.**

![Ipk](figures/fig1_ondulation_ipk.png)

![alpha](figures/fig2_alpha_dt.png)

| fp | Rampe | ΔIpk, au plus | écart à l'attendu | α (sans ondulation) | écart à l'attendu |
|---|---|---|---|---|---|
| 5 kHz | sans | ±4 mA | 0,04 mA | −0,85 à −0,83 (−0,84) | 0,001 |
| 5 kHz | avec | ±4 mA | 0,08 mA | −0,30 à −0,29 (−0,30) | 0,002 |
| 15 kHz | sans | ±36 mA | 0,11 mA | −0,91 à −0,79 | 0,003 |
| 15 kHz | avec | ±34 mA | 0,10 mA | −0,33 à −0,27 | 0,002 |
| 20 kHz | sans | ±63 mA | 0,19 mA | −0,96 à −0,75 | 0,005 |
| 20 kHz | avec | ±61 mA | 0,13 mA | −0,35 à −0,25 | 0,002 |

Le décalage de la première coupure atteint 42 ns (20 kHz, sans rampe),
prédit à 0,2 ns près. C'est un transitoire de démarrage (la vallée de
départ vient de l'étape 2), sans valeur en régime établi, contrairement à
ΔIpk et α.

**Ce qu'on en retient :**

- l'ondulation décale le courant crête de ±4 mA à 5 kHz, ±35 mA à 15 kHz,
  ±62 mA à 20 kHz, selon la phase du PWM. Rapporté à la consigne : 0,1 %
  à 5 kHz, 0,8 % à 15 kHz, 1,5 % à 20 kHz sans rampe (1,1 % avec). À
  20 kHz, c'est au-dessus de la précision utile du filament (1 %). C'est
  un décalage du crête, pas une erreur de sortie : la boucle de tension
  corrige la moyenne, ce qui n'a pas été mesuré ici ;
- elle change α de −0,13 à +0,09 au plus (20 kHz, sans rampe). Le pire φ
  tombe entre deux points de la grille de 8 (courbe attendue de la
  figure 2). Avec rampe, α reste entre −0,25 et −0,35 : la boucle de
  courant reste nettement stable. Sans rampe, la marge n'est jamais
  grande (α jusqu'à −0,97) ;
- fp fixe l'amplitude de l'ondulation (×16 de 5 à 20 kHz) ; φ fixe où
  l'on tombe dans cette enveloppe, au moment de la coupure.

Une correction faite après avoir vu l'écart : le premier attendu du
décalage de coupure lisait l'ondulation à l'instant de coupure théorique.
Il laissait jusqu'à 2,1 ns d'écart dans 8 cas sur 96, sans rampe
(`ondulation_etape4c.log`, 88/96). La référence en consigne continue
bascule en effet 36 ns plus tard au premier cycle, parce que sa vallée de
départ vient de l'étape 2. L'attendu lit maintenant r et c′ à l'instant de
bascule mesuré sur la référence, hors du cas mesuré
(`ondulation_mesure.log`, même simulations ré-analysées : 96/96, au plus
0,19 ns d'écart ; les 88 cas déjà conformes ne se dégradent pas).

## 4c-2 : boucle de tension fermée, banc cumulé

### Le banc

Le PCMC au point R1 sur le banc cumulé ([`boucle_etape4c.py`](boucle_etape4c.py)) :
correcteur échantillonné (3 bis), C_nœud, clamp et fuite (4a), commande au
pas HRPWM et chaîne de coupure réelle (4b), et la consigne réelle : PWM de
200 kHz, ISO7710, deux pôles à fp. Point R1 avec rampe (Se = 0,63 A/µs).
Le gain de boucle est mesuré sur vC par injection, de 1,4 à 2,8 kHz.

Variantes : fp = 5, 15 et 20 kHz (φ = 0) ; φ = T/2 à 15 kHz ; et, à
15 kHz, la même chaîne avec une consigne continue, pour isoler l'effet du
PWM. 23 cas.

**Un changement d'interrupteur, imposé par la convergence.** L'interrupteur
de ngspice passe de 1 MΩ à 1 mΩ d'un coup. Ici, il fait échouer chaque
simulation (« timestep too small »), toujours à k·T + 43 ns, au moment
d'un allumage. Ce qu'on suppose, sans l'avoir isolé : C_nœud et la fuite
résonnent pendant tout le blocage (Q ≈ 280, à 5,6 MHz), le courant de la
diode secondaire passe par zéro, et le retard d'allumage de 43 ns de la
4b fait tomber ce passage pile sur la fermeture de Q1. L'interrupteur
est remplacé par une conductance qui suit la grille (1 µS bloquée, 1 mΩ
passante), avec des fronts de grille de 2 ns (POSÉ, de l'ordre d'un MOSFET
réel). Contrôle : avec la consigne continue, la mesure doit retrouver celle
de la 4b-2, faite avec l'interrupteur abrupt et le retard pur.

Un cas (consigne continue, 1,7 kHz) a échoué (code 1) après environ
24 min, contre 4 min pour ses voisins ; son journal a été écrasé par la
relance. Il a été relancé avec un pas maximal de 1,84 ns au lieu de
1,85 ns. Son résultat (+0,05 dB, +0,40°) tombe entre ceux de ses voisins.

### Les valeurs attendues

Le correcteur est réglé pour fp = 15 kHz. Changer fp change le retard du
filtre. Le modèle de l'étape 0 (retard 1 T, celui de la 3 bis) donne le
rapport L(fp)/L(15 kHz), appliqué au L mesuré à 15 kHz. Tolérance :
±0,5 dB et ±3° par point. L'ondulation elle-même (PWM contre consigne
continue, ou φ = T/2 contre φ = 0) ne doit pas changer L de plus que
±0,5 dB et ±3°.

### Résultats (2026-12-14)

23 netlists, gendarme sans refus, témoin en 184 s (2 kHz : −0,86 dB,
−117,4° ; 4a : −0,84 dB, −118,8°), lot en 32 min. **18 points sur 18
conformes**, contre la référence fp = 15 kHz (ses 5 points ne se jugent
pas contre eux-mêmes).

![boucle](figures/fig3_boucle.png)

| Variante | fc | MP | Écart à l'attendu, au plus |
|---|---|---|---|
| fp 5 kHz | 1 668 Hz | 43,0° | 0,07 dB, 0,13° |
| fp 15 kHz (réglage) | 1 815 Hz | 65,1° | — (référence) |
| fp 20 kHz | 1 816 Hz | 68,5° | 0,05 dB, 0,1° |
| fp 15 kHz, φ = T/2 | — | — | écart à φ = 0 : +0,10 dB, +1,7 à +2,3° |
| fp 15 kHz, consigne continue | 1 825 Hz | 65,3° | écart au PWM : +0,05 dB, +0,3 à +0,7° |

Contrôle de l'interrupteur : en consigne continue, la mesure retrouve la
4b-2 à 0,001 dB et 0,03° près, à 1,4 et 2 kHz (les deux fréquences
mesurées en 4b-2). Le contrôle est peu sensible : à 2 kHz, même 124 ns de
retard ne font que 0,09°. Il montre que la boucle de tension ne voit ni
l'interrupteur ni la chaîne de coupure entre 1,4 et 2,8 kHz, pas que le
remplacement est neutre à plus haute fréquence.

**Ce qu'on en retient :**

- PWM contre consigne continue (φ = 0, 15 kHz) : 0,05 dB et 0,3 à 0,7°,
  croissant avec f ;
- φ = T/2 contre φ = 0 : +0,10 dB et +1,7°, +2,0°, +2,3° à 1,7, 2,0 et
  2,4 kHz, soit jusqu'à 77 % de la tolérance de ±3°. Lecture faite après
  coup, à confirmer : c'est l'avance de phase d'un retard de T/2
  (360°·f·T/2 donne 1,5°, 1,8° et 2,1°). Le PWM de consigne déphasé
  applique le nouveau rapport cyclique une demi-période plus tôt ;
- seules deux phases (0 et T/2) ont été essayées en boucle fermée, et
  seulement à 15 kHz : la 4c-1 en balaie 8, mais pas la 4c-2 ;
- le filtre compte par son retard : à 5 kHz, la marge de phase tombe de
  65° à 43° (le modèle 1 T prévoit −23,3°, mesuré −22,1° ; sa MP absolue
  est fausse de 2 à 3,4°). À 20 kHz, elle monte à 68,5°, mais
  l'ondulation du courant crête passe de ±35 à ±62 mA (4c-1) ;
- le modèle de l'étape 0 prédit l'effet de fp à 0,07 dB et 0,13° près,
  sur le banc cumulé. Ce contrôle ne porte que sur la fonction de
  transfert du filtre, presque identique par construction : il est utile,
  pas indépendant.


## Fichiers

| Fichier | Rôle |
|---|---|
| `ondulation_etape4c.py` | 4c-1 : bancs, attendus de Fourier, mesures, `etape4c_ondulation_resultats.json` |
| `boucle_etape4c.py` | 4c-2 : bancs, attendus, mesures, `etape4c_boucle_resultats.json` |
| `figures_etape4c.py`, `figures/` | figures |
| `banc_*.toml` | fiches du gendarme |
| `ondulation_etape4c.log`, `ondulation_mesure.log` | 4c-1 : premier passage (88/96, ancien attendu de Δt), puis ré-analyse (96/96) ; journaux locaux, non versionnés |
| `boucle_etape4c.log`, `boucle_mesure.log` | 4c-2 : lot (finit sur l'échec du cas relancé), puis mesure finale ; journaux locaux, non versionnés |
