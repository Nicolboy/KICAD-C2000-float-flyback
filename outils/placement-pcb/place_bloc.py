"""(Python de KiCad) Placement d'un bloc fonctionnel DE ZÉRO, d'après la méthode du concepteur (2026-12-21).

  B1  le CI central (le plus relié aux autres composants du bloc) reste où il est, les autres CI autour ;
  B2  découplage : chaque condensateur rail-masse contre la broche de rail de son CI, la masse vers l'extérieur ;
  B3  passifs et protections autour de leur broche, la pastille dans l'axe de la broche (df2 ALIGNE finit l'alignement) ;
  B4  le tout compact, si possible dans un rectangle ou un carré ;
  B5  les passifs d'un même net de part et d'autre de ce net (deux découplages en parallèle : l'un au-dessus,
      l'autre en dessous, face à face) ;
  B6  chaque pastille qui recevra un via (masse, découplage, liaison vers un autre bloc) garde sa place de via
      libre dans l'axe de la pastille.
Grille 0,25 mm relative au CI central, rotations 0/90/180/270. Recuit simulé, puis descente déterministe.
Usage : place_bloc.py entree.kicad_pcb sortie.kicad_pcb   (GROUPE, GRAINE, ITER)"""
import os, sys, math, random, itertools, json
import pcbnew

ENT, SOR = sys.argv[1], sys.argv[2]
GROUPE = os.environ.get("GROUPE", "PCMC comparateur et rampe")
GRAINE = int(os.environ.get("GRAINE", "1"))
ITER = int(os.environ.get("ITER", "60000"))
PAS = .25; MARGE = .25; ISO_CTRL = 4.02; R_VIA = .3; DEGAGE = .2
MASSES = {"GND", "GND_CTRL"}
RAILS = {"RAIL_3V3_PRI", "3V3_ISO", "RAIL_3V3_BIAS"}
NM = 1e6; mm = pcbnew.ToMM
random.seed(GRAINE)
b = pcbnew.LoadBoard(ENT)
grp = [x for x in b.Groups() if x.GetName() == GROUPE][0]
court = lambda n: n.split("/")[-1]
FPS = sorted([i.Cast() for i in grp.GetItems() if i.Cast().GetClass() == "FOOTPRINT"], key=lambda f: f.GetReference())
REF = [f.GetReference() for f in FPS]
N = len(FPS)
EST_CI = [len(list(f.Pads())) > 2 for f in FPS]


def classe(p):
    try:
        return p.GetNet().GetNetClassName()
    except Exception:
        return ""


# ---------- géométrie de chaque composant dans ses 4 rotations, origine en (0, 0) ----------
GEO = []
for f in FPS:
    pos0, rot0 = f.GetPosition(), f.GetOrientationDegrees()
    par_rot = []
    for rot in (0, 90, 180, 270):
        f.SetOrientationDegrees(rot); f.SetPosition(pcbnew.VECTOR2I(0, 0))
        bb = f.GetBoundingBox(False)
        corps = (mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()))
        pads = []
        for p in f.Pads():
            pb = p.GetBoundingBox()
            bx = (mm(pb.GetLeft()), mm(pb.GetTop()), mm(pb.GetRight()), mm(pb.GetBottom()))
            pads.append((p.GetNumber(), court(p.GetNetname()), mm(p.GetPosition().x), mm(p.GetPosition().y), bx, classe(p)))
        par_rot.append((corps, pads))
    f.SetOrientationDegrees(rot0); f.SetPosition(pos0)
    GEO.append(par_rot)

# nets du bloc
NETS = {}
for i, f in enumerate(FPS):
    for k, p in enumerate(GEO[i][0][1]):
        NETS.setdefault(p[1], []).append((i, k))
SIGNAL = {n: v for n, v in NETS.items() if n and not n.startswith("unconnected") and n not in MASSES | RAILS and len(v) >= 2}
SORTIE = {n: v[0] for n, v in NETS.items() if n and not n.startswith("unconnected") and n not in MASSES | RAILS and len(v) == 1}

# B1 : CI central = le plus relié (composants distincts touchés par ses nets de signal)
def liens(i):
    return len({j for k, p in enumerate(GEO[i][0][1]) if p[1] in SIGNAL for j, _ in SIGNAL[p[1]] if j != i})
