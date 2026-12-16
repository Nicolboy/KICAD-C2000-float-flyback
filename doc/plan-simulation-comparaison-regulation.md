# Plan de simulation : mode tension et mode courant crête

**Statut : plan, rien n'est simulé.** Révision 4 du 2026-12-12.

Historique des revues par le gendarme :
- **Révision 1 : IRRECEVABLE**, huit points bloquants.
- **Révision 2 : RECEVABLE pour l'étape 0 seulement.** Quatre nouvelles
  fautes, N1 à N4.
- **Révision 3 :** corrige N1 à N4 et la plupart des réserves. Elle n'a pas
  été relue.
- **Révision 4 (2026-12-12) :** décisions du concepteur. Deux lois
  seulement, le mode tension et le mode courant crête. Capteur : le shunt
  R19 et son ampli. Plus de détecteur de vallée ni d'ACS. PWM de consigne
  à fsw, synchronisé. Les points 1, 3, 5 et 7 du §9 sont tranchés.

Le §10 donne la suite donnée à chaque point. Le banc attend l'accord du
concepteur sur le §9 avant la première netlist.

## 1. La question, et ce que la simulation peut en dire

| Loi | Boucle interne | Boucle externe |
|---|---|---|
| **VMC** (mode tension) | aucune : le C2000 fixe le rapport cyclique en HRPWM | Vout par l'AMC0311R (U7), puis l'ADC, puis un correcteur numérique |
| **PCMC** (mode courant crête, voie A) | R19, puis U14, puis le **comparateur de régulation COMP_REG** (un second LMV7219, §2.5), qui coupe Q1 à chaque cycle ; la compensation de pente est une rampe analogique côté chaud (§4.6) | Vout par U7 ; la sortie du correcteur fixe la consigne de courant, transmise par un PWM filtré à travers un ISO7710 |
**Révision 4 : deux lois seulement.** Le concepteur veut pouvoir utiliser et valider les deux modes
sur la même carte (2026-12-12). Les trois variantes hybrides sont
reportées (hybride au plancher, hybride par mode, repli en fréquence).
L'hybride par mode n'a plus de matériel, puisque le détecteur de vallée
est abandonné avec le ZVS. Le §4 est conservé pour mémoire.

**Ce que la campagne permettra de conclure :** la comparaison des deux
lois, **sur ce modèle et avec ces valeurs POSÉES balayées**, sur la
grille du §3. La comparaison se fait de deux façons :
- à fréquence de coupure commune ;
- à la bande passante maximale que chaque loi peut atteindre (§6.1).

**Ce qu'elle ne permettra pas de conclure :**
- l'immunité réelle du comparateur au bruit, qui dépend du routage : c'est
  le rôle de la carte 1 ;
- les cycles limites réels de l'ADC ;
- une supériorité de principe d'une loi sur les autres.

## 2. Prémisses : le montage réel

Toute valeur est sourcée ou marquée **POSÉE**. Chaque valeur POSÉE entre
dans un balayage (§7, étape 4), et ne reste pas une simple ligne de liste.

### 2.1 Puissance et charge

| Grandeur | Valeur | Source |
|---|---|---|
| Vin | 11 à 25 V | `00-intention-conception.md` §2, spec |
| Vout | 5,5 à 13 V ; câblages réels 6,3 V / 3 A et 12,6 V / 1,5 A | idem, spec |
| fsw | 200 kHz | idem, spec |
| Charge, à chaud | 2,1 Ω en parallèle, 8,4 Ω en série | déduit de la spec |
| Rapport froid/chaud | 1/3 à 1/10 | **POSÉ**, balayé |
| Rendement | 0,85 | **POSÉ** (intention §3) |
| Transformateur | MSD1514-103ME, 1:1, L = 10 µH | `composants-datasheets/data/components/msd1514-103me.yaml`, p.2 |
| Fuite | 0,40 µH typ., soit k = 0,9798 | même fiche, note hors schéma, p.2 ; `simulation/gen_asc.py` |
| Isat | 13,4 A (critère 10 %) | même fiche, p.2, relue sur l'image de la page le 2026-11-28. Les 12,2 A de l'intention §3 venaient de la ligne 123ME ; l'intention est corrigée |
| Cout | 2 × 16SVPG330M, 330 µF ; ESR 6,5 mΩ max chacun | `data/components/16svpg330m.yaml` ; ESR balayé de 0,5× à 1× le max (**POSÉ**) ; zéro d'ESR vers 74 kHz |
| Clamp primaire | SMCJ43A | `gen_asc.py`, `data/carte-flyback/smcj43a.yaml` |
| Capacité du nœud | 2 nF | **POSÉE** : Coss de Q1, SMCJ43A, U12 |
| Redressement | Q2 + U12 (UCC24612) + D4 (SMCJ54A) | intention §17 ; mémoire flyback 18,9 W |
| Secondaire | non flottant : 580 kΩ vers GND | intention §20bis ; aucune netlist ne suppose un secondaire flottant |
| Mesure de Vin | **aucune** sur la carte | `proposition-carte-etude-regulation.md` §15.2 |

### 2.2 Chaîne de courant (PCMC et protection)

