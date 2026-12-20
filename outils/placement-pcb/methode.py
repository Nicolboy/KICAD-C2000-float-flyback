"""Méthode de routage des nets de signal, apprise de l'utilisateur le 2026-12-20 (groupe « Défaut franc » de KICAD-HT).
Exécuté dans l'espace de noms de df2.py (exec) : utilise ses globales (b, grp, FP, masques, cible, astar, pose, relie...).

- ordre des nets : courts et simples d'abord, plutôt au centre, rapides avant lents ; les plus longs en dernier ;
- net à 3 broches ou plus : jonction des trois broches les plus groupées (somme des 3 chemins minimale), puis chaque
  broche restante, la plus proche d'abord, accrochée à l'arbre ;
- départ du centre de la pastille, sans sortie imposée (sous le boîtier si c'est plus court) ;
- d'abord sans via ; avec via seulement si aucun chemin sur B.Cu ;
- finition : glissement des segments contre l'obstacle voisin à l'isolement exact (les bouts en T suivent),
  puis « tendre » (suite de segments -> 1 ou 2 segments H/V/45°)."""
import heapq, itertools, os, re
w = .25
SANS_VIA_FORCE = set()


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
                n = (l, a, e); nd = d0 + (1.414 if dx and dy else 1) * (1 if l == 0 else 5.) + (COUT[a, e] if l == 0 else 0.)
                if nd < g.get(n, 1e18):
                    g[n] = nd; heapq.heappush(Q, (nd, n))
        if Wv[i, j]:
            n = (1 - l, i, j); nd = d0 + 4 / G
            if nd < g.get(n, 1e18):
                g[n] = nd; heapq.heappush(Q, (nd, n))
    return g


PEN = np.zeros_like(COUT)      # pénalité durable : couloir du premier tracé d'un net dont on essaie la variante
VARIANTES = [x for x in os.environ.get("VARIANTE", "").split(",") if x]


def couloir(nom):
    """cases à moins de 0,2 mm de l'axe des pistes B.Cu de ce net, hors abords de ses broches
    (la variante change de chemin en pleine carte, pas la sortie de la pastille)"""
    m_ = np.zeros_like(COUT, dtype=bool)
    pres = np.zeros_like(m_)
    for f in FP.values():
        for p in f.Pads():
            if court(p.GetNetname()) == nom:
                q = P2(p.GetPosition()); pres |= np.hypot(XX - q[0], YY - q[1]) < float(os.environ.get("PEN_HORS_BROCHE", "0"))
    for i in grp.GetItems():
        o = i.Cast()
        if o.GetClass() == "PCB_TRACK" and court(o.GetNetname()) == nom and o.GetLayer() == pcbnew.B_Cu:
            a_, c_ = P2(o.GetStart()), P2(o.GetEnd())
            m_ |= dist(("seg", nom, [0], a_[0], a_[1], c_[0], c_[1], 0.), h=0) <= .2
    return m_ & ~pres


def cout_abords(nom):
    """surcoût sur les cases proches des broches des nets pas encore routés : à longueur égale, on leur laisse la place"""
    COUT[:] = PEN
    for f in FP.values():
        for p in f.Pads():
            n = court(p.GetNetname())
            if n == nom or n not in RESTANTS_():
                continue
            q = P2(p.GetPosition()); s_ = p.GetBoundingBox()
            D_ = np.hypot(np.maximum(abs(XX - q[0]) - mm(s_.GetWidth()) / 2, 0), np.maximum(abs(YY - q[1]) - mm(s_.GetHeight()) / 2, 0))
            COUT[:] += np.where(D_ < .7, POIDS_ABORDS, 0.)


RESTANTS_ = lambda: globals().get("RESTANTS", [])
CORRIDORS = {}                  # net -> cases de son couloir négocié, élargi de l'isolement
RESERVE = None                  # couloirs des nets pas encore routés : interdits à la finition du net en cours
POIDS_RESERVE = float(os.environ.get("POIDS_RESERVE", "3"))


def remonte(Dr, c):
    """du point c, descend le champ de distance Dr jusqu'à la broche : liste de cases"""
    ch = [c]
    while Dr.get(c, 1e18) > 0 and len(ch) < 5000:
        l, i, j = c; best = None
        for dx, dy in DIRS:
            n = (0, i + dx, j + dy)
            if n in Dr and (best is None or Dr[n] < Dr[best]):
                best = n
        if best is None or Dr[best] >= Dr[c]:
            break
        c = best; ch.append(c)
    return ch


