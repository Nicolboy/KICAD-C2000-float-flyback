# KICAD-C2000-float-flyback

- **18.9W** — real-world target power, simulated efficiency up to 92.1%
- **+4.6 to +10.7 points** (simulated) efficiency from synchronous rectification (UCC24612) vs. body-diode, depending on operating point
- **107.2V → 58.4–63.5V** — secondary overvoltage, resolved by a TVS clamp sized through simulation (×1.6 margin vs. the 100V MOSFET rating)
- PCB **placed and routed by Claude Opus 5.6** (Anthropic) from the schematic, on 4 layers; DRC: 0 error, 0 unrouted net

Flyback power supply for vacuum-tube filament heating and a low-noise
preamp stage, designed in KiCad 10, with the control side (C2000)
galvanically isolated from the power stage. **Update 2026-10-25**: the
secondary is no longer floating/galvanically isolated from the primary
in the final assembly — only the control↔power barrier remains isolated;
see `doc/plan-isolation-4couches.md` for the current barrier scope.
200kHz, 11–25V in → 5.5–13V/3A out, secondary liftable 0–90V for
cathode/filament stress reduction. Synchronous secondary rectification
(UCC24612, direct Vds sensing — no firmware timing) validated by SPICE at
the real 18.9W target, including a secondary-side overvoltage finding and
the clamp that fixes it — see *Validation* below for the figures and
`doc/sim-vs-mesure.md` for the full data.

Alimentation flyback pour le chauffage de filaments de chauffage de tubes à vide, conçue sous KiCad 10 — le côté
contrôle (C2000) reste isolé galvaniquement de l'étage de puissance.
**Mise à jour 2026-10-25** : le secondaire n'est plus flottant/isolé
galvaniquement du primaire dans le montage final — seule la barrière
contrôle↔puissance reste isolée ; voir `doc/plan-isolation-4couches.md`
pour le périmètre actuel des barrières.

Convertisseur flyback 200kHz, 11-25V en entrée → 5,5-13V/3A en sortie.
Secondaire élevable de 0 à 90V par un pont symétrique 2×100kΩ (une
résistance vers Vout+, une vers Vout-) — pour réduire le stress 
cathode/chauffage et le bruit de fond sur un préamplificateur à tubes bas bruit (montage cascode).

<p align="center">
  <img src="doc/KICAD-HT-pcbway.png" alt="Rendu 3D de la carte d'alimentation flyback KiCad" width="700px">
</p>

