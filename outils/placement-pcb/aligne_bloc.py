"""Retouche d'un placement fait à la main (Python de KiCad) : on garde positions et rotations du concepteur,
on ne fait que de petits glissements pour que les pastilles d'un même net qui se font face soient exactement
dans l'axe (piste droite). Les vias du bloc suivent la pastille de leur net la plus proche.

Règles (concepteur, 2026-12-21 : « placé rapidement avec une grille très fine, beaucoup de pads non alignés ») :
- A1 pastilles d'abord sur la grille de routage (0,05 mm), composant par composant ;
- A2 deux pastilles d'un même net de signal presque dans l'axe (écart <= SEUIL) sont mises exactement dans l'axe ;
  les paires les plus proches d'abord ;
- A3 c'est le passif qui glisse plutôt que le CI, et parmi deux CI celui qui est le plus loin du CI central ;
- A4 un axe déjà aligné (ou déjà corrigé) est verrouillé : on ne le défait pas pour une autre paire ;
- A5 refusé si le glissement fait chevaucher deux corps (marge MARGE) ou rapproche une pastille d'une pastille
  d'un autre net à moins de JEU.

Usage : aligne_bloc.py entree sortie      (GROUPE, SEUIL=0.5, MARGE=0.05, JEU=0.2)"""
import sys, os, math, json, itertools
import pcbnew

ENT, SOR = sys.argv[1:3]
GROUPE = os.environ.get("GROUPE", "PCMC comparateur et rampe")
SEUIL = float(os.environ.get("SEUIL", ".5"))
MARGE = float(os.environ.get("MARGE", ".05"))
JEU = float(os.environ.get("JEU", ".2"))
MASSES = {"GND", "GND_CTRL"}
RAILS = {"RAIL_3V3_PRI", "3V3_ISO", "RAIL_3V3_BIAS"}
NM = 1e6; GN = 50000
mm = pcbnew.ToMM
court = lambda n: n.split("/")[-1]
b = pcbnew.LoadBoard(ENT)
grp = [g for g in b.Groups() if g.GetName() == GROUPE][0]
FP = {i.Cast().GetReference(): i.Cast() for i in grp.GetItems() if i.Type() == pcbnew.PCB_FOOTPRINT_T}
VIAS = [i.Cast() for i in grp.GetItems() if i.Type() == pcbnew.PCB_VIA_T]
EST_CI = {r: len(list(f.Pads())) > 2 for r, f in FP.items()}

# chaque via suit la pastille la plus proche de son net
VIA_PAD = []
for v in VIAS:
    c = [(abs(p.GetPosition().x - v.GetPosition().x) + abs(p.GetPosition().y - v.GetPosition().y), r, p.GetNumber())
         for r, f in FP.items() for p in f.Pads() if p.GetNetCode() == v.GetNetCode()]
    if c:
        VIA_PAD.append((v, min(c)[1]))
POS0 = {r: (f.GetPosition().x, f.GetPosition().y) for r, f in FP.items()}

# CI central : le plus relié (composants distincts touchés par ses nets de signal)
def signal(n):
    return n and not n.startswith("unconnected") and n not in MASSES | RAILS
NETS = {}
for r, f in FP.items():
    for p in f.Pads():
        NETS.setdefault(court(p.GetNetname()), set()).add(r)
liens = {r: len({o for p in f.Pads() if signal(court(p.GetNetname())) for o in NETS[court(p.GetNetname())]} - {r})
         for r, f in FP.items() if EST_CI[r]}
C0 = max(liens, key=lambda r: (liens[r], r))
cx0, cy0 = (mm(v) for v in POS0[C0])


def corps(r):
    bb = FP[r].GetBoundingBox(False)
    return (mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()))


def recouvre(r):
    a = corps(r); s = 0.
    for o in FP:
        if o == r:
            continue
        c = corps(o)
        w = min(a[2], c[2]) - max(a[0], c[0]) + MARGE; h = min(a[3], c[3]) - max(a[1], c[1]) + MARGE
        if w > 0 and h > 0:
            s += w * h
    return s


def jeu_min(r):
    """plus petite distance bord à bord entre une pastille de r et une pastille d'un autre net (tout le PCB proche)"""
    d = 9.
    bb = FP[r].GetBoundingBox(False)
    for f in b.GetFootprints():
        if f.GetReference() == r:
            continue
        fb = f.GetBoundingBox(False)
        if fb.GetRight() < bb.GetLeft() - 2 * NM or fb.GetLeft() > bb.GetRight() + 2 * NM or \
           fb.GetBottom() < bb.GetTop() - 2 * NM or fb.GetTop() > bb.GetBottom() + 2 * NM:
            continue
        for p in FP[r].Pads():
            pa = p.GetBoundingBox()
            for q in f.Pads():
                if q.GetNetCode() == p.GetNetCode() and p.GetNetCode() > 0:
                    continue
                qa = q.GetBoundingBox()
                dx = max(0, qa.GetLeft() - pa.GetRight(), pa.GetLeft() - qa.GetRight())
                dy = max(0, qa.GetTop() - pa.GetBottom(), pa.GetTop() - qa.GetBottom())
                d = min(d, math.hypot(dx, dy) / NM)
    return d


