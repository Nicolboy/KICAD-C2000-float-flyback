# Étape 5 — journal de travail (non final, à transformer en README)

## Décisions du concepteur (2026-12-14)
- U12 : modèle SIMPLIS TI (`composants-datasheets/telechargement/slum597a`) chiffré,
  ne tourne que sous SIMPLIS (non installé) → repli « A » : les deux formes,
  créneau complémentaire idéal (gen_asc.py) ET émulation construite sur la fiche
  UCC24612 (variantes -1 et -2, le schéma ne fixe pas la variante).
- Pertes fer : résultats du calculateur Coilcraft fournis par le concepteur
  (captures `sources/coilcraft_*.webp`), simuler avec ET sans.
- Boucle fermée / re-réglage du VMC : plus tard, sous-étape à part.

## Fait
- `pertes_fer.py` : le calculateur se comporte exactement comme Rp = 477 Ω sous
  une tension carrée symétrique 2·L·ΔI·f (5 points, dispersion 0,8 %) ; il ignore
  D et le DCM. Rp = 477 Ω retenu (5d).
- Fiches lues (preuves `composants-datasheets/evidence/`, NON commitées, pas
  encore dans les YAML) :
  - IPD050N10N5 : Coss 560 pF typ / 730 max à 50 V (p.4) ; courbe Coss(V) p.8
    diag. 11 relevée par pixels ; RDS(on) 4,3 / 5 mΩ à 10 V 40 A (p.4) ;
  - SMCJ43A/54A : Cj Bourns p.4 (droites log-log) → CJO 1,48 / 1,20 nF,
    M 0,36, VJ 0,7 POSÉ ; SMCJ54A VBR 60 V, Vc 87,1 V @ 17,3 A → RS 1,57 Ω ;
  - UCC24612 (p.6-7) : VTHVGON −240 mV, VTHVGOFF −9 mV, réarmement 0,5 V,
    td_on 80 ns (-1) / 170 ns (-2), td_off 16 ns, ton_min 375 / 540 ns,
    RSOURCE 5,7 Ω, RSINK 0,45 Ω, VGH 9,4 V ;
  - UCC27517 (p.6-7) : ROH 5 Ω, ROL 0,5-0,6 Ω ; pilote Q1 sur RAIL_8V25, R11 = 1 Ω,
    R7 = 100 kΩ (netlist KiCad) ; Q2 : R12 = 1 Ω, R8 = 100 kΩ.
- `etape5_attendu.py` → `etape5_attendu.json` : C_nœud réelle = Coss(V)+Cj(V)
  1,24 à 1,96 nF (fiche) ; f_fuite attendue 5,7 à 7,2 MHz (4a : 5,63 MHz à 2 nF).
- `controle_modele_q.py` (5b-0) : le modèle Infineon tourne sous ngspice en AC ;
  Coss modèle = fiche à ±5 % au-dessus de 50 V, mais −16 à −25 % entre 20 et 40 V
  (zone utile) → deux attendus (fiche et modèle). RDS(on) modèle 4,45 mΩ (+3,5 %).
- Q de la résonance mesuré sur les raws 4a (`lance_5b.py --ref4a`) : 288-315
  (≈ Z0/R = 280) ; R2 non retenu (chute 0,96, extrapolé).