**Le PCB de cette version a été placé et routé par Claude Opus 5.6** (Anthropic), à partir du schéma ;
voir [Placement et routage](#placement-et-routage).

---

## Le point de conception le plus notable

Le redressement synchrone secondaire (Q2) est piloté par un **UCC24612**, pas
par le C2000 : ce contrôleur détecte directement le Vds de Q2 (diode
emulation) et pilote sa grille tout seul — aucun signal PWM ni isolateur
dédié à faire traverser la barrière pour ce canal. Avant ça, la commande
passait par un ISO7710+UCC27517 secondaires pilotés en PWM depuis le C2000 :
un timing fixé par le firmware, « à l'aveugle », sans retour sur le vrai Vds
de Q2 — remplacé une fois ce défaut identifié. L'UCC24612 est alimenté
directement depuis Vout (VDD dans sa plage 4,5-28V, pas de bootstrap
nécessaire) ; côté primaire, le PWM traverse un ISO7710F, puis le driver
UCC27517.

Chaque composant de puissance (MOSFETs, clamp, condensateurs d'entrée et de
sortie) est sourcé avec sa propre fiche datasheet dans `composants-datasheets/data/carte-flyback/`
(dépôt interne, non public — pas de lien)
— page citée, base (absolue / recommandée / typique / calculée), jamais de
valeur choisie à l'oeil. Ce sourcing a d'ailleurs fait revenir deux fois sur
le choix de Cin et Cout : le premier calcul prenait le cas 13V/3A (39W)
comme pire cas, avant d'être recorrigé sur les vrais cas d'usage — deux
câblages de filament qui tombent à **la même puissance réelle** (18,9W) et
divisent par deux la contrainte de courant et d'ondulation retenue au départ.
Le détail (formules, marges, historique des choix) est dans
[`00-intention-conception.md`](00-intention-conception.md).

---

## Architecture

| Bloc | Rôle |
|---|---|
| Primaire | Fusible F1, Cin, Q1 (MOSFET N TO-252), clamp TVS D1 (boîtier SMC), U1 (UCC27517) |
| Isolation — commande | U3 (ISO7710F, PWM primaire), U4 (ISO7710F, consigne de courant), U10 (ISO7710, PWM de polarisation), U20 (VODA1275, commande de Q5 par `Vht_EN`) — pas de canal PWM pour le secondaire |
| Isolation — retours vers C2000 | U7 (AMC0311R, `Vht`/Vout), U9 (AMC0302R, `I_Shunt_ht`, courant primaire), U22 (AMC0302R, `I_Out_ht`, courant de sortie), U11 (AMC0311R, `V_bias`) — famille ratiométrique, référence `VREF_ADC` par J4 ; U19 (ISO7710F, défaut franc) |
| Secondaire (non isolé du primaire depuis 2026-10-25) | Q2 (MOSFET N potentiel bas, rectification synchrone), U12 (UCC24612, détection Vds, alimenté direct depuis Vout) + clamp TVS D4 (SMCJ54A), banc Cout, Q5 (interrupteur de sortie) |
| Polarisation (`polarisation.kicad_sch`) | Haute tension produite sur la carte par un petit flyback : Q8, T2 (LPR6235, 1:10), D12, piloté en PWM isolé (U10 + U27) depuis un LM317M dédié (Reg4) — plus de source 80V externe |
| Couplage | Coilcraft MSD1514-103ME, 1:1 (k=0,9798, fuite 0,40µH typ. datasheet), 10µH par enroulement |
| Limitation de courant | 100% primaire, indépendante du C2000 : ampli U14 (TSV791, ×11), protection à 8,43A (U16), régulation en courant crête avec rampe (U2, U5, U6), verrou U18 ; deux dépassements de suite verrouillent l'arrêt (U21, U23, U24). Seuil → ouverture de Q1 : 134ns typ, 203ns max (simulé). Voir [`justification-protection-courant.md`](doc/justification-protection-courant.md) |
| Connecteur C2000 | `J2` (`COM_HT`, IDC 2×10), aligné broche à broche sur `J21` du shield — remplace les anciens `CpuOut1`/`CpuIn1` (§18) |

L'isolation fonctionnelle (barrière contrôle↔puissance, via les AMC03xx/
ISO7710/VODA1275) est dimensionnée pour l'écart réel présent sur la carte,
pas pour la tenue diélectrique complète des isolateurs (5000V) — pas de
slot d'isolation dans le PCB. Le primaire et le secondaire de puissance,
eux, ne sont plus traités comme deux domaines isolés (2026-10-25) : voir
`doc/plan-isolation-4couches.md`.

---

## Le schéma est généré, les feuilles sont ensuite routées à la main

```
00-intention-conception.md      source de vérité (calculs, marges, sourcing)
        │
        ├── gen_symboles.py        → lib/custom_parts.kicad_sym
        │                            (UCC27517, ISO7710, MSD1514, MOSFET 3 broches)
        │
        └── gen_composants.py      → alim.kicad_sch / flyback.kicad_sch /
              ▲                       isolation.kicad_sch (feuilles hiérarchiques)
              │                       kicad_gen.py — primitives communes
        étiquettes globales uniquement, aucun fil posé par script
```

Une fois qu'une feuille a été reprise à la main dans KiCad (repositionnement
des composants, rotation, déplacement des étiquettes Référence/Valeur), elle
devient un **fichier de travail permanent** : les générateurs ne sont plus
rejoués dessus.

ERC sur la hiérarchie complète des 6 feuilles (`alim`, `flyback`,
`isolation`, `limitation-courant`, `polarisation` + racine) : 0 erreur,
4 avertissements connus et sans effet électrique.
Empreintes custom
(`lib_fp/*.pretty/`) pour l'inductance couplée MSD1514, le MOSFET TO-252 et le
condensateur KEMET A786MW (V-chip), toutes construites à partir des cotes
mécaniques des datasheets plutôt que d'une empreinte générique approximative.

---

## Placement et routage

Le PCB de cette version a été **placé et routé par Claude Opus 5.6**, à partir
du schéma (composants et liaisons seulement), avec un placeur-routeur qu'il a
écrit pour cette carte. Le concepteur a fixé les contraintes, relu la carte et
demandé les corrections.

