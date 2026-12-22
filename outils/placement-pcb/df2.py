"""Routeur du groupe « Défaut franc », version qui pose juste du premier coup.

Règles (corrections de l'utilisateur, 2026-12-20) :
- chaque piste se raccorde au CENTRE exact des pastilles et des vias ;
- segments exactement à 0, 45 ou 90° ; aucun segment de moins de 0,1 mm, ni caché ;
- composants calés sur la grille de routage (décalage de 0,05 mm au plus) pour que
  leurs pastilles tombent sur la grille ; sinon le tracé absorbe l'écart dans un coude.
Couches : B.Cu d'abord, In2.Cu en saut court.

Usage : df2.py entree sortie [graine]   (les pistes et vias du groupe sont refaits)"""
import sys, math, heapq, random, os
import numpy as np
import pcbnew

src, dst = sys.argv[1:3]
graine = int(sys.argv[3]) if len(sys.argv) > 3 else 0
b = pcbnew.LoadBoard(src)
mm = lambda v: pcbnew.ToMM(v)
NM = 1e6
V = lambda x, y: pcbnew.VECTOR2I(int(round(float(x) * NM)), int(round(float(y) * NM)))
court = lambda n: n.split("/")[-1]
GROUPE = os.environ.get("GROUPE", "Défaut franc")
GARDE_VIAS = os.environ.get("GARDE_VIAS") == "1"
VIAS_SORTIE = os.environ.get("VIAS_SORTIE") == "1"   # toute liaison vers un autre bloc reçoit son via (bloc posé de zéro)
REPRISE = os.environ.get("REPRISE") == "1"           # finition seule d'un routage existant (rien n'est retiré ni rerouté)     # vias posés par le concepteur : on les garde et on s'y raccorde
ALIM = {"GND", "RAIL_3V3_PRI", "GND_CTRL", "3V3_ISO"}
MASSES = {"GND", "GND_CTRL"}
grp = [x for x in b.Groups() if x.GetName() == GROUPE][0]
def ITEMS():
    """éléments du groupe dans un ordre FIXE : KiCad les rend dans un ordre qui change d'un lancement à l'autre
    (ARM 25,7 ou 30,7 mm selon le lancement, 2026-12-20)"""
    def cle(i):
        o = i.Cast(); c = o.GetClass()
        if c == "FOOTPRINT":
            return (0, o.GetReference(), 0, 0, 0, 0)
        if c in ("PCB_TRACK", "PCB_ARC", "PCB_VIA"):
            s, e = o.GetStart(), o.GetEnd()
            return (1 if c != "PCB_VIA" else 2, o.GetNetname(), min((s.x, s.y), (e.x, e.y)), max((s.x, s.y), (e.x, e.y)),
                    0 if c == "PCB_VIA" else o.GetWidth(), 0 if c == "PCB_VIA" else o.GetLayer())    # PCB_VIA.GetWidth() sans couche : alerte wx
        return (3, c, o.GetPosition().x, o.GetPosition().y, 0, 0)
    return sorted(list(grp.GetItems()), key=cle)


FP = {i.Cast().GetReference(): i.Cast() for i in ITEMS() if i.Type() == pcbnew.PCB_FOOTPRINT_T}
G = float(os.environ.get("PAS", ".1"))       # pas de la grille de recherche (0,05 mm pour un placement à 0,05)
GN = int(G * NM)
LAY = (pcbnew.B_Cu, pcbnew.In2_Cu)
defauts = []

# ---------------------------------------------------------------- 0. on repart de zéro
for i in [i.Cast() for i in ITEMS()]:
    if REPRISE:
        break
    if i.GetClass() == "PCB_TRACK" or (i.GetClass() == "PCB_VIA" and not GARDE_VIAS):
        grp.RemoveItem(i); b.Delete(i)

# vias du concepteur gardés : chacun suivra la pastille la plus proche de son net (relevée avant le recalage)
VIA_PAD = []
if GARDE_VIAS:
    for v in [i.Cast() for i in ITEMS() if i.GetClass() == "PCB_VIA"]:
        cand_ = [(abs(p.GetPosition().x - v.GetPosition().x) + abs(p.GetPosition().y - v.GetPosition().y), r_, p.GetNumber())
                 for r_, f_ in FP.items() for p in f_.Pads() if p.GetNetCode() == v.GetNetCode()]
        if cand_:
            _, r_, n_ = min(cand_)
            VIA_PAD.append((v, r_, n_))