def elargi(m_):
    """cases à moins de (largeur + isolement) d'une case du masque : là, une autre piste serait trop près"""
    r2 = ((w + .2) / G) ** 2; r = int(math.ceil((w + .2) / G)); out = np.zeros_like(m_)
    for di in range(-r, r + 1):
        for dj in range(-r, r + 1):
            if di * di + dj * dj < r2:
                out |= np.roll(np.roll(m_, di, 0), dj, 1)
    return out


_CACHE_ARBRE = {}


def arbre(n):
    """plus court arbre du net n sur B.Cu, avec le coût courant (COUT) : jonction des 3 broches les plus groupées,
    puis chaque autre broche accrochée au point le plus proche de l'arbre (méthode de l'utilisateur)"""
    broches = [f.GetReference() + "." + p.GetNumber() for f in FP.values() for p in f.Pads() if court(p.GetNetname()) == n]
    if len(broches) < 2:
        return set()
    if n not in _CACHE_ARBRE:
        sauve = {r: FIN.pop(r) for r in broches if r in FIN}
        SENS.clear(); NOVIR.clear(); EXCLU.clear()
        L, Wv, cu = masques(n, w / 2)
        dep = {}
        for r in broches:
            SENS.clear(); NOVIR.clear(); dep[r] = cible(r, L, w / 2)
        SENS.clear(); NOVIR.clear(); FIN.update(sauve)
        pads_tous = [p for f in FP.values() for p in f.Pads()]
        _CACHE_ARBRE[n] = (L, dep, pads_tous)
    L, dep, pads_tous = _CACHE_ARBRE[n]
    sans_via = np.zeros((nx, ny), bool)
    D = {r: champ(dep[r], L, sans_via) for r in broches}
    pos = {r: P2(pad_de(r).GetPosition()) for r in broches}
    dd = lambda a, c: math.hypot(pos[a][0] - pos[c][0], pos[a][1] - pos[c][1])
    if len(broches) == 2:
        a, c = broches
        arr = [k for k in dep[c] if k in D[a]]
        return set(remonte(D[a], min(arr, key=lambda k: D[a][k]))) if arr else set()
    trio = min(itertools.combinations(broches, 3), key=lambda t3: dd(t3[0], t3[1]) + dd(t3[1], t3[2]) + dd(t3[0], t3[2]))
    communs = set.intersection(*[set(k for k in D[r] if k[0] == 0) for r in trio])
    communs = [c for c in communs if not any(p.HitTest(V(*xy(c[1], c[2]))) for p in pads_tous)]
    if not communs:
        return set()
    J = min(communs, key=lambda c: (sum(D[r][c] for r in trio), c))
    tree = set()
    for r in trio:
        tree |= set(remonte(D[r], J))
    for r in sorted([r for r in broches if r not in trio], key=lambda r: min(D[r].get(t, 1e18) for t in tree)):
        t = min(tree, key=lambda t: D[r].get(t, 1e18))
        if t in D[r]:
            tree |= set(remonte(D[r], t))
    return tree


def negocie(ordre, tours=int(os.environ.get("NEGO_TOURS", "15"))):
    """négociation (méthode PathFinder) : chaque net prend son plus court chemin en même temps que les autres,
    chevauchements permis mais de plus en plus chers ; à chaque tour, une case disputée garde un surcoût (historique).
    Le net qui a la variante la moins chère finit par céder la place : qui passe dessus, qui contourne"""
    hist = np.zeros((nx, ny)); chem = {}
    for it in range(tours):
        pf = .5 * 1.6 ** it
        for n in ordre:
            occ = np.zeros((nx, ny))
            for k, cs in chem.items():
                if k != n and cs:
                    mk = np.zeros((nx, ny), bool)
                    for (_, i, j) in cs:
                        mk[i, j] = True
                    occ += elargi(mk)
            COUT[:] = PEN + hist + pf * occ
            chem[n] = arbre(n)
        masq = {}
        for k, cs in chem.items():
            mk = np.zeros((nx, ny), bool)
            for (_, i, j) in cs:
                mk[i, j] = True
            masq[k] = mk
        conflit = np.zeros((nx, ny), bool)
        for k in masq:
            autres = np.zeros((nx, ny), bool)
            for k2 in masq:
                if k2 != k:
                    autres |= elargi(masq[k2])
            conflit |= masq[k] & autres
        lg = {k: round(len(cs) * G, 1) for k, cs in chem.items()}
        print("négociation tour %d : %d cases disputées, %s" % (it, int(conflit.sum()), lg), flush=True)
        if not conflit.any():
            break
        hist[conflit] += .5
    if os.environ.get("NEGO_DUMP"):
        import json as _j
        _j.dump({"chem": {k: [xy(i, j) for (_, i, j) in cs] for k, cs in chem.items()},
                 "conflit": [xy(int(i), int(j)) for i, j in np.argwhere(conflit)],
                 "pads": [(P2(p.GetPosition())[0], P2(p.GetPosition())[1], mm(p.GetBoundingBox().GetWidth()), mm(p.GetBoundingBox().GetHeight()), court(p.GetNetname()))
                          for f in FP.values() for p in f.Pads()]}, open(os.environ["NEGO_DUMP"], "w"))
    COUT[:] = PEN
    journal.append("négociation : %d tours, %d cases disputées" % (it + 1, int(conflit.sum())))
    return {k: elargi(mk) for k, mk in masq.items()}