def bouge(r, dx, dy):
    """glisse r de (dx, dy) nm si A5 le permet ; True si fait"""
    av, j_av = recouvre(r), jeu_min(r)
    FP[r].Move(pcbnew.VECTOR2I(int(dx), int(dy)))
    if recouvre(r) > av + 1e-9 or jeu_min(r) < min(JEU, j_av) - 1e-6:
        FP[r].Move(pcbnew.VECTOR2I(-int(dx), -int(dy)))
        return False
    return True


# A1 : pastilles sur la grille (même critère que le routeur)
for r, f in sorted(FP.items()):
    ps = [p for p in f.Pads() if not court(p.GetNetname()).startswith("unconnected")]
    def cand(vals):
        s = {0}
        for v in vals:
            s |= {-(v % GN), GN - v % GN}
        return [d for d in s if abs(d) <= GN // 2]
    best = None
    for dx in cand([p.GetPosition().x for p in ps]):
        for dy in cand([p.GetPosition().y for p in ps]):
            hors = sum(((p.GetPosition().x + dx) % GN != 0) + ((p.GetPosition().y + dy) % GN != 0) for p in ps)
            cle = (hors, abs(dx) + abs(dy))
            if best is None or cle < best[0]:
                best = (cle, dx, dy)
    if best[1] or best[2]:
        f.Move(pcbnew.VECTOR2I(best[1], best[2]))

# A2-A4 : paires de pastilles d'un même net de signal
paires = []
for r1, r2 in itertools.combinations(sorted(FP), 2):
    for p in FP[r1].Pads():
        n = court(p.GetNetname())
        if not signal(n):
            continue
        for q in FP[r2].Pads():
            if q.GetNetCode() == p.GetNetCode():
                paires.append((r1, p.GetNumber(), r2, q.GetNumber(), n))
pad = lambda r, k: [p for p in FP[r].Pads() if p.GetNumber() == k][0]
verrou = set()                     # (réf, 'x'|'y') : axe déjà aligné, A4


def ecart(r1, k1, r2, k2):
    a, c = pad(r1, k1).GetPosition(), pad(r2, k2).GetPosition()
    ha = abs(c.x - a.x) >= abs(c.y - a.y)               # liaison plutôt horizontale : on annule l'écart en y
    return ha, (c.y - a.y) if ha else (c.x - a.x), math.hypot(c.x - a.x, c.y - a.y)


for r1, k1, r2, k2, n in paires:                        # axes déjà alignés : verrouillés
    ha, d, _ = ecart(r1, k1, r2, k2)
    if abs(d) < 100:
        verrou |= {(r1, "y" if ha else "x"), (r2, "y" if ha else "x")}
fait, refus = [], []
for r1, k1, r2, k2, n in sorted(paires, key=lambda t: ecart(*t[:4])[2]):
    ha, d, _ = ecart(r1, k1, r2, k2)
    if not (100 <= abs(d) <= SEUIL * NM):
        continue
    ax = "y" if ha else "x"
    def rang(r):                                        # A3 : passif d'abord, puis le CI le plus loin du central
        x, y = mm(FP[r].GetPosition().x), mm(FP[r].GetPosition().y)
        return (EST_CI[r], r == C0, -math.hypot(x - cx0, y - cy0))
    ok = False
    for m in sorted((r1, r2), key=rang):
        if (m, ax) in verrou:
            continue
        s = 1 if m == r1 else -1
        if bouge(m, 0 if ha else s * d, s * d if ha else 0):
            verrou.add((m, ax)); verrou.add((r2 if m == r1 else r1, ax))
            fait.append("%s glissé de %+.3f mm en %s (%s : %s.%s - %s.%s)" % (m, s * d / NM, ax, n, r1, k1, r2, k2))
            ok = True; break
    if not ok:
        refus.append("%s.%s - %s.%s (%s, écart %.3f mm)" % (r1, k1, r2, k2, n, d / NM))

# les vias suivent leur pastille
for v, r in VIA_PAD:
    x0, y0 = POS0[r]; p = FP[r].GetPosition()
    v.Move(pcbnew.VECTOR2I(p.x - x0, p.y - y0))
deplace = {r: (round((FP[r].GetPosition().x - POS0[r][0]) / NM, 4), round((FP[r].GetPosition().y - POS0[r][1]) / NM, 4))
           for r in FP if FP[r].GetPosition().x != POS0[r][0] or FP[r].GetPosition().y != POS0[r][1]}
pcbnew.SaveBoard(SOR, b, True)
print(json.dumps({"central": C0, "alignes": fait, "refuses": refus, "deplacements_totaux_mm": deplace}, ensure_ascii=False, indent=1))