## Obstacles
- 5a (netlist 4a sous LTspice) : échec à t = 0 (diode N = 0,01 signalée par
  LTspice, `uic`, intégrateurs d'énergie sans chemin continu).
- 5b sous ngspice : gendarme D1 (`uic` + sous-circuit) → `.ic v(nesr) v(jcl)
  v(jsw)` sans uic. Puis « timestep too small » sur x1.g1 : à 26 ns, corrigé par
  `rshunt=1e9` (nœud x1.c sans chemin continu) ; puis à 132 µs, toujours x1.g1
  (réseau Miller du modèle, MOS auxiliaires). gear passe mais interdit (amortit
  la résonance mesurée).
- En cours : 5b sous LTspice (`runs/5b_lt/`), netlist 5b sans `.control` ngspice.

## Suite (2026-12-14, après midi)
- Disque C: plein (lot 5a planté) : 323 .raw de etape4c/runs supprimés à la
  demande du concepteur (51 Go libérés, regénérables, ignorés par git).
- Runner `ltspice_run._duree_tran` corrigé (suffixes SPICE : `20n` décalait
  tstart en tstop → fausse « troncature »).
- Moteur de l'étape 5 : LTspice (modèle Infineon natif ; ngspice échoue).
- 5a CONFORME aux 4 points : netlist 4a sans uic (.ic v(nesr) v(jcl) v(jsw)
  v(jsr)) sous LTspice = 4a ngspice avec uic à 0,08 % près (Ipk, Vout, clamp,
  Vds crête, f_fuite, V_on). ngspice sans uic : échec à 0,5 ps (Cn chargée à
  Vin vidée par S1 de 1 mΩ en 1 ps) → comparaison directe LTspice/4a.
  `resultats_5a.json`.
- 5b FAIT sous LTspice (`lance_5b.py`, `resultats_5b.json`, `figures/5b_vds.png`) :
  | point | Ipk / 4a | f fuite (attendu modèle) | Vds max / 4a | Q (4a) |
  |---|---|---|---|---|
  | R1 | −2,9 % | 6,94 MHz (7,01) | 52,9 V (51,9) | 53 (270) |
  | R2 | **−6,4 %** | 7,20 (7,26) | 49,8 (49,3) | 55 (352) |
  | par_11V_6V3 | +0,3 % | 5,94 (6,05) | 53,6 (52,2) | 45 (271) |
  | ser_25V_12V6 | −2,4 % | 7,65 (7,68) | 53,1 (52,2) | 57 (261) |
  f dans les bornes fiche et à 1-2 % de l'attendu modèle ; Vds max ≤ +2,7 %.
  **Q ÷5** : `Rsp` = 0,7 Ω en série avec `Dbd1` (4,08 nF, la plus grosse part
  de la Coss) dans le modèle Infineon, + Cj SMCJ en série avec RS = 1 Ω.
  Formule fermée 1/Q = Z0·Σ(ωCi)²Ri + 1/Q4a → 54 (mesuré 52) ; variante
  sans Cj 50 (mesuré 48). Variantes diag (`runs/5b_diag`) : sans Cj 48,
  RS SMCJ 0,01 Ω 63, pilote raide 52 → aucun élément seul ne domine.
  Réserve : RS du SMCJ tiré de la pente Vc–BV (avalanche), pas forcément la
  résistance vue par Cj → contribution du SMCJ à l'amortissement POSÉE.
  Ipk R2 hors tolérance 5 % : conduction effective −20 ns (charge de grille,
  ton court 763 ns → −2,6 %) + état de la vallée DCM à l'allumage différent
  (C et Q changés). Physique, pas un défaut ; la boucle fermée compensera.
  Mesure de Q corrigée : coupure = dernière descente de v(g) (pilote 0-8,25 V),
  fin d'écrêtage repérée sur la tension (i(Vcl) porte le courant de Cj).

## Reste
5b (moteur à trancher), 5c (Q2 + D4 + U12 ×3), 5d (fuites explicites k=1 +
2×0,2 µH, puis Rp 477 Ω), recoupement, figures, README, gendarme, commit.
Ne pas oublier : preuves `evidence/` à commiter dans composants-datasheets (dépôt
séparé ?) et entrées YAML (Coss, Cj, UCC24612) si on les y range.

## 5c — conception (2026-12-14, « Oui, 5c » du concepteur)
Base : netlist 5b. Secondaire actuel : `L2 0 ns`, `Rs ns nd 19m`, `D1 nd nout DID`.
Remplacer D1 par Q2 réel, en gardant le redresseur côté haut (équivalent de boucle) :
`X2 nout ng2 nd IPD050N10N5` (drain = nout, source = nd : le courant du SR
va de la source au drain, comme la diode de structure) ; D4 SMCJ54A
`Dd4 nd nout D54` (anode source, cathode drain), CJO 1,202n VJ 0,7 M 0,358,
BV 60, RS 1,566 (etape5_attendu.json, clamps). Vds_Q2 = v(nout) − v(nd) ;
.save v(nd) v(ng2) i(Vd4) (sonde sur D4).
Trois commandes (une à la fois) :
 1. complémentaire idéale : Vg2 = 9,4 V quand Q1 bloqué, temps morts 40 ns POSÉS
    (en DCM, conduction forcée = proxy de gen_asc / enveloppes) ;
 2. UCC24612-1 comportemental, 3. -2 : VDS < −240 mV → allumage après td_on
    (80 / 170 ns), extinction à VDS > −9 mV après 16 ns, mais pas avant ton_min
    (375 / 540 ns) ; réarmement à VDS > 0,5 V ; sortie 9,4 V, RSOURCE 5,7 Ω,
    RSINK 0,45 Ω, + R12 1 Ω, R8 100 kΩ. Retards par lignes T (comme 4c).
Vérifs : Ipk à 5 % de 4a, Vds_Q2 crête ≤ BV + RS·I du SMCJ54A et < 100 V,
comparer aux enveloppes `results/envelope_18w9_*.csv` (81–107 V sans D4).
- 5c, premier essai : blocage LTspice dès le démarrage dès que D4 est présente.
  Cause : la sonde `Vd4` (source 0 V) en série avec D4. Ni CJO, ni RS, ni BV, ni IS
  n'y sont pour rien (runs/5c_diag). Sonde remplacée par Rd4 = 1 mΩ : passe
  (20 s pour 30 µs, plus lent que 5b : nouvelle résonance secondaire Coss_Q2 + Cj_D4).
- Vraie cause du blocage : Q2 côté HAUT (source sur le nœud flottant nd) → LTspice
  cale à 44,83 µs (6 600 relâchements), même avec sonde 1 mΩ. Q2 côté BAS comme sur
  la carte (source = VOUT_N = masse du banc, L2 nd→ns, Rs ns→nout, boucle identique)
  + RS du SMCJ54A sorti du modèle (Rd4 = 1,566 Ω externe, équivalent exact, sert de
  sonde) : 80 µs en 2,8 s, aucun relâchement.
- 5c ideal FAIT (`resultats_5c_ideal.json`) : conduction forcée → I(L2) min −1,75 à
  −3,1 A ; Ipk +6 à +30 % / 4a, R2 Vout 4,83 V (4a 5,67 : DCM devenu CCM) ;
  Vds_Q2 crête 61-65 V (52 V à par) ≈ BV 60 + RS·I, D4 0,8-3 A crête, 28-838 mW ;
  enveloppes sans D4 : 81-107 V → D4 tient Q2 sous 100 V. Ipk 5 % non pertinent
  ici (mode changé par le proxy). LTspice rend parfois un .raw vide (relance OK).
- 5c u1, 1er essai FAUX (−25 A, Q2 allumé pendant que Q1 conduit) : la ligne de
  retard td_on transportait le « VDS < −240 mV » d'avant le réarmement. Corrigé :
  S = don(t)·don(t−td_on)·armé.
- 5c u1 corrigé FAIT (`resultats_5c_u1.json`). Ipk brut (max i(L1)) gonflé par une
  NOUVELLE résonance à l'allumage de Q1 (Coss_Q2 + Cj_D4 chargées via la fuite,
  ±1 A) → métrique `ipk_rampe` (droite sur i(L1) pendant la commande), appliquée
  aussi aux raws 4a. Écarts rampe / 4a : ideal −2,9 / −12,2 (R2, DCM→CCM) / +2,0 /
  −2,1 % ; u1 −5,3 / +10,2 / −5,5 / −4,3 %. Vds_Q2 51-65 V, D4 0,7-3 A crête.
  u1 : canal ~450 ns/période seulement (≈ ton_min), diode de structure ~2,3-2,9 µs
  → Vout −4 à −6 %. Hypothèse : comparateur −9 mV déclenché par la résonance de
  fuite (±1 A à 7 MHz dans le secondaire, L boîtier 2,5 nH → ≈ 0,1 V). À vérifier
  sur figure ; dépend de l'amortissement (Rsp) et du partage de la fuite (5d).