POIDS_ABORDS = float(os.environ.get("POIDS_ABORDS", "1.5"))


def route_net1(nom):
    """méthode de l'utilisateur : jonction des trois broches les plus groupées (somme des 3 chemins minimale),
    puis chaque broche restante, la plus proche d'abord, accrochée à l'arbre déjà posé"""
    broches = [f.GetReference() + "." + p.GetNumber() for f in FP.values() for p in f.Pads() if court(p.GetNetname()) == nom]
    net = pad_de(broches[0]).GetNet()
    for r in broches:          # pas de sortie imposée : départ du centre, du côté le plus court (sous le boîtier si besoin)
        FIN.pop(r, None)
    pos = {r: P2(pad_de(r).GetPosition()) for r in broches}
    dd = lambda a, c: math.hypot(pos[a][0] - pos[c][0], pos[a][1] - pos[c][1])
    if len(broches) == 2:
        return relie(broches[1], [broches[0]], (w,))
    # broches alignées : si une broche voit toutes les autres en ligne droite (H, V ou 45°), on les y relie directement
    global OBS
    OBS = obstacles()
    for P in (sorted(broches, key=lambda P: sum(dd(P, q) for q in broches)) if REGLES_CI else []):
        segs_ = [(pos[P], pos[q]) for q in broches if q != P]
        dirs_ = set()
        bon = True
        for a, c in segs_:
            dx, dy = c[0] - a[0], c[1] - a[1]
            if not (abs(dx) < 1e-6 or abs(dy) < 1e-6 or abs(abs(dx) - abs(dy)) < 1e-6):
                bon = False; break
            n_ = math.hypot(dx, dy); d_ = (round(dx / n_, 3), round(dy / n_, 3))
            if d_ in dirs_ or not libre_piste(nom, a, c, w):
                bon = False; break
            dirs_.add(d_)
        if bon:
            for a, c in segs_:
                piste(net, a, c, w, 0)
            journal.append("%s : broches alignées, étoile droite depuis %s" % (nom, P))
            return True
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
        journal.append("ÉCHEC %s : aucune jonction (cases atteintes depuis chaque broche : %s)"
                       % (nom, {r: len([k for k in D[r] if k[0] == 0]) for r in trio}))
        for r in trio:
            zone = [k for k in D[r] if k[0] == 0]
            if len(zone) < 100:
                xs_ = [xy(k[1], k[2]) for k in zone]; print("  cases atteintes depuis", r, sorted(xs_)[:3], "...", sorted(xs_)[-3:])
                px_, py_ = P2(pad_de(r).GetPosition())
                for dx_ in (-.9, -.8, -.7, .7, .8, .9):
                    q = (round(px_ + dx_, 4), py_); i_, j_ = cel(*q)
                    bl = [(o[0], o[1], o[-1] if o[0] == "pad" else tuple(round(v, 2) for v in o[3:7]), round(float(dist(o)[i_, j_]), 3))
                          for o in obstacles() if o[1] != nom and 0 in o[2] and dist(o)[i_, j_] < iso(nom, o[1]) + w / 2 + MARGE - EPS]
                    print("   case", q, "libre" if L[0][i_, j_] else "bloquée", bl[:3])
        return False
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
            journal.append("ÉCHEC branche %s %s -> J [%s]" % (nom, r, " | ".join(RAISON[-3:]))); return False
    fait = list(trio); reste = [r for r in broches if r not in trio]
    while reste:
        reste.sort(key=lambda a: min(dd(a, c) for c in fait)); a = reste.pop(0)
        if not relie(a, list(fait), (w,)):
            return False
        fait.append(a)
    return True