| | |
|---|---|
| Dimensions | 100 × 98 mm, 4 couches |
| Composants | tous sur une face, dont 38 points de test nommés sur la sérigraphie |
| Isolement contrôle ↔ puissance | 3,6 mm |
| Isolement des nets 90V | 1,1 mm |
| DRC | 0 erreur, 0 liaison manquante, parité avec le schéma ; 4 écarts d'empreinte volontaires, exclus et commentés |

Méthode, outils et limites : [`outils/placement-pcb/seul/README.md`](outils/placement-pcb/seul/README.md).
La version précédente, placée et routée à la main, reste accessible par le tag
git `avant-etude-regulation`. Rien n'est encore mesuré sur une carte (CEM,
échauffement).

---

## Validation — simulation et mesure

| Étape                       | État                                   |
| --------------------------- | --------------------------------------- |
| Calcul analytique           | fait — [`00-intention-conception.md`](00-intention-conception.md) |
| Simulation LTspice (diode, 10W)       | étapes 1-4 faites, modèles réels (MOSFET Infineon, clamp D1) |
| Simulation LTspice (18,9W, synchrone) | faite — proxy UCC24612, clamp secondaire dimensionné |
| Redressement synchrone (KiCad)        | implémenté — UCC24612 (U12) + clamp D4 |
| Régulation : tension (VMC) ou courant crête (PCMC) | simulée — [étape 6](simulation/etape6/README.md), [étape 7](simulation/etape7/README.md) |
| Protection de courant        | calculée et simulée — [justification](doc/justification-protection-courant.md) |
| Court-circuit, démarrage, CEM conduite | simulés avec le cuivre du PCB — [étape 8](simulation/etape8/README.md) |
| Placement + routage PCB     | fait par Claude Opus 5.6 (DRC : 0 erreur, 2026-12-28) |
| Prototype                   | à fabriquer                            |
| Mesures au banc             | à faire                                |

Balayage à Vin=11/20/25V, 6V et 12V à 10W (+ un point à charge légère) :
rendement 84-91%, et la tension drain de Q2 dépasse déjà 100V (sa tenue
en tension) à Vin≥23V environ, sans clamp secondaire modélisé à ce
stade.

<p align="center">
  <img src="simulation/plots/envelope_eta_vds.png" alt="Rendement et Vds Q2 vs Vin, 10W, redressement par diode de corps" width="100%">
</p>

Autre résultat notable : la plupart des points réels fonctionnent en
**CCM**, pas en DCM comme une estimation rapide l'avait d'abord suggéré —
déterminé sur la forme d'onde (passage par zéro de I(L2)), pas supposé.
Comparé à un modèle Schottky générique simplifié (rapide mais pas le
composant réel) pour chiffrer la perte dans le clamp D1 :

<p align="center">
  <img src="simulation/plots/compare_real_vs_schottky.png" alt="Rendement modele reel vs simplifie, et perte dans le clamp D1" width="100%">
</p>