- 5c u2 FAIT (`resultats_5c_u2.json`) : R1, R2, ser ≈ u1. par_11V_6V3 : FAUX ALLUMAGE de
  Q2 pendant la conduction de Q1 → court-circuit secondaire (−19 A, Vds_Q2 89 V, D4 18 W).
  Mécanisme : pendant que Q1 conduit, le nœud secondaire résonne (Coss_Q2 + Cj_D4 contre
  la fuite) de ~84 V jusqu'à −0,6 V ; ces plongées réarment et passent sous −240 mV ;
  deux plongées espacées de td_on = 170 ns suffisent dans l'émulation, puis ton_min
  540 ns interdit l'extinction. Réserve : le filtrage réel du comparateur VD de
  l'UCC24612 n'est pas dans la fiche ; l'émulation (deux échantillons à td_on d'écart)
  est une approximation. Risque réel à confirmer, PAS une conclusion.
- Figure `figures/5c_secondaire.png` : la résonance secondaire pendant la conduction de
  Q1 existe dans les 3 variantes (Vds_Q2 de ~5 à 63 V à R1) ; la grille du SR montre
  des rebonds puis une extinction précoce (≈ ton_min) : hypothèse « résonance qui
  déclenche le comparateur −9 mV » confirmée visuellement.
- Le partage de la fuite entre primaire et secondaire fixe l'amplitude de cette
  résonance secondaire → 5d (fuites explicites) est maintenant déterminant.