RAPIDES = re.compile(os.environ.get("NETS_RAPIDES", r"PWM|CLK|SW"))


def ordre_signaux(SIG):
    """courts et simples d'abord, plutôt au centre, rapides avant lents ; les plus longs en dernier"""
    tous = [P2(pad_de(r).GetPosition()) for l in SIG.values() for r in l]
    cx = sum(p[0] for p in tous) / len(tous); cy = sum(p[1] for p in tous) / len(tous)
    def cle(n):
        pts = [P2(pad_de(r).GetPosition()) for r in SIG[n]]
        hpwl = (max(p[0] for p in pts) - min(p[0] for p in pts)) + (max(p[1] for p in pts) - min(p[1] for p in pts))
        centre = math.hypot(sum(p[0] for p in pts) / len(pts) - cx, sum(p[1] for p in pts) / len(pts) - cy)
        rapide = 0.6 if RAPIDES.search(n) else 1.0
        return rapide * hpwl * (1 + .15 * (len(pts) - 2)) + .3 * centre
    return sorted(SIG, key=cle)


def route_net(nom):
    """variante demandée : on route une première fois, on retient le couloir, on l'enlève et on reroute en l'évitant"""
    if nom in VARIANTES:
        if route_net0(nom):
            c_ = couloir(nom)
            for i in [i.Cast() for i in grp.GetItems()]:
                if i.GetClass() in ("PCB_TRACK", "PCB_VIA") and court(i.GetNetname()) == nom:
                    grp.RemoveItem(i); b.Delete(i)
            PEN[c_] += 4.
            journal.append("%s : variante, premier couloir évité (%d cases)" % (nom, int(c_.sum())))
            ok = route_net0(nom); PEN[:] = 0.; return ok
    return route_net0(nom)


def route_net0(nom):
    """d'abord sans via ; si ça échoue, on retire ce qui a été posé et on recommence avec vias"""
    cout_abords(nom)
    global RESERVE
    RESERVE = None
    autres = [CORRIDORS[n] for n in RESTANTS_() if n != nom and n in CORRIDORS]
    if autres:
        RESERVE = np.logical_or.reduce(autres)
        COUT[:] += np.where(RESERVE, POIDS_RESERVE, 0.)
    avant = {i.Cast().m_Uuid.AsString() for i in grp.GetItems()}
    for sans_via in (True, False):
        if sans_via:
            SANS_VIA_FORCE.add(nom)
        else:
            SANS_VIA_FORCE.discard(nom)
        ok = route_net1(nom)
        SANS_VIA_FORCE.discard(nom)
        if ok:
            journal.append("%s routé %s" % (nom, "sans via" if sans_via else "avec via"))
            for _ in range(10):           # coudes inutiles redressés tout de suite : le net suivant ne vient pas s'y coller
                if not tendre({nom}, arcs=False):     # arcs en 3 segments : à la finition finale seulement
                    break
                print("  " + journal[-1], flush=True)
            if os.environ.get("FINIR_PAR_NET") == "1":
                finir([nom])              # net propre avant de passer au suivant (essai : rallonge ARM, OCP_PREC se tend devant lui)
            if [n for n in RESTANTS_() if n != nom]:
                for _ in range(20):       # puis rangé contre ses voisins, pour laisser la place aux nets qui restent
                    if not glisse(nom, plaquer=True):
                        break
                    print("  " + journal[-1], flush=True)
            return True
        for i in [i.Cast() for i in grp.GetItems()]:
            if i.m_Uuid.AsString() not in avant and i.GetClass() in ("PCB_TRACK", "PCB_VIA") and court(i.GetNetname()) == nom:
                grp.RemoveItem(i); b.Delete(i)
    journal.append("ÉCHEC %s" % nom); return False


def finir(nets):
    """glissement, tendre, petits segments, finition, jusqu'à ce que plus rien ne bouge"""
    for _tour in range(60):
        if not (any(glisse(n) for n in nets) or tendre(set(nets)) or chanfrein(set(nets)) or petits() or finition()):
            break
        print("  finition :", journal[-1], flush=True)
    else:
        journal.append("ÉCHEC finition : boucle sans fin")
    for _tour in range(20):      # en dernier : tendre referait le 45° long, d'où une boucle
        if not coude_court(set(nets)):
            break
        print("  finition :", journal[-1], flush=True)