Rejoué à la cible réelle (**18,9W**) avec un proxy de redressement
synchrone : le dépassement empire (dès Vin=20V au point 12,6V ; les deux
points dépassent à partir de 25V, jusqu'à 107,2V) — indépendant du
redresseur, c'est une résonance de l'inductance de fuite. Le passage en
synchrone (UCC24612) apporte +4,6 à +10,7 points de rendement selon le
point, mais ne corrige pas la surtension :

<p align="center">
  <img src="simulation/plots/envelope_eta_vds_18w9.png" alt="Rendement et Vds Q2 vs Vin, 18,9W, Schottky vs reel+synchrone" width="100%">
</p>

D'où le clamp secondaire **D4 (SMCJ54A)**, qui ramène Vds_Q2 à 58,4-63,5V
(marge ×1,6) pour 0-0,76W de dissipation (marge ×6,6 vs les 5W du
composant) — comparé au SMCJ43A (même réf. que D1, déjà au BOM) qui tient
aussi mais coûte jusqu'à 3,5 points de rendement de plus au pire point :

<p align="center">
  <img src="simulation/plots/clamp_comparison_18w9.png" alt="Comparaison clamp secondaire SMCJ43A vs SMCJ54A, dissipation et tenue en tension" width="100%">
</p>

Le détail, le protocole de mesure et le tableau calcul / simulation /
mesure : [`doc/sim-vs-mesure.md`](doc/sim-vs-mesure.md) (§7/§7bis pour le
passage 18,9W) ; l'implémentation KiCad correspondante :
[`00-intention-conception.md`](00-intention-conception.md) §16.

### Régulation : tension ou courant crête

Les deux lois ont été simulées sur la même grille, avec deux réglages chacune.
La régulation en courant crête donne presque le même résultat avec ses deux
réglages. La régulation en tension dépend fortement du sien : stable mais
imprécise en DCM avec l'un, en cycle limite sur 5 des 6 points CCM avec
l'autre. La carte permet d'essayer les deux. Ci-dessous, courant crête en
orange, tension en bleu (tracée seulement là où elle est stable).

<p align="center">
  <img src="simulation/etape7/figures/fig_charge.png" alt="Échelon de charge, régulation en tension contre courant crête" width="100%">
</p>

### Protection de courant, cycle par cycle

Q1 est coupé dès que le courant dépasse 8,43 A, sans attendre le C2000. Un
dépassement isolé arrête seulement le cycle en cours. Deux dépassements de
suite verrouillent l'arrêt, jusqu'à ce que le PWM soit coupé pendant au moins
200 µs.

<p align="center">
  <img src="simulation/protection/figures/chronogramme.png" alt="Chronogramme simulé : deux dépassements de suite verrouillent le défaut, avec l'état des portes logiques" width="100%">
</p>

À gauche, les signaux simulés sous ngspice ; à droite, l'état des portes à
l'instant du curseur. L'étage de puissance y est réduit à une pente de
courant : le pic de commutation n'est pas représenté.

Une version interactive montre aussi la régulation normale, le dépassement
isolé, le réarmement et le défaut un cycle sur deux, étape par étape :
[`chronogramme.html`](simulation/protection/chronogramme.html), à télécharger
puis à ouvrir dans un navigateur.

### Étape 8 : la carte dessinée, simulée avec son cuivre

Les inductances et les capacités du cuivre sont calculées à partir du fichier du
PCB (méthode PEEC, quatre couches), puis placées dans la simulation LTspice de
l'alimentation. La boucle de puissance primaire fait 4,8 nH, la secondaire 6,1 nH.

<p align="center">
  <img src="simulation/etape8/figures/champ_proche.png" alt="Courant dans le cuivre du dessus, courant de retour dans la couche interne, et champ magnétique au-dessus de la carte" width="100%">
</p>

**Lire cette figure**, à 25 V → 6,3 V / 3 A (plus c'est clair, plus c'est intense) :

- **À gauche**, le courant alternatif sur la face du dessus : il reste groupé autour
  de T1, Q1, Q2 et de leurs condensateurs.
- **Au centre**, la première couche interne : le courant de retour passe juste sous
  le courant aller. C'est ce qui garde les boucles petites.
- **À droite**, le champ magnétique 10 mm au-dessus : 25 A/m environ au plus fort, à
  côté de T1. Ce maximum est approché : le courant est supposé traverser T1 en ligne
  droite, et le champ de fuite de T1 n'est pas compté.

**Le champ électrique**, à 15 V → 12,6 V / 1,5 A, suit les tensions et non les courants :

<p align="center">
  <img src="simulation/etape8/figures/champ_electrique.png" alt="Champ électrique efficace 10 mm au-dessus de la carte" width="60%">
</p>

Le maximum, 230 V/m environ à 10 mm, est au-dessus de Q1, dont le drain commute. Toute
la zone secondaire apparaît aussi : sa masse est isolée et bouge de 17 V crête à crête.

**À 3 m, ce sont les câbles qui rayonnent, pas la carte.** Les tensions entre les masses
excitent les câbles, qui servent d'antennes : 66 dBµV/m vers 53 MHz, pour un repère de
40. Les boucles de puissance seules restent sous 0 dBµV/m. C'est un ordre de grandeur,
sans mesure pour le confirmer, avec une longueur de câbles supposée.

<p align="center">
  <img src="simulation/etape8/figures/champ_lointain.png" alt="Champ calculé à 3 m : câbles et boucles de la carte, face au repère CISPR 32 classe B" width="100%">
</p>

**Outils** : Python (NumPy, SciPy) pour le calcul du cuivre, avec un solveur PEEC écrit
pour ce projet et vérifié sur trois cas de solution connue (1,8 % d'écart au pire) ;
KiCad pour lire la géométrie ; LTspice pour les courants et les tensions ; Matplotlib
pour le tracé. Les inductances et la capacité de `SW_PRI` sont recoupées à 5 % près par
[kicad2ems](https://github.com/lowprocess/kicad2ems), un solveur indépendant.

Le bruit renvoyé dans les fils d'alimentation est relevé par une RSIL simulée
(50 µH / 50 Ω) et comparé à la limite CISPR 32 classe B, prise comme repère :

<p align="center">
  <img src="simulation/etape8/figures/cem_conduite.png" alt="Émissions conduites simulées : mode commun et différentiel, effet de la masse, des hypothèses et d'un filtre" width="100%">
</p>

- **Carte seule, à 15 V** : 47 dB au-dessus du repère vers 6,8 MHz, par mode commun à
  travers T1. Relier `VOUT_N` à `GND` ramène l'écart à 34 dB.
- **Avec cette liaison, un filtre d'entrée et un amortisseur sur Q2** (ces deux
  derniers absents de la carte actuelle) : 11 dB au-dessus, vers 26 MHz.
- **Le cuivre** ajoute 4,5 dB au mode différentiel à 200 kHz et environ 13 dB
  au-dessus de 7 MHz. Il ne change presque pas le mode commun.

C'est une estimation, pas un essai de conformité. Elle dépend de valeurs supposées,
d'abord la capacité entre enroulements de T1 (30 pF).

La même étude couvre le démarrage (aucun déclenchement), le pic d'allumage et le
court-circuit en sortie : la protection coupe à 15 et 25 V. À 11 V, la coupure
n'est pas garantie et le C2000 doit surveiller la tension de sortie.
Méthode, limites et valeurs supposées : [étape 8](simulation/etape8/README.md).

### Linéarisation HV_BIAS (étage d'origine, remplacé)

> Cette étude porte sur le premier étage de polarisation (source 80V externe
> et boucle MCP6001). Il est remplacé sur la carte actuelle par un flyback.
> Elle reste ici pour la méthode.


La boucle qui linéarise la polarisation flottante du secondaire (MCP6001 +
Q6/Q7, contre-réaction sur HV_BIAS) a d'abord été validée avec des modèles
idéaux, puis rejouée avec les composants réels (MMBF170, MCP6001 paramétré
depuis sa datasheet) une fois le schéma modifié. Ce passage aux modèles
réels a révélé un défaut invisible sur le schéma seul : à consigne figée,
la boucle part en oscillation auto-entretenue — un cycle limite qui
grandit puis se stabilise en amplitude constante, pas du bruit de
simulation, confirmé en figeant `VAR_GATE` et en observant le régime sur
plusieurs millisecondes :

<p align="center">
  <img src="simulation/plots/hv_bias_oscillation_decouverte.png" alt="Oscillation auto-entretenue trouvee en simulation, consigne VAR_GATE figee" width="100%">
</p>

La simulation a aussi servi à trouver un premier correctif et à le vérifier
avant de toucher au vrai schéma : une résistance de dégénérescence sur la
source de Q6 (330Ω) supprime l'oscillation sans sacrifier l'accès à
`HV_BIAS`=0V, et un condensateur de compensation autour de l'ampli-op
(1nF, sortie → entrée inverseuse) élimine le dépassement en échelon, même
au pire cas (front de commande 10ns).

Ce correctif n'a été validé qu'avec un signal d'entrée déjà filtré
(échelon analogique propre) — pas avec le vrai PWM du C2000. En rejouant
la boucle avec le PWM réel, il a fallu élargir le filtre d'entrée
(1kΩ/1nF → 100kΩ/100nF) pour écraser l'ondulation résiduelle avant
l'ampli-op, ce qui a réintroduit une oscillation auto-entretenue
différente — ~700kHz cette fois, confirmée indépendante du PWM par un
échelon direct avant le filtre (l'oscillation persiste à l'identique sans
aucun PWM : c'est la boucle elle-même qui devient instable avec ce
nouveau filtre, pas une fuite du signal de commande). Le premier
correctif n'avait jamais été vérifié pour ce filtre élargi.

Reporté : résistance de dégénérescence à 1kΩ (au lieu de 330Ω) et
condensateur de compensation à 100pF (au lieu de 1nF) stabilisent la
boucle avec le nouveau filtre d'entrée — vérifié sur le profil complet de
commande PWM (rapport cyclique 1%→60%→palier→99%→palier→40%→1%, 3,5s),
ondulation résiduelle en sortie sous le mV grâce au filtre de sortie déjà
en place :

<p align="center">
  <img src="simulation/plots/final-pwm.png" alt="Validation finale sous excitation PWM reelle sur le profil complet de rapport cyclique" width="100%">
</p>

---

## Licence

CERN-OHL-S v2 — voir [`LICENSE`](LICENSE).