# ---------------------------------------------------------------- 1. composants sur la grille
surg = lambda v: v % GN == 0
deplaces = {}
for r, f in sorted(FP.items()):
    pads = [p for p in f.Pads() if not court(p.GetNetname()).startswith("unconnected")]
    best = None
    def cand(vals):
        s = {0}
        for v in vals:
            r = v % GN
            s |= {-r, GN - r}
        return [d for d in s if abs(d) <= GN // 2]
    for dx in cand([p.GetPosition().x for p in pads]):
        for dy in cand([p.GetPosition().y for p in pads]):
            poids = lambda p: 1 if court(p.GetNetname()) in ALIM else 3
            hors = sum(poids(p) * ((not surg(p.GetPosition().x + dx)) + (not surg(p.GetPosition().y + dy))
                                   + 10 * ((not surg(p.GetPosition().x + dx)) and (not surg(p.GetPosition().y + dy)))) for p in pads)
            cle = (hors, abs(dx) + abs(dy))
            if best is None or cle < best[0]:
                best = (cle, dx, dy)
    _, dx, dy = best
    if os.environ.get("RECALE") == "0" or REPRISE:
        dx = dy = 0          # aucun décalage (essai : les broches presque alignées ne se relient plus en droit)
    if dx or dy:
        f.Move(pcbnew.VECTOR2I(dx, dy)); deplaces[r] = (round(dx / NM, 4), round(dy / NM, 4))
    hors = [p.GetNumber() for p in pads if not (surg(p.GetPosition().x) and surg(p.GetPosition().y))]
    if hors:
        print("  %s : pastilles hors grille %s" % (r, hors))
print("composants décalés (mm) :", deplaces)

# vias du concepteur : décalés comme leur composant, puis calés dans l'axe de leur pastille (écart <= 0,06 mm)
# et sur la grille ; sans cela le routeur ne trouve aucune case de départ sur un via à 0,025 (PCMC comparateur, 21/12)
vias_cales = {}
for v, r_, n_ in VIA_PAD:
    p = [q for q in FP[r_].Pads() if q.GetNumber() == n_][0]
    ddx, ddy = (int(round(d * NM)) for d in deplaces.get(r_, (0, 0)))
    x, y = v.GetPosition().x + ddx, v.GetPosition().y + ddy
    px, py = p.GetPosition().x, p.GetPosition().y
    x = px if abs(x - px) <= .06 * NM else int(round(x / GN)) * GN
    y = py if abs(y - py) <= .06 * NM else int(round(y / GN)) * GN
    if (x, y) != (v.GetPosition().x, v.GetPosition().y):
        vias_cales["%s.%s" % (r_, n_)] = (round((x - v.GetPosition().x) / NM, 4), round((y - v.GetPosition().y) / NM, 4))
        v.SetPosition(pcbnew.VECTOR2I(x, y))
if vias_cales:
    print("vias du concepteur calés (mm) :", vias_cales)

# ---------------------------------------------------------------- 1 bis. passifs alignés sur les broches qu'ils relient
# (décalage imposé d'abord : DEPLACE="C5:-0.75,0;C6:0.5,0")
fixe_x, fixe_y = set(), set()
for item in filter(None, os.environ.get("DEPLACE", "").split(";")):
    r, d = item.split(":"); ddx, ddy = (float(v) for v in d.split(","))
    FP[r].Move(pcbnew.VECTOR2I(int(round(ddx * NM)), int(round(ddy * NM)))); fixe_x.add(r); fixe_y.add(r)
    deplaces[r] = (round(deplaces.get(r, (0, 0))[0] + ddx, 4), round(deplaces.get(r, (0, 0))[1] + ddy, 4))
ALIGNE = float(os.environ.get("ALIGNE", "0" if GROUPE == "Défaut franc" else ".5"))   # Défaut franc : placement déjà validé
PASSIFS = {r for r, f in FP.items() if len(list(f.Pads())) == 2}
fixe_x |= set(FP) - PASSIFS; fixe_y |= set(FP) - PASSIFS
alignes = {}
def _recouvre(r):
    """surface de corps du passif r posée sur les autres composants du groupe"""
    a = FP[r].GetBoundingBox(False); s = 0.
    for r2, f2 in FP.items():
        if r2 != r:
            c = f2.GetBoundingBox(False)
            w = min(a.GetRight(), c.GetRight()) - max(a.GetLeft(), c.GetLeft())
            h = min(a.GetBottom(), c.GetBottom()) - max(a.GetTop(), c.GetTop())
            if w > 0 and h > 0:
                s += mm(w) * mm(h)
    return s
def bouge_sur(r, dx, dy):
    """aligne r seulement s'il ne vient pas se poser sur un autre composant (R16/R17, 2026-12-21)"""
    av = _recouvre(r); FP[r].Move(pcbnew.VECTOR2I(int(round(dx * NM)), int(round(dy * NM))))
    if _recouvre(r) > av + 1e-6:
        FP[r].Move(pcbnew.VECTOR2I(-int(round(dx * NM)), -int(round(dy * NM)))); return False
    return True
for phase in ((0, 1) if ALIGNE > 0 else ()):
    change = True
    while change:
        change = False
        for r in sorted(PASSIFS):
            for q in FP[r].Pads():
                n_ = court(q.GetNetname())
                if n_ in MASSES or n_.startswith("unconnected"):
                    continue
                for r2, f2 in sorted(FP.items()):
                    if r2 == r:
                        continue
                    for p2 in f2.Pads():
                        if p2.GetNetCode() != q.GetNetCode():
                            continue
                        dx = mm(p2.GetPosition().x - q.GetPosition().x); dy = mm(p2.GetPosition().y - q.GetPosition().y)
                        horiz = abs(dx) > abs(dy)
                        if horiz and r not in fixe_y and abs(dy) <= ALIGNE and (r2 in fixe_y or (phase and r not in alignes)):
                            if abs(dy) > 1e-6:
                                if not bouge_sur(r, 0, dy):
                                    continue
                                alignes.setdefault(r, []).append("y %+.3f sur %s.%s" % (dy, r2, p2.GetNumber()))
                            fixe_y.add(r); fixe_y.add(r2); change = True
                        elif not horiz and r not in fixe_x and abs(dx) <= ALIGNE and (r2 in fixe_x or (phase and r not in alignes)):
                            if abs(dx) > 1e-6:
                                if not bouge_sur(r, dx, 0):
                                    continue
                                alignes.setdefault(r, []).append("x %+.3f sur %s.%s" % (dx, r2, p2.GetNumber()))
                            fixe_x.add(r); fixe_x.add(r2); change = True
print("passifs alignés :", alignes)

# ---------------------------------------------------------------- 2. grille et obstacles
bb = grp.GetBoundingBox()
X0 = math.floor((mm(bb.GetLeft()) - 4) / G) * G; Y0 = math.floor((mm(bb.GetTop()) - 4) / G) * G
X1, Y1 = mm(bb.GetRight()) + 4, mm(bb.GetBottom()) + 4
nx, ny = int((X1 - X0) / G) + 1, int((Y1 - Y0) / G) + 1
XX, YY = np.meshgrid(X0 + np.arange(nx) * G, Y0 + np.arange(ny) * G, indexing="ij")
EPS = 1e-4
MARGE = .03                      # réserve pour l'ajustement final des coudes
CTRL = {"3V3_ISO", "GND_CTRL", "PWM_consigne", "VREF_ADC"}
iso = lambda a, c: 0 if a == c else (4.02 if (a in CTRL) != (c in CTRL) else .2)
# isolateur (ISO7710...) : ses deux rangées de broches sont à 3 mm, c'est le boîtier qui fixe l'écart.
# Ses pastilles gardent l'isolement courant (0,2 mm) ; en échange, aucune piste ni via entre ses rangées (barrière).
ISOL = {}
for _r, _f in FP.items():
    _pc = [p for p in _f.Pads() if court(p.GetNetname()) in CTRL]
    _pp = [p for p in _f.Pads() if court(p.GetNetname()) not in CTRL and not court(p.GetNetname()).startswith("unconnected")]
    if _pc and _pp:
        bc = [p.GetBoundingBox() for p in _f.Pads()]
        xs_c = [mm(p.GetPosition().x) for p in _pc]; xs_p = [mm(p.GetPosition().x) for p in _pp]
        g_ = [p for p in _f.Pads() if (mm(p.GetPosition().x) < sum(xs_c + xs_p) / len(xs_c + xs_p))]
        d_ = [p for p in _f.Pads() if p not in g_]
        x0_ = max(mm(p.GetBoundingBox().GetRight()) for p in g_); x1_ = min(mm(p.GetBoundingBox().GetLeft()) for p in d_)
        y0_ = min(mm(s.GetTop()) for s in bc); y1_ = max(mm(s.GetBottom()) for s in bc)
        ISOL[_r] = ("pad", "__barriere__", [0, 1], (x0_ + x1_) / 2, (y0_ + y1_) / 2, (x1_ - x0_) / 2, (y1_ - y0_) / 2 + .3, _r + ".barriere")
        print("isolateur %s : barrière x %.2f..%.2f, y %.2f..%.2f" % (_r, x0_, x1_, y0_ - .3, y1_ + .3))


def iso_o(net, o):
    """isolement entre le net et l'obstacle o : courant contre les pastilles et la barrière d'un isolateur"""
    if o[1] == net:
        return 0
    if o[1] == "__barriere__" or (o[0] == "pad" and o[7].split(".")[0] in ISOL):
        return .2
    return iso(net, o[1])
dans = lambda x, y: X0 - 2 < x < X1 + 2 and Y0 - 2 < y < Y1 + 2
cel = lambda x, y: (int(round((x - X0) / G)), int(round((y - Y0) / G)))
xy = lambda i, j: (round(X0 + i * G, 4), round(Y0 + j * G, 4))
P2 = lambda v: (mm(v.x), mm(v.y))
COUT = np.zeros((nx, ny))       # surcoût par case (B.Cu) : abords des broches des nets pas encore routés


def obstacles():
    O = []
    for f in b.GetFootprints():
        for p in f.Pads():
            q = p.GetPosition()
            if not dans(mm(q.x), mm(q.y)):
                continue
            s = p.GetBoundingBox()
            lay = [i for i, l in enumerate(LAY) if p.IsOnLayer(l)]
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                lay = [0, 1]
            O.append(("pad", court(p.GetNetname()), lay, mm(q.x), mm(q.y), mm(s.GetWidth()) / 2, mm(s.GetHeight()) / 2,
                      f.GetReference() + "." + p.GetNumber()))
    O += list(ISOL.values())
    for t in b.GetTracks():
        a, c = t.GetStart(), t.GetEnd()
        if not (dans(mm(a.x), mm(a.y)) or dans(mm(c.x), mm(c.y))):
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            O.append(("via", court(t.GetNetname()), [0, 1], mm(a.x), mm(a.y), mm(t.GetWidth(pcbnew.F_Cu)) / 2))
        elif t.GetLayer() in LAY:
            O.append(("seg", court(t.GetNetname()), [LAY.index(t.GetLayer())], mm(a.x), mm(a.y), mm(c.x), mm(c.y), mm(t.GetWidth()) / 2))
        elif t.GetLayer() in (pcbnew.F_Cu, pcbnew.In1_Cu):
            O.append(("seg", court(t.GetNetname()), [], mm(a.x), mm(a.y), mm(c.x), mm(c.y), mm(t.GetWidth()) / 2))
    return O


def dist(o, h=None):
    if o[0] == "pad":
        return np.hypot(np.maximum(abs(XX - o[3]) - o[5], 0), np.maximum(abs(YY - o[4]) - o[6], 0))
    if o[0] == "via":
        return np.maximum(np.hypot(XX - o[3], YY - o[4]) - (o[5] if h is None else h), 0)
    x1, y1, x2, y2 = o[3:7]; hh = o[7] if h is None else h
    L = (x2 - x1) ** 2 + (y2 - y1) ** 2
    u = np.clip(((XX - x1) * (x2 - x1) + (YY - y1) * (y2 - y1)) / L, 0, 1) if L else 0
    return np.maximum(np.hypot(XX - x1 - u * (x2 - x1), YY - y1 - u * (y2 - y1)) - hh, 0)


def piste(net, a, c, w, l=0):
    t = pcbnew.PCB_TRACK(b); t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetWidth(int(round(w * NM)))
    t.SetLayer(LAY[l]); t.SetNet(net); b.Add(t); grp.AddItem(t); return t


def via(net, p):
    v = pcbnew.PCB_VIA(b); v.SetPosition(V(*p)); v.SetWidth(int(.6 * NM)); v.SetDrill(int(.3 * NM))
    v.SetNet(net); b.Add(v); grp.AddItem(v); return v


def pad_de(rn):
    r, n = rn.split(".")
    return [p for p in FP[r].Pads() if p.GetNumber() == n][0]


# ---------------------------------------------------------------- 3. géométrie exacte
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]