def cache(a, c):
    """segment entièrement sous une pastille : invisible, interdit"""
    for f in FP.values():
        for p in f.Pads():
            if p.HitTest(V(*a)) and p.HitTest(V(*c)):
                return True
    return False


def coude_court(nets):
    """sortie de CI droite dans l'axe de la pastille, puis un 45° le plus court possible (>= 0,3 mm), puis droit :
    même dessin des deux côtés d'un arc (U4.1 / U4.3, 2026-12-20)"""
    global OBS
    if not REGLES_CI:
        return False
    OBS = obstacles()
    segs = [i.Cast() for i in grp.GetItems() if i.Cast().GetClass() == "PCB_TRACK" and court(i.Cast().GetNetname()) in nets
            and i.Cast().GetLayer() == pcbnew.B_Cu]
    def autres(s, e):
        return [o for o in segs if o is not s and o.GetNetCode() == s.GetNetCode() and e in (P2(o.GetStart()), P2(o.GetEnd()))]
    def bout(s, e):
        return P2(s.GetEnd()) if P2(s.GetStart()) == e else P2(s.GetStart())
    k = math.ceil(.3 / math.sqrt(2) / G - 1e-9) * G
    for s1 in segs:
        for A in (P2(s1.GetStart()), P2(s1.GetEnd())):
            ax_ = axe_ci(A)
            if ax_ is None:
                continue
            X = bout(s1, A)
            if (ax_ == (1, 0) and abs(X[1] - A[1]) > 1e-6) or (ax_ == (0, 1) and abs(X[0] - A[0]) > 1e-6):
                continue                         # pas une sortie dans l'axe
            n2 = autres(s1, X)
            if len(n2) != 1:
                continue
            s2 = n2[0]; Y = bout(s2, X)
            if abs(abs(Y[0] - X[0]) - abs(Y[1] - X[1])) > 1e-6 or abs(Y[0] - X[0]) <= k + 1e-6:
                continue                         # pas un 45°, ou déjà le plus court
            n3 = autres(s2, Y)
            if len(n3) != 1:
                continue
            s3 = n3[0]; Z = bout(s3, Y)
            if (ax_ == (1, 0) and abs(Z[0] - Y[0]) > 1e-6) or (ax_ == (0, 1) and abs(Z[1] - Y[1]) > 1e-6):
                continue                         # seulement droit / 45° / perpendiculaire (un H-45-H garde son 45° au milieu)
            sx = 1 if Y[0] > X[0] else -1; sy = 1 if Y[1] > X[1] else -1
            if ax_ == (1, 0):
                X2 = (round(Y[0] - sx * k, 4), A[1]); Y2 = (Y[0], round(A[1] + sy * k, 4))
            else:
                X2 = (A[0], round(Y[1] - sy * k, 4)); Y2 = (round(A[0] + sx * k, 4), Y[1])
            net = court(s1.GetNetname()); w = mm(s1.GetWidth())
            if not (libre_piste(net, A, X2, w) and libre_piste(net, X2, Y2, w) and libre_piste(net, Y2, Z, w)):
                continue
            netobj = s1.GetNet()
            for s in (s1, s2, s3):
                grp.RemoveItem(s); b.Delete(s)
            for a, c in ((A, X2), (X2, Y2), (Y2, Z)):
                piste(netobj, a, c, w, 0)
            journal.append("coude court %s en %s : 45° ramené à %.2f mm" % (net, A, k * math.sqrt(2)))
            return True
    return False


