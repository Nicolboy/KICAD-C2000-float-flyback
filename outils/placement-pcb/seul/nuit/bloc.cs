// placeroute : place et route ensemble un bloc de composants sur une couche, au-dessus d'un plan de masse.
//  Phase 1 : recuit très rapide sur un modèle simple (élastiques droits), des dizaines de départs au hasard.
//  Phase 2 : les meilleurs placements sont VRAIMENT routés (recherche de chemin à 45°, vias compris) à chaque essai,
//            et le recuit continue sur le coût mesuré du tracé réel.
// Usage : placeroute.exe bloc.txt sortie departs iter1 iter2 fils graine
using System; using System.Collections.Generic; using System.Globalization; using System.IO; using System.Linq; using System.Threading.Tasks;

class Pad { public int part, net; public string num; public double ox, oy, hx, hy; }
class Part { public string name; public double cx0, cy0, cx1, cy1; public List<int> pads = new List<int>(); public double x0, y0; public int r0; }
class Net { public string name; public double w = 1, width = .25; public char role = 'N'; public List<int> pads = new List<int>(); public bool plane, exit, hv, ctl; }
struct Obj { public double ax, ay, bx, by, r; public bool rect; public int net; public int kind; }   // kind 0 pastille, 1 piste, 2 via
class Place { public double[] x, y; public int[] r; public Place Copy() { return new Place { x = (double[])x.Clone(), y = (double[])y.Clone(), r = (int[])r.Clone() }; } }
class Poly { public int net; public double width; public List<double[]> p; }
class Layout { public List<Poly> tracks = new List<Poly>(); public List<double[]> vias = new List<double[]>(); public List<double[]> labels = new List<double[]>(); public double J; public string info; public int fail; public double sort; }

static class M {
  public static List<Part> parts = new List<Part>(); public static List<Pad> pads = new List<Pad>(); public static List<Net> nets = new List<Net>();
  public static List<double[]> supply = new List<double[]>(), loops = new List<double[]>(); public static List<int> viaPads = new List<int>(), exitPads = new List<int>(); public static List<int[]> exitNets = new List<int[]>();
  public static List<int> sigs = new List<int>(); public static double HV = 1.1; public static bool bar, anyHv; public static double bx0, bx1; public static List<bool> fix = new List<bool>();
  public static double C(int a, int b) { if (a < 0 || b < 0) return 0; if (nets[a].name.StartsWith("NC_") || nets[b].name.StartsWith("NC_")) return CLR; return nets[a].hv != nets[b].hv ? HV : nets[a].hv && a != b ? .5 : CLR; }
  public static double wArea = .12, GAP = .3, wFail = 60, wSort = 2, CLR = .2, VR = .3, MASK = .1;
  static List<string> fixes = new List<string>();
  static double D(string s) { return double.Parse(s, CultureInfo.InvariantCulture); }
  public static int PadId(string q) { int k = q.LastIndexOf('.'); int f = parts.FindIndex(p => p.name == q.Substring(0, k)); return parts[f].pads.First(i => pads[i].num == q.Substring(k + 1)); }
  public static void Load(string f) {
    foreach (var l in File.ReadAllLines(f)) { var t = l.Split(' '); switch (t[0]) {
      case "part": parts.Add(new Part { name = t[1], x0 = D(t[2]), y0 = D(t[3]), r0 = int.Parse(t[4]), cx0 = D(t[5]), cy0 = D(t[6]), cx1 = D(t[7]), cy1 = D(t[8]) }); break;
      case "pad": int n = nets.FindIndex(q => q.name == t[2]); if (n < 0) { n = nets.Count; nets.Add(new Net { name = t[2] }); }
        nets[n].pads.Add(pads.Count); parts.Last().pads.Add(pads.Count); pads.Add(new Pad { part = parts.Count - 1, num = t[1], net = n, ox = D(t[3]), oy = D(t[4]), hx = D(t[5]), hy = D(t[6]) }); break;
      case "net": var e = nets.First(q => q.name == t[1]); e.w = D(t[2]); e.width = D(t[3]); e.role = t[4][0]; e.plane = t[4] == "P"; e.exit = t.Skip(5).Contains("sort"); e.hv = t.Skip(5).Contains("ht"); e.ctl = t.Skip(5).Contains("ctl"); break;
      case "fixe": fixes.Add(t[1]); break; case "barriere": bar = true; bx0 = D(t[1]); bx1 = D(t[2]); break;
      case "supply": supply.Add(new[] { PadId(t[1]), PadId(t[2]), PadId(t[3]), PadId(t[4]), D(t[5]) }); break;
      case "loop": loops.Add(new[] { PadId(t[1]), PadId(t[2]), D(t[3]) }); break;
      case "via": viaPads.Add(PadId(t[1])); break;
      case "area": wArea = D(t[1]); break; case "ecart": GAP = D(t[1]); break; case "echec": wFail = D(t[1]); break; } }
    anyHv = nets.Any(n => n.hv);
    foreach (var p in parts) fix.Add(fixes.Contains(p.name));
    for (int n = 0; n < nets.Count; n++) { if (nets[n].plane) continue; if (nets[n].pads.Count > 1) sigs.Add(n); if (nets[n].exit) { if (nets[n].pads.Count == 1) viaPads.Add(nets[n].pads[0]); else exitNets.Add(new[] { n }); exitPads.AddRange(nets[n].pads.Count == 1 ? nets[n].pads : new List<int>()); } }
  }
}