## 5c, reprise (2026-12-14) — demande du concepteur
« au vu des courbes, j'ai des doutes sur la pertinence du résultat. C'est de
l'émulation, et on a des pics qui apparaissent partout. Tu aurais dû prendre un
modèle simple qui part de la description du fonctionnement de l'UCC. »
→ u1/u2 (lance_5c.py, bascules analogiques tanh + lignes T) ABANDONNÉS comme
résultat : les pics de grille venaient de l'émulation. Le faux allumage à par en -2
n'est PAS retenu. La variante `ideal` (proxy gen_asc) reste valable.
Fiche SLUSCM5A §7.3 lue (p.10-20) : trois fonctions que l'émulation ignorait :
commande proportionnelle (VDS régulé à −50 mV, p.15), blocage adaptatif après
extinction (max(400 ns ; 70 % du tOFF précédent ; 2,2 × anneau DCM), p.18-20),
tON(min) (p.18). Nouveau banc `lance_5c2.py` : portes logiques LTspice (A-devices),
niveaux m0 → m4, une fonction ajoutée par niveau.
- Portes LTspice : borne 6 = sortie INVERSÉE, borne 7 = directe (contraire de la doc
  CIRCUIT-ELEMENTS ; essai runs/5c_diag/porte.cir). Premier lot m0-m2 faux (Q2 passant
  en permanence) à cause de ça. Bascule NOR : Td = 1 ns obligatoire (sinon oscille).
- 1er essai m2/m3 faux : un retard pur (BUF Td) n'est pas une minuterie (recopie l'état
  d'il y a Td). Remplacé par une minuterie redéclenchable : I constante dans 1 nF,
  décharge par interrupteur SW doux, comparateur à 1 V (`if` dans une source B :
  solveur bloqué). m0 : broutage sans retard, .raw de 670 Mo, non mesurable.
- m3 -1 complet (R1, par) : 2 allumages/période, recouvrement Q1-Q2 nul, Vout 11,80 /
  5,38 V (5b diode 12,08 / 5,67). m2 (sans blocage) : broutage, .raw > 1,3 Go,
  arrêté. m4 complet : > 36 min sans atteindre la fenêtre (commande proportionnelle,
  Q2 en linéaire), arrêté → m4 en départ court après validation du raccourci sur m3.
