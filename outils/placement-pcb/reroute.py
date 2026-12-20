"""Reroute une liste de nets (ordre donné) par la méthode de jonction de l'utilisateur.
Ancien : reroute un seul net à 3 broches par point de jonction (méthode de l'utilisateur, 2026-12-20).
usage : jonction.py entree.kicad_pcb sortie.kicad_pcb NET
Le point de jonction J minimise la somme des 3 chemins les plus courts (obstacles contournés) ;
les deux branches courtes sont tracées d'abord jusqu'à J, puis la longue."""
import sys, heapq, math
entree, sortie, NETC = sys.argv[1], sys.argv[2], sys.argv[3]
import os
T = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "df2.py"), encoding="utf-8").read()
cut = lambda s: T.index(s)
sys.argv = [sys.argv[0], entree, sortie, "0"]
exec(compile(T[:T.rindex("\n", 0, cut("0. on repart"))], "df2-entete", "exec"))
exec(compile(T[T.rindex("\n", 0, cut("2. grille et obstacles")):T.rindex("\n", 0, cut("4. sorties des broches"))], "df2-2-3", "exec"))
s4 = T[T.rindex("\n", 0, cut("4. sorties des broches")):T.rindex("\n", 0, cut("5. recherche de chemin"))]
s4 = s4.replace("        piste(p.GetNet(), (px, py), e, .25)\n", "")          # les sorties existent déjà
exec(compile(s4, "df2-4", "exec"))
s5 = T[T.rindex("\n", 0, cut("5. recherche de chemin")):T.index('for ic, cap in (("U24.8"')]
exec(compile(s5, "df2-5", "exec"))

# ---- on retire tous les nets à refaire, puis on les route dans l'ordre demandé
NETS = NETC.split(",")
SUPPR = [x for x in os.environ.get("SUPPRIME", "").split(",") if x]     # nets retirés sans être refaits (essais)
for i in [i.Cast() for i in grp.GetItems()]:
    if i.GetClass() in ("PCB_TRACK", "PCB_VIA") and court(i.GetNetname()) in NETS + SUPPR:
        grp.RemoveItem(i); b.Delete(i)
_masques0 = masques
ZONES = {}         # essais : NET:x0,y0,x1,y1 (zone interdite à ce net), séparés par ;
for z in [z for z in os.environ.get("ZONE_INTERDITE", "").split(";") if z]:
    n_, r_ = z.split(":"); ZONES.setdefault(n_, []).append(tuple(float(v) for v in r_.split(",")))
def masques(net, hw):
    L, Wv, cu = _masques0(net, hw)
    if net in os.environ.get("SANS_VIA", "").split(","):      # ce net reste sur B.Cu, sans via
        L[1] &= False; Wv &= False
    for (x0, y0, x1, y1) in ZONES.get(net, []):
        m = (XX >= x0) & (XX <= x1) & (YY >= y0) & (YY <= y1)
        L[0] &= ~m; L[1] &= ~m; Wv &= ~m
    return L, Wv, cu
MARGE = 0.     # au pas de 0,5 mm la réserve bloque le centre des pastilles ; l'isolement réel (0,2 mm) reste exigé
w = .25


def champ(depart, L, Wv):
    g = {c: 0. for c in depart}; Q = [(0., c) for c in depart]; heapq.heapify(Q)
    while Q:
        d0, c = heapq.heappop(Q)
        if d0 > g.get(c, 1e18):
            continue
        l, i, j = c
        for dx, dy in DIRS:
            a, e = i + dx, j + dy
            if 0 <= a < nx and 0 <= e < ny and L[l][a, e]:
                n = (l, a, e); nd = d0 + (1.414 if dx and dy else 1) * (1 if l == 0 else 5.)
                if nd < g.get(n, 1e18):
                    g[n] = nd; heapq.heappush(Q, (nd, n))
        if Wv[i, j]:
            n = (1 - l, i, j); nd = d0 + 4 / G
            if nd < g.get(n, 1e18):
                g[n] = nd; heapq.heappush(Q, (nd, n))
    return g