CIS = [i for i in range(N) if EST_CI[i]]
C0 = max(CIS, key=lambda i: (liens(i), len(GEO[i][0][1]), REF[i] == "U2"))
X0, Y0 = mm(FPS[C0].GetPosition().x), mm(FPS[C0].GetPosition().y)
ROT0 = [0, 90, 180, 270].index(int(round(FPS[C0].GetOrientationDegrees())) % 360)

DECOUP = [i for i in range(N) if not EST_CI[i] and {p[1] for p in GEO[i][0][1]} & RAILS and {p[1] for p in GEO[i][0][1]} & MASSES]
# pastilles qui recevront un via (B6) : masses, les deux pastilles d'un découplage, sorties vers un autre bloc
A_VIA = set()
for i in range(N):
    for k, p in enumerate(GEO[i][0][1]):
        if p[1] in MASSES or i in DECOUP or (p[1] in SORTIE and SORTIE[p[1]] == (i, k)):
            A_VIA.add((i, k))

# obstacles hors du bloc
ZONE = (X0 - 30, Y0 - 30, X0 + 30, Y0 + 30)
touche = lambda a, c: a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]
OBST = []; CTRL_DEHORS = []
for f in b.GetFootprints():
    if f.GetReference() in REF:
        continue
    bb = f.GetBoundingBox(False)
    bx = (mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()))
    if touche(bx, ZONE):
        OBST.append(bx)
        for p in f.Pads():
            if classe(p) == "CTRL":
                CTRL_DEHORS.append((mm(p.GetPosition().x), mm(p.GetPosition().y)))


def inter(a, c):
    w = min(a[2], c[2]) - max(a[0], c[0]); h = min(a[3], c[3]) - max(a[1], c[1])
    return w * h if w > 0 and h > 0 else 0.


def mst(pts, aretes=None):
    if len(pts) < 2:
        return 0.
    vu = [pts[0]]; reste = list(pts[1:]); L = 0.
    while reste:
        d, j, v = min((abs(q[0] - v[0]) + abs(q[1] - v[1]), j, v) for j, q in enumerate(reste) for v in vu)
        q = reste.pop(j); L += d; vu.append(q)
        if aretes is not None:
            aretes.append((v, q))
    return L


def coupe(a, c):
    """les segments a et c se croisent-ils (hors extrémités communes) ?"""
    (x1, y1), (x2, y2) = a; (x3, y3), (x4, y4) = c
    d = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
    if abs(d) < 1e-9:
        return False
    u = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / d; v = ((x3 - x1) * (y2 - y1) - (y3 - y1) * (x2 - x1)) / d
    return .02 < u < .98 and .02 < v < .98


TAILLE_REF = .8
def boite_ref(i, corps, cote):
    l = .62 * TAILLE_REF * len(REF[i]) + .2; h = TAILLE_REF + .2; c = corps[i]; e = .15
    cx = (c[0] + c[2]) / 2; cy = (c[1] + c[3]) / 2
    return {"g": (c[0] - e - l, cy - h / 2, c[0] - e, cy + h / 2), "d": (c[2] + e, cy - h / 2, c[2] + e + l, cy + h / 2),
            "h": (cx - l / 2, c[1] - e - h, cx + l / 2, c[1] - e), "b": (cx - l / 2, c[3] + e, cx + l / 2, c[3] + e + h)}[cote]


def etat_geo(X, Y, R):
    corps = []; pads = []
    for i in range(N):
        c, ps = GEO[i][R[i]]
        corps.append((c[0] + X[i], c[1] + Y[i], c[2] + X[i], c[3] + Y[i]))
        pads.append([(n, net, x + X[i], y + Y[i], (bx[0] + X[i], bx[1] + Y[i], bx[2] + X[i], bx[3] + Y[i]), cl)
                     for n, net, x, y, bx, cl in ps])
    return corps, pads