def exact(a, c):
    dx, dy = round((c[0] - a[0]) * NM), round((c[1] - a[1]) * NM)
    return dx == 0 or dy == 0 or abs(dx) == abs(dy)


def inter(p, d, q, e):
    den = d[0] * e[1] - d[1] * e[0]
    if den == 0:
        return None
    t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (round(p[0] + t * d[0], 6), round(p[1] + t * d[1], 6))


def direction(a, c):
    return DIRS[round(math.atan2(c[1] - a[1], c[0] - a[0]) / (math.pi / 4)) % 8]


RAISON = []


def ajuste(pts, A, B, glisseA=None, glisseB=None):
    """polyligne aux angles exacts de A à B, en suivant les directions de pts (chemin de grille).
    glisseA/glisseB : direction de la piste sur laquelle le bout peut glisser (piquage en T)."""
    Q = [pts[0]]; D = []
    for i in range(len(pts) - 1):
        d = direction(pts[i], pts[i + 1])
        if D and D[-1] == d:
            Q[-1] = pts[i + 1]
        else:
            D.append(d); Q.append(pts[i + 1])
    n = len(D)
    if n == 1:
        if exact(A, B):
            return [A, B]
        if glisseA:
            A2 = inter(B, D[0], A, glisseA)
            if A2 and math.hypot(A2[0] - A[0], A2[1] - A[1]) < .15:
                return [A2, B]
        if glisseB:
            B2 = inter(A, D[0], B, glisseB)
            if B2 and math.hypot(B2[0] - B[0], B2[1] - B[1]) < .15:
                return [A, B2]
        RAISON.append("droit non aligné %s -> %s" % (A, B)); return None
    Vt = [A]
    if glisseA and not exact(A, Q[1]) and len(D) >= 1:
        pass
    for i in range(n - 2):
        v = inter(Vt[-1], D[i], Q[i + 1], D[i + 1])
        if v is None:
            return None
        Vt.append(v)
    v = inter(Vt[-1], D[n - 2], B, D[n - 1])
    if v is None:
        return None
    Vt += [v, B]
    for i in range(n):
        dx, dy = Vt[i + 1][0] - Vt[i][0], Vt[i + 1][1] - Vt[i][1]
        if dx * D[i][0] + dy * D[i][1] < -1e-9 or not exact(Vt[i], Vt[i + 1]):
            RAISON.append("sens inversé %s" % (Vt,)); return None
    for v, o in zip(Vt[1:-1], Q[1:-1]):
        if math.hypot(v[0] - o[0], v[1] - o[1]) > .3:
            RAISON.append("coude déplacé de %.2f" % math.hypot(v[0] - o[0], v[1] - o[1])); return None
    out = [Vt[0]]
    for v in Vt[1:]:
        if math.hypot(v[0] - out[-1][0], v[1] - out[-1][1]) > 1e-6:
            out.append(v)
    return out


# ---------------------------------------------------------------- 4. sorties des broches au pas de 0,5 mm
FIN = {}
_cpt = {}
for _f in FP.values():
    for _p in _f.Pads():
        _cpt[court(_p.GetNetname())] = _cpt.get(court(_p.GetNetname()), 0) + 1
for r in [r for r in ("U21", "U23", "U24") if r in FP and GROUPE == "Défaut franc"]:
    f = FP[r]; c = P2(f.GetPosition())
    for p in f.Pads():
        n = court(p.GetNetname())
        if n not in ALIM:       # signaux : départ libre du centre de la pastille (méthode du 2026-12-20)
            continue
        px, py = P2(p.GetPosition()); s = p.GetBoundingBox(); w, h = mm(s.GetWidth()) / 2, mm(s.GetHeight()) / 2
        if w > h:
            d = (1 if px > c[0] else -1, 0); L = w
        else:
            d = (0, 1 if py > c[1] else -1); L = h
        k = math.ceil((L + .3) / G - 1e-9) * G
        e = (round(px + d[0] * k, 4), round(py + d[1] * k, 4))
        piste(p.GetNet(), (px, py), e, .25)
        FIN[r + "." + p.GetNumber()] = e


# ---------------------------------------------------------------- 5. recherche de chemin
SENS = {}       # cellule de pastille hors grille -> directions permises pour en partir ou y arriver
STRICT = [True] # abord imposé par l'axe aligné sur la grille (premier essai)
def masques(net, hw):
    O = obstacles(); L = [np.ones((nx, ny), bool) for _ in (0, 1)]; Wv = np.ones((nx, ny), bool); cu = []
    for o in O:
        D = dist(o)
        if o[1] != net:
            for l in o[2]:
                L[l] &= D >= iso_o(net, o) + hw + MARGE - EPS
            Wv &= D >= iso_o(net, o) + .3 - EPS
        else:
            cu.append(o)
            if o[0] == "pad":
                Wv &= D >= .35
    for o in cu:
        if o[0] == "via":
            Wv &= np.hypot(XX - o[3], YY - o[4]) >= .9
    if net in SANS_VIA_FORCE:                       # premier essai d'un signal : B.Cu seul
        L[1][:] = False; Wv[:] = False
    return L, Wv, cu


SANS_VIA_FORCE = set()
NOVIR = set()   # cellules sous une pastille de départ ou d'arrivée : on y va tout droit


def cible(rn, L, hw):
    """cellules d'arrivée sur une broche : la sortie, le centre s'il est sur la grille, sinon l'intérieur"""
    if rn not in FIN:
        p0 = pad_de(rn)
        for l in (0,):
            for i, j in np.argwhere(np.ones((nx, ny), bool) & (abs(XX - mm(p0.GetPosition().x)) <= mm(p0.GetBoundingBox().GetWidth()) / 2 + 1e-6)
                                    & (abs(YY - mm(p0.GetPosition().y)) <= mm(p0.GetBoundingBox().GetHeight()) / 2 + 1e-6)):
                if p0.HitTest(V(*xy(int(i), int(j)))):
                    NOVIR.add((l, int(i), int(j)))
    if rn in FIN:      # le bout de la sortie est déjà une piste posée : toujours un départ valable
        i, j = cel(*FIN[rn])
        return {(0, i, j)}
    p = pad_de(rn); px, py = P2(p.GetPosition()); i, j = cel(px, py)
    if abs(XX[i, j] - px) < 1e-6 and abs(YY[i, j] - py) < 1e-6:
        return {(0, i, j)} if L[0][i, j] else set()
    s = p.GetBoundingBox(); w, h = mm(s.GetWidth()) / 2, mm(s.GetHeight()) / 2
    m = (abs(XX - px) <= max(w - hw, .05) + EPS) & (abs(YY - py) <= max(h - hw, .05) + EPS)
    xok, yok = abs((px - X0) / G - round((px - X0) / G)) < 1e-6, abs((py - Y0) / G - round((py - Y0) / G)) < 1e-6
    dirs = None
    if STRICT[0] and xok:      # centre décalé en y seulement : abord vertical, sur la colonne du centre
        m &= abs(XX - px) < 1e-6; dirs = {2, 6}
    elif STRICT[0] and yok:    # décalé en x seulement : abord horizontal, sur la ligne du centre
        m &= abs(YY - py) < 1e-6; dirs = {0, 4}
    cs = {(0, int(i), int(j)) for i, j in np.argwhere(m & L[0]) if p.HitTest(V(*xy(int(i), int(j))))}
    if dirs:
        for c in cs:
            SENS[c] = dirs
    return cs


def sources(cu, L, broches):
    """points de départ : cuivre déjà posé du net, sur l'AXE des pistes, au centre des vias et des pastilles"""
    s = {}
    for o in cu:
        if o[0] == "pad":
            if o[7] not in broches:
                continue
            for c in cible(o[7], L, .125):
                s[c] = 0.
        elif o[0] == "via":
            if PAD_SEUL[0]:
                continue
            if SEUL_VIA[0] is not None and math.hypot(o[3] - SEUL_VIA[0][0], o[4] - SEUL_VIA[0][1]) > 1e-6:
                continue
            i, j = cel(o[3], o[4])
            if abs(XX[i, j] - o[3]) < 1e-6 and abs(YY[i, j] - o[4]) < 1e-6:
                for l in (0, 1):
                    if L[l][i, j]:
                        s[(l, i, j)] = 0.
            else:            # via posé hors grille (par le concepteur) : on l'aborde sur un de ses axes
                m_ = (np.hypot(XX - o[3], YY - o[4]) <= o[5] - .05) & ((abs(XX - o[3]) < 1e-6) | (abs(YY - o[4]) < 1e-6))
                for i, j in np.argwhere(m_ & L[0]):
                    s[(0, int(i), int(j))] = 0.
        else:
            if SEUL_VIA[0] is not None or PAD_SEUL[0] or not lie_a(o, broches):
                continue                 # broche de masse : seulement SON via, pas une autre piste du net
            D = dist(o, h=0)
            for l in o[2]:
                for i, j in np.argwhere((D <= 1e-6) & L[l]):
                    s[(l, int(i), int(j))] = 0.
    return s