def route_net(nom):
    """méthode de l'utilisateur : jonction des trois broches les plus groupées (somme des 3 chemins minimale),
    puis chaque broche restante, la plus proche d'abord, accrochée à l'arbre déjà posé"""
    broches = [f.GetReference() + "." + p.GetNumber() for f in FP.values() for p in f.Pads() if court(p.GetNetname()) == nom]
    net = pad_de(broches[0]).GetNet()
    for r in broches:          # pas de sortie imposée : départ du centre, du côté le plus court (sous le boîtier si besoin)
        FIN.pop(r, None)
    pos = {r: P2(pad_de(r).GetPosition()) for r in broches}
    dd = lambda a, c: math.hypot(pos[a][0] - pos[c][0], pos[a][1] - pos[c][1])
    if len(broches) == 2:
        relie(broches[1], [broches[0]], (w,)); return
    import itertools
    trio = min(itertools.combinations(broches, 3), key=lambda t3: dd(t3[0], t3[1]) + dd(t3[1], t3[2]) + dd(t3[0], t3[2]))
    SENS.clear(); NOVIR.clear(); EXCLU.clear()
    L, Wv, cu = masques(nom, w / 2)
    D = {}
    for r in trio:
        SENS.clear(); NOVIR.clear()
        D[r] = champ(cible(r, L, w / 2), L, Wv)
    SENS.clear(); NOVIR.clear()
    communs = set.intersection(*[set(k for k in D[r] if k[0] == 0) for r in trio])
    pads_tous = [p for f in FP.values() for p in f.Pads()]
    libres = [c for c in communs if not any(p.HitTest(V(*xy(c[1], c[2]))) for p in pads_tous)]
    if not libres:
        journal.append("ÉCHEC %s : aucune jonction" % nom); return
    J = min(libres, key=lambda c: (sum(D[r][c] for r in trio), c))
    long_ = {r: D[r][J] * G for r in trio}
    print("%s : jonction %s, branches %s" % (nom, xy(J[1], J[2]), {r: round(v, 2) for r, v in long_.items()}), flush=True)
    for r in sorted(trio, key=lambda r: long_[r]):
        ok = False
        for essai in range(10):
            SENS.clear(); NOVIR.clear(); EXCLU.clear()
            L2, Wv2, cu2 = masques(nom, w / 2)
            s = {c: 0. for c in cible(r, L2, w / 2)}
            ch = astar(s, {J}, L2, Wv2)
            if ch is None:
                break
            if pose(ch, net, w) is not None:
                ok = True; journal.append("%s %s -> J : %d cellules" % (nom, r, len(ch))); break
        if not ok:
            journal.append("ÉCHEC branche %s %s -> J [%s]" % (nom, r, " | ".join(RAISON[-3:])))
    fait = list(trio); reste = [r for r in broches if r not in trio]
    while reste:
        reste.sort(key=lambda a: min(dd(a, c) for c in fait)); a = reste.pop(0)
        relie(a, list(fait), (w,)); fait.append(a)


for nom in NETS:
    route_net(nom)

# ---------------------------------------------------------------- 6. finition
def finition():
    segs = [i.Cast() for i in grp.GetItems() if i.Cast().GetClass() == "PCB_TRACK"]
    T2 = lambda v: (v.x, v.y)
    fixes = {T2(v.GetPosition()) for v in (i.Cast() for i in grp.GetItems()) if v.GetClass() == "PCB_VIA"}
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
    return all(d_obs(o, *p) - .3 >= iso(net, o[1]) - 1e-6 for o in OBS if o[1] != net)


def libre_piste(net, a, c, w):
    """une piste B.Cu de a à c, largeur w, respecte l'isolement (échantillonnée tous les 0,02 mm)"""
    n = max(1, int(math.hypot(c[0] - a[0], c[1] - a[1]) / .02))
    for k in range(n + 1):
        x, y = a[0] + (c[0] - a[0]) * k / n, a[1] + (c[1] - a[1]) * k / n
        for o in OBS:
            if o[1] != net and 0 in o[2] and d_obs(o, x, y) - w / 2 < iso(net, o[1]) - 1e-6:
                return False
    return True


def petits():
    global OBS
    OBS = obstacles()
    segs = [i.Cast() for i in grp.GetItems() if i.Cast().GetClass() == "PCB_TRACK"]
    vias = [i.Cast() for i in grp.GetItems() if i.Cast().GetClass() == "PCB_VIA"]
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
            vv = [v for v in vias if T2(v.GetPosition()) == T2(ev)]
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


