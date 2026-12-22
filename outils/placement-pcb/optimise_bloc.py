"""Cherche le meilleur placement d'un bloc fonctionnel (Python de KiCad, KiCad fermé, sur une COPIE).

Usage : optimise_bloc.py entree.kicad_pcb prefixe_sortie
        GROUPE="..."  ESSAIS=8  ITERATIONS=200000  GARDE=3  AIRE=.2
Écrit prefixe0.kicad_pcb (le meilleur), prefixe1..., bloc placé avec ses vias de masse et d'alimentation, NON ROUTÉ :
les pistes et vias du groupe sont retirés. À router ensuite par df2.py (GARDE_VIAS=1 VIAS_SORTIE=1).

Déduit de la carte, donc du placement actuel : chaque CI prend le condensateur de découplage le plus proche ;
un sous-bloc = un CI et ses passifs. Refus : bloc sur deux faces, ou à plusieurs masses (l'isolement n'est pas traité).
Le calcul est fait par optimise_bloc.cs, compilé avec le csc.exe livré avec Windows (.NET Framework 4)."""
import sys, os, math, hashlib, subprocess, tempfile
import pcbnew

ENT, PREF = sys.argv[1:3]
GROUPE = os.environ.get("GROUPE", "PCMC comparateur et rampe")
ESSAIS, ITER = int(os.environ.get("ESSAIS", "8")), int(os.environ.get("ITERATIONS", "200000"))
GARDE, AIRE = int(os.environ.get("GARDE", "3")), os.environ.get("AIRE", ".2")
MASSES = {"GND", "GND_CTRL"}
RAILS = set(os.environ.get("RAILS", "RAIL_3V3_PRI,3V3_ISO,RAIL_3V3_BIAS,RAIL_3V3_SEC,RAIL_8V25").split(","))
CSC = r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
ICI = os.path.dirname(os.path.abspath(__file__))
mm = pcbnew.ToMM
court = lambda p: p.GetNetname().split("/")[-1]


def groupe(b):
    g = [g for g in b.Groups() if g.GetName() == GROUPE]
    if len(g) != 1:
        sys.exit("groupe introuvable ou en double : %r" % GROUPE)
    it = [i.Cast() for i in g[0].GetItems()]
    return g[0], {i.GetReference(): i for i in it if i.GetClass() == "FOOTPRINT"}, [i for i in it if i.GetClass() in ("PCB_VIA", "PCB_TRACK", "PCB_ARC")]


def extrait(b, FP):
    """Décrit le bloc pour optimise_bloc.cs (format en tête de ce fichier-là)."""
    if len({f.GetLayer() for f in FP.values()}) != 1:
        sys.exit("refus : composants sur les deux faces")
    PADS = {"%s.%s" % (r, p.GetNumber()): p for r, f in sorted(FP.items()) for p in f.Pads() if p.GetNumber()}
    if len(PADS) != sum(1 for f in FP.values() for p in f.Pads() if p.GetNumber()):
        sys.exit("refus : un composant a deux pastilles de même numéro")
    masses = {court(p) for p in PADS.values()} & MASSES
    if len(masses) > 1:
        sys.exit("refus : plusieurs masses %s, l'isolement n'est pas traité" % sorted(masses))
    dehors = {p.GetNetname() for f in b.GetFootprints() if f.GetReference() not in FP for p in f.Pads()}
    ci = {r for r, f in FP.items() if len(list(f.Pads())) > 2}
    dist = lambda a, c: math.hypot(PADS[a].GetPosition().x - PADS[c].GetPosition().x, PADS[a].GetPosition().y - PADS[c].GetPosition().y)
    de = lambda r, noms: [k for k, p in PADS.items() if k.rsplit(".", 1)[0] == r and court(p) in noms]
    ref = lambda k: k.rsplit(".", 1)[0]
    L = []
    for r, f in sorted(FP.items()):
        a, pos = f.GetOrientationDegrees(), f.GetPosition()
        if abs(a / 90 - round(a / 90)) > 1e-6:
            sys.exit("refus : %s n'est pas à 0/90/180/270°" % r)
        f.SetOrientationDegrees(0)
        cy = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
        bb = cy.BBox() if cy.OutlineCount() else f.GetBoundingBox(False)
        L.append("F %s %.4f %.4f %d %.4f %.4f %.4f %.4f" % (r, mm(pos.x), mm(pos.y), round(a) % 360, *(mm(v) for v in (
            bb.GetLeft() - pos.x, bb.GetTop() - pos.y, bb.GetRight() - pos.x, bb.GetBottom() - pos.y))))
        for p in f.Pads():
            if p.GetNumber():
                q, t = p.GetPosition(), p.GetBoundingBox()
                L.append("P %s %s %.4f %.4f %.4f %.4f" % (p.GetNumber(), (court(p) or "libre_" + r + p.GetNumber()).replace(" ", "_"),
                         mm(q.x - pos.x), mm(q.y - pos.y), mm(t.GetWidth()) / 2, mm(t.GetHeight()) / 2))
        f.SetOrientationDegrees(a)
    # découplage : un condensateur par CI, le plus proche ; ceux qui restent vont au CI le plus proche
    cond = {r: (de(r, RAILS)[0], de(r, MASSES)[0]) for r in FP if r.startswith("C") and r not in ci and de(r, RAILS) and de(r, MASSES)}
    alim = {r: de(r, RAILS) for r in ci if de(r, RAILS)}
    paires = sorted((dist(k, cond[c][0]), r, c) for r in alim for k in alim[r] for c in cond if court(PADS[k]) == court(PADS[cond[c][0]]))
    lien, pris = {}, set()
    for _, r, c in paires:
        if r not in lien and c not in pris:
            lien[r] = [c]; pris.add(c)
    for _, r, c in paires:
        if c not in pris:
            lien.setdefault(r, []).append(c); pris.add(c)
        lien.setdefault(r, [c])
    for r, cs in sorted(lien.items()):
        for n, c in enumerate(cs):
            for k in (alim[r] if n == 0 else alim[r][:1]):
                if court(PADS[k]) == court(PADS[cond[c][0]]):
                    m = min(de(r, MASSES), key=lambda q: dist(q, k), default="-")
                    L.append("D %s %s %s %s" % (k, cond[c][0], m, cond[c][1]))
    # signaux, sorties, vias
    nets = {}
    for k, p in PADS.items():
        if court(p) in MASSES or (court(p) in RAILS and (ref(k) in cond or ref(k) not in ci)):
            L.append("V " + k)
        elif p.GetNetname() and not court(p).startswith("unconnected") and court(p) not in RAILS:
            nets.setdefault(p.GetNetname(), []).append(k)
    for n, ks in sorted(nets.items(), key=lambda x: (len(x[1]), x[0])):
        if len({ref(k) for k in ks}) > 1 or len(ks) > 1:
            L.append("S " + " ".join(ks))
        elif n in dehors:
            L.append("V " + ks[0])
        if n in dehors:
            L.append("E " + " ".join(ks))
    # sous-blocs : CI + découplage, CI + passifs reliés, passifs d'un même net
    K = {tuple(sorted({r, *cs})) for r, cs in lien.items()}
    for r in ci:
        K.add(tuple(sorted({r, *lien.get(r, []), *(ref(k) for ks in nets.values() if any(ref(q) == r for q in ks) for k in ks if ref(k) not in ci)})))
    K |= {tuple(sorted({ref(k) for k in ks if ref(k) not in ci})) for ks in nets.values()}
    L += ["K " + " ".join(k) for k in sorted(K) if 1 < len(k) < len(FP)]
    print("découplages :", ", ".join("%s-%s" % (r, "+".join(c)) for r, c in sorted(lien.items())))
    return L