def chanfrein(nets):
    """jamais d'angle droit : un coin à 90° reçoit un chanfrein à 45°, en gardant au moins 0,3 mm de chaque côté"""
    global OBS
    OBS = obstacles()
    segs = [i.Cast() for i in grp.GetItems() if i.Cast().GetClass() == "PCB_TRACK" and court(i.Cast().GetNetname()) in nets
            and i.Cast().GetLayer() == pcbnew.B_Cu]
    fixes = {P2(v.GetPosition()) for v in (i.Cast() for i in grp.GetItems()) if v.GetClass() == "PCB_VIA"}
    fixes |= {P2(p.GetPosition()) for f in FP.values() for p in f.Pads()}
    bouts = {}
    for s in segs:
        for e in (P2(s.GetStart()), P2(s.GetEnd())):
            bouts.setdefault(e, []).append(s)
    for e, ss in bouts.items():
        if len(ss) != 2 or not net_de_ci(court(ss[0].GetNetname())):
            continue                    # passifs seuls : des segments H/V suffisent
        if e in fixes or ss[0].GetNetCode() != ss[1].GetNetCode() or ss[0].GetWidth() != ss[1].GetWidth():
            continue
        s1, s2 = ss
        A = P2(s1.GetEnd()) if P2(s1.GetStart()) == e else P2(s1.GetStart())
        B = P2(s2.GetEnd()) if P2(s2.GetStart()) == e else P2(s2.GetStart())
        L1, L2 = math.hypot(A[0] - e[0], A[1] - e[1]), math.hypot(B[0] - e[0], B[1] - e[1])
        if L1 < 1e-6 or L2 < 1e-6:
            continue
        u1 = ((A[0] - e[0]) / L1, (A[1] - e[1]) / L1); u2 = ((B[0] - e[0]) / L2, (B[1] - e[1]) / L2)
        if abs(u1[0] * u2[0] + u1[1] * u2[1]) > 1e-6 or not (abs(u1[0]) < 1e-6 or abs(u1[1]) < 1e-6):
            continue                    # seulement les coins à 90° entre un H et un V
        net = court(s1.GetNetname()); w = mm(s1.GetWidth())
        cmax = min(L1, L2) - .3
        k = int(cmax / G + 1e-6)
        while k >= 1:
            c = k * G
            A2 = (round(e[0] + u1[0] * c, 4), round(e[1] + u1[1] * c, 4)); B2 = (round(e[0] + u2[0] * c, 4), round(e[1] + u2[1] * c, 4))
            if libre_piste(net, A2, B2, w) and not cache(A, A2) and not cache(B2, B) and c * math.sqrt(2) >= .2 - 1e-6:
                (s1.SetEnd if P2(s1.GetEnd()) == e else s1.SetStart)(V(*A2))
                (s2.SetEnd if P2(s2.GetEnd()) == e else s2.SetStart)(V(*B2))
                piste(s1.GetNet(), A2, B2, w, 0)
                if c * math.sqrt(2) < .3 - 1e-3:
                    IMPOSES.add((A2, B2))        # chanfrein court, plutôt qu'un angle droit ou un segment caché
                journal.append("chanfrein %s en %s : %.2f mm" % (net, e, c))
                return True
            k -= 1
    return False


# règles du 2026-12-20 (PCMC consigne) : sortie dans l'axe entre deux CI, étoile droite sur broches alignées.
# Pas sur Défaut franc, dont le routage a été validé avant elles (elles y font boucler la finition).
REGLES_CI = os.environ.get("REGLES_CI", "0" if GROUPE == "Défaut franc" else "1") == "1"


def axe_ci(pt):
    """pastille d'un CI (plus de 2 broches) centrée en pt : son grand axe ((1,0) ou (0,1)), sinon None"""
    for f in FP.values():
        pads = list(f.Pads())
        if len(pads) <= 2:
            continue
        for p in pads:
            if P2(p.GetPosition()) == pt:
                bb = p.GetBoundingBox()
                return (1, 0) if bb.GetWidth() >= bb.GetHeight() else (0, 1)
    return None


def sort_dans_axe(poly):
    """entre deux broches de CI, la piste sort de chaque pastille dans son grand axe (vers un passif : libre)"""
    if not REGLES_CI or axe_ci(poly[0]) is None or axe_ci(poly[-1]) is None:
        return True
    for a, c in ((poly[0], poly[1]), (poly[-1], poly[-2])):
        ax_ = axe_ci(a)
        if ax_ is None:
            continue
        dx, dy = c[0] - a[0], c[1] - a[1]
        if (ax_ == (1, 0) and abs(dy) > 1e-6) or (ax_ == (0, 1) and abs(dx) > 1e-6):
            return False
    return True


def net_de_ci(net):
    return any(court(p.GetNetname()) == net and len(list(f.Pads())) > 2 for f in FP.values() for p in f.Pads())