def tendre(nets):
    """remplace une suite de segments par 1 ou 2 segments (H/V/45°) entre les mêmes points, si l'isolement le permet"""
    global OBS
    OBS = obstacles()
    uid = lambda o: o.m_Uuid.AsString()
    segs = [i.Cast() for i in grp.GetItems() if i.Cast().GetClass() == "PCB_TRACK" and court(i.Cast().GetNetname()) in nets
            and i.Cast().GetLayer() == pcbnew.B_Cu]
    fixes = {P2(v.GetPosition()) for v in (i.Cast() for i in grp.GetItems()) if v.GetClass() == "PCB_VIA"}
    fixes |= {P2(p.GetPosition()) for f in FP.values() for p in f.Pads()}
    def porte_T(s):            # un autre bout s'appuie au milieu de s : on ne touche pas à s
        a, c = P2(s.GetStart()), P2(s.GetEnd())
        for o in segs:
            if uid(o) == uid(s) or o.GetNetCode() != s.GetNetCode():
                continue
            for e in (P2(o.GetStart()), P2(o.GetEnd())):
                if e in (a, c):
                    continue
                dx, dy = c[0] - a[0], c[1] - a[1]; LL = dx * dx + dy * dy
                u = ((e[0] - a[0]) * dx + (e[1] - a[1]) * dy) / LL
                if 0 < u < 1 and math.hypot(a[0] + u * dx - e[0], a[1] + u * dy - e[1]) < 1e-4:
                    return True
        return False
    deg = {}
    for s in segs:
        for e in (P2(s.GetStart()), P2(s.GetEnd())):
            deg[e] = deg.get(e, 0) + 1
    libres = {uid(s): s for s in segs if not porte_T(s)}
    vus = set()
    for s0 in list(libres.values()):
        if uid(s0) in vus:
            continue
        # chaîne de segments libres de même largeur, à travers les points de degré 2 qui ne sont ni pastille ni via
        ch = [s0]; vus.add(uid(s0))
        for sens in (0, 1):
            while True:
                bout = ch[-1] if sens == 0 else ch[0]
                autre_bout = None
                ends = [P2(bout.GetStart()), P2(bout.GetEnd())]
                if len(ch) > 1:
                    voisin = ch[-2] if sens == 0 else ch[1]
                    vv = [P2(voisin.GetStart()), P2(voisin.GetEnd())]
                    e = [x for x in ends if x not in vv][0]
                else:
                    e = ends[1] if sens == 0 else ends[0]
                if deg.get(e, 0) != 2 or e in fixes:
                    break
                n = [o for o in libres.values() if uid(o) not in vus and e in (P2(o.GetStart()), P2(o.GetEnd()))
                     and o.GetNetCode() == s0.GetNetCode() and o.GetWidth() == s0.GetWidth()]
                if not n:
                    break
                vus.add(uid(n[0]))
                if sens == 0:
                    ch.append(n[0])
                else:
                    ch.insert(0, n[0])
        if len(ch) < 2:
            continue
        # points de la chaîne dans l'ordre
        if len(ch) == 1:
            pts = [P2(ch[0].GetStart()), P2(ch[0].GetEnd())]
        else:
            a0 = [P2(ch[0].GetStart()), P2(ch[0].GetEnd())]; a1 = [P2(ch[1].GetStart()), P2(ch[1].GetEnd())]
            pts = [[x for x in a0 if x not in a1][0]]
            for s in ch:
                ee = [P2(s.GetStart()), P2(s.GetEnd())]
                pts.append(ee[1] if ee[0] == pts[-1] else ee[0])
        net = court(ch[0].GetNetname()); w = mm(ch[0].GetWidth())
        for span in range(len(pts) - 1, 1, -1):
            for i in range(0, len(pts) - span):
                A, B = pts[i], pts[i + span]
                dx, dy = B[0] - A[0], B[1] - A[1]; ax, ay = abs(dx), abs(dy); m = min(ax, ay)
                sx, sy = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
                options = []
                if ax < 1e-6 or ay < 1e-6 or abs(ax - ay) < 1e-6:
                    options.append([A, B])
                else:
                    X1 = (round(A[0] + sx * m, 4), round(A[1] + sy * m, 4))                         # 45° d'abord
                    X2 = (round(B[0] - sx * m, 4), round(B[1] - sy * m, 4))                         # droit d'abord
                    options += [[A, X1, B], [A, X2, B]]
                for poly in options:
                    if len(poly) - 1 >= span:
                        continue
                    if any(math.hypot(c[0] - a[0], c[1] - a[1]) < .3 - 1e-3 for a, c in zip(poly, poly[1:])):
                        continue
                    if not all(libre_piste(net, a, c, w) for a, c in zip(poly, poly[1:])):
                        continue
                    vieux = ch[i:i + span]; netobj = ch[0].GetNet()
                    for s in vieux:
                        grp.RemoveItem(s); b.Delete(s)
                    for a, c in zip(poly, poly[1:]):
                        piste(netobj, a, c, w, 0)
                    journal.append("tendu %s : %d segments -> %d en %s" % (net, span, len(poly) - 1, A))
                    return True
    return False