EXCLU = set()
PAD_SEUL = [False]     # raccord au centre d'une pastille déjà reliée, pas en T sur une piste
SEUL_VIA = [None]      # raccord imposé à ce via (une via par broche de masse)
IMPOSES = set()        # petits segments imposés par la position d'un via du concepteur (signalés à part)


def raccord_direct(r, q, larg=(.4, .25)):
    """broche -> son via en 1 ou 2 segments (H/V/45°) : on sort de la pastille dans son axe, puis 45° jusqu'au via.
    Un petit segment (0,2 à 0,3 mm) est accepté : c'est la position du via qui l'impose"""
    global OBS
    OBS = obstacles()
    p = pad_de(r); P = P2(p.GetPosition()); bb = p.GetBoundingBox(); axe_h = bb.GetWidth() >= bb.GetHeight()
    dx, dy = q[0] - P[0], q[1] - P[1]; ax, ay = abs(dx), abs(dy); m = min(ax, ay)
    sx, sy = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
    if ax < 1e-6 or ay < 1e-6 or abs(ax - ay) < 1e-6:
        polys = [[P, q]]
    else:
        X_droit = (round(q[0] - sx * m, 4), round(q[1] - sy * m, 4))      # droit d'abord (dans l'axe de la pastille si c'est le grand côté)
        X_45 = (round(P[0] + sx * m, 4), round(P[1] + sy * m, 4))
        droit_dans_axe = (abs(X_droit[1] - P[1]) < 1e-6) == axe_h
        polys = [[P, X_droit, q], [P, X_45, q]] if droit_dans_axe else [[P, X_45, q], [P, X_droit, q]]
    for w in larg:
        for poly in polys:
            lg = [math.hypot(c[0] - a[0], c[1] - a[1]) for a, c in zip(poly, poly[1:])]
            if min(lg) < .2 - 1e-6:
                continue
            if not all(libre_piste(court(p.GetNetname()), a, c, w) for a, c in zip(poly, poly[1:])):
                continue
            for a, c in zip(poly, poly[1:]):
                piste(p.GetNet(), a, c, w, 0)
                if math.hypot(c[0] - a[0], c[1] - a[1]) < .3 - 1e-3:
                    IMPOSES.add((a, c))
            journal.append("%s -> via (%.2f, %.2f) : %d segment(s) directs, %.2f mm" % (r, q[0], q[1], len(poly) - 1, w))
            return True
    return False


def lie_a(o, broches):
    """la piste o peut servir de départ : pas le tronçon de sortie de la broche qu'on cherche à relier"""
    return not any(math.hypot(x - e[0], y - e[1]) < 1e-6 for x, y in ((o[3], o[4]), (o[5], o[6])) for e in EXCLU)


def ancre(pt, net, l):
    """point exact de raccordement d'un bout de chemin posé en pt (couche l)"""
    for v in b.GetTracks():
        if v.Type() == pcbnew.PCB_VIA_T and v.GetNetCode() == net and v.HitTest(V(*pt)):
            return P2(v.GetPosition()), None
    for f in FP.values():
        for p in f.Pads():
            if p.GetNetCode() == net and p.IsOnLayer(LAY[l]) and p.HitTest(V(*pt)):
                rn = f.GetReference() + "." + p.GetNumber()
                if rn in FIN and math.hypot(FIN[rn][0] - pt[0], FIN[rn][1] - pt[1]) < 1e-6:
                    return pt, None
                return P2(p.GetPosition()), None
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetCode() == net and t.GetLayer() == LAY[l]:
            a, c = P2(t.GetStart()), P2(t.GetEnd())
            for e in (a, c):
                if math.hypot(e[0] - pt[0], e[1] - pt[1]) < 1e-6:
                    return e, None
            dx, dy = c[0] - a[0], c[1] - a[1]; LL = dx * dx + dy * dy
            if LL:
                u = ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / LL
                if 0 < u < 1 and math.hypot(a[0] + u * dx - pt[0], a[1] + u * dy - pt[1]) < 1e-6:
                    return pt, direction(a, c)
    return pt, None


def astar_simple(srcs, but, L, Wv, cvia=4.):
    if not srcs or not but:
        return None
    if isinstance(but, set):
        bx = [c[1] for c in but]; by = [c[2] for c in but]; x1, x2, y1, y2 = min(bx), max(bx), min(by), max(by)
        h = lambda i, j: (lambda a, c: max(a, c) + .414 * min(a, c))(max(x1 - i, i - x2, 0), max(y1 - j, j - y2, 0))
        fin = lambda c: c in but
    else:
        h = lambda i, j: 0; fin = but
    g = dict(srcs); par = {}; dd = {}; Q = [(v + h(c[1], c[2]), c) for c, v in srcs.items()]; heapq.heapify(Q); vu = set()
    while Q:
        f, c = heapq.heappop(Q)
        if c in vu:
            continue
        vu.add(c)
        if fin(c) and (c not in SENS or dd.get(c) is None or dd[c] in SENS[c] or c in srcs):
            ch = [c]
            while c in par:
                c = par[c]; ch.append(c)
            return ch[::-1]
        l, i, j = c; d0 = dd.get(c); gc = g[c]
        for k, (dx, dy) in enumerate(DIRS):
            a, e = i + dx, j + dy
            if not (0 <= a < nx and 0 <= e < ny) or not L[l][a, e]:
                continue
            vir = 0 if d0 is None else min((k - d0) % 8, (d0 - k) % 8)
            if vir > 2:
                continue
            if c in srcs and c not in par and c in SENS and k not in SENS[c]:
                continue
            if d0 is not None and k != d0 and (c in NOVIR or (l, a, e) in NOVIR):
                continue
            n = (l, a, e); ng = gc + (1.414 if dx and dy else 1) * (1 if l == 0 else 5.) + (0, .8, 4)[vir] + (COUT[a, e] if l == 0 else 0.)
            if ng < g.get(n, 1e9):
                g[n] = ng; par[n] = c; dd[n] = k; heapq.heappush(Q, (ng + h(a, e), n))
        if Wv[i, j]:
            n = (1 - l, i, j); ng = gc + cvia / G
            if ng < g.get(n, 1e9):
                g[n] = ng; par[n] = c; dd.pop(n, None); heapq.heappush(Q, (ng + h(i, j), n))
    return None


def astar_sens(srcs, but, L, Wv, cvia=4.):
    """A* sur la grille. Près des pastilles (cases où l'on doit aller tout droit), l'état retient aussi le sens
    d'arrivée : une case atteinte d'abord dans le mauvais sens ne ferme plus l'entrée droite vers le centre (U4.3)"""
    if not srcs or not but:
        return None
    if isinstance(but, set):
        bx = [c[1] for c in but]; by = [c[2] for c in but]; x1, x2, y1, y2 = min(bx), max(bx), min(by), max(by)
        h = lambda i, j: (lambda a, c: max(a, c) + .414 * min(a, c))(max(x1 - i, i - x2, 0), max(y1 - j, j - y2, 0))
        fin = lambda c: c in but
    else:
        h = lambda i, j: 0; fin = but
    zone = set()
    for (l_, i_, j_) in NOVIR:
        for dx_, dy_ in DIRS + [(0, 0)]:
            zone.add((l_, i_ + dx_, j_ + dy_))
    cle = lambda c, d: (c, d if c in zone else None)
    g = {}; par = {}; dd = {}; Q = []
    for c, v in srcs.items():
        s_ = (c, None); g[s_] = v; dd[s_] = None; Q.append((v + h(c[1], c[2]), s_))
    heapq.heapify(Q); vu = set()
    while Q:
        f, st = heapq.heappop(Q)
        if st in vu:
            continue
        vu.add(st); c = st[0]; d0 = dd.get(st)
        if fin(c) and (c not in SENS or d0 is None or d0 in SENS[c] or c in srcs):
            ch = [c]
            while st in par:
                st = par[st]; ch.append(st[0])
            return ch[::-1]
        l, i, j = c; gc = g[st]
        for k, (dx, dy) in enumerate(DIRS):
            a, e = i + dx, j + dy
            if not (0 <= a < nx and 0 <= e < ny) or not L[l][a, e]:
                continue
            vir = 0 if d0 is None else min((k - d0) % 8, (d0 - k) % 8)
            if vir > 2:
                continue
            if c in srcs and st not in par and c in SENS and k not in SENS[c]:
                continue
            if d0 is not None and k != d0 and (c in NOVIR or (l, a, e) in NOVIR):
                continue
            n = (l, a, e); ns = cle(n, k)
            ng = gc + (1.414 if dx and dy else 1) * (1 if l == 0 else 5.) + (0, .8, 4)[vir] + (COUT[a, e] if l == 0 else 0.)
            if ng < g.get(ns, 1e9):
                g[ns] = ng; par[ns] = st; dd[ns] = k; heapq.heappush(Q, (ng + h(a, e), ns))
        if Wv[i, j]:
            n = (1 - l, i, j); ns = (n, None); ng = gc + cvia / G
            if ng < g.get(ns, 1e9):
                g[ns] = ng; par[ns] = st; dd[ns] = None; heapq.heappush(Q, (ng + h(i, j), ns))
    return None