def tendre(nets, arcs=True):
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
                if LL == 0:
                    continue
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
        if len(ch) < 2 and not REGLES_CI:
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
        if os.environ.get("TENDRE_DIAG") == net:
            print("  TENDRE chaîne %s : %s" % (net, pts), flush=True)
        for span in range(len(pts) - 1, 0, -1):
            for i in range(0, len(pts) - span):
                A, B = pts[i], pts[i + span]
                vieux_ok = sort_dans_axe(pts[i:i + span + 1])
                if span == 1 and (vieux_ok or not REGLES_CI):
                    continue
                dx, dy = B[0] - A[0], B[1] - A[1]; ax, ay = abs(dx), abs(dy); m = min(ax, ay)
                sx, sy = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
                options = []
                if ax < 1e-6 or ay < 1e-6 or abs(ax - ay) < 1e-6:
                    options.append([A, B])
                else:
                    X1 = (round(A[0] + sx * m, 4), round(A[1] + sy * m, 4))                         # 45° d'abord
                    X2 = (round(B[0] - sx * m, 4), round(B[1] - sy * m, 4))                         # droit d'abord
                    options += [[A, X1, B], [A, X2, B]]
                if arcs and span >= 4 and ax > 1e-6 and ay > 1e-6:
                    # arc en 3 segments : droit (qui sort de la pastille), 45°, droit ; le plus long premier droit d'abord
                    for h_dabord in (True, False):
                        p_, q_ = (ax, ay) if h_dabord else (ay, ax)
                        k_ = int((p_ - .3 / math.sqrt(2)) / G + 1e-6)
                        while k_ * G >= .3 - 1e-6:
                            L1 = k_ * G; r_ = p_ - L1           # reste sur le premier axe, parcouru en 45°
                            if r_ > 1e-6 and q_ - r_ >= .3 - 1e-6:
                                if h_dabord:
                                    P1 = (round(A[0] + sx * L1, 4), A[1]); P2_ = (B[0], round(A[1] + sy * r_, 4))
                                else:
                                    P1 = (A[0], round(A[1] + sy * L1, 4)); P2_ = (round(A[0] + sx * r_, 4), B[1])
                                options.append([A, P1, P2_, B])
                            k_ -= 1
                if REGLES_CI and ax > 1e-6 and ay > 1e-6 and abs(ax - ay) > 1e-6:
                    # droit, 45°, droit sur le MÊME axe (deux broches de CI face à face, décalées) : le 45° au milieu,
                    # puis de plus en plus près de chaque bout
                    for h_ in (True, False):
                        p_, q_ = (ax, ay) if h_ else (ay, ax)
                        if p_ - q_ < .6 - 1e-6 or q_ * math.sqrt(2) < .3 - 1e-3:
                            continue
                        libre_ = p_ - q_; n_ = int(round(libre_ / G))
                        ks = sorted(range(0, n_ + 1), key=lambda k: abs(k - n_ / 2))
                        for k in ks:
                            L1 = k * G
                            if L1 < .3 - 1e-6 or libre_ - L1 < .3 - 1e-6:
                                continue
                            if h_:
                                P1 = (round(A[0] + sx * L1, 4), A[1]); P2_ = (round(A[0] + sx * (L1 + q_), 4), B[1])
                            else:
                                P1 = (A[0], round(A[1] + sy * L1, 4)); P2_ = (B[0], round(A[1] + sy * (L1 + q_), 4))
                            options.append([A, P1, P2_, B])
                for poly in options:
                    if os.environ.get("TENDRE_DIAG") == net:
                        print("    essai", poly, "courts" if any(math.hypot(c[0] - a[0], c[1] - a[1]) < .3 - 1e-3 for a, c in zip(poly, poly[1:])) else "",
                              [libre_piste(net, a, c, w) for a, c in zip(poly, poly[1:])], flush=True)
                    if not sort_dans_axe(poly):
                        continue
                    if len(poly) - 1 >= span and vieux_ok:
                        continue
                    if any(math.hypot(c[0] - a[0], c[1] - a[1]) < .3 - 1e-3 for a, c in zip(poly, poly[1:])):
                        continue
                    if not all(libre_piste(net, a, c, w) for a, c in zip(poly, poly[1:])):
                        continue
                    if any(cache(a, c) for a, c in zip(poly, poly[1:])):
                        continue
                    vieux = ch[i:i + span]; netobj = ch[0].GetNet()
                    for s in vieux:
                        grp.RemoveItem(s); b.Delete(s)
                    for a, c in zip(poly, poly[1:]):
                        piste(netobj, a, c, w, 0)
                    journal.append("tendu %s : %d segments -> %d en %s" % (net, span, len(poly) - 1, A))
                    return True
    return False