def branches_de(netname):
    """jonction (point de degré 3) et ses branches : listes de points partant de J jusqu'à une pastille, un via ou un autre noeud"""
    segs = [i.Cast() for i in grp.GetItems() if i.Cast().GetClass() == "PCB_TRACK" and court(i.Cast().GetNetname()) == netname
            and i.Cast().GetLayer() == pcbnew.B_Cu]
    deg = {}
    for s in segs:
        for e in (P2(s.GetStart()), P2(s.GetEnd())):
            deg[e] = deg.get(e, 0) + 1
    fixes = {P2(v.GetPosition()) for v in (i.Cast() for i in grp.GetItems()) if v.GetClass() == "PCB_VIA"}
    fixes |= {P2(p.GetPosition()) for f in FP.values() for p in f.Pads()}
    Js = [e for e, d in deg.items() if d == 3 and e not in fixes]
    if len(Js) != 1:
        return None, None, None
    J = Js[0]; uid = lambda o: o.m_Uuid.AsString(); br = []
    for s0 in [s for s in segs if J in (P2(s.GetStart()), P2(s.GetEnd()))]:
        pts = [J]; ss = [s0]; e = P2(s0.GetEnd()) if P2(s0.GetStart()) == J else P2(s0.GetStart()); pts.append(e)
        while deg.get(e, 0) == 2 and e not in fixes:
            n = [o for o in segs if uid(o) != uid(ss[-1]) and e in (P2(o.GetStart()), P2(o.GetEnd()))][0]
            ss.append(n); e = P2(n.GetEnd()) if P2(n.GetStart()) == e else P2(n.GetStart()); pts.append(e)
        br.append((pts, ss))
    return J, br, segs


def raccords(A, B):
    """façons de relier A à B en 1 ou 2 segments H/V/45°"""
    dx, dy = B[0] - A[0], B[1] - A[1]; ax, ay = abs(dx), abs(dy); m = min(ax, ay)
    sx, sy = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
    if ax < 1e-6 or ay < 1e-6 or abs(ax - ay) < 1e-6:
        return [[A, B]]
    return [[A, (round(A[0] + sx * m, 4), round(A[1] + sy * m, 4)), B], [A, (round(B[0] - sx * m, 4), round(B[1] - sy * m, 4)), B]]


def croisements(points):
    """croisements des droites H, V et 45° qui passent par ces points (le meilleur point de jonction est l'un d'eux)"""
    dirs = [(1, 0), (0, 1), (1, 1), (1, -1)]; out = set()
    for i, p in enumerate(points):
        for q in points[i + 1:]:
            for d in dirs:
                for e in dirs:
                    X = inter(p, d, q, e)
                    if X is not None:
                        out.add((round(X[0], 4), round(X[1], 4)))
    return out


DIR4 = [(1, 0), (0, 1), (1, 1), (1, -1)]