def place_via(i, k, corps, pads, cx, cy):
    """B6 : la place du via dans l'axe de la pastille est-elle libre ? 0 = oui par le grand axe, .3 = par le petit axe,
    1 = aucune"""
    n, net, x, y, bx, cl = pads[i][k]
    w, h = bx[2] - bx[0], bx[3] - bx[1]
    grand = [(1, 0), (-1, 0)] if w >= h else [(0, 1), (0, -1)]
    petit = [(0, 1), (0, -1)] if w >= h else [(1, 0), (-1, 0)]
    meilleur = 1.
    for poids, dirs in ((0., grand), (.3, petit)):
        for dx, dy in dirs:
            if EST_CI[i] and (dx * (x - cx) + dy * (y - cy)) <= 0:
                continue                                  # broche de CI : vers l'extérieur seulement
            vx = x + dx * (w / 2 + R_VIA); vy = y + dy * (h / 2 + R_VIA)
            r = R_VIA + DEGAGE; dv = (vx - r, vy - r, vx + r, vy + r)
            libre = True
            for j in range(N):
                if j != i and inter(dv, corps[j]) > 0:
                    libre = False; break
                if j == i:
                    for kk, q in enumerate(pads[j]):
                        if kk != k and q[1] != net and inter(dv, q[4]) > 0:
                            libre = False; break
            if libre and not any(inter(dv, o) > 0 for o in OBST):
                meilleur = min(meilleur, poids)
        if meilleur < 1:
            break
    return meilleur