def raccords(A, B):
    """façons de relier A à B en 1 ou 2 segments H/V/45°"""
    dx, dy = B[0] - A[0], B[1] - A[1]; ax, ay = abs(dx), abs(dy); m = min(ax, ay)
    sx, sy = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
    if ax < 1e-6 or ay < 1e-6 or abs(ax - ay) < 1e-6:
        return [[A, B]]
    return [[A, (round(A[0] + sx * m, 4), round(A[1] + sy * m, 4)), B], [A, (round(B[0] - sx * m, 4), round(B[1] - sy * m, 4)), B]]


DIR4 = [(1, 0), (0, 1), (1, 1), (1, -1)]


def lignes_obstacles(netname, w, zone, genres=None):
    """droites H/V/45° qui frôlent chaque obstacle d'un autre net, à l'isolement exact (+0,1 µm)"""
    out = []
    x0, y0, x1, y1 = zone
    for o in OBS:
        if o[1] == netname or (genres and o[0] not in genres):
            continue
        r = iso_o(netname, o) + w / 2 + 1e-4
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


def correct(poly):
    if any(math.hypot(c[0] - a[0], c[1] - a[1]) < .3 - 1e-3 for a, c in zip(poly, poly[1:])):
        return False
    if any(not exact(a, c) for a, c in zip(poly, poly[1:])):
        return False
    for a, m, c in zip(poly, poly[1:], poly[2:]):          # pas de virage de plus de 90°
        if (m[0] - a[0]) * (c[0] - m[0]) + (m[1] - a[1]) * (c[1] - m[1]) < -1e-9:
            return False
    return True


def glisse(netname, plaquer=False):
    """fait glisser un segment parallèlement à lui-même jusqu'à frôler l'obstacle voisin à l'isolement exact,
    si le net devient plus court ; ses voisins suivent (leurs bouts se recalculent par intersection).
    plaquer=True : juste après le routage du net, on le plaque contre une PISTE voisine déjà posée, à longueur égale :
    les pistes se rangent les unes contre les autres et laissent la place libre aux nets suivants
    (OCP_CYCLE contre PWM_PRI_OUT avant U21, ce qui laisse passer ARM jusqu'à U21.6)"""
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
        lig = [(q, e) for (q, e) in lignes_obstacles(netname, w, (min(a[0], c[0]), min(a[1], c[1]), max(a[0], c[0]), max(a[1], c[1])),
                                                      genres=("seg",) if plaquer else None)
               if e == d or e == (-d[0], -d[1])]
        ecart = lambda q: abs((q[0] - a[0]) * d[1] - (q[1] - a[1]) * d[0]) / math.hypot(*d)
        if plaquer and any(ecart(q) < 1e-4 for q, _ in lig):
            continue                      # déjà plaqué contre une piste
        L0 = math.hypot(a[0] - A[0], a[1] - A[1]) + math.hypot(c[0] - a[0], c[1] - a[1]) + math.hypot(C[0] - c[0], C[1] - c[1])
        best = None
        for q, e in lig:
            dist_ = abs((q[0] - a[0]) * d[1] - (q[1] - a[1]) * d[0]) / math.hypot(*d)
            if dist_ < 1e-4 or dist_ > (.6 if plaquer else .15):
                continue
            a2 = inter(A, direction(A, a), q, d); c2 = inter(C, direction(C, c), q, d)
            if a2 is None or c2 is None:
                continue
            a2 = (round(a2[0], 4), round(a2[1], 4)); c2 = (round(c2[0], 4), round(c2[1], 4))
            poly = [A, a2, c2, C]
            if not correct(poly):
                continue
            L1 = sum(math.hypot(y[0] - x[0], y[1] - x[1]) for x, y in zip(poly, poly[1:]))
            if L1 >= L0 - 1e-4 and not (plaquer and L1 <= L0 + 1e-4):
                continue
            if not all(libre_piste(netname, x, y, w) for x, y in zip(poly, poly[1:])):
                continue
            cle = (round(L1, 4), dist_) if plaquer else (L1,)
            if best is None or cle < best[3]:
                best = (L1, a2, c2, cle)
        if best is None:
            continue
        _, a2, c2, _ = best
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
        journal.append(("plaqué" if plaquer else "glissé") + " %s : %s-%s -> %s-%s, %.3f -> %.3f mm" % (netname, a, c, a2, c2, L0, best[0]))
        return True
    return False