def compile_cs():
    src = os.path.join(ICI, "optimise_bloc.cs")
    exe = os.path.join(tempfile.gettempdir(), "optimise_bloc_%s.exe" % hashlib.md5(open(src, "rb").read()).hexdigest()[:10])
    if not os.path.exists(exe):
        r = subprocess.run([CSC, "-nologo", "-o+", "-out:" + exe, src], capture_output=True, text=True, errors="replace")
        if r.returncode:
            sys.exit(r.stdout + r.stderr)
    return exe


b = pcbnew.LoadBoard(ENT)
_, FP, _ = groupe(b)
with tempfile.TemporaryDirectory() as tmp:
    geo = os.path.join(tmp, "bloc.txt")
    open(geo, "w", encoding="utf-8").write("\n".join(extrait(b, FP)) + "\n")
    fils = max(1, min(8, (os.cpu_count() or 2) // 2))
    r = subprocess.run([compile_cs(), geo, os.path.join(tmp, "p"), str(ESSAIS), str(ITER), str(fils), AIRE], capture_output=True, text=True, errors="replace")
    print(r.stdout.strip())
    if r.returncode:
        sys.exit(r.stderr)
    for k in range(min(GARDE, ESSAIS)):
        sortie = "%s%d.kicad_pcb" % (PREF, k)
        if os.path.abspath(sortie) == os.path.abspath(ENT):
            sys.exit("refus : la sortie écraserait l'entrée")
        b = pcbnew.LoadBoard(ENT); g, FP, CUIVRE = groupe(b)
        for i in CUIVRE:
            g.RemoveItem(i); b.Delete(i)
        P = lambda x, y: pcbnew.VECTOR2I(int(round(float(x) * 1e6)), int(round(float(y) * 1e6)))
        for l in open(os.path.join(tmp, "p%d.txt" % k)):
            t = l.split()
            if t[0] == "F":
                FP[t[1]].SetOrientationDegrees(float(t[4])); FP[t[1]].SetPosition(P(t[2], t[3]))
            else:
                r_, n_ = t[1].rsplit(".", 1)
                p = [p for p in FP[r_].Pads() if p.GetNumber() == n_][0]
                if court(p) in MASSES | RAILS:      # les vias de sortie des signaux sont posés par df2.py
                    v = pcbnew.PCB_VIA(b); v.SetPosition(P(t[2], t[3])); v.SetWidth(600000); v.SetDrill(300000)
                    v.SetNetCode(p.GetNetCode()); b.Add(v); g.AddItem(v)
        boite = lambda f: f.GetBoundingBox(False)
        gene = sorted({f.GetReference() for f in b.GetFootprints() if f.GetReference() not in FP and f.GetLayer() == next(iter(FP.values())).GetLayer()
                       for q in FP.values() if boite(f).Intersects(boite(q))})
        pcbnew.SaveBoard(sortie, b, True)
        print("écrit :", sortie, ("| ATTENTION, touche d'autres blocs : " + ", ".join(gene)) if gene else "")