def lignes_obstacles(netname, w, zone):
    """droites H/V/45° qui frôlent chaque obstacle d'un autre net, à l'isolement exact (+0,1 µm)"""
    out = []
    x0, y0, x1, y1 = zone
    for o in OBS:
        if o[1] == netname:
            continue
        r = iso(netname, o[1]) + w / 2 + 1e-4
        if o[0] == "pad":
            cx, cy, hw, hh = o[3], o[4], o[5], o[6]
            if not (x0 - 3 < cx < x1 + 3 and y0 - 3 < cy < y1 + 3):
                continue
            out += [((cx - hw - r, cy), (0, 1)), ((cx + hw + r, cy), (0, 1)), ((cx, cy - hh - r), (1, 0)), ((cx, cy + hh + r), (1, 0))]
            k = r * math.sqrt(2)
            out += [((cx + hw, cy + hh + k), (1, -1)), ((cx - hw, cy - hh - k), (1, -1)),
                    ((cx + hw, cy - hh - k), (1, 1)), ((cx - hw, cy + hh + k), (1, 1))]
        elif o[0] == "via":
            cx, cy, R = o[3], o[4], o[5] + r
            if not (x0 - 3 < cx < x1 + 3 and y0 - 3 < cy < y1 + 3):
                continue
            out += [((cx - R, cy), (0, 1)), ((cx + R, cy), (0, 1)), ((cx, cy - R), (1, 0)), ((cx, cy + R), (1, 0)),
                    ((cx, cy + R * math.sqrt(2)), (1, -1)), ((cx, cy - R * math.sqrt(2)), (1, -1)),
                    ((cx, cy + R * math.sqrt(2)), (1, 1)), ((cx, cy - R * math.sqrt(2)), (1, 1))]
        else:
            ax, ay, cx, cy, hh = o[3], o[4], o[5], o[6], o[7]
            if not (x0 - 3 < min(ax, cx) and max(ax, cx) < x1 + 3 and y0 - 3 < min(ay, cy) and max(ay, cy) < y1 + 3):
                continue
            d = direction((ax, ay), (cx, cy))
            if d is None:
                continue
            n = math.hypot(*d); nx_, ny_ = -d[1] / n, d[0] / n; R = hh + r
            for s in (1, -1):
                out.append(((ax + s * R * nx_, ay + s * R * ny_), d))
    return out


def raccords3(A, B, milieux):
    """relier A à B en 1, 2 ou 3 segments H/V/45° ; le segment du milieu suit une droite de 'milieux'"""
    res = [r for r in raccords(A, B)]
    for dA in DIR4:
        for dB in DIR4:
            for (q, dm) in milieux:
                if dm in (dA, dB) or (dm[0] * dA[1] - dm[1] * dA[0]) == 0:
                    continue
                P1 = inter(A, dA, q, dm); P2_ = inter(B, dB, q, dm)
                if P1 is None or P2_ is None:
                    continue
                P1 = (round(P1[0], 4), round(P1[1], 4)); P2_ = (round(P2_[0], 4), round(P2_[1], 4))
                res.append([A, P1, P2_, B])
    return res


def correct(poly):
    if any(math.hypot(c[0] - a[0], c[1] - a[1]) < .3 - 1e-3 for a, c in zip(poly, poly[1:])):
        return False
    if any(not exact(a, c) for a, c in zip(poly, poly[1:])):
        return False
    for a, m, c in zip(poly, poly[1:], poly[2:]):          # pas de virage de plus de 90°
        if (m[0] - a[0]) * (c[0] - m[0]) + (m[1] - a[1]) * (c[1] - m[1]) < -1e-9:
            return False
    return True