class Worker {
  int NP = M.pads.Count, NF = M.parts.Count; public double[] px, py, hx, hy, c0, c1, c2, c3; double X0, Y0, X1, Y1;
  double[,] seg = new double[80, 4]; int[] sn = new int[80]; int ns;
  public Worker() { px = new double[NP]; py = new double[NP]; hx = new double[NP]; hy = new double[NP]; c0 = new double[NF]; c1 = new double[NF]; c2 = new double[NF]; c3 = new double[NF]; }
  public void Geo(Place s) {
    X0 = Y0 = 1e9; X1 = Y1 = -1e9;
    for (int i = 0; i < NF; i++) { var f = M.parts[i]; int r = s.r[i]; double c = r == 0 ? 1 : r == 2 ? -1 : 0, q = r == 1 ? 1 : r == 3 ? -1 : 0;
      double ax = f.cx0 * c + f.cy0 * q, bx = f.cx1 * c + f.cy1 * q, ay = -f.cx0 * q + f.cy0 * c, by = -f.cx1 * q + f.cy1 * c;
      c0[i] = s.x[i] + Math.Min(ax, bx); c2[i] = s.x[i] + Math.Max(ax, bx); c1[i] = s.y[i] + Math.Min(ay, by); c3[i] = s.y[i] + Math.Max(ay, by);
      if (c0[i] < X0) X0 = c0[i]; if (c1[i] < Y0) Y0 = c1[i]; if (c2[i] > X1) X1 = c2[i]; if (c3[i] > Y1) Y1 = c3[i];
      foreach (int p in f.pads) { var a = M.pads[p]; px[p] = s.x[i] + a.ox * c + a.oy * q; py[p] = s.y[i] - a.ox * q + a.oy * c; if (c != 0) { hx[p] = a.hx; hy[p] = a.hy; } else { hx[p] = a.hy; hy[p] = a.hx; } } } }
  static double Oct(double dx, double dy) { dx = Math.Abs(dx); dy = Math.Abs(dy); return dx > dy ? dx + .41421356 * dy : dy + .41421356 * dx; }
  double PO(int a, int b) { return Oct(px[a] - px[b], py[a] - py[b]); }
  double Overlap(double gap) { double o = 0; for (int i = 1; i < NF; i++) for (int j = 0; j < i; j++) { double a = Math.Min(c2[i], c2[j]) - Math.Max(c0[i], c0[j]) + gap; if (a <= 0) continue; double b = Math.Min(c3[i], c3[j]) - Math.Max(c1[i], c1[j]) + gap; if (b > 0) o += .4 + Math.Min(a, b) + .2 * a * b; } 
    if (M.bar) for (int p = 0; p < NP; p++) { if (M.fix[M.pads[p].part]) continue; double d = M.nets[M.pads[p].net].ctl ? px[p] + hx[p] + .35 - M.bx0 : M.bx1 - (px[p] - hx[p] - .35); if (d > 0) o += .3 + .5 * d; }
    if (M.anyHv) for (int p = 1; p < NP; p++) for (int q = 0; q < p; q++) if (M.pads[p].part != M.pads[q].part && M.nets[M.pads[p].net].hv != M.nets[M.pads[q].net].hv && !M.nets[M.pads[p].net].name.StartsWith("NC_") && !M.nets[M.pads[q].net].name.StartsWith("NC_")) { double a = Math.Max(0, Math.Abs(px[p] - px[q]) - hx[p] - hx[q]), b = Math.Max(0, Math.Abs(py[p] - py[q]) - hy[p] - hy[q]), d = M.HV + .05 - Math.Sqrt(a * a + b * b); if (d > 0) o += .1 + .5 * d; }
    return o; }
  // coût électrique commun aux deux phases : boucles d'alimentation et de courant pulsé
  double Loops() { double c = 0; foreach (var s in M.supply) { double a = PO((int)s[0], (int)s[1]), g = PO((int)s[2], (int)s[3]); c += s[4] * (a + .5 * g); } foreach (var l in M.loops) c += l[2] * PO((int)l[0], (int)l[1]); return c; }
  static double Orient(double ax, double ay, double bx, double by, double cx, double cy) { return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax); }
  static bool SegHit(double ax, double ay, double bx, double by, double cx, double cy, double hx, double hy) { // Liang-Barsky
    double t0 = 0, t1 = 1, d = bx - ax, a, b; if (d > -1e-9 && d < 1e-9) { if (Math.Abs(ax - cx) >= hx) return false; } else { a = (cx - hx - ax) / d; b = (cx + hx - ax) / d; if (a > b) { d = a; a = b; b = d; } if (a > t0) t0 = a; if (b < t1) t1 = b; }
    d = by - ay; if (d > -1e-9 && d < 1e-9) { if (Math.Abs(ay - cy) >= hy) return false; } else { a = (cy - hy - ay) / d; b = (cy + hy - ay) / d; if (a > b) { d = a; a = b; b = d; } if (a > t0) t0 = a; if (b < t1) t1 = b; } return t0 < t1; }
  void Band(int a, int b) { seg[ns, 0] = px[a]; seg[ns, 1] = py[a]; seg[ns, 2] = px[b]; seg[ns, 3] = py[b]; sn[ns++] = M.pads[a].net; }
  int[] tree = new int[16]; int[] link = new int[32];
  int Tree(List<int> q) { // arbre minimal : couples (a,b) dans link
    int m = q.Count, k = 0; uint inn = 1; for (int c = 1; c < m; c++) { double best = 1e9; int bi = 0, bj = 0; for (int i = 0; i < m; i++) if ((inn >> i & 1) != 0) for (int j = 0; j < m; j++) if ((inn >> j & 1) == 0) { double d = PO(q[i], q[j]); if (d < best) { best = d; bi = i; bj = j; } } inn |= 1u << bj; link[k++] = q[bj]; link[k++] = q[bi]; } return k / 2; }
  public double Fast(Place s) {
    Geo(s); ns = 0; double J = 40 * Overlap(M.GAP) + 1.0 * Loops(); double W = X1 - X0, H = Y1 - Y0; J += M.wArea * W * H + 3 * Math.Max(0, Math.Max(W / H, H / W) - 1.3);
    foreach (var u in M.supply) Band((int)u[0], (int)u[1]);
    foreach (int n in M.sigs) { int k = Tree(M.nets[n].pads); for (int i = 0; i < k; i++) { int a = link[2 * i], b = link[2 * i + 1]; Band(a, b); J += M.nets[n].w * PO(a, b); double dx = Math.Abs(px[a] - px[b]), dy = Math.Abs(py[a] - py[b]); if (dx > .01 && dy > .01 && Math.Abs(dx - dy) > .01) J += .3; } }
    double bad = 0;
    for (int i = 0; i < ns; i++) { double ax = seg[i, 0], ay = seg[i, 1], bx = seg[i, 2], by = seg[i, 3];
      for (int p = 0; p < NP; p++) if (M.pads[p].net != sn[i] && SegHit(ax, ay, bx, by, px[p], py[p], hx[p] + .28, hy[p] + .28)) bad += SegHit(ax, ay, bx, by, px[p], py[p], hx[p] * .6, hy[p] * .6) ? 1 : .4;
      for (int j = 0; j < i; j++) if (sn[j] != sn[i]) { double d1 = Orient(ax, ay, bx, by, seg[j, 0], seg[j, 1]), d2 = Orient(ax, ay, bx, by, seg[j, 2], seg[j, 3]); if (d1 * d2 < 0) { double d3 = Orient(seg[j, 0], seg[j, 1], seg[j, 2], seg[j, 3], ax, ay), d4 = Orient(seg[j, 0], seg[j, 1], seg[j, 2], seg[j, 3], bx, by); if (d3 * d4 < 0) bad += 2; } } }
    J += 4 * bad;
    foreach (int p in M.viaPads) { double best = 9; for (int d = 0; d < 4; d++) { double vx = px[p] + (d == 0 ? 1 : d == 1 ? -1 : 0) * (hx[p] + .4), vy = py[p] + (d == 2 ? 1 : d == 3 ? -1 : 0) * (hy[p] + .4); double c = d < 2 ? hx[p] : hy[p]; int f = M.pads[p].part;
        if (M.parts[f].pads.Count == 2 && vx > c0[f] + .45 && vx < c2[f] - .45 && vy > c1[f] + .45 && vy < c3[f] - .45) continue;
        for (int i = 0; i < NP && c < best; i++) if (i != p && Math.Abs(vx - px[i]) < hx[i] + (M.pads[i].net == M.pads[p].net ? .4 : .5) && Math.Abs(vy - py[i]) < hy[i] + (M.pads[i].net == M.pads[p].net ? .4 : .5)) c += 5;
        if (c < best) best = c; } J += best; }
    foreach (var n in M.nets) if (n.exit) { double m = 9; foreach (int p in n.pads) m = Math.Min(m, Math.Min(Math.Min(px[p] - hx[p] - X0, X1 - px[p] - hx[p]), Math.Min(py[p] - hy[p] - Y0, Y1 - py[p] - hy[p]))); J += 2 * m; }
    foreach (int p in M.exitPads) J += .05 * Math.Min(Math.Min(px[p] - X0, X1 - px[p]), Math.Min(py[p] - Y0, Y1 - py[p]));
    for (int n = 0; n < M.nets.Count; n++) if (M.nets[n].role == 'V') foreach (int v in M.nets[n].pads) for (int p = 0; p < NP; p++) if (M.nets[M.pads[p].net].role == 'A' && M.pads[p].part != M.pads[v].part) { double a = Math.Max(0, Math.Abs(px[p] - px[v]) - hx[p] - hx[v]), b = Math.Max(0, Math.Abs(py[p] - py[v]) - hy[p] - hy[v]); double d2 = a * a + b * b; if (d2 < 2.25) J += .8 * (1 - d2 / 2.25); }
    return J; }

  // ------------------------------------------------------------------ routage réel
  const double G = .05; int gw, gh; double gx, gy; const int MAX = 720; bool[] blk = new bool[MAX * MAX]; byte[] tgt = new byte[MAX * MAX]; float[] near = new float[MAX * MAX];
  float[] gs = new float[MAX * MAX * 8]; int[] st = new int[MAX * MAX * 8]; int[] prev = new int[MAX * MAX * 8]; int stamp = 0; List<Obj> objs = new List<Obj>();
  float[] hk = new float[1 << 21]; int[] hv = new int[1 << 21]; int hn;
  void Push(float k, int v) { int i = hn++; while (i > 0) { int p = (i - 1) >> 1; if (hk[p] <= k) break; hk[i] = hk[p]; hv[i] = hv[p]; i = p; } hk[i] = k; hv[i] = v; }
  int Pop(out float k) { k = hk[0]; int r = hv[0]; float q = hk[--hn]; int v = hv[hn]; int i = 0; while (true) { int c = 2 * i + 1; if (c >= hn) break; if (c + 1 < hn && hk[c + 1] < hk[c]) c++; if (hk[c] >= q) break; hk[i] = hk[c]; hv[i] = hv[c]; i = c; } hk[i] = q; hv[i] = v; return r; }
  static double PtSeg(double x, double y, double ax, double ay, double bx, double by) { double dx = bx - ax, dy = by - ay, l = dx * dx + dy * dy, t = l < 1e-12 ? 0 : ((x - ax) * dx + (y - ay) * dy) / l; if (t < 0) t = 0; if (t > 1) t = 1; dx = ax + t * dx - x; dy = ay + t * dy - y; return Math.Sqrt(dx * dx + dy * dy); }
  static double PtObj(ref Obj o, double x, double y) { if (o.rect) { double a = Math.Max(0, Math.Abs(x - o.ax) - o.bx), b = Math.Max(0, Math.Abs(y - o.ay) - o.by); return Math.Sqrt(a * a + b * b); } return Math.Max(0, PtSeg(x, y, o.ax, o.ay, o.bx, o.by) - o.r); }
  static double SegSeg(double ax, double ay, double bx, double by, double cx, double cy, double dx, double dy) { if (Orient(ax, ay, bx, by, cx, cy) * Orient(ax, ay, bx, by, dx, dy) < 0 && Orient(cx, cy, dx, dy, ax, ay) * Orient(cx, cy, dx, dy, bx, by) < 0) return 0; return Math.Min(Math.Min(PtSeg(ax, ay, cx, cy, dx, dy), PtSeg(bx, by, cx, cy, dx, dy)), Math.Min(PtSeg(cx, cy, ax, ay, bx, by), PtSeg(dx, dy, ax, ay, bx, by))); }
  static double SegObj(double ax, double ay, double bx, double by, ref Obj o) { if (!o.rect) return SegSeg(ax, ay, bx, by, o.ax, o.ay, o.bx, o.by) - o.r; if (SegHit(ax, ay, bx, by, o.ax, o.ay, o.bx, o.by) || PtObj(ref o, ax, ay) == 0 || PtObj(ref o, bx, by) == 0) return 0;
    double m = Math.Min(PtObj(ref o, ax, ay), PtObj(ref o, bx, by)); for (int i = 0; i < 4; i++) m = Math.Min(m, PtSeg(o.ax + ((i & 1) == 0 ? o.bx : -o.bx), o.ay + ((i & 2) == 0 ? o.by : -o.by), ax, ay, bx, by)); return m; }
  bool Free(double ax, double ay, double bx, double by, double r, int net) { for (int i = 0; i < objs.Count; i++) { var o = objs[i]; if (o.net != net && SegObj(ax, ay, bx, by, ref o) - r < M.C(o.net, net) - 1e-4) return false; } return true; }
  static readonly int[] DX = { 1, 1, 0, -1, -1, -1, 0, 1 }, DY = { 0, 1, 1, 1, 0, -1, -1, -1 };
  void Maps(int net, double w) { int n = gw * gh; Array.Clear(blk, 0, n); Array.Clear(tgt, 0, n); Array.Clear(near, 0, n); char role = M.nets[net].role;
    foreach (var oo in objs) { var o = oo; if (o.net == net) continue; char ro = o.net < 0 ? 'N' : M.nets[o.net].role; bool soft = role == 'V' && ro == 'A' || role == 'A' && ro == 'V'; double R = M.C(o.net, net) + w / 2 + (o.net < 0 ? .01 : .02), S = soft ? R + 1.0 : R;
      double x0, y0, x1, y1; if (o.rect) { x0 = o.ax - o.bx; x1 = o.ax + o.bx; y0 = o.ay - o.by; y1 = o.ay + o.by; } else { x0 = Math.Min(o.ax, o.bx) - o.r; x1 = Math.Max(o.ax, o.bx) + o.r; y0 = Math.Min(o.ay, o.by) - o.r; y1 = Math.Max(o.ay, o.by) + o.r; }
      int i0 = Math.Max(0, (int)((x0 - S - gx) / G)), i1 = Math.Min(gw - 1, (int)((x1 + S - gx) / G) + 1), j0 = Math.Max(0, (int)((y0 - S - gy) / G)), j1 = Math.Min(gh - 1, (int)((y1 + S - gy) / G) + 1);
      for (int j = j0; j <= j1; j++) for (int i = i0; i <= i1; i++) { int c = j * gw + i; if (blk[c]) continue; double d = PtObj(ref o, gx + i * G, gy + j * G); if (d < R) blk[c] = true; else if (soft && d < S) near[c] += (float)(1.5 * (1 - (d - R) / 1.0)); } } }
  // chemin du centre de la pastille a vers l'arbre déjà posé du net (pastilles 'dest' et pistes)
  Poly Path(int a, List<int> dest, List<Poly> own, double w) {
    int net = M.pads[a].net; Maps(net, w); int tx0 = 9999, ty0 = 9999, tx1 = -1, ty1 = -1; Action<int, int> T = (i, j) => { if (i < 0 || j < 0 || i >= gw || j >= gh) return; tgt[j * gw + i] = 1; if (i < tx0) tx0 = i; if (i > tx1) tx1 = i; if (j < ty0) ty0 = j; if (j > ty1) ty1 = j; };
    foreach (int d in dest) T((int)Math.Round((px[d] - gx) / G), (int)Math.Round((py[d] - gy) / G));
    foreach (var t in own) for (int k = 0; k + 1 < t.p.Count; k++) { double L = Math.Max(Math.Abs(t.p[k + 1][0] - t.p[k][0]), Math.Abs(t.p[k + 1][1] - t.p[k][1])); int m = (int)(L / G); for (int q = 1; q < m; q++) T((int)Math.Round((t.p[k][0] + (t.p[k + 1][0] - t.p[k][0]) * q / m - gx) / G), (int)Math.Round((t.p[k][1] + (t.p[k + 1][1] - t.p[k][1]) * q / m - gy) / G)); }
    int si = (int)Math.Round((px[a] - gx) / G), sj = (int)Math.Round((py[a] - gy) / G); if (blk[sj * gw + si]) return null; stamp++; hn = 0; int cell = sj * gw + si;
    for (int d = 0; d < 8; d++) { int v = cell * 8 + d; gs[v] = (float)((d & 1) == 1 ? .02 : 0); st[v] = stamp; prev[v] = -1; Push(gs[v], v); } int end = -1; int pops = 0;
    while (hn > 0) { float k; int v = Pop(out k); int c = v >> 3, d = v & 7; if (tgt[c] == 1 && c != cell) { end = v; break; } int i = c % gw, j = c / gw; float g0 = gs[v]; double hh = Hx(i, j, tx0, ty0, tx1, ty1); if (k > g0 + hh + 1e-3) continue; if (++pops > 700000) break;
      for (int e = -2; e <= 2; e++) { int nd = (d + e) & 7; if (prev[v] < 0 && e != 0) continue; int ni = i + DX[nd], nj = j + DY[nd]; if (ni < 0 || nj < 0 || ni >= gw || nj >= gh) continue; int nc = nj * gw + ni; if (blk[nc]) continue; double st1 = ((nd & 1) == 1 ? 1.41421356 : 1) * G; float ng = (float)(g0 + st1 * (1 + near[nc]) + (e == 0 ? 0 : (e == 1 || e == -1) ? .12 : .3)); int nv = nc * 8 + nd;
        if (st[nv] != stamp || ng < gs[nv] - 1e-6f) { st[nv] = stamp; gs[nv] = ng; prev[nv] = v; Push((float)(ng + Hx(ni, nj, tx0, ty0, tx1, ty1)), nv); } } }
    if (end < 0) return null;
    var cells = new List<int>(); var dirs = new List<int>(); for (int v = end; v >= 0; v = prev[v]) { cells.Add(v >> 3); dirs.Add(v & 7); } cells.Reverse(); dirs.Reverse();
    // suite de droites (direction, point de passage), la première par le centre exact de a, la dernière par l'arrivée exacte
    var ld = new List<int>(); var lx = new List<double>(); var ly = new List<double>(); for (int k = 1; k < cells.Count; k++) if (ld.Count == 0 || dirs[k] != ld[ld.Count - 1]) { ld.Add(dirs[k]); lx.Add(gx + (cells[k] % gw) * G); ly.Add(gy + (cells[k] / gw) * G); }
    int ec = cells[cells.Count - 1]; double ex = gx + (ec % gw) * G, ey = gy + (ec / gw) * G; int pd = -1; foreach (int d in dest) if (Math.Abs(px[d] - ex) < .0251 && Math.Abs(py[d] - ey) < .0251) pd = d;
    double[] sA = null; if (pd >= 0) { ex = px[pd]; ey = py[pd]; } else { double bd = 1e9; foreach (var t in own) for (int k = 0; k + 1 < t.p.Count; k++) { double d = PtSeg(ex, ey, t.p[k][0], t.p[k][1], t.p[k + 1][0], t.p[k + 1][1]); if (d < bd) { bd = d; sA = new[] { t.p[k][0], t.p[k][1], t.p[k + 1][0], t.p[k + 1][1] }; } } }
    for (int tr = 0; tr < 6; tr++) { int m = ld.Count; var P = new List<double[]>(); P.Add(new[] { px[a], py[a] }); lx[0] = px[a]; ly[0] = py[a]; bool ok = true;
      if (pd >= 0) { if (m == 1) { double cr = DX[ld[0]] * (ey - py[a]) - DY[ld[0]] * (ex - px[a]); if (Math.Abs(cr) > 1e-6) { int s = cr > 0 ? 1 : -1; int nd = (ld[0] + s) & 7; double mx = (px[a] + ex) / 2, my = (py[a] + ey) / 2; ld.Insert(1, nd); lx.Insert(1, mx); ly.Insert(1, my); ld.Insert(2, ld[0]); lx.Insert(2, ex); ly.Insert(2, ey); continue; } } else { lx[m - 1] = ex; ly[m - 1] = ey; } }
      for (int k = 0; k + 1 < m && ok; k++) { double den = DX[ld[k]] * DY[ld[k + 1]] - DY[ld[k]] * DX[ld[k + 1]]; if (Math.Abs(den) < 1e-9) { ok = false; break; } double t = ((lx[k + 1] - lx[k]) * DY[ld[k + 1]] - (ly[k + 1] - ly[k]) * DX[ld[k + 1]]) / den; P.Add(new[] { lx[k] + t * DX[ld[k]], ly[k] + t * DY[ld[k]] }); }
      if (!ok) return null;
      if (pd >= 0) P.Add(new[] { ex, ey }); else { double ux = sA[2] - sA[0], uy = sA[3] - sA[1], den = DX[ld[m - 1]] * uy - DY[ld[m - 1]] * ux; if (Math.Abs(den) < 1e-9) return null; double t = ((sA[0] - lx[m - 1]) * uy - (sA[1] - ly[m - 1]) * ux) / den; double qx = lx[m - 1] + t * DX[ld[m - 1]], qy = ly[m - 1] + t * DY[ld[m - 1]]; if (PtSeg(qx, qy, sA[0], sA[1], sA[2], sA[3]) > 1e-6) return null; P.Add(new[] { qx, qy }); }
      int inv = -1; for (int k = 0; k < m; k++) if ((P[k + 1][0] - P[k][0]) * DX[ld[k]] + (P[k + 1][1] - P[k][1]) * DY[ld[k]] < 1e-7) { inv = k; break; }
      if (inv >= 0 && m > 2 && inv > 0 && inv < m - 1) { ld.RemoveAt(inv); lx.RemoveAt(inv); ly.RemoveAt(inv); if (ld[inv] == ld[inv - 1]) { ld.RemoveAt(inv); lx.RemoveAt(inv); ly.RemoveAt(inv); if (inv == ld.Count && pd >= 0) { lx[inv - 1] = ex; ly[inv - 1] = ey; } } continue; }
      if (inv >= 0) return null;
      for (int k = 0; k + 1 < P.Count; k++) if (!Free(P[k][0], P[k][1], P[k + 1][0], P[k + 1][1], w / 2, net)) return null;
      return new Poly { net = net, width = w, p = P }; }
    return null; }
  static double Hx(int i, int j, int x0, int y0, int x1, int y1) { return Oct(i < x0 ? x0 - i : i > x1 ? i - x1 : 0, j < y0 ? y0 - j : j > y1 ? j - y1 : 0) * G * .999; }
  void AddPoly(Poly t) { for (int k = 0; k + 1 < t.p.Count; k++) objs.Add(new Obj { ax = t.p[k][0], ay = t.p[k][1], bx = t.p[k + 1][0], by = t.p[k + 1][1], r = t.width / 2, net = t.net, kind = 1 }); }
  static double Len(Poly t) { double l = 0; for (int k = 0; k + 1 < t.p.Count; k++) l += Math.Sqrt((t.p[k + 1][0] - t.p[k][0]) * (t.p[k + 1][0] - t.p[k][0]) + (t.p[k + 1][1] - t.p[k][1]) * (t.p[k + 1][1] - t.p[k][1])); return l; }
  double WP(int p) { return Math.Min(hx[p], hy[p]) < .2 ? .25 : .4; }
  double Bord(double x, double y) { return Math.Max(0, Math.Min(Math.Min(x - X0, X1 - x), Math.Min(y - Y0, Y1 - y))); }
  bool Via(int p, Layout L, double[] want, bool sort = false) { int net = M.pads[p].net, f = M.pads[p].part; double best = 1e9, bx = 0, by = 0; double w = M.nets[net].plane ? WP(p) : Math.Min(M.nets[net].width, WP(p) < .3 ? .25 : .6);
    for (int d = 0; d < 8; d++) for (int e = 0; e < (sort ? 24 : 4); e++) { double ux = DX[d], uy = DY[d], t; double cl = M.VR + M.MASK; if ((d & 1) == 0) t = (d == 0 || d == 4 ? hx[p] : hy[p]) + cl; else { double lo = Math.Min(hx[p], hy[p]), a = hx[p], b = hy[p]; t = lo + cl; double lo2 = Math.Max(0, t - a), lo3 = Math.Max(0, t - b); while (Math.Sqrt(lo2 * lo2 + lo3 * lo3) < cl) { t += .02; lo2 = Math.Max(0, t - a); lo3 = Math.Max(0, t - b); } } t += e * .25;
        double vx = px[p] + ux * t, vy = py[p] + uy * t; double c = t * ((d & 1) == 1 ? 1.41421356 : 1) + ((d & 1) == 1 ? .15 : 0); if (sort) { c += M.wSort * Bord(vx, vy); for (int i = 0; i < NF; i++) if (vx > c0[i] - .1 && vx < c2[i] + .1 && vy > c1[i] - .1 && vy < c3[i] + .1) c += 4; }
        if (c >= best) continue;
        if (M.parts[f].pads.Count == 2 && vx > c0[f] + .4 && vx < c2[f] - .4 && vy > c1[f] + .4 && vy < c3[f] - .4) continue; // pas entre les pastilles d'un passif
        foreach (var u in M.supply) if ((int)u[1] == p) { int q = (int)u[0]; double dv = Math.Sqrt((vx - px[q]) * (vx - px[q]) + (vy - py[q]) * (vy - py[q])), dc = Math.Sqrt((px[p] - px[q]) * (px[p] - px[q]) + (py[p] - py[q]) * (py[p] - py[q])); if (dv < dc) c += 1.5 * (dc - dv); }
        for (int i = 0; i < NF; i++) if (i != f && vx > c0[i] + .1 && vx < c2[i] - .1 && vy > c1[i] + .1 && vy < c3[i] - .1) c += .8;
        if (want != null) c += .35 * Math.Sqrt((vx - want[0]) * (vx - want[0]) + (vy - want[1]) * (vy - want[1]));
        for (int i = 0; i < ns && c < best; i++) if (sn[i] != net && PtSeg(vx, vy, seg[i, 0], seg[i, 1], seg[i, 2], seg[i, 3]) < .64) c += 1.2;
        if (c >= best) continue; bool ok = true;
        for (int i = 0; i < objs.Count && ok; i++) { var o = objs[i]; double g = PtObj(ref o, vx, vy) - M.VR; if (o.net != net) { if (g < M.C(o.net, net) - 1e-4) ok = false; } else if (o.kind == 2 && g < .1) ok = false; else if (o.kind == 0 && g < M.MASK - 1e-3) ok = false; }
        if (ok && Free(px[p], py[p], vx, vy, w / 2, net)) { best = c; bx = vx; by = vy; } }
    if (best > 1e8) return false; L.vias.Add(new[] { p, bx, by }); objs.Add(new Obj { ax = bx, ay = by, bx = bx, by = by, r = M.VR, net = net, kind = 2 }); var P = new Poly { net = net, width = w, p = new List<double[]> { new[] { px[p], py[p] }, new[] { bx, by } } }; L.tracks.Add(P); AddPoly(P); return true; }

  public Layout Route(Place s, int essais) { Layout best = null; Geo(s); double ov = Overlap(M.GAP); var first = new List<int>();
    gx = Math.Floor((X0 - 1.6) / G) * G; gy = Math.Floor((Y0 - 1.6) / G) * G; gw = (int)((X1 - X0 + 3.2) / G) + 2; gh = (int)((Y1 - Y0 + 3.2) / G) + 2; if (gw > MAX || gh > MAX) return new Layout { J = 1e6, fail = 99, info = "trop grand" };
    for (int e = 0; e < essais; e++) { var L = new Layout(); objs.Clear(); for (int p = 0; p < NP; p++) objs.Add(new Obj { rect = true, ax = px[p], ay = py[p], bx = hx[p], by = hy[p], net = M.pads[p].net });
      if (M.bar) objs.Add(new Obj { rect = true, ax = (M.bx0 + M.bx1) / 2, ay = (Y0 + Y1) / 2, bx = (M.bx1 - M.bx0) / 2, by = 60, net = -1, kind = 3 });
      ns = 0; foreach (int n in M.sigs) { int k = Tree(M.nets[n].pads); for (int i = 0; i < k; i++) Band(link[2 * i], link[2 * i + 1]); }
      foreach (var u in M.supply) { var t = Path((int)u[0], new List<int> { (int)u[1] }, new List<Poly>(), Math.Min(WP((int)u[0]), WP((int)u[1]))); if (t == null) L.fail++; else { L.tracks.Add(t); AddPoly(t); } }
      foreach (var u in M.supply) { if (!Via((int)u[2], L, null)) L.fail++; else { var v = L.vias[L.vias.Count - 1]; if (!Via((int)u[3], L, new[] { v[1], v[2] })) L.fail++; } }
      foreach (int p in M.viaPads) if (M.nets[M.pads[p].net].plane && !M.supply.Any(u => (int)u[2] == p || (int)u[3] == p)) if (!Via(p, L, null)) L.fail++;
      var failed = new List<int>(); foreach (int n in first.Concat(M.sigs.Where(q => !first.Contains(q)).OrderBy(q => { int k = Tree(M.nets[q].pads); double l = 0; for (int i = 0; i < k; i++) l += PO(link[2 * i], link[2 * i + 1]); return l / Math.Max(.5, M.nets[q].w); })).ToList()) {
        var own = new List<Poly>(); int k = Tree(M.nets[n].pads); var lk = link.Take(2 * k).ToArray(); var done = new List<int> { lk[1] }; bool bad = false;
        for (int i = 0; i < k; i++) { var t = Path(lk[2 * i], done, own, Math.Min(M.nets[n].width, Math.Max(.25, 2 * Math.Min(Math.Min(hx[lk[2 * i]], hy[lk[2 * i]]), Math.Min(hx[lk[2 * i + 1]], hy[lk[2 * i + 1]]))))); if (t == null) { L.fail++; bad = true; } else { own.Add(t); AddPoly(t); } done.Add(lk[2 * i]); }
        if (bad) failed.Add(n); L.tracks.AddRange(own); }
      foreach (int n in Enumerable.Range(0, M.nets.Count).Where(q => M.nets[q].exit)) { double sv = 1e9; int bp = -1; int nv = L.vias.Count, nt = L.tracks.Count, no = objs.Count; foreach (int p in M.nets[n].pads) if (Via(p, L, null, true)) { double c = Len(L.tracks[nt]) + M.wSort * Bord(L.vias[nv][1], L.vias[nv][2]); for (int i = 0; i < NF; i++) if (L.vias[nv][1] > c0[i] - .1 && L.vias[nv][1] < c2[i] + .1 && L.vias[nv][2] > c1[i] - .1 && L.vias[nv][2] < c3[i] + .1) c += 4; if (c < sv) { sv = c; bp = p; } L.vias.RemoveRange(nv, 1); L.tracks.RemoveRange(nt, 1); objs.RemoveRange(no, objs.Count - no); } if (bp < 0) L.fail++; else { Via(bp, L, null, true); L.sort += sv; } }
      Score(L, ov); if (best == null || L.J < best.J) best = L; if (failed.Count == 0) break; foreach (int n in failed) { first.Remove(n); first.Insert(0, n); } }
    return best; }
  void Score(Layout L, double ov) { double len = 0, wl = 0, bends = 0, stub = 0; foreach (var t in L.tracks) { double l = Len(t); len += l; bends += Math.Max(0, t.p.Count - 2); if (M.nets[t.net].plane) stub += l; else wl += M.nets[t.net].w * l; for (int k = 0; k + 1 < t.p.Count; k++) { double a = Math.Abs(t.p[k + 1][0] - t.p[k][0]) + Math.Abs(t.p[k + 1][1] - t.p[k][1]); if (a < .3) bends += 1.5; } }
    // couplage réel : longueur de piste agressive, pondérée par la distance à la victime
    double cp = 0; var vic = objs.Where(o => (o.net < 0 ? 'N' : M.nets[o.net].role) == 'V').ToList(); foreach (var o in objs) if (o.kind == 1 && (o.net < 0 ? 'N' : M.nets[o.net].role) == 'A') { double l = Math.Sqrt((o.bx - o.ax) * (o.bx - o.ax) + (o.by - o.ay) * (o.by - o.ay)); int m = (int)(l / .2) + 1; for (int k = 0; k < m; k++) { double f = (k + .5) / m, x = o.ax + f * (o.bx - o.ax), y = o.ay + f * (o.by - o.ay), d = 9; foreach (var vv in vic) { var v = vv; d = Math.Min(d, PtObj(ref v, x, y) - o.r); } cp += l / m / (1 + d * d / .09); } }
    foreach (var o in objs) if (o.kind != 1 && (o.net < 0 ? 'N' : M.nets[o.net].role) == 'A') { double d = 9; foreach (var vv in vic) { var v = vv; double q; if (o.rect && v.rect) { double a = Math.Max(0, Math.Abs(o.ax - v.ax) - o.bx - v.bx), b = Math.Max(0, Math.Abs(o.ay - v.ay) - o.by - v.by); q = Math.Sqrt(a * a + b * b); } else if (o.rect) { var z = o; q = SegObj(v.ax, v.ay, v.bx, v.by, ref z) - v.r; } else q = PtObj(ref v, o.ax, o.ay) - o.r; d = Math.Min(d, Math.Max(0, q)); } cp += 1 / (1 + d * d / .09); }
    // références : rectangle du texte réel, hors pastilles, vias, corps voisins et autres textes
    double lab = 0; for (int f = 0; f < NF; f++) { double hw = M.parts[f].name.Length == 2 ? .69 : 1.07, hh = .46, cx = (c0[f] + c2[f]) / 2, cy = (c1[f] + c3[f]) / 2, best = 2.5, bx = cx, by = cy; for (int d = 0; d < 4; d++) for (int o = 0; o < 9; o++) for (int q = 0; q < 2; q++) { double sl = ((o + 1) / 2) * (o % 2 == 0 ? .3 : -.3), g = .02 + .25 * q, x = d == 0 ? c2[f] + hw + g : d == 1 ? c0[f] - hw - g : cx + sl, y = d == 2 ? c1[f] - hh - g : d == 3 ? c3[f] + hh + g : cy + sl; double c = .12 * Math.Abs(sl) + .3 * q; if (c >= best) continue; bool ok = true;
          for (int i = 0; i < NF && ok; i++) if (i != f && x + hw > c0[i] + .05 && x - hw < c2[i] - .05 && y + hh > c1[i] + .05 && y - hh < c3[i] - .05) ok = false; foreach (var v in L.vias) if (Math.Abs(x - v[1]) < hw + .43 && Math.Abs(y - v[2]) < hh + .43) { ok = false; break; } foreach (var z in L.labels) if (Math.Abs(x - z[1]) < hw + z[3] + .15 && Math.Abs(y - z[2]) < 2 * hh + .1) { ok = false; break; } if (ok) { best = c; bx = x; by = y; } }
      lab += best; L.labels.Add(new[] { f, bx, by, hw, best }); }
    double x0 = X0, y0 = Y0, x1 = X1, y1 = Y1; foreach (var v in L.vias) { x0 = Math.Min(x0, v[1] - .3); x1 = Math.Max(x1, v[1] + .3); y0 = Math.Min(y0, v[2] - .3); y1 = Math.Max(y1, v[2] + .3); } double W = x1 - x0, H = y1 - y0; double ex = 0; foreach (int p in M.exitPads) ex += Math.Min(Math.Min(px[p] - X0, X1 - px[p]), Math.Min(py[p] - Y0, Y1 - py[p]));
    double lo = Loops(), al = 0, sv = 0; foreach (var u in M.supply) foreach (var v in L.vias) if ((int)v[0] == (int)u[1]) { int q = (int)u[0], p = (int)u[1]; double dv = Math.Sqrt((v[1] - px[q]) * (v[1] - px[q]) + (v[2] - py[q]) * (v[2] - py[q])), dc = Math.Sqrt((px[p] - px[q]) * (px[p] - px[q]) + (py[p] - py[q]) * (py[p] - py[q])); if (dv < dc - .01) sv += dc - dv; }
    for (int i = 0; i < NF; i++) { bool ok = false; double xi = c0[i] + c2[i], yi = c1[i] + c3[i]; for (int j = 0; j < NF && !ok; j++) if (j != i) { double dx = Math.Abs(xi - c0[j] - c2[j]) / 2, dy = Math.Abs(yi - c1[j] - c3[j]) / 2; ok = (dx < .011 && dy < 6 || dy < .011 && dx < 6); } if (!ok) al++; }
    L.J = L.sort + .45 * al + .8 * sv + 40 * ov + M.wFail * L.fail + wl + 1.0 * lo + .7 * stub + 6 * cp + .55 * bends + 1.3 * lab + M.wArea * W * H + 3 * Math.Max(0, Math.Max(W / H, H / W) - 1.3) + .15 * ex;
    L.info = string.Format("J {0:F1} | echecs {1}, pistes {2:F1} mm, boucles {3:F1}, couplage {4:F2}, coudes {5:F0}, ref {6:F1}, aire {7:F0} mm2 ({8:F1} x {9:F1}), chev {10:F2}, via avant condensateur {11:F1}, non alignes {12}, sorties {13:F1}", L.J, L.fail, len, lo, cp, bends, lab, W * H, W, H, ov, sv, al, L.sort); }
}