def cout(X, Y, R, w_ov, detail=False):
    corps, pads = etat_geo(X, Y, R)
    D = {}
    # longueur des liaisons de signal
    ar = []; D["longueur"] = 0.
    for net, v in SIGNAL.items():
        a_ = []; D["longueur"] += mst([(pads[i][k][2], pads[i][k][3]) for i, k in v], a_); ar += [(net, s) for s in a_]
    # B7 liaisons droites (H ou V) et sans croisement
    D["droites"] = sum(.6 * min(abs(s[0][0] - s[1][0]), abs(s[0][1] - s[1][1]), 2.) for _, s in ar)
    # B9 chemin libre : chaque liaison a un trajet en L (ou droit) qui ne passe sur aucune pastille d'un autre net
    obst_net = [(p[1], (p[4][0] - .3, p[4][1] - .3, p[4][2] + .3, p[4][3] + .3)) for i in range(N) for p in pads[i]]
    def seg_libre(a, c, net):
        x0_, x1_ = sorted((a[0], c[0])); y0_, y1_ = sorted((a[1], c[1]))
        for n_, bx in obst_net:
            if n_ == net:
                continue
            if x0_ <= bx[2] and bx[0] <= x1_ and y0_ <= bx[3] and bx[1] <= y1_:
                return False
        return True
    bloque = 0
    for net, (a, c) in ar:
        chemins = [[a, c]] if abs(a[0] - c[0]) < .05 or abs(a[1] - c[1]) < .05 else [[a, (c[0], a[1]), c], [a, (a[0], c[1]), c]]
        if not any(all(seg_libre(ch[m], ch[m + 1], net) for m in range(len(ch) - 1)) for ch in chemins):
            bloque += 1
    D["chemins"] = 2.5 * bloque
    D["croisements"] = sum(2. for (n1, s1), (n2, s2) in itertools.combinations(ar, 2) if n1 != n2 and coupe(s1, s2))
    # B2 découplage : appariement glouton condensateur <-> broche de rail
    rails = [(i, k) for i in CIS for k, p in enumerate(pads[i]) if p[1] in RAILS]
    paires = []
    for c in DECOUP:
        kr = [k for k, p in enumerate(pads[c]) if p[1] in RAILS][0]
        km = [k for k, p in enumerate(pads[c]) if p[1] in MASSES][0]
        for i, k in rails:
            if pads[i][k][1] == pads[c][kr][1]:
                d = abs(pads[c][kr][2] - pads[i][k][2]) + abs(pads[c][kr][3] - pads[i][k][3])
                paires.append((d, c, i, k, kr, km))
    pris_c = set(); pris_r = set(); dec = 0.
    for d, c, i, k, kr, km in sorted(paires):
        if c in pris_c or (i, k) in pris_r:
            continue
        pris_c.add(c); pris_r.add((i, k)); dec += 3. * d
        ci = ((corps[i][0] + corps[i][2]) / 2, (corps[i][1] + corps[i][3]) / 2)
        dm = math.hypot(pads[c][km][2] - ci[0], pads[c][km][3] - ci[1])
        dr = math.hypot(pads[c][kr][2] - ci[0], pads[c][kr][3] - ci[1])
        if dm < dr + .5:
            dec += 2.                                      # masse tournée vers le CI : pas de place pour son via
    D["decouplage"] = dec
    # B3 alignement sur la broche : pour chaque broche de CI, le passif le mieux aligné
    al = 0.
    for net, v in SIGNAL.items():
        for i, k in v:
            if not EST_CI[i]:
                continue
            n, _, x, y, bx, _ = pads[i][k]
            horiz = (bx[2] - bx[0]) >= (bx[3] - bx[1])
            ds = [abs(pads[j][kk][3] - y) if horiz else abs(pads[j][kk][2] - x) for j, kk in v if not EST_CI[j]]
            if ds:
                al += .8 * min(min(ds), 1.5)
    D["alignement"] = al
    # B5 passifs d'un même net de part et d'autre
    cote = 0.
    for net, v in SIGNAL.items():
        pas_ = [(j, kk) for j, kk in v if not EST_CI[j]]
        if len(pas_) < 2:
            continue
        ci = [(pads[j][kk][2], pads[j][kk][3]) for j, kk in v if EST_CI[j]]
        nd = ci[0] if ci else (sum(pads[j][kk][2] for j, kk in pas_) / len(pas_), sum(pads[j][kk][3] for j, kk in pas_) / len(pas_))
        vec = []
        for j, kk in pas_:
            cx = (corps[j][0] + corps[j][2]) / 2 - nd[0]; cy = (corps[j][1] + corps[j][3]) / 2 - nd[1]
            l = math.hypot(cx, cy) or 1.; vec.append((cx / l, cy / l))
        for a, c in itertools.combinations(vec, 2):
            cote += 1.5 * max(0., a[0] * c[0] + a[1] * c[1])
    D["cotes"] = cote
    # B4 compacité : périmètre et écart au carré
    gx0 = min(c[0] for c in corps); gy0 = min(c[1] for c in corps); gx1 = max(c[2] for c in corps); gy1 = max(c[3] for c in corps)
    D["compacite"] = .6 * ((gx1 - gx0) + (gy1 - gy0)) + .2 * abs((gx1 - gx0) - (gy1 - gy0))
    # B6 places des vias
    vp = 0.
    for i, k in A_VIA:
        cx = (corps[i][0] + corps[i][2]) / 2; cy = (corps[i][1] + corps[i][3]) / 2
        vp += 3. * place_via(i, k, corps, pads, cx, cy)
    D["vias"] = vp
    # B8 place de la référence sérigraphiée contre le corps, hors des autres corps
    rf = 0.
    for i in range(N):
        ok = False
        for cote in "gdhb":
            bx = boite_ref(i, corps, cote)
            if not any(j != i and inter(bx, corps[j]) > 0 for j in range(N)) and not any(inter(bx, o) > 0 for o in OBST):
                ok = True; break
        rf += 0. if ok else 1.5
    D["references"] = rf
    # chevauchements (mous pendant le recuit, interdits à la fin)
    ov = 0.
    m = MARGE / 2
    ex = [(c[0] - m, c[1] - m, c[2] + m, c[3] + m) for c in corps]
    for i in range(N):
        for j in range(i + 1, N):
            ov += inter(ex[i], ex[j])
        for o in OBST:
            ov += inter(ex[i], o)
    D["chevauchement"] = w_ov * ov
    iso = 0.
    for i in range(N):
        for p in pads[i]:
            if p[5] != "CTRL":
                for q in CTRL_DEHORS:
                    if math.hypot(p[2] - q[0], p[3] - q[1]) < ISO_CTRL:
                        iso += 5.
    D["isolement"] = iso
    tot = sum(D.values())
    return (tot, D, ov) if detail else tot


g = lambda v: round(v / PAS) * PAS
X = [0.] * N; Y = [0.] * N; R = [0] * N
for i in range(N):
    if i == C0:
        X[i], Y[i], R[i] = X0, Y0, ROT0
    else:
        X[i] = X0 + g(random.uniform(-8, 8)); Y[i] = Y0 + g(random.uniform(-8, 8)); R[i] = random.randrange(4)
MOB = [i for i in range(N) if i != C0]
LIES = {i: sorted({j for k, p in enumerate(GEO[i][0][1]) if p[1] in NETS and p[1] not in MASSES
                   for j, _ in NETS[p[1]] if j != i}) for i in range(N)}