def place_jonction(netname):
    """replace la jonction et ses branches : croisements exacts de droites H/V/45° (par les points du net et
    tangentes aux obstacles à l'isolement exact), réseau le plus court puis le moins de segments"""
    global OBS
    OBS = obstacles()
    J, br, segs = branches_de(netname)
    if J is None:
        return False
    w = mm(br[0][1][0].GetWidth()); netobj = br[0][1][0].GetNet()
    L_ = lambda poly: sum(math.hypot(c[0] - a[0], c[1] - a[1]) for a, c in zip(poly, poly[1:]))
    actuel = (round(sum(L_(p) for p, _ in br), 3), sum(len(p) - 1 for p, _ in br))
    xs = [p[0] for pts, _ in br for p in pts]; ys = [p[1] for pts, _ in br for p in pts]
    lig = lignes_obstacles(netname, w, (min(xs), min(ys), max(xs), max(ys)))
    pts_cles = [p for pts, _ in br for p in pts]
    lig_pts = [(p, d) for p in pts_cles for d in DIR4]
    cands = set()
    proches = [(q, e) for (q, e) in lig if abs((J[0] - q[0]) * e[1] - (J[1] - q[1]) * e[0]) / math.hypot(*e) <= 1.0]
    for i1, (p, d) in enumerate(lig_pts):
        for (q, e) in lig_pts[i1 + 1:] + proches:
            if d == e:
                continue
            X = inter(p, d, q, e)
            if X is not None and math.hypot(X[0] - J[0], X[1] - J[1]) <= 1.0:
                cands.add((round(X[0], 4), round(X[1], 4)))
    cands.add(J)
    pads_tous = [p for f in FP.values() for p in f.Pads()]
    meilleur = None; cache = {}
    print("  jonction : %d candidats, %d droites d'obstacles" % (len(cands), len(lig)), flush=True)
    for X in sorted(cands, key=lambda X: math.hypot(X[0] - J[0], X[1] - J[1])):
        if any(p.HitTest(V(*X)) for p in pads_tous):
            continue
        tot = [0., 0]; choix = []
        for bi, (pts, _) in enumerate(br):
            opts = []
            for k in range(1, len(pts)):
                bx0, bx1 = min(X[0], pts[k][0]) - .5, max(X[0], pts[k][0]) + .5
                by0, by1 = min(X[1], pts[k][1]) - .5, max(X[1], pts[k][1]) + .5
                coins = [(bx0, by0), (bx0, by1), (bx1, by0), (bx1, by1)]
                def traverse(q, e):
                    s = [(c[0] - q[0]) * e[1] - (c[1] - q[1]) * e[0] for c in coins]
                    return min(s) <= 0 <= max(s)
                lk = [(q, e) for (q, e) in lig if traverse(q, e)]
                for r in raccords3(X, pts[k], lk):
                    poly = r + pts[k + 1:]
                    if correct(poly):
                        opts.append((round(L_(poly), 3), len(poly) - 1, poly, r))
            opts.sort(key=lambda o: o[:2])
            bon = None
            for o in opts:
                if meilleur is not None and tot[0] + o[0] > meilleur[0][0] + 1e-6:
                    break
                cle = (bi, tuple(o[3]))
                if cle not in cache:
                    cache[cle] = all(libre_piste(netname, a, c, w) for a, c in zip(o[3], o[3][1:]))
                if cache[cle]:
                    bon = o; break
            if bon is None:
                break
            choix.append(bon); tot[0] += bon[0]; tot[1] += bon[1]
        if len(choix) != len(br):
            continue
        # trois branches qui partent de X dans trois directions différentes, sinon X n'est pas une vraie jonction
        dd = {direction(X, c[3][1]) for c in choix}
        if len(dd) < 3:
            continue
        cle = (round(tot[0], 3), tot[1])
        if meilleur is None or cle < meilleur[0]:
            meilleur = (cle, X, choix)
    if meilleur is None or meilleur[0] >= actuel:
        return False
    for _, ss in br:
        for s in ss:
            grp.RemoveItem(s); b.Delete(s)
    for _, _, poly, _ in meilleur[2]:
        for a, c in zip(poly, poly[1:]):
            piste(netobj, a, c, w, 0)
    journal.append("jonction %s : %s -> %s, %.2f mm / %d segments -> %.2f mm / %d segments"
                   % (netname, J, meilleur[1], actuel[0], actuel[1], meilleur[0][0], meilleur[0][1]))
    return True