def astar(srcs, but, L, Wv, cvia=4.):
    """recherche classique d'abord (celle qui a donné ARM en 25,7 mm) ; si elle ne trouve rien, recherche qui
    distingue le sens d'arrivée près des pastilles (U4.3 de PCMC consigne)"""
    ch = astar_simple(srcs, but, L, Wv, cvia)
    return ch if ch is not None else astar_sens(srcs, but, L, Wv, cvia)


def pose(ch, net, w, via_fin=False):
    """pose le chemin de grille ch en géométrie exacte ; renvoie le nombre de vias, ou None si impossible"""
    runs = [[ch[0]]]
    for c in ch[1:]:
        if c[0] != runs[-1][-1][0]:
            runs.append([c])
        else:
            runs[-1].append(c)
    plans = []
    for k, run in enumerate(runs):
        l = run[0][0]; pts = [xy(c[1], c[2]) for c in run]
        if len(pts) == 1:
            continue
        if k == 0:
            A, gA = ancre(pts[0], net.GetNetCode(), l)
        else:
            A, gA = pts[0], None                       # via posé par ce chemin, sur la grille
        if k == len(runs) - 1 and not via_fin:
            B, gB = ancre(pts[-1], net.GetNetCode(), l)
        else:
            B, gB = pts[-1], None
        poly = ajuste(pts, A, B, gA, gB)
        if poly is None and via_fin and k == len(runs) - 1:
            # bout libre : le via de sortie se place dans l'axe
            d = direction(pts[0], pts[-1]) if len(pts) > 1 else (1, 0)
            for cand in (pts[-1], pts[-2] if len(pts) > 2 else pts[-1]):
                t = ((cand[0] - A[0]) * d[0] + (cand[1] - A[1]) * d[1]) / (d[0] ** 2 + d[1] ** 2)
                B2 = (round(A[0] + t * d[0], 6), round(A[1] + t * d[1], 6))
                if math.hypot(B2[0] - B[0], B2[1] - B[1]) < .15 and exact(A, B2):
                    poly = [A, B2]; break
        if poly is None:
            return None
        plans.append((l, poly))
    for i in range(len(plans) - 1):
        if plans[i][1][-1] != plans[i + 1][1][0]:
            return None
    nv = 0
    for i, (l, poly) in enumerate(plans):
        for a, c in zip(poly, poly[1:]):
            piste(net, a, c, w, l)
        if i < len(plans) - 1:
            via(net, poly[-1]); nv += 1
    if via_fin:
        via(net, plans[-1][1][-1]); nv += 1
    return nv


journal = []


def relie(a, cibles, larg):
    for mode in (True, False):
        STRICT[0] = mode
        if relie1(a, cibles, larg, dernier=not mode):
            STRICT[0] = True; return True
    STRICT[0] = True; return False


def relie1(a, cibles, larg, dernier):
    net = pad_de(a).GetNet(); nom = court(net.GetNetname())
    for w in larg:
        SENS.clear(); EXCLU.clear(); NOVIR.clear()
        for f in FP.values():                      # sorties des broches pas encore reliées : exclues
            for p in f.Pads():
                rn = f.GetReference() + "." + p.GetNumber()
                if p.GetNetCode() == net.GetNetCode() and rn not in cibles:
                    EXCLU.add(P2(p.GetPosition()))
                    if rn in FIN:
                        EXCLU.add(FIN[rn])
        L, Wv, cu = masques(nom, w / 2)
        s = sources(cu, L, set(cibles))
        but0 = cible(a, L, w / 2)
        s = {k: v for k, v in s.items() if k not in but0}
        but = cible(a, L, w / 2)
        interdits = set()
        RAISON.clear()
        for essai in range(15):
            ch = astar({k: v for k, v in s.items() if k not in interdits}, but - interdits, L, Wv)
            if not ch:
                RAISON.append("aucun chemin (départs %d, arrivées %d)" % (len(s), len(but)))
                if os.environ.get("DIAG"):
                    vu_ = set(c for c in but if c[0] == 0); pile = list(vu_)
                    while pile:
                        l_, i_, j_ = pile.pop()
                        for dx_, dy_ in DIRS:
                            n_ = (0, i_ + dx_, j_ + dy_)
                            if n_ not in vu_ and 0 <= n_[1] < nx and 0 <= n_[2] < ny and L[0][n_[1], n_[2]]:
                                vu_.add(n_); pile.append(n_)
                    pts = [xy(c[1], c[2]) for c in vu_]
                    print("  DIAG %s w=%.2f : %d cases atteignables depuis la broche, x %.2f..%.2f y %.2f..%.2f, départs touchés %d"
                          % (a, w, len(vu_), min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts), max(p[1] for p in pts),
                             len([c for c in s if c in vu_])), flush=True)
                break
            nv = pose(ch, net, w)
            if nv is not None:
                journal.append("%s -> %s : %.2f mm, %d via" % (a, "/".join(cibles), w, nv)); return True
            interdits.add(ch[0]); interdits.add(ch[-1])
    if dernier:
        journal.append("ÉCHEC %s -> %s  {%s}  [%s]" % (a, "/".join(cibles), nom, " | ".join(RAISON[-4:])))
    return False


def via_sortie(a, w=.4):
    p = pad_de(a); net = p.GetNet(); nom = court(net.GetNetname()); px, py = P2(p.GetPosition())
    for w in ((.25,) if a in FIN else (w, .25)):
        SENS.clear(); NOVIR.clear()
        L, Wv, cu = masques(nom, w / 2)
        but = cible(a, L, w / 2)
        if not but:
            continue
        s = {c: 0. for c in but}
        autres = [FIN[r] for r in FIN if pad_de(r).GetNetCode() != net.GetNetCode()]
        loin = lambda q: all(math.hypot(q[0] - f[0], q[1] - f[1]) >= .9 - 1e-6 for f in autres)   # laisse sortir les broches voisines
        conds = []
        if a in FIN:      # d'abord : via au bout de la sortie, ou crochet droit d'au moins 0,3 mm (jamais de petit segment)
            fx, fy = FIN[a]; dx0, dy0 = fx - px, fy - py
            def ok1(c, fx=fx, fy=fy, dx0=dx0, dy0=dy0):
                if c[0] != 0 or not Wv[c[1], c[2]]:
                    return False
                q = xy(c[1], c[2]); d = math.hypot(q[0] - fx, q[1] - fy)
                if not loin(q):
                    return False
                if d < 1e-6:
                    return True
                return .3 - 1e-3 <= d <= 1.5 and exact((fx, fy), q) and (q[0] - fx) * dx0 + (q[1] - fy) * dy0 >= -1e-9
            conds.append(ok1)
        conds.append(lambda c: c[0] == 0 and Wv[c[1], c[2]] and math.hypot(XX[c[1], c[2]] - px, YY[c[1], c[2]] - py) <= 2.0
                     and (a in FIN or exact((px, py), xy(c[1], c[2]))) and loin(xy(c[1], c[2])))
        for ok in conds:
            ch = astar(s, ok, [L[0], np.zeros_like(L[1])], np.zeros_like(Wv))
            if ch and pose(ch, net, w, via_fin=True) is not None:
                journal.append("%s : via à %.2f mm" % (a, len(ch) * G)); return True
    journal.append("ÉCHEC via %s" % a); return False


