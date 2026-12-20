"""(Python de KiCad) Placement des passifs d'un groupe autour de ses CI.

Les CI (plus de 2 pastilles) restent où le concepteur les a mis. Chaque passif (2 pastilles) est posé :
  P1  contre la broche qu'il relie, sa pastille EXACTEMENT dans l'axe de cette broche (pas de crochet) ;
  P2  au pas de 0,25 mm dans l'autre direction (grille « pas trop fine ») ;
  P3  découplage d'abord (condensateur entre un rail et une masse : au plus près de la broche du rail),
      puis les passifs de signal, de proche en proche (un passif peut s'aligner sur un passif déjà posé) ;
  P4  aucun chevauchement de corps (0,25 mm de marge), aucun corps hors du groupe touché ;
  P5  isolement : 4 mm entre une pastille de la classe CTRL et une pastille d'une autre classe ;
  P6  coût = longueur des liaisons (arbre couvrant des broches du groupe, par net), masses exclues
      (elles vont à leur via) ; à coût égal, le plus près du composant relié.
Usage : place.py entree.kicad_pcb sortie.kicad_pcb    (GROUPE = nom du groupe)"""
import os, sys, math, itertools
import pcbnew

ENT, SOR = sys.argv[1], sys.argv[2]
GROUPE = os.environ.get("GROUPE", "Défaut franc")
PAS = float(os.environ.get("PAS_PLACEMENT", ".25"))
MARGE = float(os.environ.get("MARGE_CORPS", ".25"))
ISO_CTRL = 4.02
MASSES = {"GND", "GND_CTRL"}
RAILS = {"RAIL_3V3_PRI", "3V3_ISO", "RAIL_3V3_BIAS"}
NM = 1e6; mm = pcbnew.ToMM
b = pcbnew.LoadBoard(ENT)
grp = [x for x in b.Groups() if x.GetName() == GROUPE][0]
court = lambda n: n.split("/")[-1]
FPS = sorted([i.Cast() for i in grp.GetItems() if i.Cast().GetClass() == "FOOTPRINT"], key=lambda f: f.GetReference())
CI = [f for f in FPS if len(list(f.Pads())) > 2]
PAS2 = [f for f in FPS if len(list(f.Pads())) == 2]
P2 = lambda v: (round(mm(v.x), 4), round(mm(v.y), 4))


def classe(p):
    try:
        return p.GetNet().GetNetClassName()
    except Exception:
        return ""


def boite(f, m=0.):
    bb = f.GetBoundingBox(False)
    return (mm(bb.GetLeft()) - m, mm(bb.GetTop()) - m, mm(bb.GetRight()) + m, mm(bb.GetBottom()) + m)


def touche(a, c):
    return a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]


def pboite(p):
    bb = p.GetBoundingBox()
    return (mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()))


def dist_boites(a, c):
    dx = max(0., a[0] - c[2], c[0] - a[2]); dy = max(0., a[1] - c[3], c[1] - a[3])
    return math.hypot(dx, dy)


gb = grp.GetBoundingBox()
ZONE = (mm(gb.GetLeft()) - 6, mm(gb.GetTop()) - 6, mm(gb.GetRight()) + 6, mm(gb.GetBottom()) + 6)
dehors = [boite(f) for f in b.GetFootprints() if f not in FPS and touche(boite(f), ZONE)]
pads_dehors = [(pboite(p), classe(p), p.GetParentFootprint().GetReference()) for f in b.GetFootprints() if f not in FPS
               and touche(boite(f), ZONE) for p in f.Pads()]

poses = list(CI)                       # composants déjà en place
avant = {f.GetReference(): (P2(f.GetPosition()), f.GetOrientationDegrees()) for f in FPS}


def cout_net(net):
    pts = [P2(p.GetPosition()) for f in poses for p in f.Pads() if court(p.GetNetname()) == net]
    if len(pts) < 2:
        return 0.
    # arbre couvrant minimal (Prim), en distance de Manhattan
    vu = [pts[0]]; reste = pts[1:]; L = 0.
    while reste:
        d, q = min((min(abs(q[0] - v[0]) + abs(q[1] - v[1]) for v in vu), q) for q in reste)
        L += d; vu.append(q); reste.remove(q)
    return L


def perimetre():
    bs = [boite(g) for g in poses]
    return (max(x[2] for x in bs) - min(x[0] for x in bs)) + (max(x[3] for x in bs) - min(x[1] for x in bs))