def glisse(netname):
    """fait glisser un segment parallèlement à lui-même jusqu'à frôler l'obstacle voisin à l'isolement exact,
    si le net devient plus court ; ses voisins suivent (leurs bouts se recalculent par intersection)"""
    global OBS
    OBS = obstacles()
    uid = lambda o: o.m_Uuid.AsString()
    segs = [i.Cast() for i in grp.GetItems() if i.Cast().GetClass() == "PCB_TRACK" and court(i.Cast().GetNetname()) == netname
            and i.Cast().GetLayer() == pcbnew.B_Cu]
    fixes = {P2(v.GetPosition()) for v in (i.Cast() for i in grp.GetItems()) if v.GetClass() == "PCB_VIA"}
    fixes |= {P2(p.GetPosition()) for f in FP.values() for p in f.Pads()}
    voisins = lambda e, s: [o for o in segs if uid(o) != uid(s) and e in (P2(o.GetStart()), P2(o.GetEnd()))]
    autre = lambda o, e: P2(o.GetEnd()) if P2(o.GetStart()) == e else P2(o.GetStart())
    for s in segs:
        a, c = P2(s.GetStart()), P2(s.GetEnd()); d = direction(a, c); w = mm(s.GetWidth())
        if d is None or a in fixes or c in fixes:
            continue
        na, nc = voisins(a, s), voisins(c, s)
        if len(na) != 1 or len(nc) != 1:
            continue                      # bout sur une jonction ou une T : on n'y touche pas
        n1, n2 = na[0], nc[0]; A, C = autre(n1, a), autre(n2, c)
        lig = [(q, e) for (q, e) in lignes_obstacles(netname, w, (min(a[0], c[0]), min(a[1], c[1]), max(a[0], c[0]), max(a[1], c[1])))
               if e == d or e == (-d[0], -d[1])]
        L0 = math.hypot(a[0] - A[0], a[1] - A[1]) + math.hypot(c[0] - a[0], c[1] - a[1]) + math.hypot(C[0] - c[0], C[1] - c[1])
        best = None
        for q, e in lig:
            dist_ = abs((q[0] - a[0]) * d[1] - (q[1] - a[1]) * d[0]) / math.hypot(*d)
            if dist_ < 1e-4 or dist_ > .15:
                continue
            a2 = inter(A, direction(A, a), q, d); c2 = inter(C, direction(C, c), q, d)
            if a2 is None or c2 is None:
                continue
            a2 = (round(a2[0], 4), round(a2[1], 4)); c2 = (round(c2[0], 4), round(c2[1], 4))
            poly = [A, a2, c2, C]
            if not correct(poly):
                continue
            L1 = sum(math.hypot(y[0] - x[0], y[1] - x[1]) for x, y in zip(poly, poly[1:]))
            if L1 >= L0 - 1e-4:
                continue
            if not all(libre_piste(netname, x, y, w) for x, y in zip(poly, poly[1:])):
                continue
            if best is None or L1 < best[0]:
                best = (L1, a2, c2)
        if best is None:
            continue
        _, a2, c2 = best
        # bouts d'autres segments posés en T sur l'axe de s : ils suivent, le long de leur propre direction
        for o in segs:
            if uid(o) in (uid(s), uid(n1), uid(n2)):
                continue
            for e, autre_e, setter in ((P2(o.GetStart()), P2(o.GetEnd()), o.SetStart), (P2(o.GetEnd()), P2(o.GetStart()), o.SetEnd)):
                dx, dy = c[0] - a[0], c[1] - a[1]; LL = dx * dx + dy * dy
                u = ((e[0] - a[0]) * dx + (e[1] - a[1]) * dy) / LL
                if 0 < u < 1 and math.hypot(a[0] + u * dx - e[0], a[1] + u * dy - e[1]) < 1e-4:
                    X = inter(autre_e, direction(autre_e, e), a2, d)
                    if X is None or not libre_piste(netname, autre_e, X, mm(o.GetWidth())):
                        return False
                    setter(V(round(X[0], 4), round(X[1], 4)))
        s.SetStart(V(*a2)); s.SetEnd(V(*c2))
        (n1.SetEnd if P2(n1.GetEnd()) == a else n1.SetStart)(V(*a2))
        (n2.SetEnd if P2(n2.GetEnd()) == c else n2.SetStart)(V(*c2))
        journal.append("glissé %s : %s-%s -> %s-%s, %.3f -> %.3f mm" % (netname, a, c, a2, c2, L0, best[0]))
        return True
    return False


for _tour in range(60):
    if not (any(glisse(n) for n in NETS) or tendre(set(NETS)) or petits() or finition()):
        break
    print("  finition :", journal[-1], flush=True)
else:
    journal.append("ÉCHEC finition : boucle sans fin")

# ---------------------------------------------------------------- 7. contrôle
segs = [i.Cast() for i in grp.GetItems() if i.Cast().GetClass() == "PCB_TRACK"]
vs = [i.Cast() for i in grp.GetItems() if i.Cast().GetClass() == "PCB_VIA"]
pads = [p for f in FP.values() for p in f.Pads()]
for t in segs:
    a, c = P2(t.GetStart()), P2(t.GetEnd())
    if math.hypot(c[0] - a[0], c[1] - a[1]) < .3 - 1e-3:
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
for d in defauts:
    print("  DÉFAUT", d)
pcbnew.SaveBoard(dst, b, True)