def a_un_via(a):
    p = pad_de(a)
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetCode() == p.GetNetCode() and (p.HitTest(t.GetStart()) or p.HitTest(t.GetEnd())):
            e = t.GetEnd() if p.HitTest(t.GetStart()) else t.GetStart()
            if any(v.Type() == pcbnew.PCB_VIA_T and v.GetPosition() == e for v in b.GetTracks()):
                return True
    return False


rnd = random.Random(graine)
RESERVE = None
OBS = []


def d_obs(o, x, y):
    """distance bord à bord entre le point (x, y) et l'obstacle o"""
    if o[0] == "pad":
        return math.hypot(max(abs(x - o[3]) - o[5], 0), max(abs(y - o[4]) - o[6], 0))
    if o[0] == "via":
        return max(math.hypot(x - o[3], y - o[4]) - o[5], 0)
    x1, y1, x2, y2, hh = o[3:8]; L = (x2 - x1) ** 2 + (y2 - y1) ** 2
    u = max(0, min(1, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / L)) if L else 0
    return max(math.hypot(x - x1 - u * (x2 - x1), y - y1 - u * (y2 - y1)) - hh, 0)


def libre_via(net, p):
    """un via (rayon 0,3) en p respecte l'isolement sur toutes les couches"""
    return all(d_obs(o, *p) - .3 >= iso_o(net, o) - 1e-6 for o in OBS if o[1] != net)


def libre_piste(net, a, c, w):
    """une piste B.Cu de a à c, largeur w, respecte l'isolement (échantillonnée tous les 0,02 mm)"""
    n = max(1, int(math.hypot(c[0] - a[0], c[1] - a[1]) / .02))
    for k in range(n + 1):
        x, y = a[0] + (c[0] - a[0]) * k / n, a[1] + (c[1] - a[1]) * k / n
        if RESERVE is not None and RESERVE[cel(x, y)]:
            return False                  # couloir négocié d'un net pas encore routé
        for o in OBS:
            if o[1] != net and 0 in o[2] and d_obs(o, x, y) - w / 2 < iso_o(net, o) - 1e-6:
                return False
    return True



def via_regle(r, larg=(.4, .25)):
    """Règles de placement d'un via d'alimentation (demandées le 2026-12-20) :
    V1  un via par broche de masse, et un par condensateur de rail ; piste depuis le CENTRE de la pastille ;
    V2  dans l'axe long de la pastille, vers l'extérieur du composant ; à défaut l'axe court, puis à 45° ;
    V3  au plus près : couronne du via contre le bord de la pastille (centre à 0,3 mm au-delà), dans l'axe exact
        de la pastille (le via prend le décalage de la pastille par rapport à la grille) ;
    V4  isolement des autres nets (0,2 mm, 4 mm entre commande et puissance) ; jamais sous un boîtier ni entre
        les pastilles d'un composant ;
    V5  à 0,9 mm au moins du centre des broches des autres nets : leur sortie reste libre."""
    global OBS
    OBS = obstacles()
    p = pad_de(r); f = p.GetParentFootprint(); net = p.GetNet(); nom = court(net.GetNetname())
    P = P2(p.GetPosition()); bb = p.GetBoundingBox(); hw, hh = mm(bb.GetWidth()) / 2, mm(bb.GetHeight()) / 2
    pads_f = list(f.Pads())
    fx0 = min(mm(q.GetBoundingBox().GetLeft()) for q in pads_f); fx1 = max(mm(q.GetBoundingBox().GetRight()) for q in pads_f)
    fy0 = min(mm(q.GetBoundingBox().GetTop()) for q in pads_f); fy1 = max(mm(q.GetBoundingBox().GetBottom()) for q in pads_f)
    cfx, cfy = (fx0 + fx1) / 2, (fy0 + fy1) / 2
    gb = grp.GetBoundingBox(); gcx, gcy = mm(gb.GetCenter().x), mm(gb.GetCenter().y)
    def sens(v, c, g):
        s_ = (v > c + 1e-6) - (v < c - 1e-6)
        return [s_] if s_ else ([1, -1] if v >= g else [-1, 1])        # à égalité : loin du centre du groupe
    long_h = hw >= hh
    dirs = []
    for axe_h in ((True, False) if long_h else (False, True)):          # V2 : axe long d'abord
        for s_ in (sens(P[0], cfx, gcx) if axe_h else sens(P[1], cfy, gcy)):
            dirs.append(((s_, 0) if axe_h else (0, s_), hw if axe_h else hh))
    for sx_ in sens(P[0], cfx, gcx):
        for sy_ in sens(P[1], cfy, gcy):
            dirs.append(((sx_, sy_), None))
    autres = [P2(q.GetPosition()) for g_ in FP.values() for q in g_.Pads() if q.GetNetCode() != net.GetNetCode()
              and not court(q.GetNetname()).startswith("unconnected")]
    for d, demi in dirs:
        n_ = math.hypot(*d)
        k0 = ((demi if demi is not None else math.hypot(hw, hh)) + .3)        # V3 : couronne contre la pastille
        k = math.ceil(k0 / G - 1e-9) * G
        while k <= k0 + 2.0:
            q = (round(P[0] + d[0] * k / (1 if n_ == 1 else 1), 4), round(P[1] + d[1] * k, 4))
            k += G
            if fx0 < q[0] < fx1 and fy0 < q[1] < fy1:
                continue                                                       # V4 : pas sous le composant
            if any(math.hypot(q[0] - a[0], q[1] - a[1]) < .9 for a in autres):
                continue                                                       # V5
            if not libre_via(nom, q):
                continue                                                       # V4 : isolement
            for w in larg:
                if libre_piste(nom, P, q, w):
                    piste(net, P, q, w, 0); via(net, q)
                    journal.append("%s : via en (%.2f, %.2f), %s" % (r, q[0], q[1], "axe long" if d in [x[0] for x in dirs[:2]] else "repli"))
                    return True
    journal.append("ÉCHEC via %s : aucune place conforme aux règles V1-V5" % r)
    return False


if REPRISE:
    pass
elif not GARDE_VIAS and GROUPE == "Défaut franc":
    for ic, cap in (("U24.8", "C27.1"), ("U24.7", "U24.8"), ("U23.8", "C26.1"), ("U23.7", "U23.8"), ("U21.8", "C25.1"), ("U25.5", "C29.1")):
        meme_ci = ic.split(".")[0] == cap.split(".")[0]
        # pont entre deux broches voisines d'un même CI : largeur signal (0,25 mm, la pastille fait 0,35 mm),
        # comme le concepteur ; en 0,4 mm il déborde de la pastille et ferme le passage sous la broche voisine (ARM sous U23.7)
        relie(ic, [cap], (.25,) if meme_ci else (.4, .25))
    for a in ("U24.4", "U23.4", "U21.2", "U21.4", "U25.3", "C25.2", "C26.2", "C27.2", "C29.2", "C30.2", "R38.2", "C25.1", "C29.1", "C26.1", "C27.1"):
        if not a_un_via(a):
            via_sortie(a)