- Départ court : (1) Cout seule préchargée → ÉCHEC de validation (Ipk rampe −18 à −25 %,
  dérive 1-4 %) : le courant magnétisant part de 0 et ne s'établit pas en 100 périodes.
  (2) + ic= sur L1/L2 (LTspice honore ic= sur la ligne de l'inductance sans uic, ignore
  I(L) dans .ic) → point de repos introuvable (source stepping > 50 min), arrêté.
  Raccourci NON validé, non utilisé. Coût mesuré d'un run complet m3 : ~23 min.
- Étude de pas (pas_5c2.py, R1 m3 -1, critère 0,1 % demandé par le concepteur) :
  fronts logiques 5 ns ou pas max 5 ns → jusqu'à 1 % d'écart (P(D4)), sans gain de temps.
  Vers le fin : toutes grandeurs convergées ≤ 0,08 % dès reltol 1e-5, SAUF P(D4) :
  1e-5 +3,2 %, 5e-6 +1,3 %, 2e-6 +0,44 % par rapport à 1e-6 ; 1e-7 et 3e-7 : LTspice
  s'arrête au 1er pas. → reltol 1e-6 retenu, P(D4) extrapolée à reltol → 0 par un
  second run à 2e-6 (Richardson). Un run seul : 1,5 à 3 min ; la « lenteur » venait
  des runs broutants m2/m4 et de restes du raccourci tournant en parallèle.
- LTspice en lot : au-delà de 4 processus simultanés (machine 8 cœurs / 16 threads),
  chaque LTspice ouvrant plusieurs threads, tout s'effondre : le cas R1 m3 à 1e-6 prend
  3 min à 3-4 en parallèle, et > 24 min (2644 s CPU) à 6-10 en parallèle. Les lots
  « bloqués » de l'après-midi venaient de là, pas du circuit. lance_lot prend par défaut
  cpu_count//2 = 8 processus : imposer procs (4 au total) pour LTspice.
- m3 NON SIGNIFICATIF (constat 2026-12-14) : canal 830 ns contre 1900 ns de diode de
  structure, Vout 11,80 V < 12,08 V de la diode 5b. Sans commande proportionnelle,
  l'extinction à −9 mV tombe à I = 9 mV / 5 mΩ ≈ 1,8 A, tôt dans la décharge.
- m4 (régulateur Vds −50 mV, gain 1000, sans bande passante) : run complet R1 seul
  > 25 min sans atteindre la fenêtre. Essai court 200 µs (runs/5c_diag/m4_brut) : 8 s,
  mais Q2 éteint au bout de 420 ns (fin de tON(min)) puis rallumé sur la résonance :
  la boucle raide fait passer Vds au-dessus de −9 mV. Avec un filtre de 20 ns (posé) :
  bascule qui oscille à 3 ns. La dynamique réelle du régulateur n'est pas dans la fiche.
- Constat de fond : I(Q2) ≤ 4,5 A × 5 mΩ ≤ 22 mV < 50 mV → sur tout le domaine, l'UCC
  est TOUJOURS en mode proportionnel : Vds tenu à −50 mV pendant toute la conduction,
  extinction près du courant nul (p.15). Le créneau idéal, lui, laisse Q2 passant
  après le zéro de courant (courant inverse −1,8 à −3,1 A) : artefact du proxy.
- DÉCISION du concepteur (2026-12-14) : « remplace par une diode idéale, j'ai plus envie
  de perdre du temps sur ce montage ». Variante `diode` de lance_5c.py : Q2 en place
  grille à 0 V (Coss gardée), Dsr Vfwd 50 mV (consigne UCC) Ron 5 mΩ. Modèle UCC24612
  (u1/u2, m0-m4) abandonné.
  Résultats (resultats_5c_diode.json, 40 s à 3 min par cas) :
  | point | Ipk rampe / 4a | Vout (4a) | Vds Q2 (lim SMCJ54A) | D4 | I(L2) min |
  | R1  | −2,8 % | 12,19 (12,39) | 62,5 (62,3) | 199 mW | −2,2 A |
  | R2  | +4,2 % | 5,72 (5,67)  | 55,4 (60,5) | 10 mW  | −1,2 A |
  | par | +2,2 % | 5,83 (5,66)  | 45,1 (60,8) | 18 mW  | −1,5 A |
  | ser | −2,1 % | 12,45 (12,48)| 64,5 (64,3) | 689 mW | −2,9 A |
  Ipk à 5 % de l'étape 4 aux 4 points ; Vds Q2 tenu par D4, < 100 V. I(L2) négatif =
  courant de la résonance Coss_Q2 + Cj_D4 avec la fuite à l'allumage de Q1 (la diode
  ne conduit pas en inverse). R2 : le créneau idéal (−12 %) forçait une conduction
  continue par courant inverse ; la diode donne +4,2 %.