# RETOUCHE : on part du placement du concepteur, seuls les composants de MOBILES bougent, de DMAX mm au plus
# (rotations comprises) ; les vias du bloc suivent leur pastille, rotation comprise
MOBILES = [x for x in os.environ.get("MOBILES", "").split(",") if x]
DMAX = float(os.environ.get("DMAX", "1.5"))
if os.environ.get("MESURE") == "1" or MOBILES:      # coût du placement existant, sans rien déplacer
    for i, f in enumerate(FPS):
        X[i], Y[i] = mm(f.GetPosition().x), mm(f.GetPosition().y)
        R[i] = [0, 90, 180, 270].index(int(round(f.GetOrientationDegrees())) % 360)
    if MOBILES:
        MOB = [REF.index(r) for r in MOBILES]
        XI, YI, RI = list(X), list(Y), list(R)
    else:
        ITER = 0
hors_retouche = lambda i: MOBILES and (abs(X[i] - XI[i]) > DMAX + 1e-9 or abs(Y[i] - YI[i]) > DMAX + 1e-9)
T0, T1 = 4., .02
c_act = cout(X, Y, R, 5.)
best = None
for it in range(ITER):
    fr = it / ITER
    T = T0 * (T1 / T0) ** fr
    w_ov = 5. + 300. * fr
    if it % 2000 == 0:
        c_act = cout(X, Y, R, w_ov)
    sauv = (list(X), list(Y), list(R))
    u = random.random(); i = random.choice(MOB)
    amp = max(1, int(round((4 if MOBILES else 8) * (1 - fr))))
    if u < .5:
        X[i] += PAS * random.randint(-amp, amp); Y[i] += PAS * random.randint(-amp, amp)
    elif u < .7:
        R[i] = random.randrange(4)
    elif MOBILES:
        pass
    elif u < .85:
        j = random.choice(MOB)
        if j != i and EST_CI[j] == EST_CI[i]:
            X[i], X[j] = X[j], X[i]; Y[i], Y[j] = Y[j], Y[i]
    else:
        if LIES[i]:
            j = random.choice(LIES[i])
            X[i] = X[j] + g(random.uniform(-4, 4)); Y[i] = Y[j] + g(random.uniform(-4, 4))
    if hors_retouche(i):
        X, Y, R = sauv; continue
    c_n = cout(X, Y, R, w_ov)
    if c_n <= c_act or random.random() < math.exp(-(c_n - c_act) / T):
        c_act = c_n
    else:
        X, Y, R = sauv

# descente déterministe : chaque composant, petits pas et rotations, jusqu'à ce que plus rien n'améliore
W_FIN = 400.
c_act = cout(X, Y, R, W_FIN)
for tour in range(0 if os.environ.get("MESURE") == "1" else 30):
    mieux = False
    for i in MOB:
        for dx, dy, rr in [(dx * PAS, dy * PAS, None) for dx in range(-4, 5) for dy in range(-4, 5) if dx or dy] + \
                          [(0, 0, r_) for r_ in range(4)]:
            x0_, y0_, r0_ = X[i], Y[i], R[i]
            X[i] += dx; Y[i] += dy
            if rr is not None:
                R[i] = rr
            c_n = cout(X, Y, R, W_FIN) if not hors_retouche(i) else 1e18
            if c_n < c_act - 1e-6:
                c_act = c_n; mieux = True
            else:
                X[i], Y[i], R[i] = x0_, y0_, r0_
    if not mieux:
        break

