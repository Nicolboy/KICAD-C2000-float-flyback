# Condensateurs MLCC en valeurs de décade

**Règle.** Tous les MLCC prennent 100 pF, 1 nF, 10 nF, 100 nF, 1 µF ou 10 µF. La résistance associée, en E12, garde la constante de temps.
Les trois chimiques (C1 470 µF, C3 et C4 330 µF) ne sont pas concernés : la boucle de régulation est calculée avec C3 et C4.

| Fonction | Avant | Après | Constante de temps | Effet |
|---|---|---|---|---|
| Filtre du courant de Q1 | C47 22 pF, R27 1 kΩ | **100 pF, 220 Ω** | 22 ns, inchangée | mieux : D5 et une sonde ralentissent moins ce filtre. **R27 est passée à 470 Ω le 2026-12-29**, voir [`simulation/etape8`](../simulation/etape8/README.md) |
| Rampe | C17 1,5 nF, R16 5,6 kΩ, R20 6,8 kΩ, R36 1,8 kΩ | **1 nF, 8,2 kΩ, 10 kΩ, 2,7 kΩ** | 5,1 → 5,0 µs | α au pire −0,60 → −0,59 |
| Filtre de consigne | C8 8,2 nF, R6 10 kΩ | **10 nF, 8,2 kΩ** | phase à 2 kHz −14,8 → −15,0° | pleine échelle 10,14 → 10,19 A |
| Mesures `I_Shunt_ht`, `I_Out_ht` | C33, C60 47 nF, R18, R26 1 kΩ | **100 nF, 470 Ω** | 47 µs, inchangée | voir plus bas |
| Référence 2,5 V | C7 4,7 nF | **1 nF** | – | voir plus bas |
| Réservoir de l'élévateur | C76 22 µF | **10 µF 16 V X7R** | – | ondulation environ 15 → 32 mV sur 3,3 V |

Correcteurs inchangés : marge de phase minimale 50,2 → 50,5°, marge de gain 8,0 dB ([`simulation/rampe`](../simulation/rampe/README.md)).
Protection : coupure en 134 ns au lieu de 144 ns, cinq essais simulés conformes ([`simulation/protection`](../simulation/protection/chaine.py)).

## R13 passe à 56 kΩ (E12) : à reporter dans le C2000

| | R13 = 51 kΩ | R13 = 56 kΩ |
|---|---|---|
| Rapport du pont R13/R14 | 0,1639 | **0,1515** |
| De la sortie à l'ADC, AMC0311R compris (× 3,3 / 2,56) | 0,2113 V/V | **0,1953 V/V** |
| Entrée de l'ampli à 13 V (2,25 V au plus) | 2,13 V | 1,97 V |
| Sortie maximale mesurable | 13,7 V | 14,9 V |

**Le facteur d'échelle du C2000 doit être multiplié par 6,6 / 6,1 = 1,082 avant la première mise sous tension.** Avec l'ancien facteur,
le logiciel lirait 7,6 % trop bas et réglerait la sortie 8,2 % trop haut : 13,6 V au lieu de 12,6 V, 6,8 V au lieu de 6,3 V sur le
filament. Une fois la mesure remise en volts, la boucle et ses correcteurs sont inchangés. Une protection en surtension calculée
en points d'ADC doit être corrigée de la même façon.

Les études des étapes 0 à 7 gardent 51 kΩ : elles supposent la mesure remise en volts, leurs conclusions restent valables.

## Points à surveiller

- **C7 ne doit jamais monter à 10 nF ni à 100 nF.** L'ATL431 y devient instable (fiche p. 7, fig. 5-14). C'est l'exception à la règle
  des 100 nF par circuit : C7 découple aussi U5. À 200 kHz, c'est l'ATL431 qui tient la tension (environ 1 Ω, p. 6, fig. 5-11), C7
  ne sert qu'aux fronts.
- **R18 et R26 à 470 Ω chargent davantage les AMC0302R.** La fiche recommande au moins 1 kΩ de charge (p. 5). Ici la charge n'existe que
  pendant les variations : au plus 1,65 V / 470 Ω = 3,5 mA, comme 3,3 V sur 1 kΩ, pour 11 mA de court-circuit (p. 14).
- **C8, C17, C47 et C7 en C0G.** Un X7R varierait trop avec la température et la tension.
- **C76** : calculé à 100 kHz et 22 % de rapport cyclique (prototype), 25 µH ; pas mesuré. Le LM317M n'a pas besoin de condensateur
  de sortie pour être stable (fiche p. 2).