def centre(g):
    bx = boite(g); return ((bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2)


def conforme(f):
    bf = boite(f, MARGE)
    for g in poses:
        if g is not f and touche(bf, boite(g)):
            return False
    if any(touche(bf, d) for d in dehors):
        return False
    for p in f.Pads():
        bp = pboite(p); cp = classe(p)
        for g in poses:
            if g is f:
                continue
            for q in g.Pads():
                if (cp == "CTRL") != (classe(q) == "CTRL") and dist_boites(bp, pboite(q)) < ISO_CTRL:
                    return False
        for bq, cq, r in pads_dehors:
            if (cp == "CTRL") != (cq == "CTRL") and dist_boites(bp, bq) < ISO_CTRL:
                return False
    return True


def ordre():
    """découplage d'abord, puis de proche en proche depuis les CI"""
    def nets(f):
        return {court(p.GetNetname()) for p in f.Pads()}
    dec = [f for f in PAS2 if nets(f) & RAILS and nets(f) & MASSES]
    reste = [f for f in PAS2 if f not in dec]
    out = list(dec); connus = {court(p.GetNetname()) for f in CI for p in f.Pads()}
    while reste:
        f = next((f for f in reste if nets(f) & (connus - MASSES)), reste[0])
        reste.remove(f); out.append(f); connus |= nets(f)
    return out


journal = []
if os.environ.get("MESURE") == "1":
    poses[:] = list(FPS)
for f in ([] if os.environ.get("MESURE") == "1" else ordre()):
    nets_f = [court(p.GetNetname()) for p in f.Pads()]
    ancres = []        # (broche déjà posée, numéro de la pastille de f qui la rejoint)
    for g in poses:
        for q in g.Pads():
            nq = court(q.GetNetname())
            if nq in MASSES or nq.startswith("unconnected"):
                continue
            for p in f.Pads():
                if court(p.GetNetname()) == nq:
                    ancres.append((g, q, p.GetNumber()))
    if not ancres:
        journal.append("%s : aucune broche reliée déjà posée, laissé en place" % f.GetReference()); poses.append(f); continue
    best = None
    if f in poses:
        poses.remove(f)
    per0 = perimetre()
    for g, q, num in ancres:
        Q = P2(q.GetPosition()); bq = pboite(q)
        horiz = (bq[2] - bq[0]) >= (bq[3] - bq[1])          # grand axe de la pastille visée
        for rot in (0, 90, 180, 270):
            f.SetOrientationDegrees(rot)
            f.SetPosition(pcbnew.VECTOR2I(0, 0))
            p = [x for x in f.Pads() if x.GetNumber() == num][0]
            off = P2(p.GetPosition())                         # pastille par rapport à l'origine du composant
            for axe in ("h", "v"):                           # pastille alignée sur la broche : même y (h) ou même x (v)
                for sgn in (1, -1):
                    for k in range(0, 41):
                        d = k * PAS
                        if axe == "h":
                            px = Q[0] + sgn * d; py = Q[1]
                            fx = round((px - off[0]) / PAS) * PAS; fy = py - off[1]     # x sur la grille, y exact
                            px = fx + off[0]
                        else:
                            px = Q[0]; py = Q[1] + sgn * d
                            fy = round((py - off[1]) / PAS) * PAS; fx = px - off[0]
                            py = fy + off[1]
                        f.SetPosition(pcbnew.VECTOR2I(int(round(fx * NM)), int(round(fy * NM))))
                        if f not in poses:
                            poses.append(f)
                        if not conforme(f):
                            continue
                        # P7 vers l'extérieur du composant relié : le passif s'en éloigne, il ne revient pas dessus
                        Cg = centre(g); Cf = centre(f)
                        if math.hypot(Cf[0] - Cg[0], Cf[1] - Cg[1]) < math.hypot(Q[0] - Cg[0], Q[1] - Cg[1]) + .3:
                            continue
                        c = sum(cout_net(n) * (.5 if n in RAILS else 1.) for n in set(nets_f) - MASSES)
                        c += .02 * math.hypot(px - Q[0], py - Q[1])
                        c += .5 * (perimetre() - per0)          # P8 compact : le groupe grossit le moins possible
                        # P9 découplage : la pastille de masse tournée vers l'extérieur (place pour son via), le rail
                        # côté CI ; et la pastille de masse ne doit pas faire face à une broche d'un autre net
                        pm = [x for x in f.Pads() if court(x.GetNetname()) in MASSES]
                        if pm:
                            M = P2(pm[0].GetPosition()); Pq = P2(p.GetPosition())
                            if math.hypot(M[0] - Cg[0], M[1] - Cg[1]) < math.hypot(Pq[0] - Cg[0], Pq[1] - Cg[1]) + .5:
                                c += 3.
                            for g2 in CI:
                                bb2 = boite(g2, 1.2)
                                if bb2[0] < M[0] < bb2[2] and bb2[1] < M[1] < bb2[3]:
                                    c += 2.                         # masse coincée contre un CI : pas de via possible
                        if not ((axe == "h") == horiz):
                            c += .3                               # sortie par le petit côté de la pastille : un peu pénalisé
                        if best is None or c < best[0] - 1e-9:
                            best = (c, rot, fx, fy, g.GetReference() + "." + q.GetNumber(), axe)
                        break                                     # le plus près sur cette demi-droite suffit
    if best is None:
        r0, rot0 = avant[f.GetReference()]
        f.SetOrientationDegrees(rot0); f.SetPosition(pcbnew.VECTOR2I(int(r0[0] * NM), int(r0[1] * NM)))
        journal.append("%s : aucune place conforme, laissé à sa place d'origine" % f.GetReference())
    else:
        c, rot, fx, fy, cible, axe = best
        f.SetOrientationDegrees(rot); f.SetPosition(pcbnew.VECTOR2I(int(round(fx * NM)), int(round(fy * NM))))
        journal.append("%s : contre %s, rot %d, (%.3f, %.3f), coût %.2f" % (f.GetReference(), cible, rot, fx, fy, c))
    if f not in poses:
        poses.append(f)

tot = sum(cout_net(n) for n in {court(p.GetNetname()) for f in FPS for p in f.Pads()} - MASSES)
print("\n".join(journal)); print("longueur des liaisons (arbre couvrant, masses exclues) : %.2f mm" % tot)
pcbnew.SaveBoard(SOR, b, True)
