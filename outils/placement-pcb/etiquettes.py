"""Place les références sérigraphiées d'un groupe : horizontales, collées au composant, à gauche ou à droite
d'abord (préférence de l'utilisateur), puis dessus/dessous ; jamais sur une pastille, un via, une piste nue
d'un autre composant ni sur une autre référence.
Usage : etiquettes.py entree.kicad_pcb sortie.kicad_pcb   (GROUPE = nom du groupe)"""
import os, sys, math
import pcbnew

ENT, SOR = sys.argv[1], sys.argv[2]
GROUPE = os.environ.get("GROUPE", "Défaut franc")
ECART = float(os.environ.get("ECART_SILK", ".15"))       # entre le texte et ce qu'il borde
TAILLE = float(os.environ.get("TAILLE_SILK", ".8"))
EPAIS = float(os.environ.get("EPAIS_SILK", ".12"))
b = pcbnew.LoadBoard(ENT)
NM = 1e6; mm = pcbnew.ToMM
grp = [x for x in b.Groups() if x.GetName() == GROUPE][0]
FP = sorted([i.Cast() for i in grp.GetItems() if i.Cast().GetClass() == "FOOTPRINT"], key=lambda f: f.GetReference())
gb = grp.GetBoundingBox()
X0, Y0, X1, Y1 = mm(gb.GetLeft()) - 5, mm(gb.GetTop()) - 5, mm(gb.GetRight()) + 5, mm(gb.GetBottom()) + 5


def boite(bb, m=0.):
    return (mm(bb.GetLeft()) - m, mm(bb.GetTop()) - m, mm(bb.GetRight()) + m, mm(bb.GetBottom()) + m)


def touche(a, c):
    return a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]


def proche(bb):
    x0, y0, x1, y1 = boite(bb)
    return x1 > X0 and x0 < X1 and y1 > Y0 and y0 < Y1


# obstacles : pastilles et vias de toute la carte autour du groupe, corps des composants, références déjà posées
pads, corps, autres_txt = [], {}, []
for f in b.GetFootprints():
    if not proche(f.GetBoundingBox(False)):
        continue
    for p in f.Pads():
        pads.append(boite(p.GetBoundingBox(), ECART))
    corps[f.GetReference()] = boite(f.GetBoundingBox(False), 0.)
    if f not in FP and f.Reference().IsVisible():
        autres_txt.append(boite(f.Reference().GetBoundingBox(), ECART))
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T and proche(t.GetBoundingBox()):
        pads.append(boite(t.GetBoundingBox(), ECART))
for d in b.GetDrawings():
    if d.GetClass() in ("PCB_TEXT", "PCB_TEXTBOX") and proche(d.GetBoundingBox()):
        autres_txt.append(boite(d.GetBoundingBox(), ECART))

journal = []
places = []
for f in FP:
    ref = f.Reference()
    ref.SetVisible(True)
    ref.SetTextSize(pcbnew.VECTOR2I(int(TAILLE * NM), int(TAILLE * NM)))     # 0,8 mm (choix du concepteur, 2026-12-21)
    ref.SetTextThickness(int(EPAIS * NM))
    ref.SetTextAngle(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T))      # horizontal sur la carte
    ref.SetKeepUpright(True)
    corps_f = boite(f.GetBoundingBox(False))                     # corps + pastilles, sans les textes
    cx, cy = (corps_f[0] + corps_f[2]) / 2, (corps_f[1] + corps_f[3]) / 2
    ref.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); ref.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    ref.SetPosition(pcbnew.VECTOR2I(int(cx * NM), int(cy * NM)))
    tb = boite(ref.GetBoundingBox()); tw, th = tb[2] - tb[0], tb[3] - tb[1]
    cands = []
    if len(list(f.Pads())) > 2:
        cands.append((-1, cx, cy))            # CI : au milieu du boîtier, entre ses rangées de broches, si ça tient
    # gauche / droite d'abord, centré puis glissé verticalement ; dessus / dessous ensuite
    for k, (dx, dy) in enumerate([(-1, 0), (1, 0), (0, -1), (0, 1)]):
        for glisse in [0.] + [s * k * .25 for k in range(1, 9) for s in (1, -1)]:
            if dx:
                x = corps_f[0] - ECART - tw / 2 if dx < 0 else corps_f[2] + ECART + tw / 2
                y = cy + glisse
            else:
                y = corps_f[1] - ECART - th / 2 if dy < 0 else corps_f[3] + ECART + th / 2
                x = cx + glisse
            cands.append((k * 10 + abs(glisse), x, y))
    for k, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):      # coins, en dernier
        cands.append((40 + k, corps_f[0] - ECART - tw / 2 if sx < 0 else corps_f[2] + ECART + tw / 2,
                      corps_f[1] - ECART - th / 2 if sy < 0 else corps_f[3] + ECART + th / 2))
    choix = None
    for cout, x, y in sorted(cands):
        bx = (x - tw / 2, y - th / 2, x + tw / 2, y + th / 2)
        if any(touche(bx, p) for p in pads):
            continue
        if any(touche(bx, c) for r, c in corps.items() if not (cout < 0 and r == f.GetReference())):
            continue
        if any(touche(bx, t) for t in autres_txt + places):
            continue
        choix = (x, y, bx); break
    if choix is None:
        journal.append("AUCUNE place pour %s : laissée au centre" % f.GetReference())
        continue
    x, y, bx = choix
    ref.SetPosition(pcbnew.VECTOR2I(int(round(x / .05) * .05 * NM), int(round(y / .05) * .05 * NM)))
    places.append((bx[0] - ECART, bx[1] - ECART, bx[2] + ECART, bx[3] + ECART))
    journal.append("%s : (%.2f, %.2f)" % (f.GetReference(), x, y))
pcbnew.SaveBoard(SOR, b, True)
print("\n".join(journal))