static class Prog {
  static void Move(Place s, Random R, double am, double g, Worker w, Place refp) { var sv = s.Copy(); Move0(s, R, am, g, w, refp); for (int k = 0; k < M.fix.Count; k++) if (M.fix[k]) { s.x[k] = sv.x[k]; s.y[k] = sv.y[k]; s.r[k] = sv.r[k]; } }
  static void Move0(Place s, Random R, double am, double g, Worker w, Place refp) { int nf = M.parts.Count; double u = R.NextDouble(); int i = R.Next(nf);
    if (u < .5) { if (R.Next(3) > 0) s.x[i] += Math.Round((R.NextDouble() * 2 - 1) * am / g) * g; if (R.Next(3) > 0) s.y[i] += Math.Round((R.NextDouble() * 2 - 1) * am / g) * g; }
    else if (u < .6) s.r[i] = (s.r[i] + 1 + R.Next(3)) & 3;
    else if (u < .7) { int j = R.Next(nf); double t = s.x[i]; s.x[i] = s.x[j]; s.x[j] = t; t = s.y[i]; s.y[i] = s.y[j]; s.y[j] = t; if (R.Next(2) == 0) { int q = s.r[i]; s.r[i] = s.r[j]; s.r[j] = q; } }
    else if (u < .85) { int n = M.sigs[R.Next(M.sigs.Count)]; if (R.Next(4) == 0) { if (M.supply.Count == 0) return; var a = M.supply[R.Next(M.supply.Count)]; Align(s, w, (int)a[1], (int)a[0], R); } else { var q = M.nets[n].pads; int a = q[R.Next(q.Count)], b = q[R.Next(q.Count)]; if (M.pads[a].part != M.pads[b].part) Align(s, w, a, b, R); } }
    else { // paquet : le composant et ceux qui lui sont proches
      double r = 2 + R.NextDouble() * 5; double dx = Math.Round((R.NextDouble() * 2 - 1) * am / g) * g, dy = Math.Round((R.NextDouble() * 2 - 1) * am / g) * g; double cx = s.x[i], cy = s.y[i]; bool tour = R.Next(4) == 0; for (int k = 0; k < nf; k++) { double ax = s.x[k] - cx, ay = s.y[k] - cy; if (ax * ax + ay * ay < r * r) { if (tour) { s.x[k] = cx + ay; s.y[k] = cy - ax; s.r[k] = (s.r[k] + 1) & 3; } else { s.x[k] += dx; s.y[k] += dy; } } } } }
  static void Align(Place s, Worker w, int a, int b, Random R) { w.Geo(s); int f = M.pads[a].part; if (R.Next(2) == 0) s.x[f] += w.px[b] - w.px[a]; else s.y[f] += w.py[b] - w.py[a]; }
  static void Main(string[] A) {
    System.Threading.Thread.CurrentThread.CurrentCulture = CultureInfo.InvariantCulture; CultureInfo.DefaultThreadCurrentCulture = CultureInfo.InvariantCulture; M.Load(A[0]); int dep = int.Parse(A[2]), it1 = int.Parse(A[3]), it2 = int.Parse(A[4]), th = int.Parse(A[5]), sd = int.Parse(A[6]); var po = new ParallelOptions { MaxDegreeOfParallelism = th };
    int nf = M.parts.Count; double ccx = (M.parts.Min(p => p.x0) + M.parts.Max(p => p.x0)) / 2, ccy = (M.parts.Min(p => p.y0) + M.parts.Max(p => p.y0)) / 2; var t0 = DateTime.Now;
    var start = new Place { x = M.parts.Select(p => p.x0).ToArray(), y = M.parts.Select(p => p.y0).ToArray(), r = M.parts.Select(p => p.r0).ToArray() }; Console.WriteLine("carte de depart, routee ici : " + new Worker().Route(start, 4).info);
    var r1 = new Tuple<double, Place>[dep]; if (A.Length > 7) { var pl = start.Copy(); foreach (var l in File.ReadAllLines(A[7])) { var t = l.Split(' '); if (t[0] == "part") { int k = M.parts.FindIndex(p => p.name == t[1]); pl.x[k] = double.Parse(t[2]); pl.y[k] = double.Parse(t[3]); pl.r[k] = int.Parse(t[4]) / 90; } } for (int k = 0; k < dep; k++) r1[k] = Tuple.Create(0.0, pl.Copy()); }
    else Parallel.For(0, dep, po, id => { var R = new Random(sd * 1000 + id); var w = new Worker(); var s = start.Copy(); for (int i = 0; i < nf; i++) if (!M.fix[i]) { s.x[i] = ccx + (R.NextDouble() * 2 - 1) * 8; s.y[i] = ccy + (R.NextDouble() * 2 - 1) * 8; s.r[i] = R.Next(4); } double c = w.Fast(s), bc = c; var bs = s.Copy(); for (int k = 0; k < it1; k++) { double f = (double)k / it1, T = 25 * Math.Pow(.002, f); var o = s.Copy(); Move(s, R, Math.Max(.1, 6 * (1 - f) * (1 - f)), f > .6 ? .05 : .25, w, null); double n = w.Fast(s); if (n <= c || R.NextDouble() < Math.Exp((c - n) / T)) { c = n; if (c < bc) { bc = c; bs = s.Copy(); } } else s = o; } r1[id] = Tuple.Create(bc, bs); });
    Console.WriteLine("phase 1 : {0} departs, {1:F0} s, couts {2}", dep, (DateTime.Now - t0).TotalSeconds, string.Join(" ", r1.Select(r => r.Item1).OrderBy(c => c).Take(12).Select(c => c.ToString("F1")))); var t1 = DateTime.Now;
    var sel = r1.OrderBy(r => r.Item1).Take(th).ToArray(); var r2 = new Tuple<Layout, Place>[sel.Length];
    Parallel.For(0, sel.Length, po, id => { var R = new Random(sd * 77 + id); var w = new Worker(); var s = sel[id].Item2.Copy(); var L = w.Route(s, 3); double c = L.J; var bL = L; var bs = s.Copy(); for (int k = 0; k < it2; k++) { double f = (double)k / it2, T = (A.Length > 7 ? 1.2 : 4) * Math.Pow(.02, f); var o = s.Copy(); Move(s, R, Math.Max(.1, 1.6 * (1 - f)), .05, w, null); if (R.Next(3) == 0) Move(s, R, .2, .05, w, null); if (w.Fast(s) > w.Fast(o) + 25) { s = o; continue; } var N = w.Route(s, 2); if (N.J <= c || R.NextDouble() < Math.Exp((c - N.J) / T)) { c = N.J; if (c < bL.J) { bL = N; bs = s.Copy(); } } else s = o; } r2[id] = Tuple.Create(bL, bs); });
    Console.WriteLine("phase 2 : {0} essais routes par placement, {1:F0} s", it2, (DateTime.Now - t1).TotalSeconds); int q0 = 0;
    foreach (var r in r2.OrderBy(r => r.Item1.J).Take(5)) { var L = r.Item1; var s = r.Item2; { var w = new Worker(); w.Geo(start); if (M.fix.Any(f => f)) goto fin; double ox = (w.c0.Min() + w.c2.Max()) / 2, oy = (w.c1.Min() + w.c3.Max()) / 2; w.Geo(s); double dx = Math.Round((ox - (w.c0.Min() + w.c2.Max()) / 2) * 20) / 20, dy = Math.Round((oy - (w.c1.Min() + w.c3.Max()) / 2) * 20) / 20; for (int i = 0; i < nf; i++) { s.x[i] += dx; s.y[i] += dy; } foreach (var v in L.vias) { v[1] += dx; v[2] += dy; } foreach (var v in L.labels) { v[1] += dx; v[2] += dy; } foreach (var t in L.tracks) for (int k = 0; k < t.p.Count; k++) t.p[k] = new[] { t.p[k][0] + dx, t.p[k][1] + dy }; fin: ; } Console.WriteLine(q0 + " : " + L.info); using (var o = new StreamWriter(A[1] + q0++ + ".txt")) { o.WriteLine("# " + L.info); for (int i = 0; i < nf; i++) o.WriteLine("part {0} {1:F5} {2:F5} {3}", M.parts[i].name, s.x[i], s.y[i], s.r[i] * 90); foreach (var v in L.vias) o.WriteLine("via {0} {1:F5} {2:F5}", M.nets[M.pads[(int)v[0]].net].name, v[1], v[2]); foreach (var t in L.tracks) o.WriteLine("piste {0} {1:F3} {2}", M.nets[t.net].name, t.width, string.Join(" ", t.p.Select(p => p[0].ToString("F5") + "," + p[1].ToString("F5")))); foreach (var l in L.labels) o.WriteLine("ref {0} {1:F3} {2:F3} {3:F2}", M.parts[(int)l[0]].name, l[1], l[2], l[4]); } }
  } }
