# Défaut franc : deux dépassements de courant consécutifs

## Le principe

En PCMC, le comparateur de régulation coupe Q1 à chaque cycle : ce n'est pas
un défaut. Seule la protection fixe U16 (8,43 A) en signale un.

- **Un dépassement isolé** coupe le cycle en cours, et le suivant repart.
- **Deux dépassements consécutifs** verrouillent un défaut franc : Q1 reste
  coupé, la LED D6 s'allume et U19 prévient le C2000.
- **Réarmement** : le C2000 arrête la PWM. Le défaut s'efface environ 120 µs
  après le dernier front (composants nominaux) ; prévoir 200 µs ou plus.

## La réalisation (feuille `limitation-courant`)

| Composant | Rôle |
|---|---|
| U21 | dépassement dans ce cycle |
| U23 | dépassement au cycle précédent |
| U24 | verrou du défaut franc |
| R39, D3, C30, R38, U25 | présence de la PWM : remise à zéro et réarmement |
| U13, U26 | réunissent régulation, protection et défaut franc vers le latch U18 (deux ET à 2 entrées) |

Le comptage se fait par bascules, cadencées par la PWM : il est exact, sans
constante de temps à régler.

![Logique du défaut](figures/fig_defaut.png)

[`defaut.py`](defaut.py) vérifie la séquence (portes idéales, dépassements
imposés) : dépassements isolés ignorés, verrouillage au second dépassement
consécutif, réarmement à l'arrêt de la PWM.

**Pour le désactiver : retirer R39 (470 Ω).** R38 maintient alors `ARM` à zéro,
U24 reste effacé et `FAULT` ne monte jamais. La coupure cycle par cycle de U16
reste active, mais le C2000 n'est plus prévenu et la LED reste éteinte.

## Consigne à brider à 80 %

À pleine consigne (10,1 A), la consigne dépasse la protection. Au démarrage du
coin 11 V / 12,6 V, l'étape 7 compte ainsi 29 coupures, dont 27 cycles de
suite, sans aucune panne : le défaut franc bloquerait ce démarrage.

**Le C2000 doit borner la consigne à 80 % (8,1 A), y compris l'état de
l'intégrateur.** Vérification sur le banc de l'étape 7
([`bride.py`](bride.py)) :

| Scénario | Coupures, consigne libre | Coupures, bridée | Crête libre | Crête bridée |
|---|---|---|---|---|
| Démarrage, 11 V / 12,6 V | 29 | **0** | 8,56 A | 6,74 A |
| Saut de Vin, 11 V / 12,6 V | 0 | 0 | 5,75 A | 5,75 A |
| Saut de Vin, 11 V / 6,3 V | 0 | 0 | 6,77 A | 6,77 A |

![Consigne libre et bridée](figures/fig_bride.png)

Le démarrage bridé prend environ 1 ms de plus. Les deux sauts de Vin sont
inchangés : la bride n'y agit pas. Avec la rampe RC
réelle, le courant crête disponible reste de 6,2 A (11 V / 12,6 V) à 7,6 A
(25 V / 6,3 V), pour un besoin établi de 4,4 à 5,7 A (calculé).

Ainsi bridée, la régulation coupe avant U16 (0,3 A d'écart au nominal, tolérances
non chiffrées). Un défaut franc signale
donc une vraie anomalie : régulation en panne, ou courant qui s'emballe malgré
le temps de conduction minimal (sortie en court-circuit).

## Limites

- **En VMC, ce défaut franc se déclencherait sur un saut de Vin** : 6 à 7
  cycles de suite au-dessus de 8,43 A à l'étape 7, jusqu'à 220 à l'étape 6. La
  bride n'y change rien, puisque la consigne de courant n'y régule pas. **Le
  défaut reste actif dans les deux modes, sans cavalier** (concepteur,
  2026-12-16) : en VMC, un saut de Vin qui arrête la carte est un résultat de
  la comparaison.
- La bride est simulée avec la rampe idéale de l'étape 7, sur trois cas. Les
  sept autres démarrages PCMC n'avaient aucune coupure, même sans bride ; ils
  ne sont pas rejoués.
- Le court-circuit de sortie n'est pas simulé.
- Une PWM à rapport cyclique nul pendant plus de 100 µs efface aussi le défaut.
- BAS20 représentée par une diode silicium générique (POSÉE).