## 5d (2026-12-14) — lance_5d.py, base 5c diode
- Fiche de banc : inductance déclarée « 9,798 µH magnétisante + 2 × 0,202 µH » (le
  gendarme A1 refusait le schéma en T contre « 10 µH » ; refus légitime, fiche corrigée).
- 5d fuite (schéma en T, k = 1) : équivalent à 5c à ≤ 0,11 % sur Vout, Ipk, Vds ;
  P(D4) ≤ 0,5 % (sous son imprécision numérique de 3 % à reltol 1e-5). Câblage validé.
- 5d fer (+ Rfe 477 Ω sur la magnétisante) :
  | point | Pfe simulée (Coilcraft) | Vout vs sans fer | Ipk rampe / 4a | Vds Q1 | Vds Q2 | D4 |
  | R1  | 422 mW (398) | +0,20 % | −1,4 % | 52,2 V | 62,4 V | 185 mW |
  | R2  | 265 mW (122) | −1,16 % | +5,5 % | 41,1 V | 54,1 V | 9 mW |
  | par | 185 mW (139) | −0,38 % | +2,3 % | 52,5 V | 44,6 V | 15 mW |
  | ser | 658 mW (597) | −0,02 % | −0,6 % | 51,9 V | 64,4 V | 670 mW |
  Rfe constant surestime les pertes fer hors du carré symétrique du calculateur :
  ×2,2 à R2 (D = 0,15, DCM), +33 % à par. Rfe amortit aussi la résonance de fuite
  (Vds Q1 R2 45,6 → 41,1 V), alors qu'il n'est pas valable à 5,6 MHz (limite déclarée
  dans pertes_fer.py) : cet amortissement n'est pas acquis.
  R2 : Ipk +4,2 % sans fer, +5,5 % avec un Rfe qui double les pertes → valeur réelle
  entre les deux, au seuil des 5 %.
- Critère du plan « Vds crête comparé aux enveloppes » (results/envelope_18w9_*.csv,
  18,9 W, créneau synchrone de gen_asc SANS D4) — 2 points communs :
  | point | Vds Q1 env. sync / 5d fer | Vds Q2 env. sync (schottky) / 5d fer |
  | 11V_6V3 / par | 55,5 / 52,5 V | 57,4 (18,9) / 44,6 V |
  | 25V_12V6 / ser | 51,9 / 51,9 V | 107,2 (43,0) / 64,4 V |
  Vds Q1 : cohérent (écrêteur SMCJ43A dans les deux). Vds Q2 : les enveloppes sync
  montaient à 107 V faute de D4 ; D4 SMCJ54A le tient à 64 V. R1 et R2 n'ont pas
  d'équivalent dans les enveloppes. Les enveloppes sont à 18,9 W, nos points à 16-18 W.

## Clôture (2026-12-14)
- README.md écrit. Gendarme-simulation : IRRECEVABLE (8 points de texte : attendu fiche
  absent, Q 4a R2 non mesurable, calculateur pris pour référence, conclusion trop large,
  4,5 A au lieu de 5,4 A, effet de D4 mal isolé, borne 0,11 %, changements groupés non
  déclarés), corrigé sans recalcul, puis RECEVABLE.
- SMCJ54A : PM(AV) 5,0 W à TL 75 °C (Bourns p.1, preuve evidence/smcj54a/pm_av.png).