| Élément | Valeur | Source |
|---|---|---|
| R19 | **10 mΩ**, WSK1206 Kelvin (Vishay Dale, fiche 30195). **Capteur retenu par le concepteur le 2026-12-12**, contre les capteurs Hall, TMR et AMR comparés le même jour | `flyback.kicad_sch`. Les §10, §11 et §14 de l'intention, qui donnent 7,5 mΩ, sont périmés ; le §19 donne bien 0,010 |
| U14, TSV791 | ×11 (R29 = 10 k, R28 = 1,00 k) ; chaîne à 110 mV/A | netlist du schéma, 2026-12-12. Les ×10,09 de l'intention (ligne 1218) sont périmés |
| Bande passante de U14 | GBP 35 MHz min à 3,3 V, soit environ 3,5 MHz en boucle fermée (τ ≈ 46 ns). La valeur minimale est retenue **par prudence** ; la fiche YAML donne 50 MHz typ. à 5 V | `tsv791.pdf` p.8 (cité dans l'intention) ; τ déduit |
| Comparateur LMV7219 | tpd 20 ns max | `data/carte-flyback/lmv7219.yaml`, p.5 tbl 6.5 |
| Portes U17, U18 et la porte de combinaison des deux comparateurs | 3 × 5 ns | **POSÉ**. U13 n'existe plus : U1 coupe par IN− = Q_TRIP |
| Pilote UCC27517 | tD2 23 ns | `ucc27517.yaml`, p.7 |
| Coupure de Q1 | 20 ns | **POSÉ** |
| **Retard total jusqu'à la coupure** | **≈ 124 ns** (46 + 20 + 3 × 5 + 23 + 20) | somme ; le README annonce « ~100 ns » |
| Blanking | 150 à 250 ns, **balayé** | **POSÉ** (R33/C52 = 5,6 k/100 p, intention lignes 1074-1088 et 1282) ; balayage confirmé par le concepteur le 2026-12-12 |
| **Seuil de protection fixe** | **8,43 A** : V_TH = 2,5 V × 3,3/(5,6 + 3,3) = 0,927 V, divisé par 110 mV/A (R31 = 5,6 k, R32 = 3,3 k) | netlist du schéma, 2026-12-12. Les 8,39 A et R31/R32 = 16,5 k/8,45 k de l'intention (lignes 1225-1228) sont périmés |

### 2.3 Chaîne de consigne (PCMC)

| Élément | Valeur | Source |
|---|---|---|
| PWM de consigne | **200 kHz = fsw, synchronisé sur EPWM3**, HRPWM si la voie l'a. Résolution : 750 pas de 6,67 ns, plus le HRPWM | **concepteur, 2026-12-12** : « précision donc faible fréquence, et synchronisé pour éviter les fréquences de battement ». fsw est la plus basse fréquence possible : à fsw/N, l'ondulation résiduelle se répète tous les N cycles, ce qui injecte une sous-harmonique (`piste-regulation-courant-crete.md` §7, défaut 1). La synchronisation supprime le battement, **pas le couplage** : l'ondulation est lue à t_trip = D·T + t_d, donc elle dépend de D, du rapport cyclique de consigne et de la phase φ, qui bougent avec la boucle externe (gendarme, révision 4, P6). Ce n'est **pas** un décalage fixe |
| Isolateur | ISO7710 | 18,5 ns, `iso7710.pdf` p.14 : **non vérifié dans le dépôt**, faute de YAML |
| Filtre | RC-RC, **pôles à 15 kHz** pour le réglage, balayés à 10 et 20 kHz | **concepteur**, 2026-12-12 : à 10 kHz, le PCMC plafonne vers 55° de MP à 2 kHz. Ondulation résiduelle d'environ 36 mA crête (étape 0, §F) |
| Pleine échelle | **à redimensionner à l'étape 0, rampe comprise.** La consigne vaut Ipk × 110 mV/A + Se·t_on. Avec 0,85 V, le point 11 V / 6,3 V en parallèle prend 98,6 à 99,9 % de l'échelle : le correcteur sature sans marge (gendarme, révision 4, P1). Ordre de grandeur : 0,927 V (le courant de protection) plus Se·t_on,max, soit environ 1,1 à 1,2 V | **POSÉE**, balayée |
| Phase φ de la consigne par rapport à EPWM3 | à déclarer ; **balayée sur au moins 8 valeurs** à l'étape 4 | **POSÉE** |
| Topologie et Q du filtre | **RC-RC passif**, Q < 0,5, chargé par l'entrée à haute impédance de COMP_REG. Le retard de groupe se calcule à l'étape 0 pour chaque fc balayée | **concepteur**, 2026-12-12 (§9, point 9) |
| Amplitude du PWM de consigne | **2,5 V** : tampon 74LVC1G17 alimenté par la référence ATL431, la même que celle du seuil de protection, puis un diviseur vers la pleine échelle | **concepteur**, 2026-12-12 (§9, point 10). Budget de courant de l'ATL431 à vérifier (`piste-regulation-courant-crete.md` §8.3) |
| Charge du filtre | entrée de COMP_REG (LMV7219, haute impédance) | à relever sur la fiche |

### 2.4 Chaîne de tension (toutes les variantes)

| Élément | Valeur | Source |
|---|---|---|
| AMC0311R (U7) | bande 120 kHz min, 145 kHz typ. | `data/components/amc0311r.yaml`, p.13 tbl 6.13 |
| Retard de U7 | **2,9 µs typ., 3,2 µs max** (50 %-50 %, sortie non filtrée) ; temps de montée 2,6 µs typ. Le retard pèse plus que le pôle à 120 kHz : à 5 kHz, il coûte environ 6° de phase | `amc0311r.yaml`, `tpd`, p.14 tbl 6.14 |
| Diviseur R13/R14 avec C23, RC R15/C24 | valeurs lues au schéma à l'étape 0 | `isolation.kicad_sch` |
| MCU | F28P550SJ9 : EPWMCLK 150 MHz (p.100) ; HRPWM 310 ps max (p.174) ; ADC 187 ns (p.8) | SPRSP85D |
| Voies HRPWM | 12 sur 24 (p.2). Besoin : PWM principal `EPWM3_A`, consigne, et éventuellement la polarisation, soit 3 voies. Le HRPWM sur ePWM1 à 6, voies A et B, est **vérifié** (§2.6, vérification 2) : SPRUJ53D p.2498, SPRSPC5 p.8 et p.169, SysConfig `pinmux.js` | SPRSP85D, SPRSPC5, SPRUJ53D |
| **Retard numérique** (échantillonnage, calcul, mise à jour) | **1 à 1,5 T** | **POSÉ**, balayé |

### 2.5 Matériel supposé : la carte 1, pas la carte KICAD-HT actuelle

Le banc simule **la carte 1 du banc de comparaison**. Elle diffère de la
carte KICAD-HT actuelle sur deux points. **La simulation ne donne à aucun
détecteur un signal que ce matériel ne fournirait pas** : pas de lecture
directe de la tension du nœud par le C2000, par exemple.

| Élément | Réalisation | Retard |
|---|---|---|
| **COMP_REG**, comparateur de régulation | un second LMV7219. Entrée + : la sortie de U14 plus la rampe du §4.6. Entrée − : V_TH, la consigne filtrée du §2.3 | 20 ns (`lmv7219.yaml`) |
| **U16**, protection | inchangé : seuil fixe à 8,43 A par l'ATL431 et R31/R32. Il reste seul à signaler un défaut, par U19 : deux dépassements consécutifs verrouillent un **défaut franc** (concepteur, 2026-12-16 ; `simulation/defaut/README.md`) | §2.2 |
| **Blanking** | commun aux deux comparateurs : R33/C52 agit sur le latch, qui reçoit les deux déclenchements par un OU | §2.2 |
Le détecteur de vallée des révisions 2 et 3 est **retiré** (révision 4) :
le concepteur a abandonné le ZVS après essai sur le flyback de
polarisation. Les gains de rendement étaient faibles pour une complexité
élevée, et le gain en émissions n'a pas pu être quantifié.

### 2.6 Répartition des broches : connecteur principal et connecteur annexe

> **Périmé depuis la révision 4, conservé pour mémoire.** Le bit de vallée
> n'existe plus. Les ACS sont retirés du schéma : `J2.17` porte de nouveau
> `I_Shunt_ht_comp`, et `J2.5` est libre pour la consigne. Le concepteur
> revoit les connecteurs plus tard (2026-12-12). La simulation ne modélise
> pas le connecteur.
>
> **Décidé le 2026-12-16** : `J2.5` porte `PWM_consigne` (GPIO11, EPWM6_B),
> et `VREF_ADC` entre par la barrette J4. `J2.9` garde `Vht_EN`.

> **Proposition, pas décision** (2026-11-28). Elle est à arbitrer (§9,
> point 8). Elle n'affecte pas la simulation : le banc ne modélise pas le
> connecteur.

**Le constat.** Il est établi sur les netlists de la branche
`etude-regulation` (commit 48618e3 et suivants) et sur celle du shield
(`main`). `J2` de KICAD-HT s'enfiche sur `J21` du shield. Ses dix broches
impaires sont toutes affectées, ses broches paires sont toutes à la masse.
La carte 1 a besoin de deux signaux rapides de plus : la PWM de consigne et
le bit de vallée. Sa référence REFIN (§2.4) n'est pas portée par `J21` non
plus.

La branche a déjà modifié deux broches par rapport à `main` :
- `J2.5` (`PWM_EN`) porte la sortie d'U19, un retour de défaut vers GPIO11
  configuré en entrée. La chaîne d'enable (Q8, U5) est supprimée ;
- `J2.17` porte `I_ACS`, au lieu du bit de défaut.

**Ce que chaque broche de `J21` atteint sur le devkit.** Tous ces chemins
passent par un trio de protection sur le shield.

| Broche | Réseau | Trio | Broche du devkit |
|---|---|---|---|
| 5 | `PWM_EN` | R19 100 Ω, C19 100 pF | B26 `CMP_OUT`, **GPIO11** : sa fonction mux 1 est **EPWM6_B** (SPRSP85D p.54, lu sur l'image) |
| 9 | `Vht_EN` | R26 100 Ω, C46 100 pF | B27 `CLB_OUT`, **GPIO22** |
| 17 | `I_Shunt_ht_comp` | R53 22 Ω, C69 | `ADC_8`, entrée de CMPSS3 |

**Le principe.** On sort les signaux lents vers un petit connecteur annexe.
Ils existent tous déjà sur le shield, dans les nappes génériques ADC-2
(`J2`) et GPIO-1 (`J4`). Le connecteur principal garde ce qui est rapide ou
analogique.

**Les signaux lents qui sortent de `J21`.**

| Signal | Nature | Ce qu'il tolère | Déjà sur le shield |
|---|---|---|---|
| `VREF_ADC` (REFIN des AMC) | référence continue, avec sa masse de retour | aucune dynamique | `J2` broche 5 (`VREFLO_SENSE` en 3) ; `J20` broche 15 |
| `Vht_EN` | activation statique (Q4) | des ms | `J4` broche 19 |
| Bit de défaut (U19) | information pour le C2000. La coupure est faite sur la carte par la chaîne locale | des µs | `nFAULT`, `J4` broche 13 → GPIO33 |

`PWM_EN` ne sort pas : sur la branche, il n'est déjà plus un enable.

**`J21` / `J2` proposé.** Les broches paires restent à la masse.

| Broche | `main` | Branche | Carte 1 | Pourquoi |
|---|---|---|---|---|
| 1 | `3V3_ISO` | identique | identique | — |
| 3 | `PWM_ht` | identique | identique | rapide |
| **5** | `PWM_EN`, enable | défaut, en entrée sur GPIO11 | **PWM de consigne** (§2.3), en sortie EPWM6_B sur GPIO11 | rapide. Le shield la route déjà, aucune modification n'y est nécessaire |
| 7 | `PWM_bias` | identique | identique | rapide |
| **9** | `Vht_EN` | identique | **bit de vallée** (§2.5), en entrée sur GPIO22 | timing de l'ordre de la ns, vers le bloc de vallée de l'ePWM par la X-Bar d'entrée (vérifié, §2.6 point 3) |
| 11 | `Vht` | identique | identique | analogique |
| 13 | `I_Out_ht` | identique | identique | analogique |
| 15 | `I_Shunt_ht` | identique | identique | analogique |
| 17 | bit de défaut | `I_ACS` | `I_ACS` si les capteurs ACS37030 sont montés, sinon **réserve** | seul chemin vers un CMPSS : à garder pour une mesure de courant rapide |
| 19 | `V_bias` | identique | identique | analogique |

Par rapport à la branche, seules les broches 5 et 9 changent. Toutes deux
**changent de sens** :
- la broche 5 passe d'entrée à sortie du C2000. Elle redevient une sortie,
  conforme à ce que la documentation du shield prévoit pour `PWM_EN` ;
- la broche 9 passe de sortie à entrée.

**Connecteur annexe proposé** : 2×3 broches, avec la même alternance.

| | |
|---|---|
| 1 `VREF_ADC` | 2 `VREFLO_SENSE` |
| 3 `Vht_EN` | 4 GND |
| 5 `nFAULT` | 6 GND |

**Les vérifications.**

1. ~~Structure de `nFAULT`~~ : **vérifiée le 2026-11-28** sur la netlist du
   shield. C'est une liaison point à point, pas un OU câblé : `J4.13` →
   R22 (100 Ω) → `~{FAULT_MCU}`, avec C22 (100 pF) et la double diode D23
   (BAT54S) vers `3V3_ISO_GPIO` et GND, puis la broche B28 du devkit
   (GPIO33). Aucune autre carte ne la pilote, et il n'y a pas de tirage sur
   le shield. La sortie push-pull d'U19 convient. Si aucune carte n'est
   branchée, la ligne flotte : il faut un tirage interne sur GPIO33, ou une
   résistance sur la carte comme R37 aujourd'hui.
2. ~~La voie de la consigne~~ : **vérifiée le 2026-11-28**. EPWM6_B est
   une voie HRPWM.
   - **GPIO11, mux 1 = EPWM6_B** : SPRSP85D p.54 (F28P550SJ) et SPRSPC5
     p.49, Table 5-6 (F28P551SG, la puce du devkit B). Les deux sont lus
     sur l'image.
   - **HRPWM sur la voie B** : le TRM SPRUJ53D p.2498 (§19.15) dit
     « Implemented using the A and B signal path of PWM ». La fiche SPRSPC5
     p.169 (§6.18.2) dit aussi : « For each ePWM module, there are two HR outputs »,
     sur Channel A et sur Channel B.
   - **HRPWM sur ePWM6** : SPRSPC5 p.8, Table 4-1, lue sur l'image, donne
     pour le F28P551SG 24 voies ePWM dont 12 en haute résolution. Ni la
     fiche ni le TRM ne nomment les modules. C'est le fichier
     `driverlib/.meta/pinmux.js` de SysConfig (C2000Ware 26.01) qui liste
     `hrpwm : EPWM1 … EPWM6` pour F28P55x et F28P551x : 6 modules × 2 voies,
     soit 12, ce qui concorde avec la fiche. **ePWM6 est le dernier module
     équipé** : ePWM7 à ePWM12 n'ont pas de HRPWM.

   Le trio 100 Ω / 100 pF ajoute environ 10 ns, ce qui reste négligeable à
   1 MHz.
3. ~~Le bit de vallée sur GPIO22~~ : **vérifié le 2026-11-30** dans le TRM
   SPRUJ53D. Toutes les pages ci-dessous sont lues sur l'image.
   - **N'importe quelle GPIO** peut entrer dans la X-Bar d'entrée : « The
     input of each Input X-BAR instance (INPUTx) can be any GPIO » (p.1325,
     §11.1). Le choix se fait par INPUTxSELECT.
   - **Chemin le plus court** : INPUT1 à INPUT3 vont directement sur
     TZ1/TRIP1 à TZ3/TRIP3, et INPUT6 sur TRIP6, sans passer par l'ePWM X-Bar
     (p.1327, Table 11-1). TRIP4 à TRIP12, hors TRIP6, passent en plus par
     l'ePWM X-Bar (p.2409, §19.2).
   - **Vers le bloc de vallée** : DCTRIPSEL choisit le TRIPIN qui alimente
     DCAH, DCAL, DCBH ou DCBL (p.2468, Figure 19-50). DCFCTL[SRCSEL] envoie
     ensuite l'un des DCxEVTy au bloc de vallée (p.2476, §19.11.4.3). Ce bloc
     mesure la période d'oscillation et retarde la commutation.
   - **Deux contraintes de réglage** :
     - la qualification de GPIO22 doit être **asynchrone** (GPxQSEL = 11b,
       p.2409), sinon la synchronisation ajoute des cycles d'horloge ;
     - l'impulsion du bit doit durer au moins **3 cycles de l'horloge ePWM**
       (p.1325, Note).
   - Si INPUT1 à INPUT3 servent à la vallée, la zone de déclenchement TZ
     correspondante ne doit pas être activée sur ce module.

   Le trio 100 Ω / 100 pF ajoute environ 10 ns au retard **POSÉ** du §2.5.
4. **La charge capacitive de `VREF_ADC`** : **calculée le 2026-11-30**, en
   forme fermée, sans SPICE. La charge **n'est pas un problème** pour la
   stabilité : ajouter la carte HT **améliore** la marge. La conclusion
   reste à confirmer par le modèle constructeur ou au banc.
   - **Montage** : U8 (TLV9151) en suiveur, contre-réaction prise **avant**
     R58 (10 Ω), d'après la décision #29 du shield.
   - **Charge relevée** :
     - carte HV : cinq branches 10 Ω + 100 nF en parallèle derrière
       `J3.15`, une par REFIN (R5/C6, R10/C8, R25/C22, R39/C30, R46/C35),
       relevées sur la netlist ;
     - carte HT : quatre REFIN, aujourd'hui sur `3V3_ISO` sans réseau
       propre. Le calcul suppose la même convention que la carte HV, une
       branche 10 Ω + 100 nF par REFIN.
   - **Modèle** :
     - GBW de 4,5 MHz, avec un second pôle placé pour donner 60° de marge à
       G = +1 (SBOS986E p.12, tbl 6.7) ;
     - impédance de sortie en boucle ouverte Zo plate, environ 650 Ω sous
       1 MHz (p.19, Fig. 6-26) et 525 Ω à 1 MHz (p.12). Zo est balayée de
       300 à 1500 Ω, parce que la fiche ne la donne pas sous 3,3 V ni au
       courant de sortie réel.
   - **Résultats** (marge de phase / dépassement indiciel) :

     | Charge | Zo 650 Ω | Zo 1500 Ω |
     |---|---|---|
     | HV seule (aujourd'hui) | 72° / 0,3 % | 58° / 11 % |
     | HT seule, 10 Ω + 100 nF par REFIN | 70° / 1 % | 55° / 13 % |
     | **HV + HT** | **78° / 0 %** | **66° / 4 %** |
     | HT seule, 4 × 100 nF **sans** 10 Ω | 62° / 6 % | 46° / 22 % |
     | Une seule branche 10 Ω + 100 nF | 62° / 9 % | 46° / 24 % |

   - **Pourquoi plus de capacité aide** : le zéro de R58 et de la capacité
     totale, $\Large f_z = \frac{1}{2\pi R_{s} C}$, descend sous la
     fréquence de croisement, autour de 80 kHz. La zone dangereuse est une
     charge **faible et sans résistance série** : 10 à 100 nF nus donnent 14
     à 36°. Aucune carte prévue n'est dans ce cas.
   - **La nappe vers la carte HV** ne change rien : 0 à 1 µH en série
     (**POSÉ**) laissent la marge à 78–80°.
   - **Limite du modèle** : confronté à la Fig. 6-28 de la fiche (G = +1,
     charge de 1 à 4,7 nF), il s'écarte de −12 à +26 points de dépassement.
     Ce domaine est hors de nos cas, mais l'écart borne la confiance. Sans
     carte branchée (environ 100 pF de nappe, **POSÉ**), il donne 22°, alors
     que la Fig. 6-29 donne environ 45° : le modèle est pessimiste aux
     faibles charges. La fiche ne couvre pas les charges de plusieurs
     centaines de nF.
   - **Effet de bord, en continu** : le courant des REFIN traverse R58 hors
     de la boucle. Avec $R_{REFIN}$ de 81 à 111 kΩ (valeur citée par la
     décision #29 du shield), neuf REFIN tirent jusqu'à 0,37 mA. Cela fait
     3,7 mV de chute, soit environ 0,11 % d'erreur de gain entre `VREF_ADC`
     et VREFHI. Les cinq REFIN de la carte HV seule donnent 0,06 %. L'erreur
     dépend du nombre de cartes branchées. Elle est à calibrer, ou à
     supprimer en prenant la contre-réaction après R58, ce qui ferait
     revoir la stabilité.
   - **Sur la carte HT** : en passant sur `VREF_ADC`, il faudra un réseau
     10 Ω + 100 nF par REFIN, comme sur la carte HV, soit 4 R et 4 C. C'est
     la condition du tableau. Sans les 10 Ω, la marge tombe à 46° au pire.
5. **Accès unique.** Ces réseaux sortent aussi sur `J4` : `PWM_EN` en
   broche 11, `Vht_EN` en broche 19. Sur `J4.11`, il y aurait donc une PWM
   à 1 MHz. Comme pour toute nappe dupliquée, on ne câble jamais deux
   cartes sur le même réseau.

**Pas de référence locale.** Une ATL431 sur la carte HT a été envisagée le
2026-11-28. Elle est abandonnée si le connecteur annexe est retenu : il
apporte `VREF_ADC`, conformément à la décision du shield, et garde la
ratiométrie avec l'ADC du C2000. Depuis le 2026-12-16, les quatre REFIN
sont sur `VREF_ADC`, par 10 Ω + 100 nF chacun, et le signal entre par la
barrette J4. **Sans J4 câblé, aucune mesure AMC n'est valide.**

**Coût.**
- Un petit connecteur 2×3 par carte.
- Trois réseaux existants à router vers lui sur le shield : `VREF_ADC` /
  `VREFLO_SENSE`, `Vht_EN` et `nFAULT`.
- Rien à changer sur le shield pour les broches 5 et 9 de `J21`.
- Sur la carte HT, il faut :
  - déplacer U19 de `J2.5` vers le connecteur annexe ;
  - déplacer Q4 (`Vht_EN`) de `J2.9` vers le connecteur annexe ;
  - câbler la consigne sur `J2.5` et le bit de vallée sur `J2.9`.

## 3. Les points de la grille

On calcule chaque point avec une charge résistive, P = Vout²/R et η = 0,85.
En DCM, Ipk = √(2·Pin/(L·f)). En CCM, on prend la valeur moyenne et
l'ondulation du courant primaire. Le calcul est à refaire à l'étape 0, en
fermant la frontière DCM/CCM plus finement.

| Câblage | Vout | P | Vin 11 V | 15 V | 20 V | 25 V |
|---|---|---|---|---|---|---|
| Parallèle | 5,5 V | 14,4 W | CCM, Ipk 5,54 A | CCM 5,22 | CCM 5,01 | CCM 4,89 |
| Parallèle | 6,3 V | 18,9 W | CCM, **Ipk 6,55 A** | CCM 6,12 | CCM 5,84 | CCM 5,68 |
| Série | 5,5 V | 3,6 W | CCM, Ival 0,24 A | CCM, Ival 0,05 A | **DCM** 2,06 | **DCM** 2,06 |
| Série | 9,0 V | 9,6 W | CCM 3,53 | CCM 3,42 | CCM 3,38 | CCM, Ival 0,06 A |
| Série | 12,6 V | 18,9 W | CCM, D = 0,534, Ipk 5,25 | CCM 4,96 | CCM 4,81 | CCM 4,75 |

Au total, **20 points**. Tous restent sous la protection à 8,43 A et sous
Isat.

**À retenir :**
1. **Presque toute la grille est en CCM.** Seuls deux points sont en DCM, et
   trois autres sont à la frontière (Ival < 0,3 A). Le régime DCM n'existe
   que **en charge légère et pendant la montée progressive de Vout**.
2. **Le seul point où D dépasse 0,5 est 11 V / 12,6 V.** C'est le seul où la
   compensation de pente est obligatoire.
3. **Le passage DCM/CCM** se traverse en série à 5,5 V, et pendant la
   montée progressive. Il faut y ajouter des points de grille, pour ne pas
   le juger sur deux coupes.

## 4. La loi hybride

> **Hors périmètre depuis la révision 4** : conservé pour mémoire. Le §4.6,
> la compensation de pente, reste en vigueur pour le PCMC.

### 4.1 Le matériel le permet déjà

La porte ET U13 fait conduire Q1 pendant :

$$\Large t_{on} = \min\left(t_{PWM},\ t_{trip}\right)$$

- **En PCMC**, le C2000 donne une largeur maximale, et c'est la consigne de
  courant qui coupe.
- **En mode largeur**, la consigne est garée au-dessus du besoin, et c'est
  la largeur du PWM qui coupe.

La protection fixe à 8,43 A reste **armée dans toutes les variantes** (§6.3).

### 4.2 Le domaine du mode largeur

En charge légère, le convertisseur est en DCM (§3). En DCM, le procédé
commandé par la largeur est du premier ordre.

### 4.3 Le plancher de puissance : à mesurer, pas à annoncer

L'énergie transférée par une impulsion en DCM vaut :

$$\Large P_{transf} = \frac{\left(V_{in}\,t_{on}\right)^2 f_{sw}}{2L}$$

Ce calcul **ne suffit pas** pour des impulsions courtes :
- À l'allumage, la décharge du nœud perd environ ½·C_nœud·V_ds²·f. Avec les
  2 nF POSÉS et V_ds ≈ Vin, cela fait **125 mW à 25 V**. Le pic de courant
  de cette décharge dépasse de loin le courant magnétisant d'une impulsion
  de 40 ns.
- Le t_on minimal réel est fixé par l'étage de puissance : pilote, montée
  et descente de Q1. Il n'est pas fixé par le tw(PWM) ≥ 20 ns du MCU
  (SPRSP85D p.173).

**Le gain de plancher du mode largeur sur le PCMC est donc une question
ouverte, à mesurer aux étapes 4 et 5.** L'ordre de grandeur annoncé dans la
discussion, un facteur 40, est retiré. Le **repli continu en fréquence**, à
largeur et courant minimaux, est ajouté comme quatrième variante de
comparaison en charge légère.

**Le HRPWM est indispensable dans ce mode.** La puissance varie comme le
carré de la largeur :

$$\Large \frac{\Delta P}{P} = 2\,\frac{\Delta t_{on}}{t_{on}}$$

Un pas de 6,67 ns sur 40 ns donne un saut de 33 %. Un pas HRPWM de 310 ps
donne 1,5 %.

### 4.4 La montée progressive

La charge est résistive : la puissance vaut Vout²/R. La charge légère
n'apparaît qu'à la montée de Vout depuis 0, et à vide. **La montée
progressive est le scénario qui exerce le passage de mode.**

### 4.5 Le passage d'un mode à l'autre

**La linéarisation n'est valable qu'en DCM.** L'énergie d'un cycle vaut :

$$\Large E = \tfrac{1}{2}\,L\left(I_{pk}^2 - I_{val}^2\right)$$

avec I_val = 0 en DCM. La conversion u → Ipk = √(2u/(L·f)) ne vaut donc
qu'en DCM, et le gain vu par la boucle **n'est pas le même** en CCM. Il
dépend de Vin et de D.

- **Le passage de mode se fait en DCM par construction** : il est déclenché
  en charge légère. La linéarisation y assure la continuité. L'étape 0
  vérifie que le seuil de passage est bien en DCM en tout point de la
  grille.
- **En CCM**, la boucle externe du PCMC commande Ipk directement. La
  variation de gain sur la grille est **mesurée** à l'étape 0. Elle n'est
  pas supposée nulle.
- **L'estimation de Vin** en mode largeur se fait par t_trip, au dernier
  cycle en PCMC, ou par la pente. Le choix est à arbitrer (§9).
- **L'hystérésis h** se règle de façon à garantir une seule bascule par
  traversée.

### 4.6 La compensation de pente (PCMC, voie A)

- **Valeur :** Se = m₂/2. Avec m₂ = Vout/L = 1,26 A/µs au coin 11 V /
  12,6 V, on obtient **0,63 A/µs**, soit **69 mV/µs** au comparateur (×11, 110 mV/A ; les 64 mV/µs des révisions précédentes venaient du gain périmé ×10,09). Cette
  valeur est déduite (le point de départ de
  `piste-regulation-courant-crete.md` §4.2 était 0,65 A/µs, **POSÉ**).
- **Réalisation :** une rampe RC chargée pendant la conduction et remise à
  zéro à la coupure, **sans tampon** (concepteur, 2026-12-16 ; valeurs et
  vérification dans `simulation/rampe/README.md`), puis sommée sur l'entrée de mesure
  du comparateur COMP_REG. **La rampe RC est exponentielle**, donc Se varie
  pendant la conduction. La valeur de α avec la rampe RC se calcule après
  le dimensionnement de R et C (reste de l'étape 0) et se vérifie à l'étape
  3 ou 4, avec la rampe exponentielle réelle. L'étape 2 valide le mécanisme
  avec une rampe linéaire (révisé le 2026-12-13, revue du gendarme). **Le générateur de rampe du CMPSS ne sert pas ici** : il
  appartient à la voie B. La voie A, avec sa consigne filtrée, ne peut pas
  porter de rampe.

### 4.7 Variante : la bascule au passage DCM/CCM

Cette variante a été proposée par le concepteur le 2026-11-28 : le mode
largeur pendant tout le DCM, le PCMC pendant tout le CCM. Elle utilise le
même matériel que l'hybride, **à condition que le détecteur de vallée du
§2.5 soit présent**. Seul le critère de bascule change dans le firmware.

- **Détection du mode :** le bit de vallée (§2.5). Si des vallées
  apparaissent avant l'allumage suivant, on est en DCM. **C'est la seule
  méthode retenue.** L'estimation de I_val par le calcul est écartée : elle
  supposerait de connaître Vin, qui n'est pas mesurée.
- **Hystérésis :** la frontière se déplace avec Vin, Vout et la charge. Il
  faut au moins N cycles consécutifs avec vallée pour passer en mode
  largeur, et N sans vallée pour en revenir. N est réglé en simulation.
- **Sans le détecteur de vallée,** cette variante sort de la comparaison.
- **Ce qu'elle gagne sur l'hybride :** aucune compensation de pente ni
  aucun blanking ne limitent le DCM ; le procédé y est du premier ordre.
- **Ce qu'elle perd :** sur tout le DCM, la limitation intrinsèque et la
  compensation des variations de Vin propres au PCMC disparaissent. Or ce
  sont justement les points où le PCMC n'a pas de défaut, puisqu'il n'y a
  pas de sous-harmonique en DCM.
- **Elle ne change rien en CCM :** le zéro à partie réelle positive est une
  propriété du procédé, et le PCMC ne le supprime pas. Il supprime le
  double pôle et donne la compensation de Vin.

**Les deux hybrides sont comparés** : bascule au plancher (§4.5) et bascule
au passage DCM/CCM. Sur cette grille, presque toute en CCM (§3), ils ne
diffèrent que sur quelques points et pendant la montée progressive.

## 5. Les métriques

| Métrique | Définition | Seuil (à arbitrer, §9) |
|---|---|---|
| Marges | marges de gain et de phase sur toute la grille | MP ≥ 45°, MG ≥ 6 dB |
| Échelon de charge | dépassement et temps d'établissement de Vout | — |
| Échelon de Vin | passage de 11 à 25 V : écart de Vout | — |
| Démarrage, filament froid | Ipk max ; **nombre de déclenchements de la protection à 8,43 A** ; temps pour atteindre Vout | aucun déclenchement de la protection en PCMC |
| Charge légère | ondulation de Vout ; spectre de la puissance transférée sous 20 kHz | aucune raie audible |
| Sous-harmonique | perturbation du courant de vallée (ou de t_on) d'un cycle au suivant, après une perturbation initiale connue. Le rapport Ipk(n+1)/Ipk(n) ne convient pas : à consigne fixe, Ipk est constant (gendarme, révision 4, P5) | aucune alternance en régime établi |

## 6. Règles d'équité

### 6.1 Deux points de réglage

**Les deux points de réglage ont D < 0,5.** Aucun ne contient le seul cas
où la rampe est nécessaire, 11 V / 12,6 V. Ce coin est donc un **point de
vérification des marges** pour les deux lois, sans réglage propre
(concepteur, 2026-12-12, §9 point 11).

**Correcteurs** (concepteur, 2026-12-12, §9 point 12) :
- VMC : un type III (PID avec un pôle), qui compense le double pôle LC ;
- PCMC : un PI avec un pôle ;
- fréquence de coupure commune : **2 kHz**. 1 kHz tombe sur la résonance
  LC du VMC en CCM (0,9 à 1,06 kHz) : aucun type III n'y donne un
  croisement unique (étape 0, §H.3). Décision du concepteur, 2026-12-12 ;
- marge de phase : **60°** pour les deux lois, avec un minimum de 45° sur
  toute la grille.

Chaque loi est réglée à la même fréquence de coupure et à la même marge de
phase, **en deux points distincts** :
- **R1 : 15 V / 12,6 V en série, 18,9 W**, en CCM. Le VMC y subit le zéro
  à partie réelle positive.
- **R2 : 25 V / 5,5 V en série, 3,6 W**, en DCM franc. Le point 20 V /
  5,5 V est à 91 % de la frontière : trop fragile pour un point de réglage.

**À l'étape 0, recalculer D en R1 avec les pertes.** Sans pertes, D vaut
0,456 ; avec elles, il se rapproche de 0,5.

**Deux comparaisons :**
1. **À fréquence de coupure commune.** Le filtre de consigne du PCMC (2ᵉ
   ordre à 20 kHz) plafonne cette fréquence, et bride donc le VMC.
2. **À la bande passante maximale de chaque loi**, avec MP ≥ 45°. Une loi
   n'est jugée meilleure que si elle l'est dans les deux comparaisons, ou
   si l'écart s'explique par un élément identifié, comme le filtre de
   consigne.

Une conclusion sur la robustesse d'une loi n'est retenue que si elle se
vérifie **avec les deux réglages**.

### 6.2 Les retards communs

Le retard de l'AMC0311R, le retard numérique (1 à 1,5 T) et l'ISO7710 du
PWM s'appliquent à toutes les variantes. La chaîne de courant (§2.2) et la chaîne
de consigne (§2.3) s'appliquent au PCMC.

### 6.3 La protection et l'information sur Vin

- **La protection fixe à 8,43 A est armée dans toutes les variantes.** Au
  démarrage à froid, elle limite donc aussi le VMC. La métrique compte ses
  déclenchements, au lieu de tester seulement Ipk < seuil. Un PCMC qui
  limite par sa consigne ne la déclenche jamais ; un VMC qui s'appuie sur
  elle la déclenche à chaque cycle.
- **Le VMC n'a aucune information sur Vin**, ni mesure, ni retour de
  courant. C'est une propriété de la loi, pas un biais du banc. Elle est
  déclarée comme telle, et elle limite la portée du résultat.

## 7. La progression

Chaque étape a sa formule fermée, sa valeur attendue et sa tolérance.

| Étape | Contenu | Validation |
|---|---|---|
| **0. Analytique** | mode de chaque point (§3, affiné) ; procédés petits signaux des deux variantes, en DCM et en CCM ; correcteurs réglés en R1 et R2 ; carte des marges ; valeur attendue de chaque ajout de l'étape 4 ; **table des constantes de temps** (2 nF avec la fuite, 20 ns, τ de U14, blanking) **comparées au pas maximal** | c'est la référence : écrite avant toute netlist |
| **1. Commutation idéale, boucle ouverte** | ngspice ; interrupteur et diode idéaux, k = 1 ; Cout et son ESR ; charge R | **CCM :** D/(1 − D) = Vout/Vin. **DCM :** Vout = Vin·D·√(R/(2Lf)). Tolérance 2 % |
| **2. Boucle de courant seule** | consigne fixe ; **Vout tenue par une source raide sur Cout** (12,6 V), pour que m₂ = Vout/L soit connu ; R1, puis le coin 11 V / 12,6 V, avec et sans rampe. Le retard t_d est un **retard pur de 124 ns** ; il est remplacé élément par élément à l'étape 4. **Mesure :** une perturbation connue du courant de vallée est injectée au cycle n₀, puis on suit sa décroissance ou sa croissance cycle après cycle | **dépassement :** ΔI = m₁·t_d = 0,136 A à 11 V, à 10 % près. **Rapport α :** −(m₂ − Se)/(m₁ + Se), avec m₂ calculé sans chutes résistives (le banc est idéal), à ±0,03 près. Sans rampe, à 11 V / 12,6 V, α = **−1,145** : il se mesure sur les premiers cycles, avant que le cycle limite ne sature. Avec Se = 0,63 A/µs, α = **−0,364** |
| **3. Boucles externes** | VMC, PCMC, correcteurs de l'étape 0 ; fc et MP mesurées par injection | fc à ±10 %, MP à ±5° de l'étape 0 |
| **3 bis. Contrôle du modèle continu** | en R1 et R2, contrôleur **réellement échantillonné** (échantillonneur-bloqueur sur horloge, source B), comparé au modèle continu avec retard ; repliement de l'ondulation de Vout (30 mV crête à crête, intention §7) | MP à ±5° près entre les deux modèles ; sinon le modèle continu est abandonné |
| **4. Réalisme, un ajout à la fois** | dans cet ordre : clamp SMCJ43A et C_nœud de 2 nF, puis la fuite (**jamais la fuite sans le clamp et la capacité**, faute J5) ; corps de diode du redresseur ; blanking ; pôle et retard de l'AMC0311R ; retard numérique de 1 et 1,5 T ; quantification HRPWM (`floor()`) ; retards comparateur, portes et pilote ; **ondulation de consigne, avant la quantification HRPWM** : PWM de période exactement T, phase φ, retard de l'ISO7710, filtre réel, puis COMP_REG, avec un balayage de φ (8 valeurs ou plus), du rapport cyclique de consigne et de fc (5 et 20 kHz), avec et sans rampe. La valeur attendue vient de la série de Fourier évaluée à t_trip, avec Δt_trip = r/(m₁ + Se) ; ESR à 0,5× et 1× | chaque ajout est comparé à sa valeur attendue écrite à l'étape 0, avec sa tolérance |
| **5. Modèles constructeur, quelques points** | LTspice, `gen_asc.py` : IPD050N10N5, SMCJ43A, fuite ; **Q2, U12 et D4 restaurés** | Ipk à 5 % de l'étape 4 ; Vds crête comparé aux enveloppes existantes (`results/envelope_18w9_*.csv`) |
| **6. Grille réduite** | commutation sur environ 8 points (les coins, la frontière DCM/CCM, R1, R2) × 2 variantes × 4 scénarios, soit environ 64 cas ; le reste de la grille est couvert par le modèle échantillonné de l'étape 0, validé à l'étape 3 aux points R1, R2 et coin avec les correcteurs de R1 (révisé le 2026-12-13) | réduction justifiée par l'accord entre étapes 0 et 3 ; le coût est chiffré sur le cas témoin avant lancement |

## 8. Règles d'exécution

- Tout passe par `sim-spice` : `lance()`, ou `campagne()` dès qu'il y a un
  lot, avec un cas témoin chronométré et `attendu` renseigné.
- `gendarme.py` avec une fiche `banc.toml` par étape. L'agent
  `gendarme-simulation` intervient avant l'étape 1 et après chaque
  conclusion.
- Les cas d'une même étape partent en parallèle (`exige_lot`).
- La fenêtre d'un échelon de charge se dimensionne sur τ = R·Cout (1,4 ms
  en parallèle, 5,5 ms en série) et sur l'établissement de la boucle. Elle
  est raccourcie avant la distribution des cas.
- Figures sur fond sombre.

## 9. À arbitrer avant l'étape 0

1. ~~Les deux points de réglage~~ : **R1 et R2 retenus** par le
   concepteur le 2026-12-12 (§6.1).
2. Les seuils des métriques (§5).
3. ~~La valeur du blanking~~ : **150 à 250 ns, balayé** (concepteur,
   2026-12-12).
4. ~~L'estimation de Vin de l'hybride~~ : sans objet, les hybrides sont
   reportés (révision 4).
5. ~~Les choix de la chaîne de consigne~~ : **PWM à fsw, synchronisé**
   (concepteur, 2026-12-12). Le filtre et la pleine échelle restent
   POSÉS et balayés (§2.3).
6. ~~Le retard de l'AMC0311R~~ : **vérifié le 2026-11-28**, 3,2 µs max
   (§2.4). Ce n'est plus un point ouvert.
7. ~~Le matériel supposé de la carte 1~~ : un second comparateur et un
   blanking commun. Le détecteur de vallée est retiré (révision 4).
8. La répartition des broches (§2.6) : le connecteur annexe. S'il est
   retenu, REFIN vient de `VREF_ADC` et l'ATL431 locale n'est plus
   nécessaire. Ce point ne bloque pas la simulation.
9. ~~Topologie du filtre de consigne~~ : **RC-RC passif**, Q < 0,5
   (concepteur, 2026-12-12).
10. ~~Amplitude du PWM de consigne~~ : **tampon 74LVC1G17 alimenté par la
    référence 2,5 V** de l'ATL431, puis le diviseur (concepteur,
    2026-12-12). Le budget de courant de l'ATL431 est à vérifier.
11. ~~Coin 11 V / 12,6 V~~ : **point de vérification des marges, sans
    réglage propre** (concepteur, 2026-12-12).
12. ~~Correcteurs~~ : **type III pour le VMC, PI avec un pôle pour le
    PCMC ; coupure commune à 2 kHz (1 kHz est impossible, étape 0 §H.3) ;
    MP de 60°, minimum 45°** (concepteur, 2026-12-12). La comparaison à la bande maximale de chaque loi reste
    faite en plus (§6.1).

**Ce qui bloque quoi** (revue de la révision 2) :
- **L'étape 0 peut démarrer dès maintenant** pour la carte des modes, les
  procédés petits signaux du VMC, la table des constantes de temps et les
  valeurs attendues de l'étape 4.
- Les **correcteurs** et le **procédé du PCMC** sont écrits (étape 0,
  §H, 2026-12-12). Ils attendent la revue du gendarme.
- **L'étape 1** peut démarrer (recevable), une fois sa fiche `banc.toml`
  remplie.
- Les points 2, 3 et 4 ne bloquent pas avant l'étape 3.

## 10. Suite donnée aux verdicts du gendarme

### Révision 1

| Bloquant | Suite |
|---|---|
| 1. Vout non bornés, seuil de protection absent | grille chiffrée (§3) ; seuil de 8,39 A déclaré (§2.2) |
| 2. Linéarisation valable en DCM seulement | §4.5 réécrit, relation CCM ajoutée |
| 3. Chaîne de retard incomplète | TSV791, portes et chaîne de consigne ajoutés (§2.2, §2.3) |
| 4. Retard numérique non posé | POSÉ à 1 à 1,5 T, balayé (§2.4) |
| 5. Éléments physiques manquants | clamp et C_nœud avant la fuite, corps de diode, Q2/U12/D4 restaurés, table τ / pas (§7) |
| 6. « Facteur 40 » | retiré ; perte de C_nœud chiffrée ; repli en fréquence ajouté (§4.3) |
| 7. Équité | protection armée partout, déclenchements comptés ; asymétrie sur Vin déclarée ; deux points de réglage (§6) |
| 8. Formules, valeurs attendues et tolérances ; réduction de la grille | §7 |
| Réserves | modèle continu contrôlé par échantillonnage réel (étape 3 bis) ; ESR balayé ; ISO7710 marqué non vérifié ; chemins réels des fiches ; secondaire non flottant |

### Révision 2

| Point | Suite |
|---|---|
| N1. Aucun capteur de vallée sur la carte | détecteur déclaré dans le matériel de la carte 1, avec sa chaîne et son retard (§2.5) ; l'estimation de I_val est écartée ; sans détecteur, §4.7 sort de la comparaison |
| N2. Comptes incohérents | cinq variantes (§1) ; 160 cas (§7, étape 6) ; trois points à la frontière (§3) |
| N3. Identité du comparateur du PCMC | COMP_REG (second LMV7219) pour la régulation ; U16 reste la protection ; rampe sommée sur COMP_REG ; blanking commun (§2.5) |
| N4. Retard de l'AMC0311R | inscrit au §9, point 6 |
| Réserves | R2 déplacé à 25 V, en DCM franc ; seconde comparaison à la bande passante maximale (§6.1) ; D en R1 à recalculer avec les pertes ; rampe exponentielle (§4.6) ; GBP du TSV791 retenue au minimum, par prudence (§2.2). La contradiction sur Isat est résolue : 13,4 A, et l'intention est corrigée le 2026-11-28 |

### Révision 4 (décisions du concepteur, 2026-12-12)

Ce ne sont pas des verdicts du gendarme. La révision 4 n'a pas été relue.

| Décision | Suite |
|---|---|
| Plus d'ACS, plus de ZVS | détecteur de vallée retiré (§2.5) ; hybride par mode sans objet |
| Utiliser et valider deux modes : rapport cyclique, et limitation cycle par cycle où le PWM ouvre le cycle | deux variantes au lieu de cinq (§1) ; hybrides reportés (§4) |
| Capteur : shunt R19 et ampli | §2.2. Gain ×11 et seuil 8,43 A, relus sur la netlist du schéma (l'intention est périmée) |
| Consigne « précise, donc à faible fréquence, et synchronisée » | PWM de consigne à fsw sur EPWM3 (§2.3) |
| R1 et R2, blanking balayé | §9, points 1 et 3 |

### Révision 4 : verdict du gendarme (2026-12-12)

- **Recevables** : l'étape 0 pour le VMC, et l'étape 1.
- **Irrecevables** : le procédé PCMC et les correcteurs de l'étape 0, l'étape 2 telle qu'elle était écrite, et l'ondulation de consigne de l'étape 4.

| Point | Suite |
|---|---|
| P1. Pleine échelle sans la rampe | §2.3 : à redimensionner à l'étape 0, rampe comprise |
| P2. Prémisses de consigne non déclarées | §2.3 : phase φ POSÉE et balayée ; RC-RC passif et tampon sur la référence 2,5 V, choisis par le concepteur (§9, points 9 et 10) ; R et C de la rampe à dimensionner à l'étape 0 |
| P3. Procédé PCMC (Ridley, DCM, retard du filtre) | à écrire à l'étape 0 une fois les points 9 et 10 tranchés ; coin 11 V / 12,6 V en vérification (§6.1) |
| P4. Correcteurs | type III pour le VMC, PI avec un pôle pour le PCMC, 1 kHz, MP ≥ 45° (§6.1, §9 point 12) |
| P5. Étape 2 | réécrite : Vout raide, perturbation du courant de vallée, retard pur de 124 ns, tolérance ±0,03 (§7) ; métrique du §5 corrigée |
| P6. « Décalage fixe » | retiré (§2.3) ; ajout de l'étape 4 découpé et balayé en φ |
| P7. Valeurs périmées | plan corrigé (8,43 A, 69 mV/µs, 124 ns) ; `etape0_analytique.py` et son README à corriger avant de servir de référence |
| P8. Restes des hybrides et de la vallée | §1, §3, §5, §6 et §7 nettoyés ; §2.6 marqué périmé ; §4 hors périmètre |
| Réserves R1 à R8 | à reprendre au moment de l'étape concernée : fenêtre de l'étape 1 de 40 ms ou conditions initiales analytiques (R1) ; HRPWM et synchronisation à vérifier au TRM (R3) ; offset de COMP_REG (R5) |
