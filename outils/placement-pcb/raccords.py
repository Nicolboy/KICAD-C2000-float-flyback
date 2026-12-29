"""Raccords de pistes : chaque bout doit tomber sur l'axe d'une autre piste du même net, au centre d'un via, ou dans une pastille.
Le DRC de KiCad accepte deux pistes dont les bords se recouvrent sans que leurs axes se rejoignent ; ce contrôle les liste.
usage (Python de KiCad) : raccords.py carte.kicad_pcb [tolérance en µm, 1 par défaut]. Lecture seule. Code retour 1 s'il reste un défaut."""
import math, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); TOL = float(sys.argv[2]) * 1e3 if len(sys.argv) > 2 else 1e3; T = list(b.GetTracks()); PI = [t for t in T if t.GetClass() != "PCB_VIA"]; VI = [t for t in T if t.GetClass() == "PCB_VIA"]; PA = list(b.GetPads()); ZO = [z for z in b.Zones() if not z.GetIsRuleArea()]


def axe(t, p):
    """Distance (nm) du point à l'axe de la piste (droite ou arc)."""
    if t.GetClass() == "PCB_ARC":
        c = t.GetCenter(); d = min(math.hypot(p.x - e.x, p.y - e.y) for e in (t.GetStart(), t.GetEnd())); return min(d, abs(math.hypot(p.x - c.x, p.y - c.y) - t.GetRadius())) if t.HitTest(p) else d
    a, e = t.GetStart(), t.GetEnd(); ux, uy = e.x - a.x, e.y - a.y; n = ux * ux + uy * uy; k = max(0, min(1, ((p.x - a.x) * ux + (p.y - a.y) * uy) / n)) if n else 0; return math.hypot(p.x - a.x - k * ux, p.y - a.y - k * uy)


seg = {}; mal, libres, zone, nuls, double = [], [], [], [], []
for t in PI:
    l, c = t.GetLayer(), t.GetNetCode(); k = (l, *sorted([(t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)])); lieu = (t.GetNetname(), b.GetLayerName(l))
    if t.GetLength() < 1e3: nuls.append((*lieu, t.GetStart()))
    if k in seg: double.append((*lieu, t.GetStart()))
    seg[k] = 1; voisins = [o for o in PI if o.GetNetCode() == c and o.GetLayer() == l and o.m_Uuid.AsString() != t.m_Uuid.AsString()]
    for e in (t.GetStart(), t.GetEnd()):
        if any(q.GetNetCode() == c and q.IsOnLayer(l) and q.HitTest(e) for q in PA) or any(v.GetNetCode() == c and math.hypot(v.GetX() - e.x, v.GetY() - e.y) <= TOL for v in VI): continue
        dt = min((axe(o, e) for o in voisins), default=9e9)
        if dt <= TOL: continue
        # un via décentré, une piste recouverte par le bord, une zone, ou rien
        dv = min((math.hypot(v.GetX() - e.x, v.GetY() - e.y) - v.GetWidth(l) / 2 for v in VI if v.GetNetCode() == c), default=9e9); touche = any(axe(o, e) < (o.GetWidth() + t.GetWidth()) / 2 for o in voisins) or dv < t.GetWidth() / 2
        # l'autre piste peut finir sur l'axe de celle-ci : le raccord est alors bon
        if any(axe(t, q) <= TOL and math.hypot(q.x - e.x, q.y - e.y) < t.GetWidth() for o in voisins for q in (o.GetStart(), o.GetEnd())): continue
        # à quoi il tient : le plus proche, avec le décalage des centres et la largeur de cuivre commune (deux bouts ronds décalés de d)
        w = t.GetWidth(); cand = [(axe(o, e), "piste", o.GetWidth()) for o in voisins] + [(math.hypot(v.GetX() - e.x, v.GetY() - e.y), "via", v.GetWidth(l)) for v in VI if v.GetNetCode() == c]
        def col(d, g): return 0 if d >= (w + g) / 2 else (min(w, g) if d <= abs(g - w) / 2 else 2 * math.sqrt(max(0, (w / 2) ** 2 - ((d * d + w * w / 4 - g * g / 4) / (2 * d)) ** 2)))
        d, quoi, g = max(cand, key=lambda x: (col(x[0], x[2]), -x[0]), default=(9e9, "rien", 0)); L = (*lieu, e, d / 1e3, w / 1e6, quoi, col(d, g) / 1e6)
        if touche: mal.append(L)
        elif any(z.GetNetCode() == c and z.IsOnLayer(l) and z.HitTestFilledArea(l, e, 0) for z in ZO): zone.append(L)
        else: libres.append(L)
f = lambda p: f"({p.x/1e6:.3f}, {p.y/1e6:.3f})"
print(f"{len(PI)} pistes, {len(VI)} vias"); print(f"bouts qui touchent sans rejoindre l'axe : {len(mal)}")
for n, l, e, d, w, q, k in sorted(mal, key=lambda x: x[6] / x[4]): print(f"   {n:28s} {l:7s} {f(e)}  décalé de {d:6.1f} µm du centre ({q}), cuivre commun {k:.2f} mm sur {w:.2f}")
print(f"bouts en l'air : {len(libres)}"); [print(f"   {n:28s} {l:7s} {f(e)}") for n, l, e, d, w, q, k in libres]
print(f"bouts dans une zone du même net (bon raccord) : {len(zone)}"); print(f"pistes de longueur nulle : {len(nuls)}", [(n, l, f(p)) for n, l, p in nuls][:10]); print(f"pistes en double : {len(double)}", [(n, l, f(p)) for n, l, p in double][:10])
sys.stdout.flush(); import os; os._exit(1 if mal or libres else 0)