else:
    # vias du concepteur gardés : chaque broche de masse rejoint SON via (le plus proche encore libre) ;
    # rail : condensateur -> via, puis broches du CI -> condensateur, la plus proche d'abord
    d2 = lambda r, q: math.hypot(P2(pad_de(r).GetPosition())[0] - q[0], P2(pad_de(r).GetPosition())[1] - q[1])
    vias_grp = [(court(v.GetNetname()), P2(v.GetPosition())) for v in (i.Cast() for i in ITEMS()) if v.GetClass() == "PCB_VIA"]
    alim = {}
    for r, f in sorted(FP.items()):
        for p in f.Pads():
            if court(p.GetNetname()) in ALIM:
                alim.setdefault(court(p.GetNetname()), []).append(r + "." + p.GetNumber())
    # broche de signal seule dans le groupe (elle part vers un autre bloc) : son via de sortie AVANT tout le reste,
    # pour qu'aucune piste ne l'enferme (U4.2 PWM_consigne derrière l'arc 3V3_ISO, 2026-12-20)
    seules = {}
    for r, f in sorted(FP.items()):
        for p in f.Pads():
            n_ = court(p.GetNetname())
            if n_ not in ALIM and not n_.startswith("unconnected") and n_:
                seules.setdefault(n_, []).append(r + "." + p.GetNumber())
    def enfermee(rn):
        """broche de CI dont les deux voisines de la même rangée portent un même autre net : il les reliera
        en passant devant elle (U4.2 entre U4.1 et U4.3, 3V3_ISO)"""
        f_ = FP[rn.split(".")[0]]; p_ = pad_de(rn); X_, Y_ = P2(p_.GetPosition())
        if len(list(f_.Pads())) <= 2:
            return False
        rang = sorted([q for q in f_.Pads() if abs(P2(q.GetPosition())[0] - X_) < 1e-3], key=lambda q: P2(q.GetPosition())[1])
        i_ = [q.GetNumber() for q in rang].index(p_.GetNumber())
        if 0 < i_ < len(rang) - 1:
            a_, c_ = court(rang[i_ - 1].GetNetname()), court(rang[i_ + 1].GetNetname())
            return a_ == c_ and a_ != court(p_.GetNetname()) and a_ not in MASSES
        return False
    for n_, rs in sorted(seules.items()):
        if len(rs) == 1 and not any(k == n_ for k, q in vias_grp) and (VIAS_SORTIE or enfermee(rs[0])):
            via_regle(rs[0])
    for n in sorted(alim, key=lambda n: (n in MASSES, n)):
        vs_ = [q for k, q in vias_grp if k == n]
        if n in MASSES:
            libres = list(vs_)
            for r in sorted(alim[n], key=lambda r: min([d2(r, q) for q in libres] or [1e9])):
                if not libres:
                    via_regle(r) or via_sortie(r); continue
                q = min(libres, key=lambda q: d2(r, q)); libres.remove(q)
                ok = raccord_direct(r, q)
                if not ok:
                    SEUL_VIA[0] = q; ok = relie(r, [], (.4, .25)); SEUL_VIA[0] = None
                if not ok:
                    journal.append("ÉCHEC %s : son via (%.2f, %.2f) n'est pas dans l'axe de la pastille, aucun via ajouté" % (r, q[0], q[1]))
        else:
            caps = [r for r in alim[n] if r.startswith("C")]; fait = []
            for c_ in caps:
                if vs_:
                    SEUL_VIA[0] = min(vs_, key=lambda q: d2(c_, q)); relie(c_, [], (.4, .25)); SEUL_VIA[0] = None
                else:
                    via_regle(c_) or via_sortie(c_)
                fait.append(c_)
            autres = [r for r in alim[n] if r not in caps]
            while autres:
                r = min(autres, key=lambda r: min([d2(r, P2(pad_de(c).GetPosition())) for c in fait] or [0])); autres.remove(r)
                if fait:
                    PAD_SEUL[0] = True; ok_ = relie(r, list(fait), (.4, .25)); PAD_SEUL[0] = False
                    if not ok_:
                        relie(r, list(fait), (.4, .25))
                elif vs_:
                    SEUL_VIA[0] = min(vs_, key=lambda q: d2(r, q)); relie(r, [], (.4, .25)); SEUL_VIA[0] = None
                fait.append(r)
exec(compile(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "methode.py"), encoding="utf-8").read(), "methode.py", "exec"))
SIG = {}
for r, f in FP.items():
    for p in f.Pads():
        n = court(p.GetNetname())
        if n not in ALIM and not n.startswith("unconnected"):
            SIG.setdefault(n, []).append(r + "." + p.GetNumber())
SIG = {n: l for n, l in SIG.items() if len(l) > 1}
ordre = ordre_signaux(SIG)
if graine:                       # variantes : quelques échanges de voisins dans l'ordre (comparer plusieurs versions)
    for _ in range(2):
        k = rnd.randrange(len(ordre) - 1); ordre[k], ordre[k + 1] = ordre[k + 1], ordre[k]
PRIO = [x for x in os.environ.get("PRIORITE", "").split(",") if x in SIG]
ordre = PRIO + [n for n in ordre if n not in PRIO]
print("ordre des signaux :", ordre)
MARGE = 0.       # au pas de 0,5 mm la réserve bloque le centre des pastilles ; l'isolement réel (0,2 mm) reste exigé
# ---------------------------------------------------------------- 6. finition
def finition():
    segs = [i.Cast() for i in ITEMS() if i.Cast().GetClass() == "PCB_TRACK"]
    T2 = lambda v: (v.x, v.y)
    fixes = {T2(v.GetPosition()) for v in (i.Cast() for i in ITEMS()) if v.GetClass() == "PCB_VIA"}
    fixes |= {T2(p.GetPosition()) for f in FP.values() for p in f.Pads()}
    uid = lambda o: o.m_Uuid.AsString()
    def voisin(s, e):
        vs = [o for o in segs if uid(o) != uid(s) and o.GetNetCode() == s.GetNetCode() and o.GetLayer() == s.GetLayer()
              and e in (o.GetStart(), o.GetEnd())]
        def axe(o):
            A_, C_ = P2(o.GetStart()), P2(o.GetEnd()); E_ = P2(e); dx, dy = C_[0] - A_[0], C_[1] - A_[1]; LL = dx * dx + dy * dy
            u = max(0, min(1, ((E_[0] - A_[0]) * dx + (E_[1] - A_[1]) * dy) / LL)) if LL else 0
            return math.hypot(A_[0] + u * dx - E_[0], A_[1] + u * dy - E_[1]) < 1e-4
        others = [o for o in segs if uid(o) != uid(s) and o.GetNetCode() == s.GetNetCode() and o.GetLayer() == s.GetLayer()
                  and e not in (o.GetStart(), o.GetEnd()) and axe(o)]
        return vs[0] if len(vs) == 1 and T2(e) not in fixes and not others else None
    autre = lambda o, e: o.GetEnd() if o.GetStart() == e else o.GetStart()
    for s in segs:                                   # 1. alignés, même largeur : un seul segment
        for e in (s.GetStart(), s.GetEnd()):
            o = voisin(s, e)
            if o is None or o.GetWidth() != s.GetWidth():
                continue
            A, C = autre(s, e), autre(o, e)
            if (e.x - A.x) * (C.y - e.y) - (e.y - A.y) * (C.x - e.x) == 0 and (e.x - A.x) * (C.x - e.x) + (e.y - A.y) * (C.y - e.y) > 0:
                s.SetStart(A); s.SetEnd(C); grp.RemoveItem(o); b.Delete(o); return True
    for s in segs:                                   # 2. court entre deux coudes : on prolonge les voisins
        if mm(s.GetLength()) >= .3:
            continue
        a, c = s.GetStart(), s.GetEnd(); n1, n2 = voisin(s, a), voisin(s, c)
        if n1 is None or n2 is None:
            continue
        A, C = autre(n1, a), autre(n2, c)
        X = inter(P2(A), direction(P2(A), P2(a)), P2(C), direction(P2(C), P2(c)))
        if X is None or math.hypot(X[0] - mm(a.x), X[1] - mm(a.y)) > .4:
            continue
        XV = V(*X)
        if not (exact(P2(A), X) and exact(P2(C), X)):
            continue
        (n1.SetEnd if n1.GetEnd() == a else n1.SetStart)(XV); (n2.SetEnd if n2.GetEnd() == c else n2.SetStart)(XV)
        grp.RemoveItem(s); b.Delete(s); return True
    return False


while finition():
    pass