# pastilles sur la grille de routage de df2 (0,05 mm), comme le fait df2 lui-même : son recalage ne défera rien
GN = 50000
def sur_grille(i):
    ps = [p for p in GEO[i][R[i]][1] if not p[1].startswith("unconnected")]
    def cand(vals):
        s = {0}
        for v in vals:
            r_ = v % GN; s |= {-r_, GN - r_}
        return [d for d in s if abs(d) <= GN // 2]
    xs = [int(round((X[i] + p[2]) * NM)) for p in ps]; ys = [int(round((Y[i] + p[3]) * NM)) for p in ps]
    best_ = None
    for dx in cand(xs):
        for dy in cand(ys):
            hors = sum(((x + dx) % GN != 0) + ((y + dy) % GN != 0) + 10 * (((x + dx) % GN != 0) and ((y + dy) % GN != 0))
                       for x, y in zip(xs, ys))
            cle = (hors, abs(dx) + abs(dy))
            if best_ is None or cle < best_[0]:
                best_ = (cle, dx, dy)
    X[i] = (int(round(X[i] * NM)) + best_[1]) / NM; Y[i] = (int(round(Y[i] * NM)) + best_[2]) / NM
for i in range(N):
    if not MOBILES or i in MOB:
        sur_grille(i)
# B10 calage fin des CI : deux broches de CI d'un même net qui se font face (axes parallèles, moins de 0,3 mm
# de décalage) sont mises exactement dans l'axe ; c'est le CI le plus loin du central qui glisse
cales = []
for net, v in SIGNAL.items():
    ci_ = [(i, k) for i, k in v if EST_CI[i]]
    for (i, k), (j, kk) in itertools.combinations(ci_, 2):
        corps, pads = etat_geo(X, Y, R)
        a = pads[i][k]; c = pads[j][kk]
        ha = abs(c[2] - a[2]) >= abs(c[3] - a[3])         # liaison plutôt horizontale : on annule l'écart en y
        d = (c[3] - a[3]) if ha else (c[2] - a[2])
        if 1e-4 < abs(d) <= .3:
            m = j if math.hypot(X[j] - X0, Y[j] - Y0) >= math.hypot(X[i] - X0, Y[i] - Y0) else i
            if m == C0:
                continue
            sg = -1 if m == j else 1
            sv = (X[m], Y[m]); c_av = cout(X, Y, R, W_FIN)
            if ha:
                Y[m] += sg * d
            else:
                X[m] += sg * d
            c_ap, D_, ov_ = cout(X, Y, R, W_FIN, True)
            if ov_ > 1e-6:
                X[m], Y[m] = sv
            else:
                cales.append("%s calé de %.3f mm (%s)" % (REF[m], d, net))
tot, D, ov = cout(X, Y, R, W_FIN, True)
for i, f in enumerate(FPS):
    f.SetOrientationDegrees([0, 90, 180, 270][R[i]])
    f.SetPosition(pcbnew.VECTOR2I(int(round(X[i] * NM)), int(round(Y[i] * NM))))
if MOBILES:                                          # vias du bloc : suivent leur pastille, rotation comprise
    suivis = []
    for v in [x.Cast() for x in grp.GetItems() if x.Type() == pcbnew.PCB_VIA_T]:
        c_ = [(abs(p.GetPosition().x - v.GetPosition().x) + abs(p.GetPosition().y - v.GetPosition().y), f, p.GetNumber())
              for f in FPS for p in f.Pads() if p.GetNetCode() == v.GetNetCode()]
        if c_:
            _, f, n_ = min(c_, key=lambda t: t[0])
            p = [q for q in f.Pads() if q.GetNumber() == n_][0]
            suivis.append((v, FPS.index(f), n_, v.GetPosition().x - p.GetPosition().x, v.GetPosition().y - p.GetPosition().y,
                           f.GetOrientationDegrees()))
for i, f in enumerate(FPS):
    f.SetOrientationDegrees([0, 90, 180, 270][R[i]])
    f.SetPosition(pcbnew.VECTOR2I(int(round(X[i] * NM)), int(round(Y[i] * NM))))
if MOBILES:
    for v, i, n_, ox, oy, r0 in suivis:
        p = [q for q in FPS[i].Pads() if q.GetNumber() == n_][0]
        a = math.radians(-(FPS[i].GetOrientationDegrees() - r0))      # KiCad : y vers le bas
        rx, ry = ox * math.cos(a) - oy * math.sin(a), ox * math.sin(a) + oy * math.cos(a)
        v.SetPosition(pcbnew.VECTOR2I(int(round((p.GetPosition().x + rx) / GN)) * GN, int(round((p.GetPosition().y + ry) / GN)) * GN))
pcbnew.SaveBoard(SOR, b, True)
print(json.dumps({"graine": GRAINE, "central": REF[C0], "cout": round(tot, 2), "cales": cales, "chevauchement_mm2": round(ov, 4),
                  "detail": {k: round(v, 2) for k, v in D.items()}}, ensure_ascii=False))