# ---------------------------------------------------------------- 6 bis. plus de petit segment
def petits():
    global OBS
    OBS = obstacles()
    segs = [i.Cast() for i in ITEMS() if i.Cast().GetClass() == "PCB_TRACK"]
    vias = [i.Cast() for i in ITEMS() if i.Cast().GetClass() == "PCB_VIA"]
    uid = lambda o: o.m_Uuid.AsString()
    T2 = lambda v: (v.x, v.y)
    sur = lambda e, s: [o for o in segs if uid(o) != uid(s) and o.GetNetCode() == s.GetNetCode() and o.GetLayer() == s.GetLayer()
                        and T2(e) in (T2(o.GetStart()), T2(o.GetEnd()))]
    autre = lambda o, e: o.GetEnd() if T2(o.GetStart()) == T2(e) else o.GetStart()
    padsP = {T2(p.GetPosition()) for f in FP.values() for p in f.Pads()}
    for s in segs:
        if mm(s.GetLength()) >= .3 - 1e-3 or s.GetLayer() != pcbnew.B_Cu:
            continue
        net = court(s.GetNetname()); w = mm(s.GetWidth())
        # a) via au bout d'un petit segment : on rapproche ou on éloigne le via
        for ev, e in ((s.GetEnd(), s.GetStart()), (s.GetStart(), s.GetEnd())):
            vv = [v for v in vias if T2(v.GetPosition()) == T2(ev)] if not GARDE_VIAS else []   # vias du concepteur : on ne les bouge pas
            if not vv or sur(ev, s) or len(sur(e, s)) != 1 or T2(e) in padsP:
                continue
            v = vv[0]; n = sur(e, s)[0]; E = P2(e); A = P2(autre(n, e)); EV = P2(ev)
            dn = direction(A, E); ds = direction(E, EV)
            pas = lambda d: (G * ((d[0] > 1e-9) - (d[0] < -1e-9)), G * ((d[1] > 1e-9) - (d[1] < -1e-9)))
            pn, ps = pas(dn), pas(ds)
            cands = [("via au bout de la piste", E, None)]
            cands += [("piste prolongée de %.2f mm" % math.hypot(pn[0] * k, pn[1] * k), (round(E[0] + pn[0] * k, 4), round(E[1] + pn[1] * k, 4)), "n")
                      for k in range(1, 11)]
            cands += [("crochet de %.2f mm" % math.hypot(ps[0] * k, ps[1] * k), (round(E[0] + ps[0] * k, 4), round(E[1] + ps[1] * k, 4)), "s")
                      for k in range(1, 7) if math.hypot(ps[0] * k, ps[1] * k) >= .3 - 1e-3]
            for nom, p, mode in cands:
                if not exact(E, p) or not libre_via(net, p):
                    continue
                if mode == "n" and not libre_piste(net, E, p, mm(n.GetWidth())):
                    continue
                if mode == "s" and not libre_piste(net, E, p, w):
                    continue
                v.SetPosition(V(*p))
                if mode == "s":
                    (s.SetEnd if T2(s.GetEnd()) == T2(ev) else s.SetStart)(V(*p))
                else:
                    (n.SetEnd if T2(n.GetEnd()) == T2(e) else n.SetStart)(V(*p)); grp.RemoveItem(s); b.Delete(s)
                journal.append("petit segment %s en %s : %s" % (net, E, nom)); return True
            journal.append("petit segment %s en %s : gardé (isolement)" % (net, E))
        # b) chanfrein vers une jonction : on prolonge la piste jusqu'à l'axe d'une branche (T)
        for a, c in ((s.GetStart(), s.GetEnd()), (s.GetEnd(), s.GetStart())):
            n1 = sur(a, s)
            if len(n1) != 1 or T2(a) in padsP or any(T2(v.GetPosition()) == T2(a) for v in vias):
                continue
            n1 = n1[0]; A = P2(autre(n1, a)); Am = P2(a); d1 = direction(A, Am)
            for o in sur(c, s):
                O1, O2 = P2(o.GetStart()), P2(o.GetEnd())
                X = inter(Am, d1, O1, direction(O1, O2))
                if X is None:
                    continue
                X = (round(X[0], 4), round(X[1], 4))
                u = ((X[0] - O1[0]) * (O2[0] - O1[0]) + (X[1] - O1[1]) * (O2[1] - O1[1])) / ((O2[0] - O1[0]) ** 2 + (O2[1] - O1[1]) ** 2)
                av = (X[0] - Am[0]) * d1[0] + (X[1] - Am[1]) * d1[1]
                if not (-1e-6 <= u <= 1 + 1e-6) or av <= 0 or math.hypot(X[0] - Am[0], X[1] - Am[1]) > .5 or not exact(A, X):
                    continue
                if not libre_piste(net, Am, X, mm(n1.GetWidth())):
                    continue
                (n1.SetEnd if T2(n1.GetEnd()) == T2(a) else n1.SetStart)(V(*X)); grp.RemoveItem(s); b.Delete(s)
                journal.append("petit segment %s en %s : piste prolongée jusqu'à la branche (T)" % (net, Am)); return True
    return False


if os.environ.get("NEGOCIE") == "1":          # essai PathFinder : ne converge pas sur ce groupe (2026-12-20)
    CORRIDORS.update(negocie(ordre))
RESTANTS = []
for k_, n in enumerate([] if REPRISE else ordre):
    RESTANTS[:] = ordre[k_ + 1:]
    route_net(n)
RESTANTS[:] = []; COUT[:] = 0.; RESERVE = None

ALIM_GRP = sorted({court(p.GetNetname()) for f in FP.values() for p in f.Pads()} & ALIM)
if not os.environ.get("SANS_FINITION"): finir(list(SIG) + ALIM_GRP)      # alimentations comprises (pont U4.3-U4.1)

# ---------------------------------------------------------------- 7. contrôle
segs = [i.Cast() for i in ITEMS() if i.Cast().GetClass() == "PCB_TRACK"]
vs = [i.Cast() for i in ITEMS() if i.Cast().GetClass() == "PCB_VIA"]
pads = [p for f in FP.values() for p in f.Pads()]
for t in segs:
    a, c = P2(t.GetStart()), P2(t.GetEnd())
    if math.hypot(c[0] - a[0], c[1] - a[1]) < .3 - 1e-3 and (a, c) not in IMPOSES and (c, a) not in IMPOSES:
        defauts.append("segment court %s %.3f mm en %s" % (court(t.GetNetname()), math.hypot(c[0] - a[0], c[1] - a[1]), a))
    if not exact(a, c):
        defauts.append("segment désaxé %s en %s" % (court(t.GetNetname()), a))
    for p in pads:
        if p.GetNetCode() == t.GetNetCode() and p.HitTest(t.GetStart()) and p.HitTest(t.GetEnd()) and p.GetParentFootprint().GetReference() + "." + p.GetNumber() not in FIN:
            defauts.append("segment caché sous %s.%s (%.2f mm)" % (p.GetParentFootprint().GetReference(), p.GetNumber(), mm(t.GetLength())))
    for e in (t.GetStart(), t.GetEnd()):
        for p in pads:
            if p.GetNetCode() == t.GetNetCode() and p.HitTest(e) and p.GetPosition() != e and \
                    not any(o is not t and e in (o.GetStart(), o.GetEnd()) for o in segs):
                defauts.append("bout hors centre %s sur %s.%s" % (court(t.GetNetname()), p.GetParentFootprint().GetReference(), p.GetNumber()))
        for v in vs:
            if v.GetNetCode() == t.GetNetCode() and v.HitTest(e) and v.GetPosition() != e and \
                    not any(o is not t and e in (o.GetStart(), o.GetEnd()) for o in segs):
                defauts.append("bout hors centre de via %s" % court(t.GetNetname()))
def _sur_axe(e, o):
    a_, c_ = P2(o.GetStart()), P2(o.GetEnd()); dx, dy = c_[0] - a_[0], c_[1] - a_[1]; LL = dx * dx + dy * dy
    u = max(0, min(1, ((e[0] - a_[0]) * dx + (e[1] - a_[1]) * dy) / LL)) if LL else 0
    return math.hypot(a_[0] + u * dx - e[0], a_[1] + u * dy - e[1]) < 1e-4
_centres = {P2(v.GetPosition()) for v in vs} | {P2(p.GetPosition()) for p in pads}
for t_ in segs:                 # bout qui touche une autre piste du même net sans être raccordé (ni bout, ni axe, ni centre)
    for e in (P2(t_.GetStart()), P2(t_.GetEnd())):
        if e in _centres or any(o is not t_ and o.GetNetCode() == t_.GetNetCode() and o.GetLayer() == t_.GetLayer() and _sur_axe(e, o) for o in segs):
            continue
        for o in segs:
            if o is t_ or o.GetNetCode() != t_.GetNetCode() or o.GetLayer() != t_.GetLayer():
                continue
            a_, c_ = P2(o.GetStart()), P2(o.GetEnd())
            if e in (a_, c_):
                continue
            dx, dy = c_[0] - a_[0], c_[1] - a_[1]; LL = dx * dx + dy * dy
            u = max(0, min(1, ((e[0] - a_[0]) * dx + (e[1] - a_[1]) * dy) / LL)) if LL else 0
            dd_ = math.hypot(a_[0] + u * dx - e[0], a_[1] + u * dy - e[1])
            if 1e-4 < dd_ < mm(o.GetWidth()) / 2 + mm(t_.GetWidth()) / 2:
                defauts.append("bout hors axe %s en %s (%.3f mm de l'axe)" % (court(t_.GetNetname()), e, dd_))
print("\n".join(journal))
print("échecs", sum(j.startswith("ÉCHEC") for j in journal), "vias", len(vs), "segments", len(segs), "défauts", len(defauts))
_ls = sum(mm(s.GetLength()) for s in segs if court(s.GetNetname()) not in ALIM)
_vs = sum(1 for v in vs if court(v.GetNetname()) not in ALIM)
print("BILAN échecs %d vias_signaux %d défauts %d longueur_signaux %.2f" % (sum(j.startswith("ÉCHEC") for j in journal), _vs, len(defauts), _ls))
for d in defauts:
    print("  DÉFAUT", d)
pcbnew.SaveBoard(dst, b, True)
